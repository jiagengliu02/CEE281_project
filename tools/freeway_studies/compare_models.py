"""Second-model comparison: IDM vs Newell on the same road, demand and drivers.

Run from the project root:
    python3 tools/freeway_studies/compare_models.py

Writes results/model_comparison/modes.csv, capacity_sweep.csv, time_step.csv and
report.md (about four minutes).
If matplotlib is installed it also draws results/figures/fig6 and fig7.
Nothing here changes the simulator; each run only sets `car_following_model`.
"""
import copy
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from freeway.behavior import VEHICLE_LENGTH_M  # noqa: E402
from freeway.model import simulate  # noqa: E402
from freeway.newell import triangular_capacity_vph  # noqa: E402

OUT = ROOT / 'results' / 'model_comparison'
FIGURES = ROOT / 'results' / 'figures'
MODELS = ('idm', 'newell')
MODEL_LABEL = {'idm': 'IDM', 'newell': 'Newell'}
MODES = ('open', 'closure', 'fixed', 'adaptive', 'adaptive_fault')
SCENARIOS = {'default': 'default.json', 'heavy': 'heavy_demand.json'}
SWEEP_DEMANDS_VPH = (2400, 2700, 3000, 3300, 3600, 3900, 4200, 4500, 4800)
PEAK_WINDOW_S = (300, 510)        # 30 s detector intervals ending inside the loaded period
SWEEP_WINDOW_S = (300, 600)       # second half of a constant-demand run


def load(name):
    config = json.loads((ROOT / 'freeway' / 'configs' / name).read_text(encoding='utf-8'))
    config.pop('extra_scenarios', None)
    return config


def discharge_vph(run, window):
    """Mean flow over all lanes at the 900 m detector, downstream of the work zone."""
    totals = {}
    for row in run['observations']:
        if row['position_m'] == 900:
            totals[row['interval_end_s']] = totals.get(row['interval_end_s'], 0) + row['count']
    counts = [n for end, n in totals.items() if window[0] < end <= window[1]]
    interval = run_interval(run)
    return sum(counts) / len(counts) * 3600 / interval


def run_interval(run):
    row = run['observations'][0]
    return row['interval_end_s'] - row['interval_start_s']


def idm_capacity_vph(d):
    """Largest equilibrium flow of one IDM lane at the mean driver parameters."""
    v0, headway, gap = d['desired_speed']['mean'], d['headway']['mean'], d['min_gap']['mean']
    best = 0.0
    for i in range(1, 1000):
        v = v0 * i / 1000
        spacing = (gap + v * headway) / math.sqrt(1 - (v / v0) ** 4) + VEHICLE_LENGTH_M
        best = max(best, 3600 * v / spacing)
    return best


def row_from(run, **labels):
    m = run['metrics']
    return {**labels,
            'generated_vehicles': m['generated_vehicles'], 'exited_vehicles': m['exited_vehicles'],
            'total_delay_veh_min': round(m['total_delay_vehicle_s'] / 60, 1),
            'max_road_queue_veh': m['max_road_queue'],
            'residual_on_road_veh': m['remaining_on_road'],
            'residual_ramp_queue_veh': m['remaining_ramp_queue'],
            'residual_main_queue_veh': m['remaining_main_queue'],
            'lane_changes': m['lane_changes'], 'mandatory_merges': m['mandatory_merges'],
            'guard_interventions': m['safety_interventions']}


def run_modes():
    rows, trajectories = [], {}
    for scenario, name in SCENARIOS.items():
        for model in MODELS:
            config = {**load(name), 'car_following_model': model}
            for mode in MODES:
                run = simulate(config, mode)
                row = row_from(run, scenario=scenario, model=model, mode=mode)
                row['peak_discharge_900m_vph'] = round(discharge_vph(run, PEAK_WINDOW_S))
                rows.append(row)
                print(scenario, model, mode, row['total_delay_veh_min'], 'veh.min', flush=True)
                if scenario == 'default' and mode == 'closure':
                    trajectories[model] = [(r['time_s'], r['vehicle_id'], r['position_m'])
                                           for r in run['traces'] if r['lane_id'] == 1]
    return rows, trajectories


def run_sweep():
    """Constant mainline demand, no ramp traffic, left lane closed."""
    rows = []
    for model in MODELS:
        for demand in SWEEP_DEMANDS_VPH:
            config = {**load('default.json'), 'car_following_model': model,
                      'demand': [{'start_s': 0, 'main_vph': demand, 'ramp_vph': 0}]}
            run = simulate(config, 'closure')
            row = row_from(run, model=model, main_demand_vph=demand)
            row['discharge_900m_vph'] = round(discharge_vph(run, SWEEP_WINDOW_S))
            rows.append(row)
            print('sweep', model, demand, row['discharge_900m_vph'], 'veh/h', flush=True)
    return rows


def run_time_step():
    """Newell closure runs at the configured time step and at half of it."""
    rows = []
    for scenario, name in SCENARIOS.items():
        base = load(name)
        for dt in (base['dt_s'], base['dt_s'] / 2):
            config = {**base, 'car_following_model': 'newell', 'dt_s': dt}
            run = simulate(config, 'closure')
            row = row_from(run, scenario=scenario, model='newell', dt_s=dt)
            row['peak_discharge_900m_vph'] = round(discharge_vph(run, PEAK_WINDOW_S))
            rows.append(row)
            print('time step', scenario, dt, row['total_delay_veh_min'], 'veh.min', flush=True)
    return rows


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_report(modes, sweep, steps, capacity):
    pick = {(r['scenario'], r['model'], r['mode']): r for r in modes}
    lines = ['# IDM vs Newell (second-model comparison)', '',
             'Same road, demand, arrivals and per-driver parameters; only the car-following law differs.',
             'Delay in veh.min includes residual queues and boundary waits. Discharge is the mean flow',
             f'at the 900 m detector for intervals ending in ({PEAK_WINDOW_S[0]}, {PEAK_WINDOW_S[1]}] s.', '']
    for scenario in SCENARIOS:
        lines += [f'## Demand: {scenario}', '',
                  '| Mode | IDM delay | Newell delay | IDM discharge (veh/h) | Newell discharge (veh/h) | '
                  'IDM left on road | Newell left on road |',
                  '|---|---:|---:|---:|---:|---:|---:|']
        for mode in MODES:
            a, b = pick[scenario, 'idm', mode], pick[scenario, 'newell', mode]
            lines.append(f"| {mode} | {a['total_delay_veh_min']} | {b['total_delay_veh_min']} | "
                         f"{a['peak_discharge_900m_vph']} | {b['peak_discharge_900m_vph']} | "
                         f"{a['residual_on_road_veh']} | {b['residual_on_road_veh']} |")
        lines.append('')
    lines += ['## Bottleneck discharge against mainline demand (closure, no ramp traffic)', '',
              f'Mean flow at 900 m for intervals ending in ({SWEEP_WINDOW_S[0]}, {SWEEP_WINDOW_S[1]}] s.', '',
              '| Mainline demand (veh/h) | IDM discharge | Newell discharge | IDM delay (veh.min) | Newell delay (veh.min) |',
              '|---:|---:|---:|---:|---:|']
    by = {(r['model'], r['main_demand_vph']): r for r in sweep}
    for demand in SWEEP_DEMANDS_VPH:
        a, b = by['idm', demand], by['newell', demand]
        lines.append(f"| {demand} | {a['discharge_900m_vph']} | {b['discharge_900m_vph']} | "
                     f"{a['total_delay_veh_min']} | {b['total_delay_veh_min']} |")
    lines += ['', 'Analytic capacity of the two open lanes at the mean driver parameters: '
              f"IDM equilibrium {2 * capacity['idm']:.0f} veh/h, "
              f"Newell triangular diagram {2 * capacity['newell']:.0f} veh/h.", '']
    lines += ['## Newell time-step check (closure)', '',
              '| Demand | dt (s) | Exits | Delay (veh.min) | Discharge (veh/h) | Left on road |',
              '|---|---:|---:|---:|---:|---:|']
    for r in steps:
        lines.append(f"| {r['scenario']} | {r['dt_s']} | {r['exited_vehicles']} | {r['total_delay_veh_min']} | "
                     f"{r['peak_discharge_900m_vph']} | {r['residual_on_road_veh']} |")
    lines.append('')
    (OUT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')


def draw_figures(trajectories, sweep, capacity, config):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not installed: figures skipped (tables are complete).')
        return
    color = {'idm': '#2a78d6', 'newell': '#eb6834'}
    text, muted, grid = '#0b0b0b', '#52514e', '#e4e3df'
    plt.rcParams.update({'axes.edgecolor': muted, 'axes.labelcolor': text, 'xtick.color': muted,
                         'ytick.color': muted, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.grid': True, 'grid.color': grid, 'grid.linewidth': 0.6,
                         'axes.axisbelow': True, 'figure.dpi': 150, 'legend.frameon': False,
                         'font.size': 9})
    FIGURES.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, model in zip(axes, MODELS):
        tracks = {}
        for t, vid, x in trajectories[model]:
            tracks.setdefault(vid, []).append((t, x))
        for points in tracks.values():
            # Break the line where the vehicle was in another lane.
            segment = [points[0]]
            for a, b in zip(points, points[1:]):
                if b[0] - a[0] > 2 * config['dt_s']:
                    ax.plot(*zip(*segment), color=color[model], lw=0.5, alpha=0.6)
                    segment = []
                segment.append(b)
            ax.plot(*zip(*segment), color=color[model], lw=0.5, alpha=0.6)
        ax.axvspan(240, 480, color=grid, alpha=0.5, lw=0)
        for y in (config['taper_start_m'], config['closure_end_m']):
            ax.axhline(y, color=muted, lw=0.8, ls='--')
        ax.text(8, config['closure_end_m'] + 12, 'left lane closed 500–850 m', color=muted, fontsize=8)
        ax.set_title(f'{MODEL_LABEL[model]}: closure, unmetered ramp (centre lane)', loc='left', color=text)
        ax.set_xlabel('Time (s)')
        ax.set_xlim(0, config['duration_s'])
    axes[0].set_ylabel('Position (m)')
    fig.suptitle('Same demand and drivers, two car-following models '
                 '(shaded: 240–480 s peak)', x=0.01, ha='left', color=text)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig6_model_trajectories.png')
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    lo, hi = SWEEP_DEMANDS_VPH[0], SWEEP_DEMANDS_VPH[-1]
    ax.plot([lo, hi], [lo, hi], color=muted, lw=1, ls=':')
    ax.text(lo + 60, lo + 190, 'discharge = demand', color=muted, fontsize=8, rotation=38)
    for model in MODELS:
        rows = [r for r in sweep if r['model'] == model]
        ax.plot([r['main_demand_vph'] for r in rows], [r['discharge_900m_vph'] for r in rows],
                color=color[model], lw=2, marker='o', ms=5, label=MODEL_LABEL[model])
        ax.axhline(2 * capacity[model], color=color[model], lw=1, ls='--')
        ax.text(hi, 2 * capacity[model] + 40, f'{MODEL_LABEL[model]} two-lane capacity '
                f'{2 * capacity[model]:,.0f}', color=text, fontsize=8, ha='right')
    ax.set_xlabel('Mainline demand (veh/h)')
    ax.set_ylabel('Discharge at 900 m (veh/h)')
    ax.set_ylim(2200, 4400)
    ax.set_title('Bottleneck discharge, left lane closed, no ramp traffic',
                 loc='left', color=text)
    ax.legend(loc='lower right')
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig7_model_capacity.png')
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    config = load('default.json')
    d = config['driver_distribution']
    capacity = {'idm': idm_capacity_vph(d),
                'newell': triangular_capacity_vph(d['desired_speed']['mean'], d['headway']['mean'],
                                                  d['min_gap']['mean'], VEHICLE_LENGTH_M)}
    modes, trajectories = run_modes()
    sweep = run_sweep()
    write_csv(OUT / 'modes.csv', modes)
    steps = run_time_step()
    write_csv(OUT / 'capacity_sweep.csv', sweep)
    write_csv(OUT / 'time_step.csv', steps)
    write_report(modes, sweep, steps, capacity)
    draw_figures(trajectories, sweep, capacity, config)
    print('Wrote', OUT)


if __name__ == '__main__':
    main()
