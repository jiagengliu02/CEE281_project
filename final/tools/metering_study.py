"""RQ2: when does ramp metering reduce total delay at the work zone?

Run from the project root:
    python3 tools/metering_study.py

Four metering policies (unmetered, fixed, forecast rule, ALINEA) under four
driver-behaviour models, three demand scenarios and three driver seeds, plus
the forecast ablation and the detector-fault case. Writes
results/metering_study/*.csv, report.md and the full logs of one ALINEA run in
results/metering_study/alinea_default/ (about eight minutes), and
results/figures/fig16-fig18 when matplotlib is installed.
"""
import copy
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from freeway.model import simulate  # noqa: E402
from plot_style import MUTED, TEXT, pyplot  # noqa: E402

OUT = ROOT / 'results' / 'metering_study'
FIGURES = ROOT / 'results' / 'figures'
LATE = json.loads((ROOT / 'freeway/configs/lmrs_late_merge.json').read_text(encoding='utf-8'))['lmrs']
BEHAVIOUR = {'idm_mobil': {}, 'idm_lmrs': {'lane_change_model': 'lmrs'},
             'idm_lmrs_late': {'lane_change_model': 'lmrs', 'lmrs': LATE},
             'newell_mobil': {'car_following_model': 'newell'}}
BEHAVIOUR_LABEL = {'idm_mobil': 'IDM + MOBIL-style', 'idm_lmrs': 'IDM + LMRS',
                   'idm_lmrs_late': 'IDM + LMRS late merge', 'newell_mobil': 'Newell + MOBIL-style'}
SCENARIOS = {'default': 'default.json', 'heavy': 'heavy_demand.json', 'two_lane': 'two_lane.json'}
SCENARIO_LABEL = {'default': 'Default demand, 3 lanes', 'heavy': 'Heavy demand, 3 lanes', 'two_lane': 'Two lanes'}
POLICIES = ('closure', 'fixed', 'adaptive', 'alinea')
POLICY_LABEL = {'closure': 'Unmetered', 'fixed': 'Fixed interval', 'adaptive': 'Forecast rule', 'alinea': 'ALINEA'}
POLICY_COLOR = {'closure': '#52514e', 'fixed': '#e87ba4', 'adaptive': '#eb6834', 'alinea': '#2a78d6'}
SEEDS = (281, 1, 2)


def load(scenario, behaviour, seed=None, tmc=None):
    config = json.loads((ROOT / 'freeway/configs' / SCENARIOS[scenario]).read_text(encoding='utf-8'))
    config.pop('extra_scenarios', None)
    config.pop('modes', None)
    config.update(copy.deepcopy(BEHAVIOUR[behaviour]))
    if seed is not None:
        config['driver_distribution'] = {**config['driver_distribution'], 'seed': seed}
    if tmc:
        config['tmc'] = {**config['tmc'], **tmc}
    return config


def measure(run, **labels):
    """Total delay and the part of it spent waiting on the ramp side (queue plus ramp road)."""
    m = run['metrics']
    ramp_speed = 12.0
    ramp_time = sum(f['ramp_queue'] for f in run['frames'][1:])          # one frame per second
    ramp_delay = max(0.0, ramp_time - m['ramp_distance_m'] / ramp_speed)
    total = m['total_delay_vehicle_s']
    return {**labels, 'total_delay_veh_min': round(total / 60, 1),
            'ramp_side_delay_veh_min': round(ramp_delay / 60, 1),
            'mainline_delay_veh_min': round((total - ramp_delay) / 60, 1),
            'exited_vehicles': m['exited_vehicles'], 'max_ramp_queue_veh': m['max_ramp_queue'],
            'residual_on_road_veh': m['remaining_on_road'],
            'residual_boundary_veh': m['remaining_main_queue'] + m['remaining_ramp_queue'],
            'fallback_time_s': m['fallback_time_s'], 'guard_interventions': m['safety_interventions']}


def run_grid():
    rows, departures = [], {}
    for scenario in SCENARIOS:
        for behaviour in BEHAVIOUR:
            for seed in SEEDS:
                if seed != SEEDS[0] and scenario == 'heavy':
                    continue                      # heavy-demand seeds are in results/lane_change_comparison
                config = load(scenario, behaviour, seed)
                for policy in POLICIES:
                    run = simulate(config, policy)
                    rows.append(measure(run, scenario=scenario, behaviour=behaviour, seed=seed, policy=policy))
                    if (scenario, behaviour, seed) == ('default', 'idm_mobil', SEEDS[0]):
                        departures[policy] = [(f['time'], f['exits']) for f in run['frames']]
                print(scenario, behaviour, seed, [r['total_delay_veh_min'] for r in rows[-4:]], flush=True)
    return rows, departures


def run_information_tests():
    """Default demand, baseline behaviour: forecast ablation and detector faults."""
    rows = []
    cases = (('forecast rule', 'adaptive', None), ('forecast rule, forecasts set to zero', 'adaptive', {'use_forecast': False}),
             ('forecast rule, detector faults', 'adaptive_fault', None), ('ALINEA', 'alinea', None),
             ('unmetered', 'closure', None), ('fixed interval', 'fixed', None))
    for label, mode, tmc in cases:
        run = simulate(load('default', 'idm_mobil', tmc=tmc), mode)
        row = measure(run, case=label)
        row['road_estimate_mae_veh'] = round(run['metrics']['road_estimate_mae_veh'], 2)
        rows.append(row)
        print('information', label, row['total_delay_veh_min'], flush=True)
    return rows


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def pick(rows, scenario, behaviour, policy, seed=SEEDS[0]):
    return next(r for r in rows if (r['scenario'], r['behaviour'], r['policy'], r['seed']) ==
                (scenario, behaviour, policy, seed))


def write_report(rows, information):
    lines = ['# Ramp metering at the work zone (RQ2)', '',
             'Total delay in veh.min, including ramp and boundary waiting and unfinished trips. In brackets: change',
             f'against the unmetered run with the same demand, behaviour and seed. Driver seed {SEEDS[0]} unless stated.', '']
    for scenario in SCENARIOS:
        lines += [f'## {SCENARIO_LABEL[scenario]}', '',
                  '| Behaviour | ' + ' | '.join(POLICY_LABEL[p] for p in POLICIES) + ' |', '|---|' + '---:|' * len(POLICIES)]
        for behaviour in BEHAVIOUR:
            base = pick(rows, scenario, behaviour, 'closure')['total_delay_veh_min']
            cells = [f'{base}']
            for policy in POLICIES[1:]:
                value = pick(rows, scenario, behaviour, policy)['total_delay_veh_min']
                cells.append(f'{value} ({100 * (value / base - 1):+.0f}%)')
            lines.append(f'| {BEHAVIOUR_LABEL[behaviour]} | ' + ' | '.join(cells) + ' |')
        lines.append('')
    lines += ['## Where the delay sits (default demand, seed 281)', '',
              'Ramp side = waiting in the ramp queue and on the ramp road; mainline = everything else.', '',
              '| Behaviour | Policy | Mainline (veh.min) | Ramp side (veh.min) | Total |', '|---|---|---:|---:|---:|']
    for behaviour in BEHAVIOUR:
        for policy in POLICIES:
            r = pick(rows, 'default', behaviour, policy)
            lines.append(f"| {BEHAVIOUR_LABEL[behaviour]} | {POLICY_LABEL[policy]} | {r['mainline_delay_veh_min']} | "
                         f"{r['ramp_side_delay_veh_min']} | {r['total_delay_veh_min']} |")
    lines += ['', '## Driver seeds: change in total delay against unmetered', '',
              '| Scenario | Behaviour | Seed | Unmetered (veh.min) | ' + ' | '.join(POLICY_LABEL[p] for p in POLICIES[1:]) + ' |',
              '|---|---|---:|---:|' + '---:|' * (len(POLICIES) - 1)]
    for scenario in ('default', 'two_lane'):
        for behaviour in BEHAVIOUR:
            for seed in SEEDS:
                base = pick(rows, scenario, behaviour, 'closure', seed)['total_delay_veh_min']
                cells = [f"{100 * (pick(rows, scenario, behaviour, p, seed)['total_delay_veh_min'] / base - 1):+.0f}%"
                         for p in POLICIES[1:]]
                lines.append(f'| {SCENARIO_LABEL[scenario]} | {BEHAVIOUR_LABEL[behaviour]} | {seed} | {base} | ' + ' | '.join(cells) + ' |')
    helped = sum(pick(rows, s, b, p, seed)['total_delay_veh_min'] < 0.98 * pick(rows, s, b, 'closure', seed)['total_delay_veh_min']
                 for s in SCENARIOS for b in BEHAVIOUR for seed in SEEDS if not (s == 'heavy' and seed != SEEDS[0])
                 for p in POLICIES[1:])
    cases = sum(1 for s in SCENARIOS for b in BEHAVIOUR for seed in SEEDS if not (s == 'heavy' and seed != SEEDS[0])) * 3
    lines += ['', f'Metered runs with at least 2% less delay than the matching unmetered run: {helped} of {cases}.', '',
              '## Information tests (default demand, IDM + MOBIL-style rule)', '',
              '| Case | Total delay (veh.min) | Ramp-side delay | Max ramp queue | Fallback (s) | Segment-count estimate MAE (veh) |',
              '|---|---:|---:|---:|---:|---:|']
    for r in information:
        lines.append(f"| {r['case']} | {r['total_delay_veh_min']} | {r['ramp_side_delay_veh_min']} | {r['max_ramp_queue_veh']} | "
                     f"{r['fallback_time_s']} | {r['road_estimate_mae_veh']} |")
    lines.append('')
    (OUT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')


def draw(rows, departures):
    plt = pyplot()
    if plt is None:
        return
    FIGURES.mkdir(parents=True, exist_ok=True)
    behaviours = list(BEHAVIOUR)

    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.9))
    for ax, scenario in zip(axes, SCENARIOS):
        for b, behaviour in enumerate(behaviours):
            for p, policy in enumerate(POLICIES):
                r = pick(rows, scenario, behaviour, policy)
                x = b + (p - 1.5) * 0.2
                ax.bar(x, r['mainline_delay_veh_min'], width=0.18, color=POLICY_COLOR[policy], edgecolor='white', linewidth=0.5)
                ax.bar(x, r['ramp_side_delay_veh_min'], bottom=r['mainline_delay_veh_min'], width=0.18,
                       color=POLICY_COLOR[policy], alpha=0.45, hatch='////', edgecolor='white', linewidth=0.5)
        ax.set_xticks(range(len(behaviours)))
        ax.set_xticklabels([BEHAVIOUR_LABEL[b].replace(' + ', '\n+ ') for b in behaviours], fontsize=7)
        ax.set_title(SCENARIO_LABEL[scenario], loc='left', color=TEXT)
        ax.grid(axis='x', visible=False)
    axes[0].set_ylabel('Total delay (veh·min)')
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor=POLICY_COLOR[p]) for p in POLICIES]
    handles.append(plt.Rectangle((0, 0), 1, 1, facecolor=MUTED, alpha=0.45, hatch='////', edgecolor='white'))
    fig.legend(handles, [POLICY_LABEL[p] for p in POLICIES] + ['hatched: waiting on the ramp side'],
               loc='lower center', ncol=5, fontsize=8)
    fig.suptitle('Total delay by metering policy under four behaviour models (solid: mainline, hatched: ramp side)',
                 x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(FIGURES / 'fig16_metering_delay.png')
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.8))
    base = dict(departures['closure'])
    for policy in POLICIES:
        t = [p[0] for p in departures[policy]]
        axes[0].plot(t, [p[1] for p in departures[policy]], color=POLICY_COLOR[policy], lw=1.6, label=POLICY_LABEL[policy])
        axes[1].plot(t, [p[1] - base[p[0]] for p in departures[policy]], color=POLICY_COLOR[policy], lw=1.6)
    axes[0].set_title('Cumulative departures at the downstream boundary', loc='left', color=TEXT)
    axes[0].set_ylabel('Vehicles')
    axes[0].legend(loc='upper left', fontsize=8)
    axes[1].set_title('Difference from the unmetered run', loc='left', color=TEXT)
    axes[1].set_ylabel('Vehicles ahead (+) or behind (−)')
    for ax in axes:
        ax.set_xlabel('Time (s)')
        ax.axvspan(240, 480, color='#e4e3df', alpha=0.5, lw=0, zorder=0)
    fig.suptitle('Metering does not change what the work zone discharges (default demand, IDM + MOBIL-style; '
                 'shaded: peak)', x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig17_cumulative_departures.png')
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.8), sharey=True)
    for ax, scenario in zip(axes, ('default', 'two_lane')):
        for b, behaviour in enumerate(behaviours):
            for p, policy in enumerate(POLICIES[1:]):
                changes = []
                for seed in SEEDS:
                    base_delay = pick(rows, scenario, behaviour, 'closure', seed)['total_delay_veh_min']
                    changes.append(100 * (pick(rows, scenario, behaviour, policy, seed)['total_delay_veh_min'] / base_delay - 1))
                x = b + (p - 1) * 0.22
                ax.scatter([x] * len(changes), changes, color=POLICY_COLOR[policy], s=22, zorder=3,
                           label=POLICY_LABEL[policy] if b == 0 else None)
                ax.plot([x, x], [min(changes), max(changes)], color=POLICY_COLOR[policy], lw=1)
        ax.axhline(0, color=TEXT, lw=0.8)
        ax.set_xticks(range(len(behaviours)))
        ax.set_xticklabels([BEHAVIOUR_LABEL[b].replace(' + ', '\n+ ') for b in behaviours], fontsize=7)
        ax.set_title(SCENARIO_LABEL[scenario], loc='left', color=TEXT)
        ax.grid(axis='x', visible=False)
        ax.set_yscale('symlog', linthresh=100)
    axes[0].set_ylabel('Change in total delay vs unmetered (%)')
    axes[0].legend(loc='upper left', fontsize=8)
    fig.suptitle(f'Metering effect for three driver seeds {SEEDS} (below zero: metering helps)',
                 x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig18_metering_seeds.png')
    plt.close(fig)


def export_alinea_logs():
    """One ALINEA run at default demand with every interface file (traces, observations,
    estimates, forecasts, control log, metrics), so its observe-to-act loop can be audited."""
    from freeway.run import run_case
    OUT.mkdir(parents=True, exist_ok=True)
    run_case(load('default', 'idm_mobil'), 'alinea', OUT / 'alinea_default')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    export_alinea_logs()
    rows, departures = run_grid()
    information = run_information_tests()
    write_csv(OUT / 'grid.csv', rows)
    write_csv(OUT / 'information_tests.csv', information)
    write_report(rows, information)
    draw(rows, departures)
    print('Wrote', OUT)


if __name__ == '__main__':
    main()
