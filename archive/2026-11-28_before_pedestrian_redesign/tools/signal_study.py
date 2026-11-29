"""RQ4: signal controllers on the four standard scenarios, repeated over arrival seeds.

Run from the project root:
    python3 tools/signal_study.py

Every controller of a scenario and seed sees the same arrival table. Writes
results/signal_study/seeds.csv and report.md (about five minutes), and
Figures 10-11 when matplotlib is installed.
"""
import copy
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from intersection.control import DEFAULT_MODES  # noqa: E402
from intersection.model import make_arrivals, simulate  # noqa: E402
from plot_style import CONTROLLER_COLOR, CONTROLLER_LABEL, GRID, MUTED, TEXT, pyplot  # noqa: E402

OUT = ROOT / 'results' / 'signal_study'
FIGURES = ROOT / 'results' / 'figures'
CONFIG = json.loads((ROOT / 'intersection/configs/default.json').read_text(encoding='utf-8'))
SCENARIOS = ('balanced', 'directional_shift', 'detector_fault', 'heavy')
SCENARIO_LABEL = {'balanced': 'Balanced', 'directional_shift': 'Directional shift',
                  'detector_fault': 'Shift + detector faults', 'heavy': 'Heavy demand'}
MODES = DEFAULT_MODES + ('adaptive_full',)
SEEDS = (281, 1, 2, 3, 4)


def run_all():
    rows, heavy_frames = [], {}
    for seed in SEEDS:
        config = {**copy.deepcopy(CONFIG), 'arrival_seed': seed}
        for scenario in SCENARIOS:
            arrivals = make_arrivals(config, config['scenarios'][scenario])
            for mode in MODES:
                run = simulate(config, scenario, mode, arrivals)
                m = run['metrics']
                rows.append({'scenario': scenario, 'seed': seed, 'controller': mode,
                             'generated_vehicles': m['generated_vehicles'], 'exited_vehicles': m['exited_vehicles'],
                             'total_delay_veh_min': round(m['total_delay_vehicle_s'] / 60, 1),
                             'delay_per_vehicle_s': round(m['total_delay_vehicle_s'] / m['generated_vehicles'], 1),
                             'worst_approach_delay_s': max(m['delay_per_generated_vehicle_s'].values()),
                             'service_imbalance_ratio': m['service_imbalance_ratio'],
                             'max_boundary_queue_veh': max(m['max_boundary_queue_by_approach'].values()),
                             'residual_vehicles': m['remaining_on_road'] + m['remaining_boundary_queue'],
                             'green_phases': m['green_phases'], 'fallback_time_s': m['fallback_time_s'],
                             'red_light_runs': m['red_light_runs'],
                             'conflict_box_steps': m['conflict_box_steps_with_both_groups'],
                             'guard_interventions': m['safety_interventions']})
                print(seed, scenario, mode, rows[-1]['total_delay_veh_min'], flush=True)
                if seed == SEEDS[0] and scenario == 'heavy' and mode in ('adaptive', 'exhaustive'):
                    heavy_frames[mode] = (run['frames'], run['phases'])
    return rows, heavy_frames


def stats(rows, scenario, mode, key='total_delay_veh_min'):
    values = [r[key] for r in rows if r['scenario'] == scenario and r['controller'] == mode]
    return sum(values) / len(values), min(values), max(values)


def write_report(rows):
    lines = ['# Signal controllers on the standard scenarios (RQ4)', '',
             f'Total delay in veh.min: mean over {len(SEEDS)} arrival seeds {SEEDS}, with the range in brackets.',
             'Every controller of a scenario and seed sees the same arrivals. The fixed plan is the Webster plan',
             'for 450 veh/h per approach and is never retuned.', '',
             '| Scenario | ' + ' | '.join(CONTROLLER_LABEL[m] for m in MODES) + ' |', '|---|' + '---:|' * len(MODES)]
    for scenario in SCENARIOS:
        cells = []
        for mode in MODES:
            mean, low, high = stats(rows, scenario, mode)
            cells.append(f'{mean:.0f} [{low:.0f}, {high:.0f}]')
        lines.append(f'| {SCENARIO_LABEL[scenario]} | ' + ' | '.join(cells) + ' |')
    lines += ['', 'Change against the fixed plan with the same seed (mean of the per-seed changes; negative = less delay):', '',
              '| Scenario | ' + ' | '.join(CONTROLLER_LABEL[m] for m in MODES[1:]) + ' |', '|---|' + '---:|' * (len(MODES) - 1)]
    for scenario in SCENARIOS:
        cells = []
        for mode in MODES[1:]:
            changes = []
            for seed in SEEDS:
                pick = {r['controller']: r['total_delay_veh_min'] for r in rows
                        if r['scenario'] == scenario and r['seed'] == seed}
                changes.append(100 * (pick[mode] / pick['fixed'] - 1))
            wins = sum(c < 0 for c in changes)
            cells.append(f'{sum(changes) / len(changes):+.0f}% ({wins}/{len(SEEDS)} seeds better)')
        lines.append(f'| {SCENARIO_LABEL[scenario]} | ' + ' | '.join(cells) + ' |')
    lines += ['', 'Greens per run (mean) and worst-approach delay per vehicle (mean, s):', '',
              '| Scenario | ' + ' | '.join(CONTROLLER_LABEL[m] for m in MODES) + ' |', '|---|' + '---:|' * len(MODES)]
    for scenario in SCENARIOS:
        cells = [f"{stats(rows, scenario, m, 'green_phases')[0]:.0f} greens, "
                 f"{stats(rows, scenario, m, 'worst_approach_delay_s')[0]:.0f} s" for m in MODES]
        lines.append(f'| {SCENARIO_LABEL[scenario]} | ' + ' | '.join(cells) + ' |')
    safety = (sum(r['red_light_runs'] for r in rows), sum(r['conflict_box_steps'] for r in rows),
              sum(r['guard_interventions'] for r in rows))
    lines += ['', f'Across all {len(rows)} runs: {safety[0]} red-light runs, {safety[1]} steps with both groups in the '
              f'conflict box, {safety[2]} numerical guard interventions.', '']
    (OUT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')


def draw(rows, heavy_frames):
    plt = pyplot()
    if plt is None:
        return
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.4))
    for ax, scenario in zip(axes, SCENARIOS):
        for i, mode in enumerate(MODES):
            mean, low, high = stats(rows, scenario, mode)
            hatch = {'adaptive_no_forecast': '///', 'adaptive_full': '...'}.get(mode)
            ax.bar(i, mean, width=0.72, color=CONTROLLER_COLOR[mode], hatch=hatch, edgecolor='white', linewidth=0.5)
            ax.plot([i, i], [low, high], color=TEXT, lw=1)
            ax.text(i, high, f'{mean:.0f}', ha='center', va='bottom', fontsize=7, color=TEXT)
        ax.set_title(SCENARIO_LABEL[scenario], loc='left', color=TEXT)
        ax.set_xticks([])
        ax.grid(axis='x', visible=False)
        ax.margins(y=0.12)
    axes[0].set_ylabel('Total delay (veh·min)')
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor=CONTROLLER_COLOR[m], edgecolor='white',
                             hatch={'adaptive_no_forecast': '///', 'adaptive_full': '...'}.get(m)) for m in MODES]
    fig.legend(handles, [CONTROLLER_LABEL[m] for m in MODES], loc='lower center', ncol=len(MODES), fontsize=8,
               title='Bars from left to right', title_fontsize=8)
    fig.suptitle(f'Signal controllers on the four standard scenarios '
                 f'(bars: mean of {len(SEEDS)} arrival seeds; lines: range)', x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout(rect=(0, 0.13, 1, 1))
    fig.savefig(FIGURES / 'fig10_signal_controllers.png')
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(10, 5), sharex=True, sharey=True)
    for ax, mode in zip(axes, ('adaptive', 'exhaustive')):
        frames, phases = heavy_frames[mode]
        t = [f['time'] for f in frames]
        for group, idx, colour in (('N + S', (0, 1), '#2a78d6'), ('E + W', (2, 3), '#eb6834')):
            waiting = [sum(f['stopped'][i] + f['boundary'][i] for i in idx) for f in frames]
            ax.plot(t, waiting, color=colour, lw=1.4, label=f'{group} approaches')
        top = ax.get_ylim()[1]
        for p in phases:
            if p['stage'] == 'green':
                colour = '#2a78d6' if p['group'] == 'NS' else '#eb6834'
                ax.axvspan(p['start_s'], p['end_s'], ymin=0.94, ymax=1.0, color=colour, lw=0)
        greens = sum(p['stage'] == 'green' for p in phases)
        ax.set_title(f'{CONTROLLER_LABEL[mode]}: {greens} greens (strip at the top: which group is green)',
                     loc='left', color=TEXT)
        ax.set_ylabel('Vehicles waiting')
        ax.axvline(600, color=MUTED, lw=0.8, ls='--')
    axes[0].legend(loc='upper left', ncol=2, bbox_to_anchor=(0, 0.92))
    axes[1].text(604, 5, 'demand drops at 600 s', color=MUTED, fontsize=8)
    axes[1].set_xlabel('Time (s)')
    fig.suptitle('Heavy demand (800 veh/h per approach): stopped plus boundary-queue vehicles and the '
                 'phase timeline', x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig11_heavy_phase_timeline.png')
    plt.close(fig)


def figures_only():
    """Redraw from the saved table; only the two heavy runs of Figure 11 are simulated again."""
    rows = list(csv.DictReader((OUT / 'seeds.csv').open(encoding='utf-8')))
    for r in rows:
        r.update(seed=int(r['seed']), total_delay_veh_min=float(r['total_delay_veh_min']))
    config = {**copy.deepcopy(CONFIG), 'arrival_seed': SEEDS[0]}
    heavy = {}
    for mode in ('adaptive', 'exhaustive'):
        run = simulate(config, 'heavy', mode)
        heavy[mode] = (run['frames'], run['phases'])
    draw(rows, heavy)


def main():
    if '--figures-only' in sys.argv:
        return figures_only()
    OUT.mkdir(parents=True, exist_ok=True)
    rows, heavy_frames = run_all()
    with (OUT / 'seeds.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_report(rows)
    draw(rows, heavy_frames)
    print('Wrote', OUT)


if __name__ == '__main__':
    main()
