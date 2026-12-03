"""Add the RQ3 replays (C, S and SD for every load pair) to intersection.html.

Run from the project root after intersection_ped_phase.py:
    python3 tools/intersection_studies/intersection_replay.py --workers 8

Each replay re-simulates the recorded seed-281 run with frames kept, checks
that its measures equal the archived run, and keeps the last ten minutes of
the demand window. Route and crossing indices are mapped by id onto the
geometry-review network, so the street-scene renderer draws the runs directly.
Writes results/intersection_study/rq3_replay.json, then rebuilds the
intersection page (results/westwood_leconte/viewer.html and intersection.html).
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from intersection.run import run_experiments  # noqa: E402
from intersection.study_model import StudySimulation  # noqa: E402
from intersection_ped_phase import BASE_VPH, PEDESTRIAN, SCHEMES, VEHICLE, jobs  # noqa: E402

OUT = ROOT / 'results/intersection_study'
SEED = 281
WINDOW = (1500, 2100)         # last ten minutes of the 300-2,100 s demand window
STAGES = ['NS_GREEN', 'NS_YELLOW', 'NS_CLEAR', 'EW_GREEN', 'EW_YELLOW', 'EW_CLEAR', 'PED_WALK', 'PED_CLEAR']


def compact(frame):
    """Flat [id, route, s, v] cars and [id, path, s, walking] pedestrians plus counters."""
    return {'t': round(frame['t']), 'g': STAGES.index(frame['stage']), 'e': round(frame['elapsed'], 1),
            'c': [x for v in frame['cars'] for x in (v[0], v[1], round(v[2], 1), round(v[3], 1))],
            'p': [x for p in frame['peds'] for x in (p[0], p[1], round(p[2], 1), p[4])],
            'w': frame['ped_walk_paths'], 'q': sum(frame['queues'].values()), 'b': frame['boundary'],
            'x': frame['exited']}


def replay(job):
    name = job['name']
    with gzip.open(OUT / 'runs' / f'{name}.json.gz', 'rt') as f:
        row = json.load(f)['row']
    result = StudySimulation(job['config'], keep_frames=True).run()
    mismatched = [k for k in row if k in result['metrics'] and result['metrics'][k] != row[k]]
    assert not mismatched, f'{name}: replay disagrees with the recorded run on {mismatched}'
    frames = [compact(f) for f in result['frames'] if WINDOW[0] <= f['t'] < WINDOW[1]]
    phases = [[round(p['start_s'], 1), round(p['end_s'], 1), STAGES.index(p['stage'])]
              for p in result['phases'] if p['end_s'] > WINDOW[0] and p['start_s'] < WINDOW[1]]
    net = result['network']
    return name, {'frames': frames, 'phases': phases}, [r['id'] for r in net['routes']], [p['id'] for p in net['ped_paths']]


def remap(data, route_map, path_map):
    for f in data['frames']:
        for i in range(1, len(f['c']), 4):
            f['c'][i] = route_map[f['c'][i]]
        for i in range(1, len(f['p']), 4):
            f['p'][i] = path_map[f['p'][i]]
        f['w'] = sorted(path_map[i] for i in f['w'])


def number(v):
    try:
        return float(v)
    except ValueError:
        return v


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    config = json.loads((ROOT / 'intersection/configs/default.json').read_text())
    site = ROOT / 'results/westwood_leconte'
    review = run_experiments(config, site)['network']            # geometry-review network and page payload
    route_index = {r['id']: r['index'] for r in review['routes']}
    path_index = {p['id']: p['index'] for p in review['ped_paths']}
    runs = {}
    selected = [j for j in jobs() if j['config']['seed'] == SEED]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for name, data, routes, paths in pool.map(replay, selected):
            remap(data, [route_index[r] for r in routes], [path_index[p] for p in paths])
            _, vehicle, ped, scheme, _ = name.split('_')
            runs[f'{round(BASE_VPH * float(vehicle))}_{ped}_{scheme}'] = data
            print('replay', name, len(data['frames']), 'frames', flush=True)
    with (OUT / 'ped_phase_cells.csv').open() as f:
        cells = [{k: number(v) for k, v in r.items()} for r in csv.DictReader(f)]
    payload = {'window': WINDOW, 'seed': SEED, 'stages': STAGES, 'schemes': list(SCHEMES),
               'vehicles': [round(BASE_VPH * v) for v in VEHICLE], 'pedestrians': list(PEDESTRIAN),
               'runs': runs, 'cells': cells}
    (OUT / 'rq3_replay.json').write_text(json.dumps(payload, separators=(',', ':')))
    run_experiments(config, site)                                 # rebuild the page with the RQ3 replays embedded
    shutil.copy2(site / 'viewer.html', ROOT / 'intersection.html')
    print('Wrote', OUT / 'rq3_replay.json', 'and', ROOT / 'intersection.html')


if __name__ == '__main__':
    main()
