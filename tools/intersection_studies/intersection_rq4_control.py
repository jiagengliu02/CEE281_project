"""RQ4: signal control and vehicle flow under concurrent crossings at Westwood and Le Conte.

Run from the project root:
    python3 tools/intersection_studies/intersection_rq4_control.py --workers 8

Four controllers share the concurrent (C) phase plan, its fixed fallback and the same travelers:
    fixed       tuned fixed-time plan (fixed_plans.json, independent cycle)
    responsive  queue-responsive rule on sampled slow vehicles near the stop line
    io          the same rule on an input-output inventory (upstream arrivals minus
                stop-line departures, cumulative counters), no forecast
    predictive  io plus a gap-out forecast: end the green when the inventory is
                predicted to clear within h seconds (h chosen on development seeds)

Development (seeds 101, 102; the two development loads of the fixed-plan search)
selects the forecast horizon, and a separate fixed plan for balanced demand so that
the balanced baseline is not a plan tuned for north-south-heavy demand.
Evaluation uses seeds 281, 391, 503, 617, 733 in six cases: nominal demand, a
directional shift, missing and delayed detector reports, heavy demand, and balanced
demand. Writes rq4_control_development.csv, rq4_control_design.json,
rq4_control_summary.csv, rq4_control_cells.csv, rq4_control.md and rq4_control.png
under results/intersection_study/.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from intersection_study import DEVELOPMENT_SEEDS, OUT, ROOT, SEEDS, config, run_jobs, task, write_csv  # noqa: E402

CONTROLLERS = ('fixed', 'responsive', 'io', 'predictive')
LABEL = {'fixed': 'Fixed time', 'responsive': 'Queue-responsive', 'io': 'I/O estimate',
         'predictive': 'I/O + forecast'}
COLOR = {'fixed': '#52514e', 'responsive': '#e87ba4', 'io': '#2a78d6', 'predictive': '#eb6834'}
IO = {'queue_estimate': 'inventory', 'predict_terms': ['gap']}
HORIZONS = (5., 10., 15., 20., 'lag')
DEV_LOADS = ((.75, 300), (1.25, 900))           # the loads used to select the fixed plans
BALANCED_VPH = 315.
SHIFT = {'direction_shift_s': 900., 'direction_factors': {'N': .5, 'S': .5, 'E': 820 / 440 + 1 - 410 / 440,
                                                          'W': 820 / 440 + 1 - 410 / 440}}
CASES = {
    'nominal': dict(vehicle=1., ped=600, settings={}),
    'direction_shift': dict(vehicle=1., ped=600, settings=SHIFT),
    'missing': dict(vehicle=1., ped=600, settings={'fault': {'start_s': 900., 'end_s': 1140., 'kind': 'missing'}}),
    'delayed': dict(vehicle=1., ped=600, settings={'fault': {'start_s': 900., 'end_s': 1140., 'kind': 'delay',
                                                             'delay_s': 30.}}),
    'heavy': dict(vehicle=1.8, ped=1200, settings={}),
    'balanced': dict(vehicle=1., ped=600, settings={}, balanced=True),
}
CASE_LABEL = {'nominal': 'Nominal', 'direction_shift': 'Directional shift', 'missing': 'Missing reports',
              'delayed': 'Delayed reports', 'heavy': 'Heavy demand', 'balanced': 'Balanced demand'}
TICK_LABEL = {k: v.replace(' ', '\n') for k, v in CASE_LABEL.items()}
METRICS = ('mean_vehicle_delay_s', 'throughput_during_evaluation', 'unfinished_vehicles',
           'maximum_boundary_queue', 'p95_pedestrian_wait_s', 'mean_pedestrian_delay_s', 'fallback_s',
           'red_light_violations')


def controller_settings(controller, horizon):
    if controller == 'fixed':
        return 'fixed', {}
    if controller == 'responsive':
        return 'responsive', {}
    if controller == 'io':
        return 'predictive', {**IO, 'prediction_horizon_s': 0.}
    return 'predictive', {**IO, 'prediction_horizon_s': horizon}


def make(name, block, controller, horizon, seed, vehicle, ped, plan, balanced=False, **settings):
    policy, extra = controller_settings(controller, horizon)
    c = config('C', policy, seed, vehicle, ped, cycle_s=plan['cycle_s'], ns_split=plan['ns_split'],
               **settings, **extra)
    if balanced:
        c['demand']['vehicle_vph'] = dict.fromkeys('NSEW', BALANCED_VPH * vehicle)
    return task(name, block, c, controller=controller, case=settings.get('case', block), vehicle_multiplier=vehicle,
                pedestrian_vph=ped, cycle_s=plan['cycle_s'], ns_split=plan['ns_split'],
                horizon=str(horizon) if controller == 'predictive' else '', balanced=balanced)


def per_person(r):
    return float(r['person_delay_s']) / (float(r['evaluation_vehicles']) + float(r['evaluation_pedestrians']))


def development(workers):
    """Select the forecast horizon and a balanced-demand fixed plan on development seeds only."""
    plan = json.loads((OUT / 'fixed_plans.json').read_text())['plans']['C']['independent_cycle']
    jobs = []
    for h in HORIZONS:
        for d, (vehicle, ped) in enumerate(DEV_LOADS):
            for seed in DEVELOPMENT_SEEDS:
                jobs.append(make(f'rq4dev_h{h}_{d}_{seed}', 'rq4_dev_horizon', 'predictive', h, seed, vehicle, ped, plan))
    for cycle in (100, 120, 140):
        for split in (.45, .5, .55):
            for d, (vehicle, ped) in enumerate(DEV_LOADS):
                for seed in DEVELOPMENT_SEEDS:
                    try:
                        jobs.append(make(f'rq4dev_bal_{cycle}_{split}_{d}_{seed}', 'rq4_dev_balanced', 'fixed', None,
                                         seed, vehicle, ped, {'cycle_s': cycle, 'ns_split': split}, balanced=True))
                    except ValueError:
                        continue
    rows = run_jobs(jobs, workers)
    write_csv(OUT / 'rq4_control_development.csv', rows)
    horizon_scores = {str(h): mean(per_person(r) for r in rows if r['block'] == 'rq4_dev_horizon' and r['horizon'] == str(h))
                      for h in HORIZONS}
    best_h = min(HORIZONS, key=lambda h: horizon_scores[str(h)])
    plans = defaultdict(list)
    for r in rows:
        if r['block'] == 'rq4_dev_balanced':
            plans[(r['cycle_s'], r['ns_split'])].append(r)
    plan_scores = {f'{c}_{s}': mean(per_person(r) for r in v) for (c, s), v in plans.items() if len(v) == 4}
    best_plan = min(plan_scores, key=plan_scores.get)
    design = {'development_seeds': DEVELOPMENT_SEEDS, 'development_loads': DEV_LOADS,
              'criterion': 'mean accrued excess time per person (same as the fixed-plan selection)',
              'horizon_scores_s_per_person': horizon_scores, 'selected_horizon_s': best_h,
              'balanced_plan_scores_s_per_person': plan_scores,
              'balanced_plan': {'cycle_s': float(best_plan.split('_')[0]), 'ns_split': float(best_plan.split('_')[1])},
              'nominal_plan': plan}
    (OUT / 'rq4_control_design.json').write_text(json.dumps(design, indent=2))
    print(json.dumps({k: design[k] for k in ('horizon_scores_s_per_person', 'selected_horizon_s', 'balanced_plan')},
                     indent=2), flush=True)
    return design


def evaluation_jobs(design):
    jobs = []
    for case, spec in CASES.items():
        plan = design['balanced_plan'] if spec.get('balanced') else design['nominal_plan']
        for controller in CONTROLLERS:
            for seed in SEEDS:
                jobs.append(make(f'rq4ctl_{case}_{controller}_{seed}', 'rq4_control', controller,
                                 design['selected_horizon_s'], seed, spec['vehicle'], spec['ped'], plan,
                                 balanced=spec.get('balanced', False), case=case, **spec['settings']))
    return jobs


def cells(rows):
    """Mean and seed range per case and controller, plus paired differences against fixed and responsive."""
    by = defaultdict(dict)
    for r in rows:
        by[(r['case'], r['controller'])][int(r['seed'])] = r
    out = []
    for case in CASES:
        for controller in CONTROLLERS:
            runs = by[(case, controller)]
            cell = {'case': case, 'controller': controller, 'runs': len(runs)}
            for k in METRICS:
                values = [float(r[k]) for r in runs.values()]
                cell[k] = mean(values)
                cell[k + '_min'], cell[k + '_max'] = min(values), max(values)
            approach = defaultdict(float)
            for r in runs.values():
                delay, count = json.loads(r['approach_delay_s']), json.loads(r['approach_vehicles'])
                for a in 'NSEW':
                    approach[a] += delay[a] / max(1, count[a]) / len(runs)
            cell.update({f'{a}_vehicle_delay_s': approach[a] for a in 'NSEW'})
            for ref in ('fixed', 'responsive'):
                diffs = [float(runs[s]['mean_vehicle_delay_s']) - float(by[(case, ref)][s]['mean_vehicle_delay_s'])
                         for s in runs if s in by[(case, ref)]]
                cell[f'vehicle_delay_minus_{ref}_s'] = mean(diffs)
                cell[f'seeds_better_than_{ref}'] = sum(d < 0 for d in diffs)
            out.append(cell)
    return out


def markdown(table, design):
    lines = ['# RQ4: signal control under concurrent crossings', '',
             f"Forecast horizon {design['selected_horizon_s']} s and balanced fixed plan "
             f"{design['balanced_plan']['cycle_s']:.0f} s / {design['balanced_plan']['ns_split']:.0%} north-south, "
             'both selected on development seeds. Five evaluation seeds per cell; ranges are across seeds.', '',
             '| Case | Controller | Vehicle delay (s/veh) | Range | vs fixed | Seeds better than fixed | '
             'vs queue-responsive | Exits | Vehicles left | Max outside queue | p95 ped wait (s) | Fallback (s) |',
             '|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for c in table:
        lines.append(f"| {CASE_LABEL[c['case']]} | {LABEL[c['controller']]} | {c['mean_vehicle_delay_s']:.1f} | "
                     f"{c['mean_vehicle_delay_s_min']:.0f}–{c['mean_vehicle_delay_s_max']:.0f} | "
                     f"{c['vehicle_delay_minus_fixed_s']:+.1f} | {c['seeds_better_than_fixed']}/5 | "
                     f"{c['vehicle_delay_minus_responsive_s']:+.1f} | {c['throughput_during_evaluation']:.0f} | "
                     f"{c['unfinished_vehicles']:.1f} | {c['maximum_boundary_queue']:.0f} | "
                     f"{c['p95_pedestrian_wait_s']:.0f} | {c['fallback_s']:.0f} |")
    lines += ['', 'Approach-level mean vehicle delay (s/veh, N/S/E/W):', '']
    for c in table:
        lines.append(f"- {CASE_LABEL[c['case']]}, {LABEL[c['controller']]}: "
                     + ' / '.join(f"{c[a + '_vehicle_delay_s']:.0f}" for a in 'NSEW'))
    lines += ['', f"Red-light violations across all runs: {sum(c['red_light_violations'] * c['runs'] for c in table):.0f}.", '']
    (OUT / 'rq4_control.md').write_text('\n'.join(lines))


def latex_table(table):
    """Vehicle delay and vehicles left by case and controller. Missing and late reports share a row when identical."""
    pick = {(c['case'], c['controller']): c for c in table}
    same = all(abs(pick[('missing', k)]['mean_vehicle_delay_s'] - pick[('delayed', k)]['mean_vehicle_delay_s']) < 1e-9
               for k in CONTROLLERS)
    rows = [('nominal', 'Nominal'), ('balanced', 'Balanced'), ('direction_shift', 'Directional shift'),
            ('missing', 'Missing or late reports' if same else 'Missing reports')]
    rows += [] if same else [('delayed', 'Late reports')]
    rows += [('heavy', 'Heavy demand')]
    lines = [r'\begin{tabular}{@{}lrrrrrrrr@{}}', r'\toprule',
             r'& \multicolumn{4}{c}{Vehicle delay (s/veh)} & \multicolumn{4}{c}{Vehicles left} \\',
             r'\cmidrule(lr){2-5}\cmidrule(lr){6-9}',
             r'Case & Fixed & Queue & I/O & I/O+F & Fixed & Queue & I/O & I/O+F \\', r'\midrule']
    for case, label in rows:
        cells = [pick[(case, k)] for k in CONTROLLERS]
        lines.append(f"{label} & " + ' & '.join(f"{c['mean_vehicle_delay_s']:.1f}" for c in cells) + ' & '
                     + ' & '.join(f"{c['unfinished_vehicles']:.0f}" for c in cells) + r' \\')
    lines += [r'\bottomrule', r'\end{tabular}']
    folder = ROOT / 'results/final_report_tables'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'rq4_control.tex').write_text('\n'.join(lines) + '\n')


def figure(table):
    from plot_style import TEXT, pyplot
    plt = pyplot()
    if plt is None:
        return
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    width = .2
    for i, controller in enumerate(CONTROLLERS):
        xs, ys, lo, hi = [], [], [], []
        for j, case in enumerate(CASES):
            c = next(c for c in table if c['case'] == case and c['controller'] == controller)
            xs.append(j + (i - 1.5) * width)
            ys.append(c['mean_vehicle_delay_s'])
            lo.append(c['mean_vehicle_delay_s'] - c['mean_vehicle_delay_s_min'])
            hi.append(c['mean_vehicle_delay_s_max'] - c['mean_vehicle_delay_s'])
        ax.bar(xs, ys, width=width * .92, color=COLOR[controller], label=LABEL[controller])
        ax.errorbar(xs, ys, yerr=[lo, hi], fmt='none', ecolor=TEXT, elinewidth=.6, capsize=1.5)
    ax.set_xticks(range(len(CASES)), [TICK_LABEL[c] for c in CASES])
    ax.set_ylabel('Mean vehicle delay (s/veh)')
    ax.grid(axis='x', visible=False)
    ax.legend(ncol=4, loc='lower left', bbox_to_anchor=(0, 1.0), borderaxespad=.2)
    fig.tight_layout()
    fig.savefig(OUT / 'rq4_control.png')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--from-records', action='store_true', help='rebuild outputs from rq4_control_summary.csv')
    args = parser.parse_args()
    if args.from_records:
        design = json.loads((OUT / 'rq4_control_design.json').read_text())
        with (OUT / 'rq4_control_summary.csv').open() as f:
            rows = list(csv.DictReader(f))
    else:
        design = development(args.workers)
        rows = run_jobs(evaluation_jobs(design), args.workers)
        write_csv(OUT / 'rq4_control_summary.csv', rows)
        with (OUT / 'rq4_control_summary.csv').open() as f:
            rows = list(csv.DictReader(f))
    table = cells(rows)
    write_csv(OUT / 'rq4_control_cells.csv', table)
    markdown(table, design)
    latex_table(table)
    figure(table)
    print((OUT / 'rq4_control.md').read_text())


if __name__ == '__main__':
    main()
