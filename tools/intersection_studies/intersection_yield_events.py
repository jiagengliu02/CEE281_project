"""RQ3 follow-up: how often do vehicles stop for crossing pedestrians?

Run from the project root after intersection_ped_phase.py:
    python3 tools/intersection_studies/intersection_yield_events.py --workers 8

Re-simulates the recorded RQ3 runs without changing the model and counts, for
evaluation vehicles, every vehicle the model stopped because a walking
pedestrian was in (or within 1.5 s of) its crossing zone. Each re-run must
reproduce the archived measures exactly. Counts are conflict exposure under
the model's always-yield rule; they are not crash predictions.

Writes results/intersection_study/yield_events.csv (one row per run),
yield_cells.csv (five-seed means per load and plan) and rq3_yield_tradeoff.png.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import json
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from intersection.study_model import StudySimulation  # noqa: E402
from intersection_ped_phase import BASE_VPH, PEDESTRIAN, SCHEMES, SEEDS, VEHICLE, jobs  # noqa: E402

OUT = ROOT / 'results/intersection_study'
DEMAND_HOURS = 0.5                 # evaluation trips are requested during 1,800 s


class LastKey(dict):
    """A dict that remembers the key most recently written."""
    last = None

    def __setitem__(self, key, value):
        self.last = key
        super().__setitem__(key, value)


class BlockTap(dict):
    """block_time with a callback each time the model books pedestrian-caused stop time."""
    def __init__(self, values, on_pedestrian):
        super().__init__(values)
        self.on_pedestrian = on_pedestrian

    def __setitem__(self, key, value):
        if key == 'pedestrian' and value > self.get(key, 0.):
            self.on_pedestrian(value - self[key])
        super().__setitem__(key, value)


class YieldStudy(StudySimulation):
    """Same dynamics; records which vehicle each pedestrian-caused stop belongs to.

    advance_cars() adds a stopped vehicle's step to car_wait[v.id] and then, when
    the binding obstacle is a pedestrian, to block_time['pedestrian']. The vehicle
    written to car_wait last is therefore the one that is yielding.
    """
    def __init__(self, config):
        super().__init__(config)
        self.car_wait = LastKey(self.car_wait)
        self.block_time = BlockTap(self.block_time, self.note_yield)
        self.yield_s = defaultdict(float)

    def note_yield(self, seconds):
        self.yield_s[self.car_wait.last] += seconds

    def yield_summary(self):
        turn = {v['id']: self.routes[v['route']]['turn'] for v in self.arrivals}
        evaluation = [v for v in self.arrivals if v['evaluation']]
        turning = sum(turn[v['id']] != 'T' for v in evaluation)
        by_turn = {k: sum(turn[i] == k for i in self.yield_s) for k in 'LRT'}
        stops = sorted(self.yield_s.values())
        return {'yielding_vehicles': len(stops), 'yielding_left': by_turn['L'], 'yielding_right': by_turn['R'],
                'yielding_through': by_turn['T'], 'turning_vehicles': turning,
                'yield_stop_s': sum(stops), 'median_yield_stop_s': stops[len(stops) // 2] if stops else 0.,
                'longest_yield_stop_s': stops[-1] if stops else 0.}


def execute(job):
    name = job['name']
    with gzip.open(OUT / 'runs' / f'{name}.json.gz', 'rt') as f:
        row = json.load(f)['row']
    sim = YieldStudy(job['config'])
    metrics = sim.run()['metrics']
    mismatched = [k for k in row if k in metrics and metrics[k] != row[k]]
    assert not mismatched, f'{name}: re-run disagrees with the recorded run on {mismatched}'
    summary = sim.yield_summary()
    assert abs(summary['yield_stop_s'] - metrics['block_time_s']['pedestrian']) < 1e-6
    labels = job['labels']
    return {'name': name, 'vehicle_vph': round(BASE_VPH * labels['vehicle_multiplier']),
            'pedestrian_vph': labels['pedestrian_vph'], 'scheme': job['config']['study']['scheme'],
            'seed': job['config']['seed'], 'evaluation_vehicles': metrics['evaluation_vehicles'],
            'evaluation_pedestrians': metrics['evaluation_pedestrians'],
            'mean_vehicle_delay_s': metrics['mean_vehicle_delay_s'],
            'pedestrian_crossing_hold_s': metrics['crossing_hold_s'], **summary}


def cells(rows):
    by = defaultdict(list)
    for r in rows:
        by[(r['vehicle_vph'], r['pedestrian_vph'], r['scheme'])].append(r)
    out = []
    for (veh, ped, scheme), runs in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1], SCHEMES.index(kv[0][2]))):
        assert sorted(r['seed'] for r in runs) == sorted(SEEDS), (veh, ped, scheme)
        per_hour = [r['yielding_vehicles'] / DEMAND_HOURS for r in runs]
        share = [r['yielding_vehicles'] - r['yielding_through'] for r in runs]
        out.append({'vehicle_vph': veh, 'pedestrian_vph': ped, 'scheme': scheme,
                    'yields_per_hour': round(mean(per_hour), 1),
                    'yields_per_hour_min': min(per_hour), 'yields_per_hour_max': max(per_hour),
                    'turning_vehicles_per_hour': round(mean(r['turning_vehicles'] / DEMAND_HOURS for r in runs), 1),
                    'share_of_turning_vehicles': round(mean(s / r['turning_vehicles'] for s, r in zip(share, runs)), 4),
                    'yields_left_per_hour': round(mean(r['yielding_left'] / DEMAND_HOURS for r in runs), 1),
                    'yields_right_per_hour': round(mean(r['yielding_right'] / DEMAND_HOURS for r in runs), 1),
                    'yields_through_per_hour': round(mean(r['yielding_through'] / DEMAND_HOURS for r in runs), 1),
                    'mean_stop_per_yield_s': round(sum(r['yield_stop_s'] for r in runs) /
                                                   max(1, sum(r['yielding_vehicles'] for r in runs)), 2),
                    'longest_yield_stop_s': round(max(r['longest_yield_stop_s'] for r in runs), 1),
                    'mean_vehicle_delay_s': round(mean(r['mean_vehicle_delay_s'] for r in runs), 1)})
    return out


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def read_csv(path):
    def number(v):
        try:
            return float(v)
        except ValueError:
            return v
    with path.open() as f:
        return [{k: number(v) for k, v in r.items()} for r in csv.DictReader(f)]


# Teal for the plan without an exclusive phase, one orange for both scramble plans (SD dashed).
# Validated with the dataviz palette checks: CVD dE 11.0, normal-vision dE 24.5, contrast >= 3:1.
COLOR = {'C': '#00897b', 'S': '#d2691e', 'SD': '#d2691e'}
DASH = {'C': '-', 'S': '-', 'SD': (0, (4, 2.5))}
NAME = {'C': 'C · Concurrent crossings', 'S': 'S · Scramble every cycle', 'SD': 'SD · Scramble on request'}
INK, MUTED, GRID = '#142e3f', '#47616f', '#e3e8ea'


def figure(table, vehicle_vph=630):
    """Two panels on one pedestrian-volume axis: what C costs (yields) and what S/SD cost (delay)."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not installed: figure skipped')
        return
    delay = {(int(r['vehicle_vph']), int(r['pedestrian_vph']), r['scheme']): r for r in read_csv(OUT / 'ped_phase_cells.csv')}
    yields = {(int(r['vehicle_vph']), int(r['pedestrian_vph']), r['scheme']): r for r in table}
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 10, 'axes.edgecolor': GRID, 'axes.labelcolor': MUTED,
                         'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.spines.left': False, 'axes.grid': True, 'axes.grid.axis': 'y', 'grid.color': GRID,
                         'grid.linewidth': 0.8, 'axes.axisbelow': True, 'legend.frameon': False})
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.06, 3.25))
    x = list(PEDESTRIAN)

    def series(ax, scheme, mean_key, lo_key, hi_key, source):
        rows = [source[(vehicle_vph, p, scheme)] for p in x]
        ax.fill_between(x, [r[lo_key] for r in rows], [r[hi_key] for r in rows], color=COLOR[scheme], alpha=.13 if scheme == 'C' else .07, lw=0)
        ax.plot(x, [r[mean_key] for r in rows], color=COLOR[scheme], lw=2, ls=DASH[scheme], marker='o', ms=5.5,
                mfc=COLOR[scheme] if scheme != 'SD' else 'white', mec=COLOR[scheme], mew=1.6,
                label=NAME[scheme], zorder=3 if scheme == 'C' else 2, clip_on=False)
        return [r[mean_key] for r in rows]

    for scheme in ('S', 'SD', 'C'):
        y = series(left, scheme, 'yields_per_hour', 'yields_per_hour_min', 'yields_per_hour_max', yields)
        if scheme == 'C':
            share = yields[(vehicle_vph, x[-1], 'C')]['share_of_turning_vehicles']
            left.annotate(f'{y[0]:.0f}', (x[0], y[0]), xytext=(0, 9), textcoords='offset points', ha='center', color=INK)
            left.annotate(f'{y[-1]:.0f} per hour\n{100 * share:.0f}% of turning vehicles', (x[-1], yields[(vehicle_vph, x[-1], 'C')]['yields_per_hour_max']), xytext=(6, 7),
                          textcoords='offset points', ha='right', va='bottom', color=INK, linespacing=1.35)
    left.annotate('S and SD: 0 at every volume', (x[2], 0), xytext=(0, 8), textcoords='offset points', ha='center', color=INK)
    left.set_ylim(-8, 158)
    left.set_yticks([0, 40, 80, 120])
    left.set_title('Vehicles stopped for a crossing pedestrian, per hour', loc='left', color=INK, fontsize=10.5, fontweight='bold', pad=10)

    for scheme in ('S', 'SD', 'C'):
        y = series(right, scheme, 'mean_vehicle_delay_s', 'vehicle_delay_min_s', 'vehicle_delay_max_s', delay)
        if scheme == 'C':
            right.annotate(f'C  {y[-1]:.0f} s', (x[-1], y[-1]), xytext=(-8, -12), textcoords='offset points', ha='right', va='top', color=INK)
        if scheme == 'S':
            right.annotate(f'S and SD  {y[-1]:.0f} s', (x[-1], y[-1]), xytext=(-8, 22), textcoords='offset points', ha='right', color=INK)
        if scheme == 'SD':
            right.annotate(f'SD  {y[0]:.0f} s', (x[0], y[0]), xytext=(11, -9), textcoords='offset points', ha='left', va='center', color=INK)
    right.set_ylim(0, 62)
    right.set_yticks([0, 20, 40, 60])
    right.set_title('Mean vehicle delay, seconds per vehicle', loc='left', color=INK, fontsize=10.5, fontweight='bold', pad=10)

    for ax in (left, right):
        ax.set_xscale('log')
        ax.set_xticks(x)
        ax.set_xticklabels([f'{p:,}' for p in x])
        ax.minorticks_off()
        ax.set_xlim(x[0] * .82, x[-1] * 1.22)
        ax.tick_params(length=0, pad=6)
        ax.set_xlabel('Pedestrians per hour')
    handles, labels = right.get_legend_handles_labels()
    order = [labels.index(NAME[k]) for k in ('C', 'S', 'SD')]
    fig.legend([handles[i] for i in order], [labels[i] for i in order], loc='lower center', ncol=3,
               bbox_to_anchor=(.5, -.005), handlelength=2.6, columnspacing=2.4, labelcolor=INK)
    fig.tight_layout(rect=(0, .085, 1, 1), w_pad=3.2)
    fig.savefig(OUT / 'rq3_yield_tradeoff.png', dpi=220, facecolor='white')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--schemes', default='C,S,SD', help='comma-separated plans to re-run (default: all three)')
    parser.add_argument('--from-records', action='store_true', help='rebuild the cells and figure from yield_events.csv')
    args = parser.parse_args()
    if args.from_records:
        rows = read_csv(OUT / 'yield_events.csv')
        for r in rows:
            for k in ('vehicle_vph', 'pedestrian_vph', 'seed', 'yielding_vehicles', 'yielding_left', 'yielding_right',
                      'yielding_through', 'turning_vehicles'):
                r[k] = int(r[k])
    else:
        wanted = set(args.schemes.split(','))
        selected = [j for j in jobs() if j['config']['study']['scheme'] in wanted]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            rows = []
            for i, row in enumerate(pool.map(execute, selected), 1):
                rows.append(row)
                if i % 25 == 0 or i == len(selected):
                    print(f'{i}/{len(selected)} runs checked against the archive', flush=True)
        write_csv(OUT / 'yield_events.csv', rows)
    table = cells(rows)
    write_csv(OUT / 'yield_cells.csv', table)
    figure(table)
    for r in table:
        print(f"{r['vehicle_vph']:5d} {r['pedestrian_vph']:5d} {r['scheme']:3s} yields/h {r['yields_per_hour']:6.1f} "
              f"({r['yields_per_hour_min']:.0f}-{r['yields_per_hour_max']:.0f})  of turning {100 * r['share_of_turning_vehicles']:5.1f}%  "
              f"L/R/T {r['yields_left_per_hour']:.0f}/{r['yields_right_per_hour']:.0f}/{r['yields_through_per_hour']:.0f}  "
              f"stop {r['mean_stop_per_yield_s']:.1f} s  delay {r['mean_vehicle_delay_s']:.1f}")


if __name__ == '__main__':
    main()
