"""Stage-one Westwood/Le Conte geometry demonstration.

IDM on lane-linked metric paths; permissive left turns yield to opposing arrivals.
Geometric connector reservations are conservative and explicitly NOT a calibrated
intersection capacity model. One synthetic baseline, no policy comparison yet.
"""
from dataclasses import dataclass
import math
import random

from freeway.behavior import idm_acceleration, motion
from .geometry import build_network, sample, distance


@dataclass
class Car:
    id: int
    route: int
    born: float
    s: float = 0.0
    v: float = 0.0
    reserved: bool = False
    committed: bool = False


@dataclass
class Pedestrian:
    id: int
    route: int
    born: float
    speed: float
    s: float = 0.0
    walking: bool = False


def phase_plan(c):
    s = c['signal']
    return [('NS_GREEN', s['ns_green_s']), ('NS_YELLOW', s['yellow_s']),
            ('NS_CLEAR', s['min_all_red_s']), ('EW_GREEN', s['ew_green_s']),
            ('EW_YELLOW', s['yellow_s']), ('EW_CLEAR', s['min_all_red_s']),
            ('PED_WALK', s['ped_walk_s']), ('PED_CLEAR', s['ped_clearance_s'])]


class IntersectionSimulation:
    def __init__(self, config):
        self.c = config
        self.net = build_network(config)
        self.routes = self.net['routes']
        self.plan = phase_plan(config)
        self.stage_index, self.stage_start = 0, 0.0
        self.cars, self.boundary, self.peds = [], [], []
        self.frames, self.events, self.crossings, self.ped_crossings = [], [], [], []
        self.phases = [{'start_s':0.0,'stage':'NS_GREEN'}]
        self.exited = self.ped_exited = self.generated = self.ped_generated = 0
        self.red_violations = self.ped_vehicle_conflicts = 0
        self.total_wait = self.ped_wait = 0.0
        self.max_boundary = 0
        self.min_gap = math.inf
        self.arrivals, self.ped_arrivals = self.make_arrivals()
        self.next_car = self.next_ped = 0
        self.length = config['dynamics']['vehicle_length_m']
        self.last_positions = {}

    @property
    def stage(self):
        return self.plan[self.stage_index][0]

    def make_arrivals(self):
        c = self.c
        rows, pedestrians = [], []
        for arm, rate in c['demand']['vehicle_vph'].items():
            rng = random.Random(f"{c['seed']}:{arm}")
            t = 0
            while rate > 0:
                t += rng.expovariate(rate / 3600)
                if t >= c['duration_s']:
                    break
                turns = list(c['demand']['turn_probabilities'])
                turn = rng.choices(turns, weights=list(c['demand']['turn_probabilities'].values()))[0]
                eligible = [r for r in self.routes if r['approach'] == arm and r['turn'] == turn]
                rows.append({'time':t,'route':rng.choice(eligible)['index']})
        rows.sort(key=lambda r:r['time'])
        for i, r in enumerate(rows):
            r['id'] = i
        rng = random.Random(f"{c['seed']}:pedestrians")
        t, rate = 0, c['demand']['pedestrians_per_hour']
        while rate > 0:
            t += rng.expovariate(rate / 3600)
            if t >= c['duration_s']:
                break
            diagonal = rng.random() < c['demand']['diagonal_share']
            path = rng.choice([p for p in self.net['ped_paths'] if p['diagonal'] == diagonal])
            pedestrians.append({'time':t,'route':path['index'],'id':len(pedestrians),
                                'speed':rng.uniform(*c['dynamics']['ped_speed_mps'])})
        return rows, pedestrians

    def generate(self, t):
        while self.next_car < len(self.arrivals) and self.arrivals[self.next_car]['time'] <= t + 1e-8:
            a = self.arrivals[self.next_car]
            self.boundary.append(Car(a['id'], a['route'], a['time']))
            self.generated += 1
            self.next_car += 1
        while self.next_ped < len(self.ped_arrivals) and self.ped_arrivals[self.next_ped]['time'] <= t + 1e-8:
            a = self.ped_arrivals[self.next_ped]
            # Waiting positions lie on a continuous sidewalk extension of the
            # walking path. WALK advances from that position without teleporting.
            self.peds.append(Pedestrian(a['id'],a['route'],a['time'],a['speed'],
                                       s=-(1.4+(a['id'] % 5)*.55)))
            self.ped_generated += 1
            self.next_ped += 1
        # Queue discipline by actual physical entry, including shared lanes before bays.
        blocked = set()
        for car in self.boundary[:]:
            route = self.routes[car.route]
            point = sample(route, 0)
            key = (round(point[0],1),round(point[1],1))
            if key in blocked:
                continue
            blockers = [o for o in self.cars if distance(point[:2], sample(self.routes[o.route],o.s)[:2]) < 9.0]
            if blockers:
                blocked.add(key)
                continue
            car.v = min(5.0, route['speed_mps'])
            self.cars.append(car)
            self.boundary.remove(car)
        self.max_boundary = max(self.max_boundary, len(self.boundary))

    def occupied(self):
        return [car for car in self.cars
                if car.s > self.routes[car.route]['stop_s'] - 0.01
                and car.s - self.length < self.routes[car.route]['connector_end_s']]

    def update_signal(self, t):
        stage, duration = self.plan[self.stage_index]
        if t-self.stage_start < duration - 1e-8:
            return
        if stage.endswith('CLEAR') and stage != 'PED_CLEAR' and self.occupied():
            return
        if stage == 'PED_CLEAR' and any(p.walking for p in self.peds):
            return
        previous = stage
        self.phases[-1]['end_s'] = round(t,3)
        self.stage_index = (self.stage_index+1) % len(self.plan)
        self.stage_start = t
        self.phases.append({'start_s':round(t,3),'stage':self.stage})
        if self.stage.endswith('YELLOW'):
            group = self.stage[:2]
            for car in self.cars:
                route = self.routes[car.route]
                remaining = route['stop_s']-car.s
                if route['group'] == group and 0 <= remaining < car.v*car.v/6.0+0.4 and car.reserved:
                    car.committed = True
        self.events.append({'time_s':round(t,3),'from':previous,'to':self.stage,
                            'reason':'clearance complete' if previous.endswith('CLEAR') else 'demonstration fixed duration'})

    def can_reserve(self, car):
        r = self.routes[car.route]
        if self.stage != r['group']+'_GREEN' or any(p.walking for p in self.peds):
            return False
        # A receiving lane must have space. This checks downstream vehicles even if
        # they entered from another approach.
        for other in self.cars:
            if other is car:
                continue
            q = self.routes[other.route]
            if q['exit_lane'] == r['exit_lane'] and other.s >= q['connector_end_s']:
                if other.s-q['connector_end_s'] < self.length+3:
                    return False
            if other.reserved and other.s-self.length < q['connector_end_s']:
                if self.net['conflicts'][car.route][other.route]:
                    return False
        # Permissive left yield: opposing through/right vehicles within a declared
        # six-second arrival horizon, not just those already inside the junction.
        if r['turn'] == 'L':
            opposite = {'N':'S','S':'N','E':'W','W':'E'}[r['approach']]
            for other in self.cars:
                q = self.routes[other.route]
                rem = q['stop_s']-other.s
                if q['approach'] == opposite and q['turn'] in ('T','R') and 0 <= rem < max(12,other.v*6):
                    return False
        return True

    def advance_cars(self, t):
        dt, d = self.c['dt_s'], self.c['dynamics']
        # Through/right first, then permissive left. The whole connector reservation
        # is a conservative stage-one safeguard; it is disclosed, not hidden capacity.
        ordered = sorted(self.cars, key=lambda car:(self.routes[car.route]['turn']=='L',
                                                   self.routes[car.route]['stop_s']-car.s,car.id))
        for car in ordered:
            r = self.routes[car.route]
            if car.s-self.length >= r['connector_end_s']:
                car.reserved = False
            if car.s < r['stop_s'] and self.stage != r['group']+'_GREEN' and not car.committed:
                car.reserved = False
            if 0 <= r['stop_s']-car.s < 13 and not car.reserved and self.can_reserve(car):
                car.reserved = True
        poses = {car.id:sample(self.routes[car.route],car.s) for car in self.cars}
        updates = []
        for car in self.cars:
            r = self.routes[car.route]
            x,y,theta = poses[car.id]
            gap, lead_v = 1e6, car.v
            for other in self.cars:
                if other is car:
                    continue
                q = self.routes[other.route]
                candidate = None
                if q['lane_id'] == r['lane_id'] and car.s < r['connector_end_s'] and other.s < q['connector_end_s'] + self.length:
                    candidate = other.s-car.s-self.length
                elif q['id'] == r['id']:
                    candidate = other.s-car.s-self.length
                elif q['exit_lane'] == r['exit_lane'] and car.s >= r['connector_end_s'] and other.s >= q['connector_end_s']:
                    candidate = (other.s-q['connector_end_s'])-(car.s-r['connector_end_s'])-self.length
                elif q['approach'] == r['approach'] and car.s < r['stop_s'] and other.s < q['stop_s']:
                    ox,oy,_ = poses[other.id]
                    along=(ox-x)*math.cos(theta)+(oy-y)*math.sin(theta)
                    lateral=abs(-(ox-x)*math.sin(theta)+(oy-y)*math.cos(theta))
                    if lateral < 2.25 and along > 0:
                        candidate=along-self.length
                if candidate is not None and candidate > -self.length+1e-6 and candidate < gap:
                    gap, lead_v = max(.01,candidate),other.v
            stop = car.s < r['stop_s'] and not (car.reserved or car.committed)
            obstacle = r['stop_s']-car.s if stop else 1e6
            if obstacle < gap:
                gap, lead_v = obstacle,0.0
            desired = r['speed_mps']
            if r['turn'] != 'T' and r['stop_s']-car.s < 20 and car.s < r['connector_end_s']:
                desired = d['turn_speed_mps']
            a = idm_acceleration(car.v,gap,car.v-lead_v,desired,d['headway_s'],d['min_gap_m'],
                                 d['max_accel_mps2'],d['comfortable_braking_mps2'])
            a = max(-d['max_braking_mps2'],min(d['max_accel_mps2'],a))
            s,v = motion(car.s,car.v,a,dt)
            # Geometric no-overlap guard, also valid for a stopped queue at a bay.
            limit=car.s+max(0,gap-.15)
            if s > limit:
                s,v=limit,0.0
            if car.s < r['stop_s'] <= s:
                allowed = self.stage == r['group']+'_GREEN' or (self.stage == r['group']+'_YELLOW' and car.committed)
                if not allowed:
                    self.red_violations += 1
                self.crossings.append({'vehicle_id':car.id,'route':r['id'],'time_s':round(t+dt,3),'stage':self.stage})
            if gap < 1e5:
                self.min_gap=min(self.min_gap,gap)
            updates.append((car,s,v))
        for car,s,v in updates:
            car.s,car.v=s,v
            if s > self.routes[car.route]['length']+self.length:
                self.cars.remove(car)
                self.exited += 1
        self.total_wait += dt*(len(self.boundary)+sum(car.v < .5 for car in self.cars))

    def advance_peds(self,t):
        dt=self.c['dt_s']
        for ped in self.peds[:]:
            if not ped.walking and self.stage == 'PED_WALK':
                ped.walking=True
                self.ped_crossings.append({'pedestrian_id':ped.id,'path':ped.route,'time_s':round(t,3),'stage':self.stage})
            if ped.walking:
                ped.s += ped.speed*dt
                if ped.s > self.net['ped_paths'][ped.route]['length']:
                    self.peds.remove(ped)
                    self.ped_exited+=1
            else:
                self.ped_wait+=dt
        if any(p.walking for p in self.peds) and self.occupied():
            self.ped_vehicle_conflicts+=1

    def snapshot(self,t):
        queues={a:0 for a in 'NSEW'}
        for car in self.cars+self.boundary:
            if car in self.boundary or car.v < .5:
                queues[self.routes[car.route]['approach']]+=1
        self.frames.append({'t':round(t,2),'stage':self.stage,'elapsed':round(t-self.stage_start,2),
            'cars':[[v.id,v.route,round(v.s,3),round(v.v,2)] for v in self.cars],
            'peds':[[p.id,p.route,round(p.s,3),round(p.speed,2),int(p.walking)] for p in self.peds],
            'boundary':len(self.boundary),'generated':self.generated,'exited':self.exited,
            'ped_generated':self.ped_generated,'ped_exited':self.ped_exited,'queues':queues})

    def run(self):
        dt=self.c['dt_s']
        self.snapshot(0)
        for step in range(round(self.c['duration_s']/dt)):
            t=round(step*dt,8)
            self.update_signal(t)
            self.generate(t)
            self.advance_cars(t)
            self.advance_peds(t)
            assert self.generated == len(self.cars)+len(self.boundary)+self.exited
            assert self.ped_generated == len(self.peds)+self.ped_exited
            if (step+1) % round(self.c['frame_interval_s']/dt)==0:
                self.snapshot((step+1)*dt)
        self.phases[-1]['end_s']=self.c['duration_s']
        return {'network':self.net,'config':self.c,'frames':self.frames,'phases':self.phases,
                'events':self.events,'crossings':self.crossings,'ped_crossings':self.ped_crossings,
                'arrivals':self.arrivals,'ped_arrivals':self.ped_arrivals,
                'metrics':{'generated':self.generated,'exited':self.exited,
                    'remaining':len(self.cars),'boundary':len(self.boundary),
                    'ped_generated':self.ped_generated,'ped_exited':self.ped_exited,'ped_remaining':len(self.peds),
                    'red_light_violations':self.red_violations,'ped_vehicle_conflict_steps':self.ped_vehicle_conflicts,
                    'maximum_boundary_queue':self.max_boundary,'minimum_following_gap_m':round(self.min_gap,3) if math.isfinite(self.min_gap) else None},
                'purpose':'Stage 1 geometry and motion verification only. Not calibrated or comparative experimental results.'}


def simulate(config):
    return IntersectionSimulation(config).run()
