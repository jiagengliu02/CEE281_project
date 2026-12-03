"""Reproducible RQ3/RQ4 experiment on the retained Westwood/Le Conte geometry.

IDM vehicle motion, geometric vehicle reservations, local pedestrian yielding,
complete corner-to-corner pedestrian trips, and detector-fed bounded actuation.
The stage-one model/viewer remain available for historical geometry review.
"""
from dataclasses import dataclass
from functools import lru_cache
import copy
import hashlib
import json
import math
import random
import numpy as np

from freeway.behavior import idm_acceleration, motion
from .geometry import build_network, sample, distance
from .model import Car

MODEL_VERSION = 'westwood-pedestrian-3'
GATE_APPROACH_MARGIN_M = .7
OPPOSITE = {'N':'S','S':'N','E':'W','W':'E'}


@lru_cache(maxsize=12)
def geometry_cache(config_json):
    c = json.loads(config_json)
    n = build_network(c)
    # Conflict intervals include vehicle half-width, pedestrian radius and margin.
    # Arc coordinates describe front bumper (vehicle) and pedestrian centre.
    gates = {}
    for r in n['routes']:
        ss = np.arange(max(0,r['stop_s']-5), r['connector_end_s']+5, .4)
        xy = np.array([sample(r,s)[:2] for s in ss])
        for p in n['ped_paths']:
            ps = np.arange(0,p['length']+.01,.4)
            pq = np.array([sample(p,s)[:2] for s in ps])
            pairs = np.argwhere(((xy[:,None,:]-pq[None,:,:])**2).sum(axis=2)<1.75**2)
            if len(pairs):
                gates[(r['index'],p['index'])] = (float(ss[pairs[:,0].min()]-.5),
                    float(ss[pairs[:,0].max()]+.5),float(ps[pairs[:,1].min()]-.5),
                    float(ps[pairs[:,1].max()]+.5))
    shared = {}
    for r in n['routes']:
        for q in n['routes']:
            if r['lane_id']==q['lane_id'] or r['approach']!=q['approach']:continue
            if distance(sample(r,0)[:2],sample(q,0)[:2])>.5:continue
            bound=min(r['stop_s'],q['stop_s'])
            for station in np.arange(0,bound,.25):
                if distance(sample(r,station)[:2],sample(q,station)[:2])>2.6:
                    bound=float(station);break
            shared[f"{r['index']}:{q['index']}"]=bound
    n['shared_until_s']=shared
    return n,gates


def network_for(c):
    return geometry_cache(json.dumps({k:c[k] for k in ('geometry','dynamics','reference','origin','name')},sort_keys=True))


def percentile(values,q):
    return float(np.percentile(values,q)) if values else None


def make_demand(c,n):
    """Pedestrian identities/OD/counts stay fixed when their arrival times change."""
    st=c['study']; warm=st['warmup_s']; end=warm+st['evaluation_s']
    cars=[];peds=[]
    for arm,rate in c['demand']['vehicle_vph'].items():
        rng=random.Random(f"{c['seed']}:vehicle:{arm}")
        change=st.get('direction_shift_s',end)
        factor=st.get('direction_factors',{}).get(arm,1.)
        for lo,hi,multiplier in [(0,min(change,end),1.),(min(change,end),end,factor)]:
            t=lo
            while rate*multiplier>0 and hi>lo:
                t+=rng.expovariate(rate*multiplier/3600)
                if t>=hi:break
                turn=rng.choices(['L','T','R'],[c['demand']['turn_probabilities'][a] for a in ['L','T','R']])[0]
                route=rng.choice([r for r in n['routes'] if r['approach']==arm and r['turn']==turn])
                cars.append({'time':t,'route':route['index']})
    cars.sort(key=lambda x:x['time'])
    for i,a in enumerate(cars):a['id']=i;a['evaluation']=a['time']>=warm
    rng=random.Random(f"{c['seed']}:pedestrian-identities")
    pulse_rng=random.Random(f"{c['seed']}:pedestrian-pulse-times")
    for start,duration in [(0,warm),(warm,st['evaluation_s'])]:
        number=round(c['demand']['pedestrians_per_hour']*duration/3600)
        # Uniform conditional-on-count arrivals; identical counts for every pattern.
        times=sorted(start+rng.random()*duration for _ in range(number))
        for t in times:
            diagonal=rng.random()<c['demand']['diagonal_share']
            path=rng.choice([p for p in n['ped_paths'] if p['diagonal']==diagonal])
            speed=rng.uniform(*c['dynamics']['ped_speed_mps'])
            alternate=rng.randrange(2)
            if st.get('pattern','dispersed')=='pulse' and start==warm:
                interval=st.get('pulse_interval_s',600.)
                width=st.get('pulse_width_s',120.)
                block=math.floor((t-warm)/interval)
                # Distribute within each block's pulse; preserve all identities.
                t=warm+block*interval+st.get('pulse_offset_s',120.)+pulse_rng.random()*width
                t=min(end-1e-6,t)
            peds.append({'id':len(peds),'time':t,'origin':path['origin'],
                'destination':path['destination'],'direct_route':path['index'],
                'speed':speed,'alternate':alternate,'evaluation':start==warm})
    peds.sort(key=lambda p:(p['time'],p['id']))
    return cars,peds


@dataclass
class Trip:
    id: int
    born: float
    legs: tuple
    speed: float
    evaluation: bool
    reference_s: float
    origin: str
    destination: str
    leg: int=0
    s: float=0.
    walking: bool=False
    wait: float=0.
    second_wait: float=0.
    crossing_hold: float=0.
    distance: float=0.
    leg_wait: float=0.
    max_leg_wait: float=0.
    leg_wait_start: float=0.

    @property
    def route(self):return self.legs[self.leg]


class SignalController:
    """Consumes sampled observations only; no agent lists or future arrivals."""
    def __init__(self,c,n):
        self.c=c;self.st=c['study'];self.scheme=self.st['scheme']
        self.clear={g:math.ceil(max(p['length'] for p in n['ped_paths']
            if (not p['diagonal'] and self.ped_group(p)==g))/min(c['dynamics']['ped_speed_mps']))+1
            for g in ('NS','EW')}
        self.exclusive_clear=math.ceil(max(p['length'] for p in n['ped_paths'])/min(c['dynamics']['ped_speed_mps']))+1
        self.sequence=['NS_GREEN','NS_YELLOW','NS_CLEAR','EW_GREEN','EW_YELLOW','EW_CLEAR']
        if self.scheme!='C':self.sequence+=['PED_WALK','PED_CLEAR']
        self.index=0;self.start=0.
        # Start inside the nominal plan even for offsets beyond the initial green.
        offset = self.st.get('signal_offset_s', 0.)
        if offset:
            durations = [self.fixed_duration(stage) for stage in self.sequence]
            offset %= sum(durations)
            while offset >= durations[self.index]:
                offset -= durations[self.index]
                self.index += 1
            self.start = -offset
        self.walk_closed=None;self.target=None;self.last_obs=None
        self.log=[];self.fallback_s=0.;self.stale=False
        # SD serves the exclusive phase only after a sampled pedestrian request (push-button call).
        self.ped_call=False;self.ped_phases_served=0;self.ped_phases_skipped=0
        self.max_green=float(self.st.get('max_green_s',75.))
        self.min_green=float(self.st.get('min_green_s',12.))
        self.wait_target=float(self.st.get('wait_target_s',120.))
        # 'predictive' applies the responsive termination rule to queues forecast h seconds ahead.
        # h='lag' uses the WALK clearance that separates a C termination decision from the end of green.
        self.horizon=self.st.get('prediction_horizon_s','lag') if self.st['policy']=='predictive' else 0.
        self.ema_alpha=float(self.st.get('prediction_ema_alpha',.3))
        self.arrival_rate={'NS':None,'EW':None};self.discharge_rate={'NS':None,'EW':None};self.prev_counts=None

    def horizon_for(self,group):
        if self.horizon=='lag':return float(self.clear[group]) if self.scheme=='C' else 0.
        return float(self.horizon)

    def learn_rates(self,obs):
        """EMA rates from cumulative counters: upstream arrivals, and stop-line discharge over fully green, still-queued spans."""
        prev=self.prev_counts
        if prev is not None and obs['measurement_s']<=prev['measurement_s']:return
        self.prev_counts=obs
        if prev is None:return
        span=obs['measurement_s']-prev['measurement_s'];a=self.ema_alpha
        for g in ('NS','EW'):
            lam=(obs['arrivals_cum'][g]-prev['arrivals_cum'][g])/span
            self.arrival_rate[g]=lam if self.arrival_rate[g] is None else a*lam+(1-a)*self.arrival_rate[g]
            if self.stage==g+'_GREEN' and self.start<=prev['measurement_s'] and obs['queues'][g]>=1:
                mu=(obs['discharges_cum'][g]-prev['discharges_cum'][g])/span
                self.discharge_rate[g]=mu if self.discharge_rate[g] is None else a*mu+(1-a)*self.discharge_rate[g]

    def backlog(self,obs,group):
        """Queue input to the rule: sampled slow vehicles near the stop line, or the input-output inventory
        (upstream arrivals minus stop-line departures, which also covers vehicles held upstream of the approach)."""
        if self.st.get('queue_estimate','queue')=='inventory':
            return obs['arrivals_cum'][group]-obs['discharges_cum'][group]
        return obs['queues'][group]

    def forecast(self,obs,group,other):
        """Inputs to the termination rule; each term in predict_terms is evaluated at t+h, the others as measured.

        'gap': served queue for gap-out, 'opposing': opposing vs served queue comparison, 'ped': oldest wait.
        Returns (served queue for gap-out, served queue for comparison, opposing queue, oldest wait).
        """
        own=self.backlog(obs,group);opposing=self.backlog(obs,other);oldest=obs['ped_oldest_other'][group]
        h=self.horizon_for(group)
        if not h:return own,own,opposing,oldest
        terms=self.st.get('predict_terms',('gap','opposing','ped'))
        lam_s=self.arrival_rate[group] or 0.;lam_o=self.arrival_rate[other] or 0.
        mu_s=self.discharge_rate[group] or 0.
        own_hat=max(0.,own+(lam_s-mu_s)*h)
        compare=('opposing' in terms)
        return (own_hat if 'gap' in terms else own,own_hat if compare else own,
                opposing+lam_o*h if compare else opposing,oldest+h if 'ped' in terms else oldest)

    @staticmethod
    def ped_group(p):
        return 'NS' if p['id'].split('_rev')[0] in ('east','west') else 'EW'

    @property
    def stage(self):return self.sequence[self.index]

    def fixed_duration(self,stage):
        signal=self.c['signal']
        if stage.endswith('GREEN'):return signal[stage[:2].lower()+'_green_s']
        if stage.endswith('YELLOW'):return signal['yellow_s']
        if stage=='PED_WALK':return signal['ped_walk_s']
        if stage=='PED_CLEAR':return self.exclusive_clear
        return signal['min_all_red_s']

    def permitted(self,p,t):
        if self.scheme!='C':return self.stage=='PED_WALK'
        if p['diagonal'] or self.stage!=self.ped_group(p)+'_GREEN':return False
        elapsed=t-self.start
        if self.st['policy']=='fixed' or self.stale:
            return elapsed<self.fixed_duration(self.stage)-self.clear[self.stage[:2]]-1e-8 and self.walk_closed is None
        return self.walk_closed is None and elapsed<self.max_green-self.clear[self.stage[:2]]-1e-8

    def update(self,t,observation,occupied,ped_walking):
        if observation is not None:
            self.last_obs=observation
            if observation['ped_waiting']>0:self.ped_call=True
        obs=self.last_obs
        self.stale=obs is None or t-obs['measurement_s']>self.st.get('stale_after_s',12.)
        adaptive=self.st['policy'] in ('responsive','predictive')
        responsive=adaptive and not self.stale
        if adaptive and self.stale:self.fallback_s+=self.c['dt_s']
        if self.st['policy']=='predictive' and observation is not None:self.learn_rates(observation)
        stage=self.stage;elapsed=t-self.start;duration=self.fixed_duration(stage);reason='fixed duration'
        if responsive and stage.endswith('GREEN'):
            group=stage[:2];other='EW' if group=='NS' else 'NS'
            own_gap,own,opposing,oldest=self.forecast(obs,group,other)
            terminate=(own_gap<=.5 or opposing>max(3.,1.5*own) or oldest>=self.wait_target)
            reason='gap out' if own_gap<=.5 else 'opposing queue' if opposing>max(3.,1.5*own) else 'waiting target'
            if self.scheme=='C':
                if self.walk_closed is None and (elapsed>=self.max_green-self.clear[group] or (elapsed>=7 and terminate)):
                    self.walk_closed=t
                    self.target=max(self.min_green,t-self.start+self.clear[group])
                    self.log.append({'time_s':t,'stage':stage,'reason':'close WALK: '+reason,
                        'measurement_s':obs['measurement_s'],'queues':obs['queues'],'target_s':self.target})
                if self.target is None:return False
                duration=self.target
            else:
                if elapsed<self.max_green and not(elapsed>=self.min_green and terminate):return False
                duration=elapsed
                if elapsed>=self.max_green:reason='maximum green'
        elif responsive and stage=='PED_WALK':
            duration=7. if obs['ped_waiting']==0 else 15.
            reason='pedestrian demand / walk bound'
        elif stage.endswith('GREEN') and self.scheme=='C' and self.walk_closed is not None:
            # A stale-data fallback never shortens already-started clearance.
            duration=max(duration,self.target or 0.)
        if elapsed<duration-1e-8:return False
        # Physical interlocks are not supplied to the performance controller.
        if stage.endswith('CLEAR') and (occupied or ped_walking):return False
        if stage.endswith('GREEN') and self.scheme=='C' and ped_walking:
            # Close admission even if an unexpectedly slow walker remains.
            if self.walk_closed is None:self.walk_closed=t
            return False
        previous=stage;self.index=(self.index+1)%len(self.sequence);self.start=t
        self.walk_closed=None;self.target=None
        if self.stage=='PED_WALK':
            if self.scheme=='SD' and not self.ped_call and not self.stale:
                # No request since the last WALK: omit WALK and its clearance (stale data falls back to service).
                self.ped_phases_skipped+=1;self.index=0;reason='no pedestrian call: WALK omitted'
            else:
                self.ped_phases_served+=1;self.ped_call=False
        self.log.append({'time_s':t,'from':previous,'to':self.stage,
            'reason':('stale observation fallback' if self.stale and self.st['policy'] in ('responsive','predictive') else reason),
            'measurement_s':None if obs is None else obs['measurement_s'],
            'queues':None if obs is None else obs['queues']})
        return True


class StudySimulation:
    def __init__(self,c,keep_frames=False):
        self.c=copy.deepcopy(c);self.st=self.c['study']
        self.net,self.gates=network_for(c);self.routes=self.net['routes']
        self.arrivals,self.ped_arrivals=make_demand(c,self.net)
        self.car_info={a['id']:a for a in self.arrivals};self.ped_info={p['id']:p for p in self.ped_arrivals}
        self.cars=[];self.boundary=[];self.peds=[];self.next_car=self.next_ped=0
        self.generated=self.ped_generated=self.exited=self.ped_exited=0
        self.length=c['dynamics']['vehicle_length_m'];self.controller=SignalController(c,self.net)
        self.frames=[];self.phases=[{'start_s':0.,'stage':self.stage}]
        self.crossings=[];self.ped_crossings=[];self.completed_cars=[];self.completed_peds=[]
        self.series=[];self.observations=[];self.pending=[];self.latest=None
        self.keep_frames=keep_frames;self.max_queues={a:0 for a in 'NSEW'};self.max_boundary=0
        self.block_time={'pedestrian':0.,'shared_lane':0.,'vehicle_conflict':0.,'red_signal':0.}
        self.red_violations=0;self.min_gap=math.inf;self.guard_steps=0
        self.car_wait={};self.boundary_wait={};self.ped_conflicts=0
        # Cumulative per-axis counters: upstream arrival detector (where demand joins, before any outside queue)
        # and stop-line departures. Reports carry running totals, so a dropped report loses no counts.
        self.arrival_cum={'NS':0,'EW':0};self.discharge_cum={'NS':0,'EW':0}
        self.reference=self.reference_times()

    @property
    def stage(self):return self.controller.stage

    def legs_for(self,a):
        direct=self.net['ped_paths'][a['direct_route']]
        if self.st['scheme'] in ('S','SD') or not direct['diagonal']:return (direct['index'],)
        paths=[p for p in self.net['ped_paths'] if not p['diagonal']]
        alternatives=[]
        for p in paths:
            if p['origin']!=a['origin']:continue
            for q in paths:
                if q['origin']==p['destination'] and q['destination']==a['destination']:
                    alternatives.append((p['index'],q['index']))
        return sorted(alternatives)[a['alternate']]

    def reference_times(self):
        d=self.c['dynamics'];dt=self.c['dt_s'];out=[]
        for r in self.routes:
            s=0.;v=5.;t=0.
            while s<=r['length']+self.length:
                speed=self.desired(r,s)
                a=idm_acceleration(v,1e6,0.,speed,d['headway_s'],d['min_gap_m'],d['max_accel_mps2'],d['comfortable_braking_mps2'])
                a=max(-d['max_braking_mps2'],min(d['max_accel_mps2'],a))
                s,v=motion(s,v,a,dt);t+=dt
            out.append(t)
        return out

    def desired(self,r,s):
        if r['turn']!='T' and r['stop_s']-s<20 and s<r['connector_end_s']:
            return self.c['dynamics']['turn_speed_mps']
        return r['speed_mps']

    def generate(self,t):
        while self.next_car<len(self.arrivals) and self.arrivals[self.next_car]['time']<=t+1e-8:
            a=self.arrivals[self.next_car];self.boundary.append(Car(a['id'],a['route'],a['time']))
            self.arrival_cum[self.routes[a['route']]['group']]+=1
            self.generated+=1;self.next_car+=1;self.car_wait[a['id']]=0.;self.boundary_wait[a['id']]=0.
        while self.next_ped<len(self.ped_arrivals) and self.ped_arrivals[self.next_ped]['time']<=t+1e-8:
            a=self.ped_arrivals[self.next_ped];path=self.net['ped_paths'][a['direct_route']]
            self.peds.append(Trip(a['id'],a['time'],self.legs_for(a),a['speed'],a['evaluation'],
                path['length']/a['speed'],a['origin'],a['destination'],leg_wait_start=a['time']))
            self.ped_generated+=1;self.next_ped+=1
        blocked=set();poses=[sample(self.routes[o.route],o.s) for o in self.cars]
        admitted = set()
        for car in self.boundary:
            point=sample(self.routes[car.route],0);key=(round(point[0],1),round(point[1],1))
            if key in blocked:continue
            # Adjacent inbound lanes may accept cars independently. Paths that
            # share a physical entrance still use one FIFO until their bay opens.
            heading = point[2]
            lateral_x, lateral_y = -math.sin(heading), math.cos(heading)
            if any(abs((px-point[0])*lateral_x + (py-point[1])*lateral_y) < 2.35
                   and distance(point[:2],(px,py)) < 9. for px,py,_ in poses):
                blocked.add(key)
                continue
            car.v=5.;self.cars.append(car);admitted.add(car.id);poses.append(point);blocked.add(key)
        if admitted:
            self.boundary = [v for v in self.boundary if v.id not in admitted]
        self.max_boundary=max(self.max_boundary,len(self.boundary))

    def occupied(self):
        return [v for v in self.cars if v.s>self.routes[v.route]['stop_s']-.01 and v.s-self.length<self.routes[v.route]['connector_end_s']]

    def observe(self,t):
        period=self.st.get('observation_interval_s',5.)
        if abs(t/period-round(t/period))<1e-6:
            q={g:0 for g in ('NS','EW')};old={g:0. for g in q}
            for v in self.cars:
                r=self.routes[v.route]
                if v.s<r['stop_s'] and v.v<2.:q[r['group']]+=1
            waiting=[p for p in self.peds if not p.walking]
            for g in old:
                candidates=[t-p.leg_wait_start for p in waiting if self.st['scheme']!='C' or SignalController.ped_group(self.net['ped_paths'][p.route])!=g]
                old[g]=max(candidates,default=0.)
            o={'measurement_s':t,'queues':q,'ped_waiting':len(waiting),'ped_oldest_other':old,
               'arrivals_cum':dict(self.arrival_cum),'discharges_cum':dict(self.discharge_cum)}
            fault=self.st.get('fault');drop=False;delay=0.
            if fault and fault['start_s']<=t<fault['end_s']:
                drop=fault['kind']=='missing';delay=fault.get('delay_s',0.) if not drop else 0.
            self.observations.append({**o,'delivery_s':None if drop else t+delay,'dropped':drop})
            if not drop:self.pending.append((t+delay,o))
        delivered=[x for x in self.pending if x[0]<=t+1e-8]
        self.pending=[x for x in self.pending if x[0]>t+1e-8]
        if delivered:
            newest=max((o for _,o in delivered),key=lambda o:o['measurement_s'])
            if self.latest is None or newest['measurement_s']>=self.latest['measurement_s']:self.latest=newest
            return self.latest
        return None

    def can_reserve(self,car):
        r=self.routes[car.route]
        if self.stage!=r['group']+'_GREEN':return False
        for other in self.cars:
            if other is car:continue
            q=self.routes[other.route]
            if q['exit_lane']==r['exit_lane'] and other.s>=q['connector_end_s'] and other.s-q['connector_end_s']<self.length+3:return False
            if other.reserved and other.s-self.length<q['connector_end_s'] and self.net['conflicts'][car.route][other.route]:return False
        if r['turn']=='L':
            for o in self.cars:
                q=self.routes[o.route];rem=q['stop_s']-o.s
                if q['approach']==OPPOSITE[r['approach']] and q['turn'] in ('T','R') and 0<=rem<max(12,o.v*self.st.get('left_gap_s',6.)):return False
        return True

    def pedestrian_obstacle(self,car):
        obstacle=1e6;gap_time=self.st.get('ped_gap_s',1.5)
        for p in self.peds:
            if not p.walking:continue
            gate=self.gates.get((car.route,p.route))
            if gate is None:continue
            lo,hi,plo,phi=gate
            if car.s>hi+self.length:continue
            if p.s<=phi+.4 and p.s+p.speed*gap_time>=plo and car.s<=lo-GATE_APPROACH_MARGIN_M:
                obstacle=min(obstacle,max(0.,lo-GATE_APPROACH_MARGIN_M-car.s))
        return obstacle

    def advance_cars(self,t):
        dt=self.c['dt_s'];d=self.c['dynamics']
        ordered=sorted(self.cars,key=lambda v:(self.routes[v.route]['turn']=='L',self.routes[v.route]['stop_s']-v.s,v.id))
        for v in ordered:
            r=self.routes[v.route]
            if v.s-self.length>=r['connector_end_s']:v.reserved=False
            if v.s<r['stop_s'] and self.stage!=r['group']+'_GREEN' and not v.committed:v.reserved=False
            if 0<=r['stop_s']-v.s<13 and not v.reserved and self.can_reserve(v):v.reserved=True
        poses={v.id:sample(self.routes[v.route],v.s) for v in self.cars}
        updates=[];direct_yield=set();followers={};ped_stops={v.id:self.pedestrian_obstacle(v) for v in self.cars}
        groups={a:[v for v in self.cars if self.routes[v.route]['approach']==a] for a in 'NSEW'}
        exits={r['exit_lane']:[] for r in self.routes}
        for v in self.cars:exits[self.routes[v.route]['exit_lane']].append(v)
        for v in self.cars:
            r=self.routes[v.route];x,y,theta=poses[v.id]
            gap,lead_v,leader=1e6,v.v,None
            candidates=groups[r['approach']]+[o for o in exits[r['exit_lane']] if self.routes[o.route]['approach']!=r['approach']]
            for o in candidates:
                if o is v:continue
                q=self.routes[o.route];candidate=None
                if q['lane_id']==r['lane_id'] and v.s<r['connector_end_s'] and o.s<q['connector_end_s']+self.length:candidate=o.s-v.s-self.length
                elif q['id']==r['id']:candidate=o.s-v.s-self.length
                elif q['exit_lane']==r['exit_lane'] and v.s>=r['connector_end_s'] and o.s>=q['connector_end_s']:candidate=(o.s-q['connector_end_s'])-(v.s-r['connector_end_s'])-self.length
                elif (f"{r['index']}:{q['index']}" in self.net['shared_until_s']
                    and v.s<self.net['shared_until_s'][f"{r['index']}:{q['index']}"]
                    and o.s-self.length<self.net['shared_until_s'][f"{r['index']}:{q['index']}"]):
                    candidate=o.s-v.s-self.length
                elif q['approach']==r['approach'] and v.s<r['stop_s'] and o.s<q['stop_s']:
                    ox,oy,_=poses[o.id];along=(ox-x)*math.cos(theta)+(oy-y)*math.sin(theta);lateral=abs(-(ox-x)*math.sin(theta)+(oy-y)*math.cos(theta))
                    if lateral<2.25 and along>0:candidate=along-self.length
                if candidate is not None and candidate>-self.length+1e-6 and candidate<gap:gap,lead_v,leader=max(.01,candidate),o.v,o
            signal_stop=v.s<r['stop_s'] and not(v.reserved or v.committed)
            reason=None
            obstacle=r['stop_s']-v.s if signal_stop else 1e6
            if obstacle<gap:gap,lead_v=obstacle,0.;reason='red_signal' if self.stage!=r['group']+'_GREEN' else 'vehicle_conflict'
            if ped_stops[v.id]<gap:gap,lead_v=ped_stops[v.id],0.;reason='pedestrian'
            if signal_stop and self.stage!=r['group']+'_GREEN':
                reason='red_signal'
            elif (reason is None and leader is not None and leader.v<.5 and
                  self.routes[leader.route]['turn']!='T' and r['turn']=='T' and
                  self.routes[leader.route]['lane_id']==r['lane_id']):
                followers[v.id]=leader.id
            a=idm_acceleration(v.v,gap,v.v-lead_v,self.desired(r,v.s),d['headway_s'],d['min_gap_m'],d['max_accel_mps2'],d['comfortable_braking_mps2'])
            a=max(-d['max_braking_mps2'],min(d['max_accel_mps2'],a));s,speed=motion(v.s,v.v,a,dt)
            limit=v.s+max(0,gap-.15)
            if s>limit:s,speed=limit,0.;self.guard_steps+=1
            if v.s<r['stop_s']<=s:
                allowed=self.stage==r['group']+'_GREEN' or(self.stage==r['group']+'_YELLOW' and v.committed)
                self.red_violations+=int(not allowed);self.discharge_cum[r['group']]+=1
                self.crossings.append({'vehicle_id':v.id,'route':r['id'],'time_s':round(t+dt,3),'stage':self.stage})
            if gap<1e5:self.min_gap=min(self.min_gap,gap)
            if speed<.5:
                self.car_wait[v.id]+=dt
                if reason=='pedestrian' and r['turn']!='T':
                    direct_yield.add(v.id)
                if reason and self.car_info[v.id]['evaluation']:self.block_time[reason]+=dt
            updates.append((v,s,speed))
        for v,s,speed in updates:
            if speed<.5 and followers.get(v.id) in direct_yield and self.car_info[v.id]['evaluation']:
                self.block_time['shared_lane']+=dt
            v.s,v.v=s,speed
            if s>self.routes[v.route]['length']+self.length:
                self.cars.remove(v);self.exited+=1
                self.completed_cars.append({'id':v.id,'route':v.route,'approach':self.routes[v.route]['approach'],
                    'arrival_s':v.born,'exit_s':t+dt,'travel_s':t+dt-v.born,
                    'delay_s':t+dt-v.born-self.reference[v.route],'wait_s':self.car_wait[v.id],
                    'boundary_wait_s':self.boundary_wait[v.id],'evaluation':self.car_info[v.id]['evaluation']})
        for v in self.boundary:self.car_wait[v.id]+=dt;self.boundary_wait[v.id]+=dt

    def advance_peds(self,t):
        dt=self.c['dt_s']
        for p in self.peds[:]:
            path=self.net['ped_paths'][p.route]
            if not p.walking and self.controller.permitted(path,t):
                p.walking=True
                self.ped_crossings.append({'pedestrian_id':p.id,'path':p.route,'time_s':t,'stage':self.stage,'leg':p.leg})
            if not p.walking:
                p.wait+=dt;p.leg_wait+=dt;p.max_leg_wait=max(p.max_leg_wait,p.leg_wait)
                if p.leg:p.second_wait+=dt
                continue
            advance=p.speed*dt;limit=path['length']
            for v in self.cars:
                gate=self.gates.get((v.route,p.route))
                if gate is None:continue
                lo,hi,plo,phi=gate
                # Pedestrian priority except for a vehicle already committed inside
                # the local crossing zone. It clears before the pedestrian enters.
                if v.s>lo-GATE_APPROACH_MARGIN_M and v.s-self.length<hi+.7 and p.s<plo:
                    limit=min(limit,max(p.s,plo-.5))
            step=max(0.,min(advance,limit-p.s));p.s+=step;p.distance+=step
            if step<advance-1e-8 and p.s<path['length']-1e-8:p.crossing_hold+=dt
            if p.s>=path['length']-1e-8:
                if p.leg+1<len(p.legs):p.leg+=1;p.s=0.;p.walking=False;p.leg_wait=0.;p.leg_wait_start=t+dt
                else:
                    self.peds.remove(p);self.ped_exited+=1
                    self.completed_peds.append({'id':p.id,'origin':p.origin,'destination':p.destination,
                        'arrival_s':p.born,'exit_s':t+dt,'travel_s':t+dt-p.born,'delay_s':t+dt-p.born-p.reference_s,
                        'wait_s':p.wait,'max_leg_wait_s':p.max_leg_wait,'second_wait_s':p.second_wait,'crossing_hold_s':p.crossing_hold,
                        'distance_m':p.distance,'legs':len(p.legs),'evaluation':p.evaluation})

    def snapshot(self,t):
        queues={a:0 for a in 'NSEW'}
        for v in self.boundary:queues[self.routes[v.route]['approach']]+=1
        for v in self.cars:
            if v.v<.5:queues[self.routes[v.route]['approach']]+=1
        for a,q in queues.items():self.max_queues[a]=max(q,self.max_queues[a])
        self.series.append({'t':t,'stage':self.stage,'queues':queues,'boundary':len(self.boundary),
            'ped_waiting':sum(not p.walking for p in self.peds),'ped_walking':sum(p.walking for p in self.peds),
            'oldest_ped_wait_s':max([t-p.born for p in self.peds if not p.walking],default=0.),
            'exited':self.exited,'ped_exited':self.ped_exited,'fallback':self.controller.stale})
        if self.keep_frames:
            self.frames.append({'t':round(t,3),'stage':self.stage,'elapsed':round(t-self.controller.start,3),
                'cars':[[v.id,v.route,round(v.s,3),round(v.v,3)] for v in self.cars],
                'peds':[[p.id,p.route,round(p.s,3),round(p.speed,3),int(p.walking)] for p in self.peds],
                'ped_walk_paths':[p['index'] for p in self.net['ped_paths'] if self.controller.permitted(p,t)],
                'boundary':len(self.boundary),'generated':self.generated,'exited':self.exited,
                'ped_generated':self.ped_generated,'ped_exited':self.ped_exited,'queues':queues})

    def run(self):
        dt=self.c['dt_s'];end=self.st['warmup_s']+self.st['evaluation_s'];limit=end+self.st['drain_s']
        self.snapshot(0.)
        for step in range(math.ceil(limit/dt)):
            t=round(step*dt,8);self.generate(t)
            changed=self.controller.update(t,self.observe(t),bool(self.occupied()),any(p.walking for p in self.peds))
            if changed:
                self.phases[-1]['end_s']=t;self.phases.append({'start_s':t,'stage':self.stage})
                if self.stage.endswith('YELLOW'):
                    for v in self.cars:
                        r=self.routes[v.route];rem=r['stop_s']-v.s
                        if r['group']==self.stage[:2] and 0<=rem<v.v*v.v/6+.4 and v.reserved:v.committed=True
            self.advance_peds(t);self.advance_cars(t)
            assert self.generated==self.exited+len(self.cars)+len(self.boundary)
            assert self.ped_generated==self.ped_exited+len(self.peds)
            if (step+1)%round(self.c['frame_interval_s']/dt)==0:self.snapshot(round(t+dt,8))
            # Use the same declared cutoff for every run; no strategy-dependent horizon.
        self.phases[-1]['end_s']=limit
        return self.results(limit,end)

    def results(self,limit,end):
        vehicles=[r for r in self.completed_cars if r['evaluation']];peds=[r for r in self.completed_peds if r['evaluation']]
        unfinished_v=[v for v in self.cars+self.boundary if self.car_info[v.id]['evaluation']]
        unfinished_p=[p for p in self.peds if p.evaluation]
        veh_total=len([v for v in self.arrivals if v['evaluation']]);ped_total=len([p for p in self.ped_arrivals if p['evaluation']])
        vtime=sum(v['travel_s'] for v in vehicles)+sum(limit-v.born for v in unfinished_v)
        ptime=sum(p['travel_s'] for p in peds)+sum(limit-p.born for p in unfinished_p)
        vdelay=sum(v['delay_s'] for v in vehicles)+sum(max(0.,limit-v.born-self.reference[v.route]) for v in unfinished_v)
        pdelay=sum(p['delay_s'] for p in peds)+sum(max(0.,limit-p.born-p.reference_s) for p in unfinished_p)
        maxwait=[p['wait_s'] for p in peds]+[p.wait for p in unfinished_p]
        continuous_wait=[p['max_leg_wait_s'] for p in peds]+[p.max_leg_wait for p in unfinished_p]
        m={'evaluation_vehicles':veh_total,'evaluation_pedestrians':ped_total,
            'completed_vehicles':len(vehicles),'completed_pedestrians':len(peds),'unfinished_vehicles':len(unfinished_v),'unfinished_pedestrians':len(unfinished_p),
            'vehicle_travel_s':vtime,'pedestrian_travel_s':ptime,'vehicle_delay_s':vdelay,'pedestrian_delay_s':pdelay,
            'person_delay_s':vdelay+pdelay,'person_time_s':vtime+ptime,'all_completed':not(unfinished_v or unfinished_p),
            'mean_vehicle_delay_s':vdelay/veh_total if veh_total else 0.,'mean_pedestrian_delay_s':pdelay/ped_total if ped_total else 0.,
            'mean_pedestrian_wait_s':sum(maxwait)/ped_total if ped_total else 0.,'p95_pedestrian_wait_s':percentile(maxwait,95),
            'maximum_pedestrian_wait_s':max(maxwait,default=0.),'ped_wait_target_violations':sum(x>self.st.get('wait_target_s',120.) for x in continuous_wait),'maximum_single_wait_s':max(continuous_wait,default=0.),
            'mean_pedestrian_distance_m':sum(p['distance_m'] for p in peds)/len(peds) if peds else 0.,
            'second_wait_s':sum(p['second_wait_s'] for p in peds)+sum(p.second_wait for p in unfinished_p),
            'crossing_hold_s':sum(p['crossing_hold_s'] for p in peds)+sum(p.crossing_hold for p in unfinished_p),
            'boundary_wait_s':sum(self.boundary_wait[a['id']] for a in self.arrivals if a['evaluation']),
            'maximum_boundary_queue':self.max_boundary,'maximum_approach_queues':self.max_queues,
            'residual_boundary':len(self.boundary),'red_light_violations':self.red_violations,'guard_steps':self.guard_steps,
            'minimum_following_gap_m':self.min_gap if math.isfinite(self.min_gap) else None,
            'fallback_s':self.controller.fallback_s,'block_time_s':self.block_time,
            'ped_phases_served':self.controller.ped_phases_served,'ped_phases_skipped':self.controller.ped_phases_skipped,
            # Exclusive-phase decisions inside the demand window only (warm-up and drain excluded).
            'ped_phases_served_eval':sum(e.get('to')=='PED_WALK' and self.st['warmup_s']<=e['time_s']<end for e in self.controller.log),
            'ped_phases_skipped_eval':sum(e.get('reason')=='no pedestrian call: WALK omitted' and self.st['warmup_s']<=e['time_s']<end for e in self.controller.log),
            'approach_vehicles':{a:sum(1 for v in self.arrivals if v['evaluation'] and self.routes[v['route']]['approach']==a) for a in 'NSEW'},
            'approach_delay_s':{a:sum(v['delay_s'] for v in vehicles if v['approach']==a)+sum(max(0,limit-v.born-self.reference[v.route]) for v in unfinished_v if self.routes[v.route]['approach']==a) for a in 'NSEW'},
            'throughput_during_evaluation':sum(end>=v['exit_s']>=self.st['warmup_s'] for v in self.completed_cars)}
        return {'network':self.net,'config':{**self.c,'duration_s':limit},'metrics':m,'frames':self.frames,'phases':self.phases,
            'events':self.controller.log,'observations':self.observations,'series':self.series,
            'arrivals':self.arrivals,'ped_arrivals':self.ped_arrivals,'vehicle_trips':self.completed_cars,'pedestrian_trips':self.completed_peds,
            'crossings':self.crossings,'ped_crossings':self.ped_crossings,'model_version':MODEL_VERSION,
            'purpose':'Synthetic RQ3/RQ4 experiment on reconstructed geometry; not field-calibrated.'}


def experiment_config(base,scheme='S',policy='fixed',seed=281,**settings):
    c=copy.deepcopy(base);c['seed']=seed;c['dt_s']=.2;c['frame_interval_s']=1.
    c['study']={'scheme':scheme,'policy':policy,'warmup_s':300.,'evaluation_s':1800.,'drain_s':600.,
        'pattern':'dispersed','observation_interval_s':5.,'stale_after_s':12.,'wait_target_s':120.,**settings}
    n,_=network_for(c);ctrl=SignalController(c,n)
    cycle=c['study'].get('cycle_s',120.);split=c['study'].get('ns_split',.55)
    c['signal']['ped_walk_s']=9.
    available=cycle-2*(c['signal']['yellow_s']+c['signal']['min_all_red_s'])
    if scheme!='C':available-=9+ctrl.exclusive_clear
    c['signal']['ns_green_s']=round(available*split,1);c['signal']['ew_green_s']=round(available*(1-split),1)
    if scheme=='C':
        for g in ('NS','EW'):
            if c['signal'][g.lower()+'_green_s']<7+ctrl.clear[g]:raise ValueError('Infeasible WALK/clearance in fixed plan')
    elif min(c['signal']['ns_green_s'],c['signal']['ew_green_s'])<10:raise ValueError('Infeasible vehicle green')
    c['signal']['ped_clearance_s']=ctrl.exclusive_clear
    return c
