"""Add the RQ4 replays (four controllers in five test cases) to intersection.html.

Run from the project root after intersection_rq4_control.py:
    python3 tools/intersection_studies/intersection_rq4_replay.py --workers 8

Each replay re-simulates the recorded seed-281 run with frames kept, checks that
its measures equal the archived run, and keeps a ten-minute window: the last ten
minutes of the demand window, or 900-1,500 s for the detector-fault case so the
fault and the recovery are both visible. Alongside the frames it keeps what the
controller was told every 5 s (the stop-line sample and the input-output
inventory), the reason each vehicle green ended and the fallback intervals.
Missing and delayed reports gave identical outcomes, so only the missing-report
case is embedded. Writes results/intersection_study/rq4_replay.json, then
rebuilds the intersection page (results/westwood_leconte/viewer.html and
intersection.html).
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
from intersection_replay import STAGES, compact, number, remap  # noqa: E402
from intersection_rq4_control import CONTROLLERS, evaluation_jobs  # noqa: E402
from intersection_study import SEEDS  # noqa: E402

OUT = ROOT / 'results/intersection_study'
SEED = 281
CASES = ('nominal', 'balanced', 'direction_shift', 'missing', 'heavy')
WINDOW = {'missing': (900, 1500)}
DEFAULT_WINDOW = (1500, 2100)   # last ten minutes of the 300-2,100 s demand window


def replay(job):
    name, case = job['name'], job['labels']['case']
    lo, hi = WINDOW.get(case, DEFAULT_WINDOW)
    with gzip.open(OUT / 'runs' / f'{name}.json.gz', 'rt') as f:
        row = json.load(f)['row']
    result = StudySimulation(job['config'], keep_frames=True).run()
    mismatched = [k for k in row if k in result['metrics'] and result['metrics'][k] != row[k]]
    assert not mismatched, f'{name}: replay disagrees with the recorded run on {mismatched}'
    frames = []
    for f in result['frames']:
        if lo <= f['t'] < hi:
            q = f['queues']
            frames.append({**compact(f), 'a': [q['N'] + q['S'], q['E'] + q['W']]})
    phases = [[round(p['start_s'], 1), round(p['end_s'], 1), STAGES.index(p['stage'])]
              for p in result['phases'] if p['end_s'] > lo and p['start_s'] < hi]
    # What the controller was told: [time, sampled NS, sampled EW, inventory NS, inventory EW, delivered].
    reports = [[round(o['measurement_s']), o['queues']['NS'], o['queues']['EW'],
                o['arrivals_cum']['NS'] - o['discharges_cum']['NS'], o['arrivals_cum']['EW'] - o['discharges_cum']['EW'],
                int(not o['dropped'])]
               for o in result['observations'] if lo <= o['measurement_s'] <= hi]
    # Why each vehicle green ended, including the last one before the window.
    ends = [[round(e['time_s'], 1), e['reason']] for e in result['events']
            if e.get('from', '').endswith('_GREEN') and e['time_s'] < hi]
    before = [e for e in ends if e[0] < lo]
    ends = before[-1:] + [e for e in ends if e[0] >= lo]
    fallback, start = [], None
    for s in result['series']:
        if s['fallback'] and start is None:
            start = s['t']
        if not s['fallback'] and start is not None:
            fallback.append([start, s['t']])
            start = None
    if start is not None:
        fallback.append([start, result['series'][-1]['t']])
    fallback = [[max(a, lo), min(b, hi)] for a, b in fallback if b > lo and a < hi]
    net = result['network']
    data = {'frames': frames, 'phases': phases, 'reports': reports, 'ends': ends, 'fallback': fallback}
    return name, data, [r['id'] for r in net['routes']], [p['id'] for p in net['ped_paths']]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    config = json.loads((ROOT / 'intersection/configs/default.json').read_text())
    design = json.loads((OUT / 'rq4_control_design.json').read_text())
    site = ROOT / 'results/westwood_leconte'
    review = run_experiments(config, site)['network']            # geometry-review network and page payload
    route_index = {r['id']: r['index'] for r in review['routes']}
    path_index = {p['id']: p['index'] for p in review['ped_paths']}
    selected = [j for j in evaluation_jobs(design)
                if j['config']['seed'] == SEED and j['labels']['case'] in CASES]
    labels = {j['name']: j['labels'] for j in selected}
    runs = {}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for name, data, routes, paths in pool.map(replay, selected):
            remap(data, [route_index[r] for r in routes], [path_index[p] for p in paths])
            runs[f"{labels[name]['case']}_{labels[name]['controller']}"] = data
            print('replay', name, len(data['frames']), 'frames', flush=True)
    with (OUT / 'rq4_control_cells.csv').open() as f:
        cells = [{k: number(v) for k, v in r.items()} for r in csv.DictReader(f) if r['case'] in CASES]
    with (OUT / 'rq4_control_summary.csv').open() as f:
        rows = [r for r in csv.DictReader(f) if r['case'] in CASES]
    seeds = {}
    for r in rows:
        seeds.setdefault(f"{r['case']}_{r['controller']}", {})[int(r['seed'])] = round(float(r['mean_vehicle_delay_s']), 2)
    payload = {'seed': SEED, 'seeds': list(SEEDS), 'stages': STAGES, 'cases': list(CASES),
               'controllers': list(CONTROLLERS),
               'windows': {c: WINDOW.get(c, DEFAULT_WINDOW) for c in CASES},
               'plans': {'nominal': design['nominal_plan'], 'balanced': design['balanced_plan']},
               'horizon_s': design['selected_horizon_s'], 'runs': runs, 'cells': cells,
               'seed_delay': {k: [v[s] for s in SEEDS] for k, v in seeds.items()}}
    (OUT / 'rq4_replay.json').write_text(json.dumps(payload, separators=(',', ':')))
    run_experiments(config, site)                                 # rebuild the page with the replays embedded
    shutil.copy2(site / 'viewer.html', ROOT / 'intersection.html')
    print('Wrote', OUT / 'rq4_replay.json', 'and', ROOT / 'intersection.html')


if __name__ == '__main__':
    main()
