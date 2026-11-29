"""Run the frozen RQ3/RQ4 study. python3 tools/intersection_studies/intersection_study.py --all

Development seeds select credible fixed plans. Evaluation uses separate seeds.
Every cached run is keyed by configuration AND simulator source SHA256.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import copy
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from intersection.study_model import StudySimulation,experiment_config

OUT=ROOT/'results/intersection_study'
BASE=json.loads((ROOT/'intersection/configs/default.json').read_text())
SEEDS=[281,391,503,617,733]
DEVELOPMENT_SEEDS=[101,102]
SOURCE_FILES=['intersection/study_model.py','intersection/geometry.py','freeway/behavior.py']


def source_hash():
    return hashlib.sha256(b''.join((ROOT/p).read_bytes() for p in SOURCE_FILES)).hexdigest()


def config(scheme,policy,seed,vehicle=1.,pedestrian=600,right=.2,diagonal=.35,**kw):
    b=copy.deepcopy(BASE);b['demand']['vehicle_vph']={a:q*vehicle for a,q in b['demand']['vehicle_vph'].items()}
    b['demand']['pedestrians_per_hour']=pedestrian;b['demand']['diagonal_share']=diagonal
    b['demand']['turn_probabilities']={'L':.18,'T':.82-right,'R':right}
    return experiment_config(b,scheme,policy,seed,**kw)


def task(name,block,c,**labels):return {'name':name,'block':block,'config':c,'labels':labels,'source_sha256':source_hash()}


def execute(job):
    fingerprint=hashlib.sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
    path=OUT/'runs'/f"{job['name']}.json.gz";path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        try:
            with gzip.open(path,'rt') as f:old=json.load(f)
            if old.get('fingerprint')==fingerprint:return old['row']
        except (EOFError, OSError, ValueError):
            pass
    started=time.monotonic();run=StudySimulation(job['config']).run()
    row={'name':job['name'],'block':job['block'],**job['labels'],
        'scheme':job['config']['study']['scheme'],'policy':job['config']['study']['policy'],
        'seed':job['config']['seed'],'source_sha256':job['source_sha256'],
        **run['metrics'],'wall_seconds':round(time.monotonic()-started,3)}
    temporary = path.with_suffix('.partial')
    with gzip.open(temporary,'wt',compresslevel=3) as f:json.dump({'fingerprint':fingerprint,'row':row,'run':run},f,separators=(',',':'))
    temporary.replace(path)
    return row


def write_csv(path,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
        for r in rows:w.writerow({k:json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in r.items()})


def run_jobs(jobs,workers):
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(execute,j):j['name'] for j in jobs}
        for i,f in enumerate(as_completed(futures),1):
            row=f.result();rows.append(row)
            if i%10==0 or i==len(jobs):print(f'{i}/{len(jobs)} complete, elapsed {time.monotonic()-start:.1f}s',flush=True)
    return sorted(rows,key=lambda r:r['name'])


def development(workers):
    jobs=[]
    for scheme in ['C','S']:
        for cycle in [100,120,140]:
            for split in [.45,.55,.65]:
                for d,(vehicle,ped) in enumerate([(.75,300),(1.25,900)]):
                    for seed in DEVELOPMENT_SEEDS:
                        try:c=config(scheme,'fixed',seed,vehicle,ped,cycle_s=cycle,ns_split=split,warmup_s=300,evaluation_s=1200,drain_s=900)
                        except ValueError:continue
                        jobs.append(task(f'dev_{scheme}_{cycle}_{split}_{d}_{seed}','development',c,cycle_s=cycle,ns_split=split,development_case=d))
    rows=run_jobs(jobs,workers);write_csv(OUT/'development.csv',rows)
    chosen={}
    for scheme in ['C','S']:
        options=[]
        for cycle in [100,120,140]:
            for split in [.45,.55,.65]:
                group=[r for r in rows if r['scheme']==scheme and r['cycle_s']==cycle and r['ns_split']==split]
                if len(group)!=4:continue
                score=sum(r['person_delay_s']/(r['evaluation_vehicles']+r['evaluation_pedestrians']) for r in group)/len(group)
                options.append({'cycle_s':cycle,'ns_split':split,'score_person_s':score,'all_development_completed':all(r['all_completed'] for r in group)})
        chosen[scheme]={'common_cycle':min([o for o in options if o['cycle_s']==120],key=lambda o:o['score_person_s']),
            'independent_cycle':min(options,key=lambda o:o['score_person_s']),'candidates':options}
    (OUT/'fixed_plans.json').write_text(json.dumps({'source_sha256':source_hash(),'development_seeds':DEVELOPMENT_SEEDS,'plans':chosen},indent=2))
    print(json.dumps(chosen,indent=2),flush=True)
    return chosen


def evaluation_jobs(plans):
    jobs=[]
    def make(name,block,scheme,policy,seed,vehicle=1.,ped=600,right=.2,diag=.35,plan='common_cycle',**settings):
        timing=plans['S' if scheme=='E' else scheme][plan]
        c=config(scheme,policy,seed,vehicle,ped,right,diag,cycle_s=timing['cycle_s'],ns_split=timing['ns_split'],**settings)
        jobs.append(task(name,block,c,vehicle_multiplier=vehicle,pedestrian_vph=ped,right_share=right,diagonal_share=diag,
            pattern=settings.get('pattern','dispersed'),signal_offset_s=settings.get('signal_offset_s',0),case=settings.get('case','base'),
            cycle_s=timing['cycle_s'],ns_split=timing['ns_split'],dt_s=c['dt_s']))
    # RQ3 primary grid: all 270 paired runs, shared 120 s cycle.
    for vehicle in [.5,1.,1.5]:
        for ped in [150,600,1200]:
            for right in [.1,.2,.3]:
                for scheme in ['C','S']:
                    for seed in SEEDS:make(f'rq3_{vehicle}_{ped}_{right}_{scheme}_{seed}','rq3',scheme,'fixed',seed,vehicle,ped,right)
    # Mechanism: same S timing in E. Independent OD shares, no changed geometry.
    for vehicle,ped,right in [(.5,600,.2),(1.,1200,.3),(1.5,1200,.3)]:
        for diag in [0.,.35,.6]:
            for scheme in ['C','E','S']:
                for seed in SEEDS:make(f'mechanism_{vehicle}_{ped}_{diag}_{scheme}_{seed}','mechanism',scheme,'fixed',seed,vehicle,ped,right,diag)
    # RQ4 main causal comparison: equal counts/OD, multiple signal offsets.
    for pattern in ['dispersed','pulse']:
        for offset in [0.,40.,80.]:
            for scheme in ['C','S']:
                for policy in ['fixed','responsive']:
                    for seed in SEEDS:make(f'rq4_{pattern}_{offset}_{scheme}_{policy}_{seed}','rq4',scheme,policy,seed,1.,600,
                        plan='independent_cycle',pattern=pattern,signal_offset_s=offset)
    # Four additional required stress cases, common demand per controller pairing.
    cases={'direction_shift':{'direction_shift_s':900.,'direction_factors':{'N':.5,'S':.5,'E':820/440+1-410/440,'W':820/440+1-410/440}},
        'missing':{'fault':{'start_s':900.,'end_s':1140.,'kind':'missing'}},
        'delayed':{'fault':{'start_s':900.,'end_s':1140.,'kind':'delay','delay_s':30.}},'heavy':{}}
    for case,settings in cases.items():
        for scheme in ['C','S']:
            for policy in ['fixed','responsive']:
                for seed in SEEDS:make(f'stress_{case}_{scheme}_{policy}_{seed}','stress',scheme,policy,seed,
                    1.8 if case=='heavy' else 1.,1200 if case=='heavy' else 600,plan='independent_cycle',case=case,**settings)
    # Independent cycle check of RQ3, and model/time-step sensitivity at one hard point.
    for scheme in ['C','S']:
        for seed in SEEDS:
            make(f'cycle_{scheme}_{seed}','cycle_sensitivity',scheme,'fixed',seed,1.,1200,.3,plan='independent_cycle')
            for sensitivity in ['base','half_dt','short_ped_gap','slow_walk','short_left_gap']:
                make(f'sensitivity_{sensitivity}_{scheme}_{seed}','sensitivity',scheme,'fixed',seed,1.,1200,.3,case=sensitivity)
                c=jobs[-1]['config']
                if sensitivity=='half_dt':c['dt_s']=.1;jobs[-1]['labels']['dt_s']=.1
                if sensitivity=='short_ped_gap':c['study']['ped_gap_s']=.75
                if sensitivity=='short_left_gap':c['study']['left_gap_s']=4.
                if sensitivity=='slow_walk':
                    c['dynamics']['ped_speed_mps']=[.9,1.2]
                    # Recompute feasible timing with the same cycle/split policy.
                    c=experiment_config(c,scheme,'fixed',seed,**{k:v for k,v in c['study'].items() if k not in ('scheme','policy')})
                    jobs[-1]['config']=c
    # Independent supplemental conditions selected by design, before scoring.
    for scheme in ['C', 'S']:
        for policy in ['fixed', 'responsive']:
            for seed in SEEDS:
                make(f'balanced_{scheme}_{policy}_{seed}', 'stress', scheme, policy,
                     seed, plan='independent_cycle', case='balanced')
                jobs[-1]['config']['demand']['vehicle_vph'] = dict.fromkeys('NSEW', 315.)
                for vehicle, pedestrians in [(.5, 1200), (1.5, 1200)]:
                    for pattern in ['dispersed', 'pulse']:
                        make(f'load_{vehicle}_{pattern}_{scheme}_{policy}_{seed}', 'arrival_load',
                             scheme, policy, seed, vehicle, pedestrians, plan='independent_cycle', pattern=pattern)
                make(f'width_{scheme}_{policy}_{seed}', 'pulse_width', scheme, policy, seed,
                     plan='independent_cycle', pattern='pulse', pulse_width_s=60)
    return jobs


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--pilot',action='store_true');parser.add_argument('--evaluate',action='store_true');parser.add_argument('--all',action='store_true');parser.add_argument('--workers',type=int,default=6);args=parser.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    if args.pilot or args.all:plans=development(args.workers)
    else:
        p=json.loads((OUT/'fixed_plans.json').read_text())
        if p['source_sha256']!=source_hash():raise ValueError('Simulator changed since development; rerun --pilot')
        plans=p['plans']
    if args.evaluate or args.all:
        jobs=evaluation_jobs(plans)
        protocol={'model_source_sha256':source_hash(),'evaluation_seeds':SEEDS,'development_seeds':DEVELOPMENT_SEEDS,
            'warmup_s':300,'evaluation_s':1800,'drain_s':600,'base_config':BASE,'jobs':[{**j, 'config':{k:v for k,v in j['config'].items() if k not in BASE or v!=BASE[k]}} for j in jobs],
            'note':'Frozen before evaluation. Fixed plans selected only on development seeds. Unfinished trips retained at common cutoff.'}
        (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2))
        rows=run_jobs(jobs,args.workers);write_csv(OUT/'summary.csv',rows)
        (OUT/'summary.json').write_text(json.dumps(rows,indent=2))
        print('Evaluation finished:',len(rows),'runs',flush=True)


if __name__=='__main__':main()
