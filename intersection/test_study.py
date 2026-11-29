"""Independent experiment validation: pairing, transitions, motion and trip accounting."""
import copy
import json
import math
from pathlib import Path
import unittest
import sys
from .study_model import StudySimulation,experiment_config,make_demand,network_for,SignalController
from .geometry import sample,distance
from .verify import audit_run,audit_scene

ROOT=Path(__file__).resolve().parent
BASE=json.loads((ROOT/'configs/default.json').read_text())


def audit_pedestrians(run):
    errors=[];checks=0;n=run['network'];d=run['config']['dynamics']
    for f in run['frames']:
        for p in f['peds']:
            if not p[4]:continue
            px,py,_=sample(n['ped_paths'][p[1]],p[2])
            for v in f['cars']:
                x,y,angle=sample(n['routes'][v[1]],v[2]-d['vehicle_length_m']/2)
                if abs(px-x)>7 or abs(py-y)>7:continue
                checks+=1
                dx=(px-x)*math.cos(angle)+(py-y)*math.sin(angle)
                dy=-(px-x)*math.sin(angle)+(py-y)*math.cos(angle)
                # Circle-versus-oriented-rectangle; pedestrian radius 0.28 m.
                a=max(0,abs(dx)-d['vehicle_length_m']/2)
                b=max(0,abs(dy)-d['vehicle_width_m']/2)
                if a*a+b*b<.28**2:errors.append(('pedestrian_vehicle_overlap',f['t'],p[0],v[0]))
    return {'errors':errors,'near_pairs_checked':checks}


class StudyTests(unittest.TestCase):
    def config(self,scheme='C',**kwargs):
        return experiment_config(BASE,scheme,warmup_s=0,evaluation_s=240,drain_s=240,**kwargs)

    def test_paired_od_and_arrivals(self):
        c=self.config();n,_=network_for(c);a,p=make_demand(c,n)
        c['study']['scheme']='S';b,q=make_demand(c,n)
        self.assertEqual((a,p),(b,q))
        c['study']['pattern']='pulse';c['study']['pulse_width_s']=60
        b,q=make_demand(c,n)
        self.assertEqual(a,b)
        strip=lambda rows:sorted([{k:v for k,v in r.items() if k!='time'} for r in rows],key=lambda r:r['id'])
        self.assertEqual(strip(p),strip(q))

    def test_diagonal_trip_identity(self):
        for scheme,legs in [('S',1),('C',2),('E',2)]:
            c=self.config(scheme);c['demand']['vehicle_vph']={a:0 for a in 'NSEW'};c['demand']['diagonal_share']=1
            sim=StudySimulation(c);out=sim.run();trips=out['pedestrian_trips']
            self.assertTrue(out['metrics']['all_completed'])
            self.assertTrue(all(p['legs']==legs for p in trips))
            self.assertEqual(len(set(p['id'] for p in trips)),len(sim.ped_arrivals))
            self.assertTrue(all(p['travel_s']>=p['wait_s'] for p in trips))

    def test_zero_demand(self):
        c=self.config();c['demand']['vehicle_vph']={a:0 for a in 'NSEW'};c['demand']['pedestrians_per_hour']=0
        run=StudySimulation(c).run();self.assertEqual(run['metrics']['person_time_s'],0)
        self.assertTrue(run['metrics']['all_completed'])

    def test_complete_cohort_accounting(self):
        run=StudySimulation(self.config('S')).run();m=run['metrics']
        self.assertTrue(m['all_completed'])
        self.assertAlmostEqual(m['person_time_s'],sum(p['travel_s'] for p in run['pedestrian_trips']+run['vehicle_trips']),places=6)

    def test_fault_uses_stale_age_and_recovers(self):
        c=self.config(policy='responsive',fault={'start_s':60,'end_s':150,'kind':'delay','delay_s':30})
        run=StudySimulation(c).run()
        self.assertGreater(run['metrics']['fallback_s'],50)
        self.assertTrue(any(e['reason']=='stale observation fallback' for e in run['events']))
        self.assertFalse(run['series'][-1]['fallback'])
        for e in run['events']:
            if e.get('measurement_s') is not None:self.assertLessEqual(e['measurement_s'],e['time_s'])

    def test_no_future_demand_leakage(self):
        c=self.config(policy='responsive');a=StudySimulation(c);b=StudySimulation(c)
        b.arrivals=[x for x in b.arrivals if x['time']<120]
        b.ped_arrivals=[x for x in b.ped_arrivals if x['time']<120]
        x=a.run();y=b.run()
        self.assertEqual([e for e in x['events'] if e['time_s']<120],[e for e in y['events'] if e['time_s']<120])

    def test_every_route_and_nonconflicting_motion(self):
        c=self.config();c['demand']['vehicle_vph']={a:0 for a in 'NSEW'};c['demand']['pedestrians_per_hour']=0
        n,_=network_for(c)
        for route in n['routes']:
            sim=StudySimulation(c);a={'id':0,'time':0.,'route':route['index'],'evaluation':True}
            sim.arrivals=[a];sim.car_info={0:a}
            run=sim.run();self.assertEqual(run['metrics']['completed_vehicles'],1,route['id'])


def motion_audits():
    records=[]
    for scheme,policy in [('C','fixed'),('C','responsive'),('S','fixed'),('S','responsive'),('E','fixed')]:
        c=experiment_config(BASE,scheme,policy,seed=9001,warmup_s=0,evaluation_s=360,drain_s=360)
        c['frame_interval_s']=c['dt_s'];c['demand']['pedestrians_per_hour']=1200
        c['demand']['vehicle_vph']={a:q*1.5 for a,q in c['demand']['vehicle_vph'].items()}
        run=StudySimulation(c,True).run();audit=audit_run(run);p=audit_pedestrians(run)
        errors=audit['errors']+p['errors']
        record={'scheme':scheme,'policy':policy,'passed':not errors,'error_count':len(errors),'first_errors':errors[:12],
            'frames':len(run['frames']),'pedestrian_vehicle_checks':p['near_pairs_checked'],'metrics':run['metrics']}
        records.append(record);print(scheme,policy,'errors',len(errors),errors[:3],flush=True)
    out=ROOT.parent/'results/intersection_study';out.mkdir(parents=True,exist_ok=True)
    (out/'motion_verification.json').write_text(json.dumps({'passed':all(r['passed'] for r in records),'runs':records},indent=2))
    return all(r['passed'] for r in records)


def audit_evaluation():
    """Inspect every integration step in three preselected scored stress cases."""
    out = ROOT.parent / 'results/intersection_study'
    protocol = json.loads((out / 'protocol.json').read_text())
    records = []
    for name in ('rq4_pulse_80.0_C_responsive_281', 'rq4_pulse_80.0_S_fixed_281',
                 'stress_heavy_C_fixed_391'):
        job = next(job for job in protocol['jobs'] if job['name']==name)
        config = {**protocol['base_config'], **job['config']}
        config['frame_interval_s'] = config['dt_s']
        run = StudySimulation(config, True).run()
        vehicle = audit_run(run)
        pedestrian = audit_pedestrians(run)
        errors = vehicle['errors'] + pedestrian['errors']
        records.append(dict(name=name, errors=len(errors), first_errors=errors[:5],
                            frames=vehicle['frames_audited'], pairs=pedestrian['near_pairs_checked']))
    (out / 'evaluation_motion_audit.json').write_text(json.dumps(records, indent=2))
    return not any(row['errors'] for row in records)


if __name__=='__main__':
    if '--audit-evaluation' in sys.argv:
        raise SystemExit(0 if audit_evaluation() else 1)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(StudyTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    ok=motion_audits()
    raise SystemExit(0 if result.wasSuccessful() and ok else 1)
