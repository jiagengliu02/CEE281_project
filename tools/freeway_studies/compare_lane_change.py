"""Lane-change model comparison: the MOBIL-style rule against LMRS (IDM car following).

Run from the project root:
    python3 tools/freeway_studies/compare_lane_change.py

Three variants on the same road, demand and drivers:
    mobil      the project's original MOBIL-style rule with courtesy yielding
    lmrs       LMRS with the paper's parameters (drivers anticipate 295 m / 43 s)
    lmrs_late  LMRS reacting to the lane end only 208 m ahead, like the MOBIL rule

Writes results/lane_change_comparison/modes.csv, capacity_sweep.csv,
merge_positions.csv, seeds.csv and report.md (about ten minutes). If matplotlib is
installed it also draws results/figures/fig8 and fig9.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_models import (PEAK_WINDOW_S, SWEEP_DEMANDS_VPH, SWEEP_WINDOW_S, discharge_vph,  # noqa: E402
                            idm_capacity_vph, load, row_from, write_csv)
from freeway.behavior import lane_end  # noqa: E402
from freeway.model import simulate  # noqa: E402

OUT = ROOT / 'results' / 'lane_change_comparison'
FIGURES = ROOT / 'results' / 'figures'
LATE = json.loads((ROOT / 'freeway/configs/lmrs_late_merge.json').read_text(encoding='utf-8'))['lmrs']
VARIANTS = {'mobil': {}, 'lmrs': {'lane_change_model': 'lmrs'},
            'lmrs_late': {'lane_change_model': 'lmrs', 'lmrs': LATE}}
LABEL = {'mobil': 'MOBIL-style rule', 'lmrs': 'LMRS (paper parameters)', 'lmrs_late': 'LMRS, late merge'}
SCENARIOS = {'default': 'default.json', 'heavy': 'heavy_demand.json', 'two_lane': 'two_lane.json'}
MODES = ('open', 'closure', 'fixed', 'adaptive')
SEEDS = (281, 1, 2)                 # driver-parameter seeds for the metering check
MODE_LABEL = {'open': 'No work zone', 'closure': 'Closure, unmetered',
              'fixed': 'Closure, fixed 12 s', 'adaptive': 'Closure, adaptive'}


def run_modes():
    rows, merges = [], []
    for scenario, name in SCENARIOS.items():
        for variant, extra in VARIANTS.items():
            config = {**load(name), **extra}
            for mode in MODES:
                run = simulate(config, mode)
                row = row_from(run, scenario=scenario, lane_change=variant, mode=mode)
                row['peak_discharge_900m_vph'] = round(discharge_vph(run, PEAK_WINDOW_S))
                rows.append(row)
                print(scenario, variant, mode, row['total_delay_veh_min'], 'veh.min', flush=True)
                if scenario == 'default' and mode == 'closure':
                    merges += [{'lane_change': variant, 'time_s': r['time_s'], 'position_m': r['position_m']}
                               for r in run['lane_changes'] if r['reason'] == 'closure_merge']
    return rows, merges


def run_sweep():
    """Constant mainline demand, no ramp traffic, left lane closed."""
    rows = []
    for variant, extra in VARIANTS.items():
        for demand in SWEEP_DEMANDS_VPH:
            config = {**load('default.json'), **extra,
                      'demand': [{'start_s': 0, 'main_vph': demand, 'ramp_vph': 0}]}
            run = simulate(config, 'closure')
            row = row_from(run, lane_change=variant, main_demand_vph=demand)
            row['discharge_900m_vph'] = round(discharge_vph(run, SWEEP_WINDOW_S))
            rows.append(row)
            print('sweep', variant, demand, row['discharge_900m_vph'], 'veh/h', flush=True)
    return rows


def run_seeds():
    """Does metering change total delay? Repeat the key cases with other driver seeds."""
    rows = []
    for scenario in ('heavy', 'two_lane'):
        for variant, extra in VARIANTS.items():
            for seed in SEEDS:
                config = {**load(SCENARIOS[scenario]), **extra}
                config['driver_distribution'] = {**config['driver_distribution'], 'seed': seed}
                delay = {mode: simulate(config, mode)['metrics']['total_delay_vehicle_s'] / 60
                         for mode in ('closure', 'fixed', 'adaptive')}
                rows.append({'scenario': scenario, 'lane_change': variant, 'seed': seed,
                             'closure_delay_veh_min': round(delay['closure'], 1),
                             'fixed_change_percent': round(100 * (delay['fixed'] / delay['closure'] - 1), 1),
                             'adaptive_change_percent': round(100 * (delay['adaptive'] / delay['closure'] - 1), 1)})
                print('seed', scenario, variant, seed, rows[-1]['fixed_change_percent'],
                      rows[-1]['adaptive_change_percent'], flush=True)
    return rows


def median(values):
    values = sorted(values)
    return values[len(values) // 2]


def write_report(modes, sweep, merges, seeds):
    pick = {(r['scenario'], r['lane_change'], r['mode']): r for r in modes}
    names = list(VARIANTS)
    lines = ['# Lane-change model comparison (IDM car following)', '',
             'Same road, demand, arrivals and drivers; only the lane-change model differs.',
             'Delay in veh.min includes residual queues and boundary waits. Discharge is the mean flow',
             f'at the 900 m detector for intervals ending in ({PEAK_WINDOW_S[0]}, {PEAK_WINDOW_S[1]}] s.', '']
    for scenario in SCENARIOS:
        lines += [f'## Scenario: {scenario}', '',
                  '| Run | ' + ' | '.join(f'Delay {LABEL[n]}' for n in names) + ' | '
                  + ' | '.join(f'Discharge {LABEL[n]}' for n in names) + ' |',
                  '|---|' + '---:|' * (2 * len(names))]
        for mode in MODES:
            cells = [pick[scenario, n, mode] for n in names]
            lines.append(f'| {MODE_LABEL[mode]} | ' + ' | '.join(str(c['total_delay_veh_min']) for c in cells)
                         + ' | ' + ' | '.join(str(c['peak_discharge_900m_vph']) for c in cells) + ' |')
        lines.append('')
    lines += ['## Where vehicles leave the closing lane (default demand, unmetered closure)', '',
              '| Lane-change model | Merges | Median position (m) | Merges in the last 100 m before the lane end |',
              '|---|---:|---:|---:|']
    end = lane_end(load('default.json'))
    for n in names:
        positions = [m['position_m'] for m in merges if m['lane_change'] == n]
        late = sum(p >= end - 100 for p in positions)
        lines.append(f'| {LABEL[n]} | {len(positions)} | {median(positions):.0f} | {late} |')
    lines += ['', f'The usable lane end is at {end:.0f} m.', '',
              '## Bottleneck discharge against mainline demand (closure, no ramp traffic)', '',
              f'Mean flow at 900 m for intervals ending in ({SWEEP_WINDOW_S[0]}, {SWEEP_WINDOW_S[1]}] s.', '',
              '| Mainline demand (veh/h) | ' + ' | '.join(LABEL[n] for n in names) + ' |',
              '|---:|' + '---:|' * len(names)]
    by = {(r['lane_change'], r['main_demand_vph']): r for r in sweep}
    for demand in SWEEP_DEMANDS_VPH:
        lines.append(f'| {demand} | ' + ' | '.join(str(by[n, demand]['discharge_900m_vph']) for n in names) + ' |')
    capacity = 2 * idm_capacity_vph(load('default.json')['driver_distribution'])
    lines += ['', f'Analytic IDM capacity of the two open lanes at the mean driver parameters: {capacity:.0f} veh/h.', '',
              '## Metering effect by driver seed', '',
              'Change in total delay against the unmetered closure with the same seed (negative = metering helps).', '',
              '| Scenario | Lane-change model | Seed | Unmetered delay (veh.min) | Fixed 12 s | Adaptive |',
              '|---|---|---:|---:|---:|---:|']
    for r in seeds:
        lines.append(f"| {r['scenario']} | {LABEL[r['lane_change']]} | {r['seed']} | {r['closure_delay_veh_min']} | "
                     f"{r['fixed_change_percent']:+.1f}% | {r['adaptive_change_percent']:+.1f}% |")
    lines.append('')
    (OUT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')


def draw_figures(merges, sweep):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not installed: figures skipped (tables are complete).')
        return
    color = {'mobil': '#2a78d6', 'lmrs': '#1baf7a', 'lmrs_late': '#eda100'}
    text, muted, grid = '#0b0b0b', '#52514e', '#e4e3df'
    plt.rcParams.update({'axes.edgecolor': muted, 'axes.labelcolor': text, 'xtick.color': muted,
                         'ytick.color': muted, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.grid': True, 'grid.color': grid, 'grid.linewidth': 0.6,
                         'axes.axisbelow': True, 'figure.dpi': 150, 'legend.frameon': False,
                         'font.size': 9})
    FIGURES.mkdir(parents=True, exist_ok=True)
    config = load('default.json')
    end = lane_end(config)

    fig, axes = plt.subplots(len(VARIANTS), 1, figsize=(6.4, 5.6), sharex=True, sharey=True)
    bins = list(range(0, 601, 50))
    for ax, variant in zip(axes, VARIANTS):
        positions = [m['position_m'] for m in merges if m['lane_change'] == variant]
        ax.hist(positions, bins=bins, color=color[variant], rwidth=0.9)
        ax.axvline(end, color=muted, lw=0.8, ls='--')
        ax.set_title(f'{LABEL[variant]}: {len(positions)} merges, median at {median(positions):.0f} m',
                     loc='left', color=text, fontsize=9)
        ax.set_ylabel('Merges per 50 m')
        ax.grid(axis='x', visible=False)
    axes[0].text(end - 6, axes[0].get_ylim()[1] * 0.8, f'lane end {end:.0f} m', color=muted, fontsize=8, ha='right')
    axes[-1].set_xlabel('Position where the vehicle left the closing lane (m)')
    fig.suptitle('Where drivers leave the closing lane (default demand, unmetered)',
                 x=0.01, ha='left', color=text)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig8_merge_positions.png')
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    lo, hi = SWEEP_DEMANDS_VPH[0], SWEEP_DEMANDS_VPH[-1]
    ax.plot([lo, hi], [lo, hi], color=muted, lw=1, ls=':')
    ax.text(lo + 60, lo + 190, 'discharge = demand', color=muted, fontsize=8, rotation=38)
    for variant in VARIANTS:
        rows = [r for r in sweep if r['lane_change'] == variant]
        ax.plot([r['main_demand_vph'] for r in rows], [r['discharge_900m_vph'] for r in rows],
                color=color[variant], lw=2, marker='o', ms=5, label=LABEL[variant])
    capacity = 2 * idm_capacity_vph(config['driver_distribution'])
    ax.axhline(capacity, color=muted, lw=1, ls='--')
    ax.text(hi, capacity + 40, f'IDM two-lane capacity {capacity:,.0f}', color=text, fontsize=8, ha='right')
    ax.set_xlabel('Mainline demand (veh/h)')
    ax.set_ylabel('Discharge at 900 m (veh/h)')
    ax.set_ylim(2200, 4400)
    ax.set_title('Bottleneck discharge by lane-change model (closure, no ramp traffic)',
                 loc='left', color=text)
    ax.legend(loc='upper left')
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig9_lane_change_capacity.png')
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    modes, merges = run_modes()
    sweep = run_sweep()
    seeds = run_seeds()
    write_csv(OUT / 'seeds.csv', seeds)
    write_csv(OUT / 'modes.csv', modes)
    write_csv(OUT / 'capacity_sweep.csv', sweep)
    write_csv(OUT / 'merge_positions.csv', merges)
    write_report(modes, sweep, merges, seeds)
    draw_figures(merges, sweep)
    print('Wrote', OUT)


if __name__ == '__main__':
    main()
