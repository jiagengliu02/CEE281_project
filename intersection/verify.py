"""Independent geometric / trajectory checks for the single reconstructed site."""
import copy
import json
import math
from pathlib import Path
from .geometry import build_network, inside_polygon, sample, distance
from .model import simulate, IntersectionSimulation

ROOT=Path(__file__).resolve().parent


def rectangle(route,s,length=4.6,width=1.8):
    x,y,theta=sample(route,s-length/2)
    u=(math.cos(theta),math.sin(theta));v=(-u[1],u[0])
    return [(x+u[0]*a+v[0]*b,y+u[1]*a+v[1]*b)
            for a,b in [(-length/2,-width/2),(length/2,-width/2),(length/2,width/2),(-length/2,width/2)]]


def overlap(a,b):
    for poly in (a,b):
        for p,q in zip(poly,poly[1:]+poly[:1]):
            axis=(-(q[1]-p[1]),q[0]-p[0])
            aa=[v[0]*axis[0]+v[1]*axis[1] for v in a]
            bb=[v[0]*axis[0]+v[1]*axis[1] for v in b]
            if max(aa)<=min(bb)+1e-7 or max(bb)<=min(aa)+1e-7:
                return False
    return True


def intersects_polygon(a,b):
    """Intersection with a possibly concave curb/median polygon."""
    if any(inside_polygon(p,b) for p in a) or any(inside_polygon(p,a) for p in b):
        return True
    def cross(u,v): return u[0]*v[1]-u[1]*v[0]
    for p,q in zip(a,a[1:]+a[:1]):
        u=[q[j]-p[j] for j in (0,1)]
        for r,s in zip(b,b[1:]+b[:1]):
            v=[s[j]-r[j] for j in (0,1)];d=cross(u,v)
            if abs(d)<1e-9:continue
            w=[r[j]-p[j] for j in (0,1)]
            t,z=cross(w,v)/d,cross(w,u)/d
            if 1e-6<t<1-1e-6 and 1e-6<z<1-1e-6:return True
    return False


def audit_scene(n,c):
    errors=[];footprints=0;max_heading_jump=0
    forbidden=n['medians']+[p['polygon'] for p in n.get('scene',{}).get('parking',[])]
    for r in n['routes']:
        for i in range(1,len(r['points'])-1):
            a,b,d=r['points'][i-1:i+2]
            x=math.atan2(b[1]-a[1],b[0]-a[0]);y=math.atan2(d[1]-b[1],d[0]-b[0])
            jump=abs((y-x+math.pi)%(2*math.pi)-math.pi)
            max_heading_jump=max(max_heading_jump,math.degrees(jump))
            if jump>math.radians(7):errors.append(('abrupt_path_heading',r['id'],i,math.degrees(jump)))
        for i in range(24,int(r['length']*4)-4):
            box=rectangle(r,i/4,c['dynamics']['vehicle_length_m'],c['dynamics']['vehicle_width_m']);footprints+=1
            for index,zone in enumerate(forbidden):
                if intersects_polygon(box,zone):
                    errors.append(('vehicle_route_hits_island_or_parking',r['id'],round(i/4,2),index))
    return {'errors':errors,'footprints_checked':footprints,'max_heading_step_deg':round(max_heading_jump,3)}


def audit_run(run):
    n=run['network'];c=run['config'];errors=[];checked=0
    max_count=0;previous_peds={};previous_t=0
    for frame in run['frames']:
        cars=frame['cars'];max_count=max(max_count,len(cars))
        if frame['generated'] != frame['exited']+len(cars)+frame['boundary']:
            errors.append(('vehicle_conservation',frame['t']))
        if frame['ped_generated'] != frame['ped_exited']+len(frame['peds']):
            errors.append(('pedestrian_conservation',frame['t']))
        for ped in frame['peds']:
            if ped[0] in previous_peds:
                old=previous_peds[ped[0]]
                p=sample(n['ped_paths'][ped[1]],ped[2])
                q=sample(n['ped_paths'][old[1]],old[2])
                if distance(p[:2],q[:2])>max(c['dynamics']['ped_speed_mps'])*(frame['t']-previous_t)+.01:
                    errors.append(('pedestrian_position_jump',frame['t'],ped[0]))
        previous_peds={p[0]:p for p in frame['peds']};previous_t=frame['t']
        boxes=[]
        for car in cars:
            route=n['routes'][car[1]]
            box=rectangle(route,car[2],c['dynamics']['vehicle_length_m'],c['dynamics']['vehicle_width_m'])
            boxes.append(box)
            # Allow the vehicle to straddle the open simulation boundaries.
            if 6 < car[2] < route['length']-1:
                for vertex in box:
                    if not inside_polygon(vertex,n['road_outline']):
                        errors.append(('vehicle_outside_pavement',frame['t'],car[0],route['id'],vertex))
                        break
        for i,a in enumerate(cars):
            pa=sample(n['routes'][a[1]],a[2])
            for j in range(i+1,len(cars)):
                b=cars[j];pb=sample(n['routes'][b[1]],b[2])
                if distance(pa[:2],pb[:2])<7:
                    checked+=1
                    if overlap(boxes[i],boxes[j]):
                        errors.append(('vehicle_overlap',frame['t'],a[0],b[0]))
        if frame['stage'] in ('PED_WALK','PED_CLEAR'):
            for car in cars:
                r=n['routes'][car[1]]
                if r['stop_s'] < car[2] < r['connector_end_s']+c['dynamics']['vehicle_length_m']:
                    errors.append(('vehicle_in_ped_phase',frame['t'],car[0]))
    for crossing in run['crossings']:
        r=next(r for r in n['routes'] if r['id']==crossing['route'])
        if crossing['stage'] not in (r['group']+'_GREEN',r['group']+'_YELLOW'):
            errors.append(('red_crossing',crossing))
    return {'errors':errors,'frames_audited':len(run['frames']),'close_vehicle_pairs_checked':checked,
            'max_simultaneous_vehicles':max_count}


def verify():
    c=json.loads((ROOT/'configs/default.json').read_text());n=build_network(c)
    scene=audit_scene(n,c);errors=scene['errors'][:]
    expected={'N':(4,2),'S':(3,2),'E':(2,1),'W':(2,1)}
    for a,(incoming,outgoing) in expected.items():
        arm=n['approaches'][a]
        if (arm['incoming_count'],arm['outgoing_count'])!=(incoming,outgoing):
            errors.append(('lane_count',a))
    for route in n['routes']:
        for i in range(1,200):
            p=sample(route,route['length']*i/200)
            if not inside_polygon(p[:2],n['road_outline']):
                errors.append(('route_outside_pavement',route['id'],i))
        if not 0 < route['stop_s'] < route['connector_end_s'] < route['length']:
            errors.append(('route_order',route['id']))
    for i,row in enumerate(n['conflicts']):
        for j,v in enumerate(row):
            if v!=n['conflicts'][j][i]:errors.append(('asymmetric_conflict',i,j))
    # Audit each simulation step, not only the half-second viewer samples.
    c['frame_interval_s']=c['dt_s']
    run=simulate(c);audit=audit_run(run);errors+=audit['errors']
    if run['metrics']['red_light_violations'] or run['metrics']['ped_vehicle_conflict_steps']:
        errors.append(('runtime_violation',run['metrics']))
    # Signal timings can change elapsed clearance, but must preserve ordering.
    stages=[p['stage'] for p in run['phases']]
    required=['NS_GREEN','NS_YELLOW','NS_CLEAR','EW_GREEN','EW_YELLOW','EW_CLEAR','PED_WALK','PED_CLEAR']
    if any(s!=required[i%8] for i,s in enumerate(stages)):
        errors.append(('phase_order',stages))
    empty=copy.deepcopy(c);empty['duration_s']=20
    empty['demand']['vehicle_vph']={a:0 for a in 'NSEW'};empty['demand']['pedestrians_per_hour']=0
    zero=simulate(empty)
    if zero['metrics']['generated'] or zero['metrics']['ped_generated']:
        errors.append(('zero_demand',zero['metrics']))
    # The random demonstration need not serve every rare turn. Exercise each of
    # the 14 lane-to-lane routes independently, with no other traffic.
    route_smoke=[]
    for route in n['routes']:
        fixture=copy.deepcopy(empty);fixture['duration_s']=90
        sim=IntersectionSimulation(fixture)
        sim.arrivals=[{'time':0.0,'route':route['index'],'id':0}]
        one=sim.run();one_audit=audit_run(one)
        passed=one['metrics']['exited']==1 and not one_audit['errors']
        route_smoke.append({'route':route['id'],'passed':passed})
        if not passed:
            errors.append(('single_route_fixture',route['id'],one['metrics'],one_audit['errors'][:2]))
    result={'passed':not errors,'geometry':{'incoming_lanes':len(n['lanes']),'vehicle_paths':len(n['routes']),
             'pedestrian_directions':len(n['ped_paths'])},'trajectory_audit':{k:v for k,v in audit.items() if k!='errors'},
             'scene_audit':{k:v for k,v in scene.items() if k!='errors'},
             'single_route_checks':route_smoke,
             'metrics':run['metrics'],'error_count':len(errors),'first_errors':errors[:25],
             'scope':'Geometric/motion consistency of stage-one baseline; not empirical validation.'}
    out=ROOT.parent/'results/westwood_leconte';out.mkdir(parents=True,exist_ok=True)
    (out/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return result['passed']


if __name__=='__main__':
    raise SystemExit(0 if verify() else 1)
