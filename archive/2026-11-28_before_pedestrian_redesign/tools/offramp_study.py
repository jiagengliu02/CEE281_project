"""RQ5: an off-ramp terminal signal under a work-zone diversion surge.

Run from the project root:
    python3 tools/offramp_study.py

The east approach (E) is a freeway off-ramp with 300 m of storage. Vehicles that
cannot enter it wait outside, i.e. on the freeway: that is spillback. The surge
is the excess demand of the freeway work zone (about 800 veh/h) diverting by
the ramp. Writes results/offramp_study/*.csv, report.md and verification.json
(about eight minutes), and Figures 12-14 when matplotlib is installed.
"""
import copy
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from intersection.model import make_arrivals, simulate  # noqa: E402
from intersection.verify import audit_run  # noqa: E402
from plot_style import (CONTROLLER_COLOR, CONTROLLER_LABEL, CONTROLLER_STYLE, GRID, MUTED, TEXT,  # noqa: E402
                        pyplot)

OUT = ROOT / 'results' / 'offramp_study'
FIGURES = ROOT / 'results' / 'figures'
CONFIG = json.loads((ROOT / 'intersection/configs/offramp.json').read_text(encoding='utf-8'))
CONTROLLERS = tuple(CONFIG['controllers'])
RAMP = CONFIG['control']['guard']['approach']
BASE = CONFIG['scenarios']['nominal']['demand'][0]['rates_vph']
SURGES_VPH = (600, 700, 800, 900, 1000, 1100, 1200)
ON_FRACTIONS = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
CROSS_GREENS_S = (10, 15, 20, 30)
SEEDS = (281, 1, 2, 3, 4)
SCENARIO_LABEL = {'nominal': 'Nominal (ramp 300)', 'surge': 'Surge (ramp 900)',
                  'large_surge': 'Large surge (ramp 1,100)',
                  'large_surge_fault': 'Large surge, entrance loop missing'}


def surge_config(ramp_vph, seed=None, guard=None):
    """The off-ramp configuration with one scenario 'x': a 300 s surge on the ramp."""
    config = copy.deepcopy(CONFIG)
    config['scenarios'] = {'x': {'label': f'ramp surge {ramp_vph}', 'demand': [
        {'start_s': 0, 'rates_vph': BASE},
        {'start_s': 300, 'rates_vph': {**BASE, RAMP: ramp_vph}},
        {'start_s': 600, 'rates_vph': BASE}]}}
    if seed is not None:
        config['arrival_seed'] = seed
    if guard:
        config['control']['guard'].update(guard)
    return config


def row_from(m, **labels):
    d = m['delay_by_approach_vehicle_s']
    return {**labels,
            'total_delay_veh_min': round(m['total_delay_vehicle_s'] / 60, 1),
            'ramp_delay_veh_min': round(d[RAMP] / 60, 1),
            'cross_street_delay_veh_min': round((d['N'] + d['S']) / 60, 1),
            'spillback_time_s': m['spillback_time_by_approach_s'][RAMP],
            'spillback_veh_min': round(m['boundary_wait_by_approach_vehicle_s'][RAMP] / 60, 1),
            'max_spillback_queue_veh': m['max_boundary_queue_by_approach'][RAMP],
            'max_cross_street_boundary_queue_veh': max(m['max_boundary_queue_by_approach'][a] for a in 'NS'),
            'exited_vehicles': m['exited_vehicles'],
            'residual_vehicles': m['remaining_on_road'] + m['remaining_boundary_queue'],
            'service_imbalance_ratio': m['service_imbalance_ratio'],
            'green_phases': m['green_phases'], 'fallback_time_s': m['fallback_time_s'],
            'red_light_runs': m['red_light_runs'],
            'conflict_box_steps': m['conflict_box_steps_with_both_groups'],
            'guard_interventions': m['safety_interventions']}


def run_scenarios():
    """The four declared scenarios with every controller; each run is audited from its raw logs."""
    rows, audits, timelines = [], {}, {}
    for scenario in CONFIG['scenarios']:
        arrivals = make_arrivals(CONFIG, CONFIG['scenarios'][scenario])
        for mode in CONTROLLERS:
            run = simulate(CONFIG, scenario, mode, arrivals)
            audit = audit_run(CONFIG, run)
            audits[f'{scenario}/{mode}'] = {k: v for k, v in audit.items() if k != 'loop_counts_recomputed_from_traces'}
            rows.append(row_from(run['metrics'], scenario=scenario, controller=mode))
            print(scenario, mode, rows[-1]['spillback_time_s'], 's spillback', flush=True)
            if scenario in ('large_surge', 'large_surge_fault') and mode in ('fixed', 'exhaustive', 'spillback_guard'):
                timelines[scenario, mode] = (run['frames'], run['phases'], run['control_log'])
    return rows, audits, timelines


def run_surge_sweep():
    rows = []
    for ramp_vph in SURGES_VPH:
        config = surge_config(ramp_vph)
        arrivals = make_arrivals(config, config['scenarios']['x'])
        for mode in CONTROLLERS:
            m = simulate(config, 'x', mode, arrivals)['metrics']
            rows.append(row_from(m, ramp_surge_vph=ramp_vph, controller=mode))
        print('surge sweep', ramp_vph, flush=True)
    return rows


def run_guard_sweep(ramp_vph=1100):
    """Guard thresholds and cross-street service green at the large surge, with and without the entrance loop."""
    rows = []
    for mode, cross_greens in (('spillback_guard', CROSS_GREENS_S), ('spillback_guard_zone', (15,))):
        for cross in cross_greens:
            for on in ON_FRACTIONS:
                guard = {'on_fraction': on, 'off_fraction': round(on / 2, 3), 'cross_green_s': cross}
                m = simulate(surge_config(ramp_vph, guard=guard), 'x', mode)['metrics']
                rows.append(row_from(m, controller=mode, on_fraction=on, off_fraction=guard['off_fraction'],
                                     cross_green_s=cross))
        print('guard sweep', mode, flush=True)
    return rows


def run_seeds():
    rows = []
    for ramp_vph in (900, 1100):
        for seed in SEEDS:
            config = surge_config(ramp_vph, seed=seed)
            arrivals = make_arrivals(config, config['scenarios']['x'])
            for mode in ('fixed', 'adaptive', 'exhaustive', 'spillback_guard'):
                m = simulate(config, 'x', mode, arrivals)['metrics']
                rows.append(row_from(m, ramp_surge_vph=ramp_vph, seed=seed, controller=mode))
        print('seeds', ramp_vph, flush=True)
    return rows


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def table(lines, header, rows):
    lines += ['| ' + ' | '.join(header) + ' |', '|---|' + '---:|' * (len(header) - 1)]
    lines += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    lines.append('')


def write_report(scenarios, sweep, guard, seeds):
    plan = simulate(CONFIG, 'nominal', 'fixed')['metrics']['fixed_plan']
    lines = ['# Off-ramp terminal under a diversion surge (RQ5)', '',
             f"East approach = off-ramp, 300 m storage. Nominal demand N/S {BASE['N']}, W {BASE['W']}, ramp {BASE[RAMP]} veh/h; "
             'the surge lasts from 300 to 600 s; runs last 1,200 s.',
             f"Fixed baseline: Webster plan for the nominal demand, greens NS {plan['green_s']['NS']} s / "
             f"EW {plan['green_s']['EW']} s, cycle {plan['cycle_s']} s. Surge-timed fixed plan: greens "
             f"NS {CONFIG['fixed_plan']['hindsight_green_s']['NS']} s / EW {CONFIG['fixed_plan']['hindsight_green_s']['EW']} s.",
             f"Spillback = at least {CONFIG['spillback_min_queue_veh']} vehicles held outside the ramp entry (on the freeway).", '']
    for scenario in CONFIG['scenarios']:
        lines += [f'## {SCENARIO_LABEL[scenario]}', '']
        table(lines, ['Controller', 'Total delay (veh.min)', 'Ramp delay', 'Cross-street delay', 'Spillback time (s)',
                      'Spillback (veh.min)', 'Max spillback queue', 'Service imbalance', 'Fallback (s)'],
              [[CONTROLLER_LABEL[r['controller']], r['total_delay_veh_min'], r['ramp_delay_veh_min'],
                r['cross_street_delay_veh_min'], r['spillback_time_s'], r['spillback_veh_min'],
                r['max_spillback_queue_veh'], r['service_imbalance_ratio'], r['fallback_time_s']]
               for r in scenarios if r['scenario'] == scenario])
    lines += ['## Spillback time (s) against the size of the surge', '']
    table(lines, ['Ramp surge (veh/h)'] + [CONTROLLER_LABEL[m] for m in CONTROLLERS],
          [[v] + [next(r['spillback_time_s'] for r in sweep if r['ramp_surge_vph'] == v and r['controller'] == m)
                  for m in CONTROLLERS] for v in SURGES_VPH])
    lines += ['## Total delay (veh.min) against the size of the surge', '']
    table(lines, ['Ramp surge (veh/h)'] + [CONTROLLER_LABEL[m] for m in CONTROLLERS],
          [[v] + [next(r['total_delay_veh_min'] for r in sweep if r['ramp_surge_vph'] == v and r['controller'] == m)
                  for m in CONTROLLERS] for v in SURGES_VPH])
    lines += ['## Guard settings at the large surge (ramp 1,100 veh/h)', '',
              'off threshold = half the on threshold. Cells: spillback veh.min / cross-street delay veh.min.', '']
    header = ['Guard on at (share of storage)'] + [f'entrance loop, cross green {c} s' for c in CROSS_GREENS_S] + ['zone only, 15 s']
    body = []
    for on in ON_FRACTIONS:
        cells = [on]
        for mode, cross in [('spillback_guard', c) for c in CROSS_GREENS_S] + [('spillback_guard_zone', 15)]:
            r = next(r for r in guard if r['controller'] == mode and r['on_fraction'] == on and r['cross_green_s'] == cross)
            cells.append(f"{r['spillback_veh_min']} / {r['cross_street_delay_veh_min']}")
        body.append(cells)
    table(lines, header, body)
    lines += ['## Arrival seeds', '', 'Mean [min, max] over seeds ' + str(SEEDS) + '.', '']
    body = []
    for v in (900, 1100):
        for mode in ('fixed', 'adaptive', 'exhaustive', 'spillback_guard'):
            pick = [r for r in seeds if r['ramp_surge_vph'] == v and r['controller'] == mode]
            def cell(key):
                values = [r[key] for r in pick]
                return f'{sum(values) / len(values):.0f} [{min(values):.0f}, {max(values):.0f}]'
            body.append([f'{v} / {CONTROLLER_LABEL[mode]}', cell('spillback_time_s'), cell('spillback_veh_min'),
                         cell('cross_street_delay_veh_min'), cell('total_delay_veh_min')])
    table(lines, ['Ramp surge / controller', 'Spillback time (s)', 'Spillback (veh.min)', 'Cross-street delay (veh.min)',
                  'Total delay (veh.min)'], body)
    everything = scenarios + sweep + guard + seeds
    lines += [f"Across all {len(everything)} runs: {sum(r['red_light_runs'] for r in everything)} red-light runs, "
              f"{sum(r['conflict_box_steps'] for r in everything)} steps with both groups in the conflict box, "
              f"{sum(r['guard_interventions'] for r in everything)} numerical guard interventions.", '']
    (OUT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')


def draw(sweep, guard, timelines):
    plt = pyplot()
    if plt is None:
        return
    FIGURES.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.9))
    for ax, key, label in ((axes[0], 'spillback_time_s', 'Spillback time (s)'),
                           (axes[1], 'cross_street_delay_veh_min', 'Cross-street delay, N + S (veh·min)')):
        for mode in CONTROLLERS:
            rows = [r for r in sweep if r['controller'] == mode]
            ax.plot([r['ramp_surge_vph'] for r in rows], [r[key] for r in rows], color=CONTROLLER_COLOR[mode],
                    ls=CONTROLLER_STYLE.get(mode, '-'), lw=1.8, marker='o', ms=4, label=CONTROLLER_LABEL[mode])
        ax.set_xlabel('Ramp flow during the 300 s surge (veh/h)')
        ax.set_ylabel(label)
    axes[0].legend(loc='upper left', fontsize=7.5)
    axes[0].set_title('Time with a queue held on the freeway', loc='left', color=TEXT)
    axes[1].set_title('What the protection costs the cross street', loc='left', color=TEXT)
    fig.suptitle('Off-ramp terminal: spillback and cross-street delay against the size of the diversion surge',
                 x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig12_spillback_vs_surge.png')
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    for mode, cross, marker in (('spillback_guard', 15, 'o'), ('spillback_guard', 30, 's'), ('spillback_guard_zone', 15, '^')):
        rows = [r for r in guard if r['controller'] == mode and r['cross_green_s'] == cross]
        name = CONTROLLER_LABEL[mode] + (f', cross green {cross} s' if mode == 'spillback_guard' else '')
        ax.plot([r['cross_street_delay_veh_min'] for r in rows], [r['spillback_veh_min'] for r in rows],
                color=CONTROLLER_COLOR[mode], marker=marker, ms=6, lw=1, ls='-' if cross == 15 else '--', label=name,
                alpha=1 if cross == 15 else 0.65)
        if cross == 15:
            for r in rows:
                if mode == 'spillback_guard' and r['on_fraction'] > 0.65:
                    continue          # these never switch on and coincide with exhaustive service
                ax.annotate(f"{r['on_fraction']:.1f}", (r['cross_street_delay_veh_min'], r['spillback_veh_min']),
                            textcoords='offset points', xytext=(5, 4), fontsize=7, color=TEXT)
    reference = [r for r in sweep if r['ramp_surge_vph'] == 1100 and r['controller'] in ('fixed', 'exhaustive', 'fixed_hindsight')]
    for r in reference:
        ax.scatter(r['cross_street_delay_veh_min'], r['spillback_veh_min'], color=CONTROLLER_COLOR[r['controller']],
                   marker='D', s=42, zorder=3)
        ax.annotate(CONTROLLER_LABEL[r['controller']], (r['cross_street_delay_veh_min'], r['spillback_veh_min']),
                    textcoords='offset points', xytext=(7, -3), fontsize=7.5, color=TEXT)
    ax.set_xlabel('Cross-street delay, N + S (veh·min)')
    ax.set_ylabel('Vehicles held on the freeway (veh·min)')
    ax.set_yscale('symlog', linthresh=10)
    ax.legend(loc='upper right', fontsize=7.5)
    ax.set_title('Guard trade-off at the large surge (labels: guard-on share of storage)',
                 loc='left', color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig13_guard_tradeoff.png')
    plt.close(fig)

    index = list('NSEW').index(RAMP)
    panels = [('large_surge', 'fixed'), ('large_surge', 'exhaustive'), ('large_surge', 'spillback_guard'),
              ('large_surge_fault', 'spillback_guard')]
    fig, axes = plt.subplots(len(panels), 1, figsize=(10, 7.4), sharex=True, sharey=True)
    for ax, (scenario, mode) in zip(axes, panels):
        frames, phases, log = timelines[scenario, mode]
        t = [f['time'] for f in frames]
        ax.fill_between(t, [f['approach_truth'][index] for f in frames], color=CONTROLLER_COLOR[mode], alpha=0.35, lw=0,
                        label='vehicles on the ramp')
        on_ramp = [f['approach_truth'][index] for f in frames]
        ax.fill_between(t, on_ramp, [a + f['boundary'][index] for a, f in zip(on_ramp, frames)], color='#c8372d', lw=0,
                        label='held on the freeway (spillback)')
        for p in phases:
            if p['stage'] == 'green' and p['group'] == 'EW':
                ax.axvspan(p['start_s'], p.get('end_s', t[-1]), ymin=0.93, ymax=1.0, color=CONTROLLER_COLOR[mode], lw=0)
        active = [r['issue_time_s'] for r in log if r.get('guard_active')]
        extra = f'; guard active {len(set(round(a) for a in active))} s' if mode == 'spillback_guard' else ''
        fault = ' (entrance loop missing 420–540 s)' if scenario.endswith('fault') else ''
        ax.set_title(f'{CONTROLLER_LABEL[mode]}{fault}{extra}', loc='left', color=TEXT)
        ax.axvspan(300, 600, color=GRID, alpha=0.45, lw=0, zorder=0)
        if scenario.endswith('fault'):
            ax.axvspan(420, 540, ymin=0, ymax=0.05, color=TEXT, lw=0)
        ax.set_ylabel('Vehicles')
    axes[0].legend(loc='upper left', fontsize=7.5, bbox_to_anchor=(0, 0.9))
    axes[-1].set_xlabel('Time (s); grey band: surge; strip at the top: ramp group (E + W) green')
    fig.suptitle('Large surge (ramp 1,100 veh/h): vehicles on the 300 m ramp and vehicles held outside it',
                 x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig14_ramp_timeline.png')
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    scenarios, audits, timelines = run_scenarios()
    sweep = run_surge_sweep()
    guard = run_guard_sweep()
    seeds = run_seeds()
    write_csv(OUT / 'scenarios.csv', scenarios)
    write_csv(OUT / 'surge_sweep.csv', sweep)
    write_csv(OUT / 'guard_sweep.csv', guard)
    write_csv(OUT / 'seeds.csv', seeds)
    (OUT / 'verification.json').write_text(json.dumps(audits, indent=2), encoding='utf-8')
    write_report(scenarios, sweep, guard, seeds)
    draw(sweep, guard, timelines)
    print('Wrote', OUT)


if __name__ == '__main__':
    main()
