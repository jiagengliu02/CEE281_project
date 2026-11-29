"""Reduce the completed pedestrian experiments to paired estimates and figures.

Run with Python, matplotlib and NumPy after tools/intersection_studies/intersection_study.py --all.
"""
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, TwoSlopeNorm
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/intersection_study'
SEEDS = [281, 391, 503, 617, 733]
TEAL, BLUE, GOLD = '#15736e', '#37577b', '#bf712f'


def dump_csv(name, rows):
    with (OUT / name).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def load_runs():
    rows = json.loads((OUT / 'summary.json').read_text())
    protocol = json.loads((OUT / 'protocol.json').read_text())
    jobs = {job['name']:job for job in protocol['jobs']}
    assert len(jobs) == len(rows) == len(set(r['name'] for r in rows))
    groups = defaultdict(dict)
    audit = []
    for r in rows:
        with gzip.open(OUT/'runs'/f"{r['name']}.json.gz", 'rt') as f:
            saved = json.load(f)
        run = saved['run']
        job = jobs[r['name']]
        config = {**protocol['base_config'], **job['config']}
        assert saved['fingerprint'] == digest_default({**job, 'config':config})
        assert r['red_light_violations'] == 0
        assert r['completed_vehicles'] + r['unfinished_vehicles'] == r['evaluation_vehicles']
        assert r['completed_pedestrians'] + r['unfinished_pedestrians'] == r['evaluation_pedestrians']
        people = r['evaluation_vehicles'] + r['evaluation_pedestrians']
        r['seconds'] = r['person_time_s'] / people
        r['excess'] = r['person_delay_s'] / people
        r['weighted_seconds'] = (1.5*r['vehicle_travel_s']+r['pedestrian_travel_s']) / (1.5*r['evaluation_vehicles']+r['evaluation_pedestrians'])
        r['car_component'] = r['vehicle_travel_s'] / people
        r['ped_component'] = r['pedestrian_travel_s'] / people
        r['shared_block'] = r['block_time_s']['shared_lane']
        r['turn_yield'] = r['block_time_s']['pedestrian']
        end = config['study']['warmup_s'] + config['study']['evaluation_s']
        r['queues_at_demand_end'] = next(f['queues'] for f in run['series'] if f['t']==end)
        r['queues_after_drain'] = run['series'][-1]['queues']
        r['approach_means'] = {}
        for arm in 'NSEW':
            count = sum(a['evaluation'] and run['network']['routes'][a['route']]['approach']==arm for a in run['arrivals'])
            r['approach_means'][arm] = r['approach_delay_s'][arm] / count if count else 0.
        phases = run['phases']
        longest = max(phases, key=lambda p:p['end_s']-p['start_s'])
        peds = sorted(run['ped_arrivals'], key=lambda p:p['id'])
        ids = digest([{k:v for k,v in p.items() if k!='time'} for p in peds])
        arrivals = digest(run['arrivals'])
        ped_times = digest([p['time'] for p in peds])
        key=(r['block'],r['case'],r['vehicle_multiplier'],r['pedestrian_vph'],r['right_share'],r['diagonal_share'],r['seed'])
        values = groups[key]
        assert values.setdefault('identities',(arrivals,ids)) == (arrivals,ids), key
        assert values.setdefault(r['pattern'],ped_times) == ped_times, key
        audit.append(dict(name=r['name'], seed=r['seed'], vehicles_sha256=arrivals,
                          pedestrians_sha256=ids,times_sha256=ped_times,
                          longest_phase_s=round(longest['end_s']-longest['start_s'],2),longest_stage=longest['stage'],
                          residual_vehicles=r['unfinished_vehicles'],residual_pedestrians=r['unfinished_pedestrians']))
    dump_csv('cohort_audit.csv',audit)
    return rows


def digest_default(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def subset(rows, **select):
    return [r for r in rows if all(r[k] == v for k,v in select.items())]


def pairs(rows, left, right, metric='seconds'):
    keys = ['seed','signal_offset_s','pattern','case','vehicle_multiplier','pedestrian_vph','right_share','diagonal_share']
    select = lambda q: {tuple(r[k] for k in keys):r[metric] for r in subset(rows, **q)}
    a,b = select(left),select(right)
    assert a.keys()==b.keys() and a, (left,right)
    # Collapse the designed offsets within each independent seed.
    return [mean(a[k]-b[k] for k in a if k[0]==s) for s in SEEDS]


def summaries(rows):
    data = []
    conditions = ['block','vehicle_multiplier','pedestrian_vph','right_share','diagonal_share','pattern','case']
    for key in sorted(set(tuple(r[k] for k in conditions) for r in rows)):
        attrs = dict(zip(conditions,key))
        group = subset(rows,**attrs)
        def compare(label, left, right):
            ds = pairs(group,left,right)
            data.append({**attrs,'contrast':label,'mean_s_person':mean(ds),'mean_s_at_1p5_persons_per_car':mean(pairs(group,left,right,'weighted_seconds')),'seed_min':min(ds),'seed_max':max(ds),
                         **dict(zip([f'seed_{s}' for s in SEEDS],ds))})
        if any(r['scheme']=='E' for r in group):
            compare('E-C',{'scheme':'E'},{'scheme':'C'})
            compare('S-E',{'scheme':'S'},{'scheme':'E'})
        for policy in sorted(set(r['policy'] for r in group)):
            compare(f'S-C {policy}',{'scheme':'S','policy':policy},{'scheme':'C','policy':policy})
        if any(r['policy']=='responsive' for r in group):
            for scheme in ['C','S']:
                compare(f'responsive-fixed {scheme}',{'scheme':scheme,'policy':'responsive'},{'scheme':scheme,'policy':'fixed'})
    interactions=[]
    for row in data:
        if row['pattern'] != 'pulse' or row['block'] not in ('rq4','arrival_load'):
            continue
        keys = {k:row[k] for k in conditions if k!='pattern'}
        other, = subset(data,**keys,pattern='dispersed',contrast=row['contrast'])
        values = [row[f'seed_{s}']-other[f'seed_{s}'] for s in SEEDS]
        interactions.append({**keys,'contrast':row['contrast'],'pulse_minus_dispersed_s_person':mean(values),
                             'seed_min':min(values),'seed_max':max(values),
                             'seeds_with_reversal':sum(row[f'seed_{s}']*other[f'seed_{s}']<0 for s in SEEDS),
                             **dict(zip([f'seed_{s}' for s in SEEDS],values))})
    dump_csv('arrival_interactions.csv',interactions)
    dump_csv('paired_effects.csv',data)
    return data


def chart_save(fig,name):
    fig.savefig(OUT/(name+'.png'),dpi=195,bbox_inches='tight',facecolor='white')
    plt.close(fig)


def figures(rows,data):
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#233845'})
    plot_grid(data)
    plot_mechanism(data)
    plot_patterns(data)
    plot_trace()
    plot_scramble_trace()


def plot_grid(data):
    grid=subset(data,block='rq3')
    vals=[r['mean_s_person'] for r in grid]
    diverging = min(vals)<0<max(vals)
    norm = TwoSlopeNorm(0,min(vals),max(vals)) if diverging else Normalize(min(0,min(vals)),max(0,max(vals)))
    palette = 'BrBG_r' if diverging else 'YlOrBr'
    fig,axes = plt.subplots(1,3,figsize=(9.5,3.15),sharey=True,layout='constrained')
    for ax,right in zip(axes,[.1,.2,.3]):
        a=np.array([[subset(grid,vehicle_multiplier=v,pedestrian_vph=p,right_share=right)[0]['mean_s_person'] for v in [.5,1.,1.5]] for p in [150,600,1200]])
        im=ax.imshow(a,origin='lower',cmap=palette,norm=norm,aspect='auto')
        for i,j in np.ndindex(a.shape):
            shade=plt.get_cmap(palette)(norm(a[i,j]))
            color='white' if sum(c*w for c,w in zip(shade,(.213,.715,.072)))<.52 else '#18252a'
            ax.text(j,i,f'{a[i,j]:+.0f}',ha='center',va='center',color=color,weight='bold')
        ax.set(xticks=[0,1,2],xticklabels=['630','1,260','1,890'],yticks=[0,1,2],yticklabels=['150','600','1,200'],title=f'{right:.0%} right turns',xlabel='Vehicles/h')
    axes[0].set_ylabel('Pedestrians/h')
    fig.colorbar(im,ax=axes,shrink=.85,label='S minus C (s/person)')
    chart_save(fig,'rq3_demand')


def plot_mechanism(data):
    fig,axes=plt.subplots(1,3,figsize=(9.5,3.05),sharey=True,layout='constrained')
    for ax,(v,p,r) in zip(axes,[(.5,600,.2),(1.,1200,.3),(1.5,1200,.3)]):
        base=subset(data,block='mechanism',vehicle_multiplier=v)
        for label,color,off in [('E-C',BLUE,-.02),('S-E',GOLD,.02)]:
            pts=sorted(subset(base,contrast=label),key=lambda a:a['diagonal_share'])
            x=[a['diagonal_share']+off for a in pts]
            y=[a['mean_s_person'] for a in pts]
            ax.errorbar(x,y,yerr=[[m-a['seed_min'] for m,a in zip(y,pts)],[a['seed_max']-m for m,a in zip(y,pts)]],marker='o',capsize=3,color=color,label=label)
        ax.axhline(0,color='#999',lw=.8)
        ax.set(xticks=[0,.35,.6],xticklabels=['0%','35%','60%'],xlabel='Diagonal trip share',title=f'{1260*v:,.0f} veh/h · {p:,} ped/h')
    axes[0].set_ylabel('Change (s/person)');axes[-1].legend(frameon=False)
    chart_save(fig,'rq3_mechanism')


def plot_patterns(data):
    fig,axes=plt.subplots(1,2,figsize=(9,3.0),layout='constrained')
    center=subset(data,block='rq4')
    for ax,(a,b,title) in zip(axes,[('S-C fixed','S-C responsive','Scramble minus concurrent'),('responsive-fixed C','responsive-fixed S','Responsive minus fixed timing')]):
        for j,(name,color) in enumerate([(a,BLUE),(b,GOLD)]):
            for i,pattern in enumerate(['dispersed','pulse']):
                q=subset(center,contrast=name,pattern=pattern)[0]
                for k,s in enumerate(SEEDS):
                    ax.scatter(i-.13+j*.26+(k-2)*.014,q[f'seed_{s}'],color=color,s=15,alpha=.7)
                ax.plot([i-.2+j*.26,i-.06+j*.26],[q['mean_s_person']]*2,color=color,lw=2.7,label=name.split()[-1] if i==0 else None)
        ax.axhline(0,color='#999',lw=.8);ax.set(title=title,xticks=[0,1],xticklabels=['Dispersed','Concentrated'],ylabel='Change (s/person)',xlim=(-.42,1.42))
        ax.legend(frameon=False,fontsize=9)
    chart_save(fig,'rq4_patterns')


def plot_trace():
    f=OUT/'runs/stress_missing_C_responsive_281.json.gz'
    run=json.load(gzip.open(f))['run'];series=[s for s in run['series'] if 780<=s['t']<=1320]
    t=[s['t'] for s in series]
    fig,axes=plt.subplots(3,1,figsize=(9,3.8),sharex=True,layout='constrained',gridspec_kw={'height_ratios':[.5,1.2,1.2]})
    colors={'NS_GREEN':TEAL,'EW_GREEN':BLUE,'NS_YELLOW':'#e4b459','EW_YELLOW':'#e4b459'}
    for ph in run['phases']:
        axes[0].axvspan(ph['start_s'],ph['end_s'],color=colors.get(ph['stage'],'#d4dade'),lw=0)
    axes[0].set(yticks=[],ylabel='Phase')
    for axis in axes[1:]:axis.axvspan(900,1140,color='#e7e8eb',label='Missing input')
    for g,color in [('NS',TEAL),('EW',BLUE)]:
        axes[1].plot(t,[sum(s['queues'][a] for a in g) for s in series],color=color,label=g)
    axes[1].set_ylabel('Queued cars');axes[1].legend(ncol=3,loc='upper right',fontsize=8)
    axes[2].plot(t,[s['ped_waiting'] for s in series],color=GOLD)
    axes[2].set(ylabel='Waiting people',xlabel='Simulation time (s)',xlim=(780,1320))
    chart_save(fig,'rq4_detector_trace')


def plot_scramble_trace():
    fig, axes = plt.subplots(3, 1, figsize=(9, 3.1), sharex=True, layout='constrained',
                             gridspec_kw={'height_ratios':[.45,.45,1.4]})
    colors={'NS_GREEN':TEAL,'EW_GREEN':BLUE,'PED_WALK':GOLD,'PED_CLEAR':'#e0b581',
            'NS_YELLOW':'#f2cd67','EW_YELLOW':'#f2cd67'}
    for i,policy in enumerate(['fixed','responsive']):
        with gzip.open(OUT/f'runs/rq4_pulse_0.0_S_{policy}_281.json.gz','rt') as f:
            run=json.load(f)['run']
        if policy == 'fixed':
            wave = [p['time'] for p in run['ped_arrivals'] if 930 <= p['time'] <= 1180]
            axes[2].axvspan(min(wave), max(wave), color='#e4e8ed', zorder=0)
        for phase in run['phases']:
            axes[i].axvspan(phase['start_s'],phase['end_s'],color=colors.get(phase['stage'],'#d4dade'),lw=0)
        axes[i].set(yticks=[],ylabel=policy.title())
        series=[f for f in run['series'] if 930<=f['t']<=1180]
        axes[2].plot([f['t'] for f in series],[sum(f['queues'].values()) for f in series],
                     color=[BLUE,GOLD][i],label=policy.title())
    axes[2].set(ylabel='Queued vehicles',xlabel='Simulation time (s)',xlim=(930,1180))
    axes[2].legend(frameon=False)
    chart_save(fig,'rq4_scramble_trace')


def main():
    rows=load_runs()
    data=summaries(rows)
    figures(rows,data)
    keys=['block','case','vehicle_multiplier','pedestrian_vph','right_share','diagonal_share','pattern','scheme','policy']
    table=[]
    for key in sorted(set(tuple(r[k] for k in keys) for r in rows)):
        labels=dict(zip(keys,key));g=subset(rows,**labels)
        fields=['excess','seconds','car_component','ped_component','turn_yield','shared_block','mean_vehicle_delay_s','mean_pedestrian_delay_s','p95_pedestrian_wait_s','ped_wait_target_violations','maximum_boundary_queue','unfinished_vehicles','unfinished_pedestrians','throughput_during_evaluation','second_wait_s','mean_pedestrian_distance_m','fallback_s','evaluation_pedestrians','evaluation_vehicles']
        table.append({**labels,'runs':len(g),**{k:mean(r[k] for r in g) for k in fields},
            **{f'{arm}_delay_s':mean(r['approach_means'][arm] for r in g) for arm in 'NSEW'},
            **{f'{arm}_max_queue':mean(r['maximum_approach_queues'][arm] for r in g) for arm in 'NSEW'},
            **{f'{arm}_queue_at_demand_end':mean(r['queues_at_demand_end'][arm] for r in g) for arm in 'NSEW'},
            **{f'{arm}_queue_after_drain':mean(r['queues_after_drain'][arm] for r in g) for arm in 'NSEW'}})
    dump_csv('group_metrics.csv',table)
    print('Verified trip pairing, cohorts, stop-line permissions and cache identity for',len(rows),'runs.')


if __name__=='__main__':
    main()
