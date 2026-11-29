"""One metric road graph for the simulator and viewer, reconstructed from street views.

Coordinates: local metres, x east / y north. Vehicles use front-bumper arc length.
No second, decorative road geometry is maintained in JavaScript.
"""
import bisect
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
R = 6378137.0
DESTINATIONS = {
    'N': {'L': 'E', 'T': 'S', 'R': 'W'},
    'S': {'L': 'W', 'T': 'N', 'R': 'E'},
    'E': {'L': 'S', 'T': 'W', 'R': 'N'},
    'W': {'L': 'N', 'T': 'E', 'R': 'S'},
}


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def unit(a, b):
    d = distance(a, b)
    return [(b[0] - a[0]) / d, (b[1] - a[1]) / d]


def path_record(points):
    result, cumulative = [points[0]], [0.0]
    for p in points[1:]:
        d = distance(result[-1], p)
        if d > 1e-8:
            cumulative.append(cumulative[-1] + d)
            result.append(p)
    return {'points': result, 's': cumulative, 'length': cumulative[-1]}


def sample(path, s):
    i = min(len(path['points']) - 2, max(0, bisect.bisect_right(path['s'], s) - 1))
    a, b = path['points'][i:i + 2]
    q = (s - path['s'][i]) / (path['s'][i + 1] - path['s'][i])
    return a[0] + q * (b[0] - a[0]), a[1] + q * (b[1] - a[1]), math.atan2(b[1] - a[1], b[0] - a[0])


def bezier(a, b, c, d, steps=45):
    return [[(1-t)**3*a[j]+3*(1-t)**2*t*b[j]+3*(1-t)*t*t*c[j]+t**3*d[j]
             for j in (0, 1)] for t in (i / steps for i in range(steps + 1))]


def smooth_polyline(points, trim=6.0):
    """Round digitized bends with tangent-continuous curves, keeping endpoints."""
    result = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        u, v = unit(a, b), unit(b, c)
        reach = min(trim, distance(a, b)*.4, distance(b, c)*.4)
        p = [b[j]-u[j]*reach for j in (0, 1)]
        q = [b[j]+v[j]*reach for j in (0, 1)]
        result.append(p)
        result.extend(bezier(p, [p[j]+u[j]*reach*.65 for j in (0, 1)],
                             [q[j]-v[j]*reach*.65 for j in (0, 1)], q, 28)[1:])
    result.append(points[-1])
    return result


def crossing_outline(crossings):
    """Boundary of the union of the two diagonal bands; no interior X seams."""
    bands = []
    for walk in crossings:
        if not walk['id'].startswith('diagonal'):
            continue
        a, b = walk['stripe_points']; u = unit(a, b)
        v = [-u[1]*walk['width_m']/2, u[0]*walk['width_m']/2]
        bands.append([[p[j]+sign*v[j] for j in (0,1)]
                      for p,sign in [(a,1),(b,1),(b,-1),(a,-1)]])
    edges = []
    def cross(a,b): return a[0]*b[1]-a[1]*b[0]
    for i, band in enumerate(bands):
        other = bands[1-i]
        for a,b in zip(band,band[1:]+band[:1]):
            d=[b[j]-a[j] for j in (0,1)]; cuts=[0.,1.]
            for p,q in zip(other,other[1:]+other[:1]):
                e=[q[j]-p[j] for j in (0,1)]; den=cross(d,e)
                if abs(den)<1e-9: continue
                v=[p[j]-a[j] for j in (0,1)]
                t,z=cross(v,e)/den,cross(v,d)/den
                if 0<t<1 and 0<=z<=1: cuts.append(t)
            cuts.sort()
            for lo,hi in zip(cuts,cuts[1:]):
                middle=[a[j]+(lo+hi)/2*d[j] for j in (0,1)]
                if not inside_polygon(middle,other):
                    edges.append([[a[j]+t*d[j] for j in (0,1)] for t in (lo,hi)])
    return edges


def lane_markings(network):
    """Display-only paint, shared by the webpage and static review.

    Match adjacent lanes at the same longitudinal station, so a shared upstream
    lane acquires a separator only where the left pocket actually opens.
    Markings end at stop lines / exit boundaries, outside the conflict area.
    """
    marks = []

    def add(kind, points, color='white', dashed=False):
        if len(points) > 1:
            marks.append({'kind': kind, 'points': points, 'color': color,
                          'width_m': .16, 'dash_m': [2.0, 2.0] if dashed else []})

    def at_axis(path, axis, value):
        for a, b in zip(path['points'], path['points'][1:]):
            if min(a[axis], b[axis]) - 1e-6 <= value <= max(a[axis], b[axis]) + 1e-6:
                q = (value-a[axis])/(b[axis]-a[axis])
                return [a[j]+q*(b[j]-a[j]) for j in (0,1)]
        raise ValueError('Marking station outside lane')

    def paired(a, b, axis):
        lo = max(min(p[axis] for p in a['points']), min(p[axis] for p in b['points']))
        hi = min(max(p[axis] for p in a['points']), max(p[axis] for p in b['points']))
        count = max(2, math.ceil((hi-lo)/.6))
        return [(at_axis(a,axis,v),at_axis(b,axis,v))
                for v in (lo+(hi-lo)*i/count for i in range(count+1))]

    def offset(path, amount):
        points = []
        for i in range(math.ceil(path['length'])+1):
            x,y,t = sample(path,min(i,path['length']))
            points.append([x-math.sin(t)*amount,y+math.cos(t)*amount])
        return points

    for arm, spec in network['approaches'].items():
        axis = 1 if arm in ('N','S') else 0
        incoming = [l for l in network['lanes'] if l['approach']==arm]
        outgoing = spec['outbound']
        for a,b in zip(incoming,incoming[1:]):
            points = [[(x+y)/2 for x,y in zip(p,q)] for p,q in paired(a,b,axis)
                      if abs(p[1-axis]-q[1-axis]) > .6]
            stop = a['points'][-1][axis]
            # Pocket tapers and the final 12 m are solid; other same-direction
            # separators are dashed. No line is painted down a lane center.
            if arm in ('E','W'):
                add('turn_pocket_separator',points)
            else:
                far = [p for p in points if abs(p[axis]-stop)>=12]
                near = [p for p in points if abs(p[axis]-stop)<=12.6]
                add('inbound_separator',far,dashed=True)
                add('inbound_stop_approach',near)
        for a,b in zip(outgoing,outgoing[1:]):
            add('outbound_separator', [[(x+y)/2 for x,y in zip(p,q)]
                                      for p,q in paired(a,b,axis)], dashed=True)
        for side in (incoming[-1],outgoing[-1]):
            add('outer_lane_edge',offset(side,-spec['lane_width_m']/2))
        center = [[(x+y)/2 for x,y in zip(p,q)]
                  for p,q in paired(incoming[0],outgoing[0],axis)]
        # Opposing directions: double yellow in the gaps without a raised median.
        # Do not draw paint on top of the physical median.
        for sign in (-1,1):
            segment=[]
            for p in center:
                q=p.copy();q[1-axis]+=sign*.17
                if any(inside_polygon(q,ring) for ring in network['medians']):
                    add('opposing_direction',segment,'yellow');segment=[]
                else:
                    segment.append(q)
            add('opposing_direction',segment,'yellow')
    return marks


def build_network(config):
    extent = json.loads((ROOT / config['reference']['extent']).read_text())
    e = extent['extent']
    lat, lon = config['origin']['lat'], config['origin']['lon']
    ox = R * math.radians(lon)
    oy = R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    scale = math.cos(math.radians(lat))

    def xy(p):
        mx = e['xmin'] + p[0] / extent['width'] * (e['xmax'] - e['xmin'])
        my = e['ymax'] - p[1] / extent['height'] * (e['ymax'] - e['ymin'])
        return [round((mx - ox) * scale, 4), round((my - oy) * scale, 4)]

    g = config['geometry']
    metric = g.get('coordinate_system') == 'local_metres'
    suffix = '_m' if metric else '_px'
    transform = (lambda p: list(p)) if metric else xy
    network = {
        'name': config['name'], 'origin': config['origin'],
        'road_outline': [transform(p) for p in g['road_outline'+suffix]],
        'medians': [[transform(p) for p in ring] for ring in g['medians'+suffix]],
        'bike_strips': [[transform(p) for p in ring] for ring in g['bike_strips'+suffix]],
        'corners': {k: transform(p) for k, p in g['corners'+suffix].items()},
        'aerial_bounds': [(e['xmin']-ox)*scale, (e['ymin']-oy)*scale,
                          (e['xmax']-ox)*scale, (e['ymax']-oy)*scale],
        'approaches': {}, 'lanes': [], 'routes': [], 'crosswalks': [], 'ped_paths': [],
        'scene': g.get('scene', {}),
        'coordinate_system': g.get('coordinate_system', 'aerial_digitization'),
    }
    for name, arm in g['approaches'].items():
        network['approaches'][name] = {
            'street': arm['street'], 'subtitle': arm['subtitle'],
            'group': arm['group'], 'speed_mps': arm['speed_mps'],
            'lane_width_m': arm['lane_width_m'],
            'incoming_count': len(arm['inbound']), 'outgoing_count': len(arm['outbound'+suffix]),
            'outbound': [path_record([transform(p) for p in points]) for points in arm['outbound'+suffix]],
            'description': arm.get('description', ''),
        }
        for lane in arm['inbound']:
            points = [transform(p) for p in lane['points'+suffix]]
            if lane.get('smooth'):
                points = smooth_polyline(points)
            network['lanes'].append(dict(lane, approach=name, **path_record(points)))

    for lane in network['lanes']:
        a = lane['approach']
        through_lanes = [l for l in network['lanes'] if l['approach'] == a and 'T' in l['turns']]
        for turn in lane['turns']:
            dest = DESTINATIONS[a][turn]
            outputs = network['approaches'][dest]['outbound']
            out_index = min(through_lanes.index(lane), len(outputs)-1) if turn == 'T' else (len(outputs)-1 if turn == 'R' else 0)
            outgoing = outputs[out_index]
            start, end = lane['points'][-1], outgoing['points'][0]
            ua, ub = unit(lane['points'][-2], start), unit(end, outgoing['points'][1])
            h = distance(start, end) * (0.55 if turn == 'R' else 0.48)
            curve = bezier(start, [start[j]+h*ua[j] for j in (0,1)],
                           [end[j]-h*ub[j] for j in (0,1)], end)
            path = path_record(lane['points'] + curve[1:] + outgoing['points'][1:])
            network['routes'].append(dict(path,
                id=f"{lane['id']}_{turn}", index=len(network['routes']),
                lane_id=lane['id'], approach=a, destination=dest, turn=turn,
                group=network['approaches'][a]['group'],
                exit_lane=f'{dest}_out_{out_index}', stop_s=lane['length'],
                connector_end_s=lane['length']+path_record(curve)['length'],
                speed_mps=network['approaches'][a]['speed_mps']))

    for name, walk in g['crosswalks'+suffix].items():
        network['crosswalks'].append(dict(id=name, **{k: walk[k] for k in ('from','to','width_m')},
                                          stripe_points=[transform(p) for p in walk['stripe_points']],
                                          **path_record([transform(p) for p in walk['points']])))
        for reverse in (False, True):
            points = [transform(p) for p in walk['points']]
            if reverse:
                points.reverse()
            network['ped_paths'].append(dict(id=name+('_rev' if reverse else ''),
                index=len(network['ped_paths']), diagonal=name.startswith('diagonal'),
                origin=walk['to'] if reverse else walk['from'],
                destination=walk['from'] if reverse else walk['to'], **path_record(points)))

    # Connector conflict matrix is geometric, not a whole-box lock. Parallel routes
    # remain simultaneous. Intersecting/merging connectors reserve until the rear clears.
    network['conflicts'] = []
    for a in network['routes']:
        row = []
        pa = [sample(a, a['stop_s']+i*(a['connector_end_s']-a['stop_s'])/40)[:2] for i in range(41)]
        for b in network['routes']:
            if a['id'] == b['id'] or a['lane_id'] == b['lane_id']:
                row.append(False)
                continue
            pb = [sample(b, b['stop_s']+i*(b['connector_end_s']-b['stop_s'])/40)[:2] for i in range(41)]
            row.append(any(distance(x, y) < 2.4 for x in pa for y in pb))
        network['conflicts'].append(row)
    network['lane_markings'] = g['lane_markings_m'] if metric else lane_markings(network)
    network['scramble_outline'] = crossing_outline(network['crosswalks'])
    return network


def inside_polygon(point, polygon):
    x, y = point
    inside = False
    for a, b in zip(polygon, polygon[1:]+polygon[:1]):
        if (a[1] > y) != (b[1] > y) and x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside = not inside
    return inside
