"""RQ1: one figure and one table that put the four behaviour models side by side.

Run from the project root, after tools/freeway_studies/compare_models.py and tools/freeway_studies/compare_lane_change.py:
    python3 tools/freeway_studies/behaviour_figures.py

Reads their CSV files (no simulation) and writes results/behaviour_summary.csv,
results/behaviour_summary.md and results/figures/fig15_capacity_four_models.png.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from plot_style import MUTED, TEXT, pyplot  # noqa: E402

RESULTS = ROOT / 'results'
LABEL = {'idm_mobil': 'IDM + MOBIL-style rule', 'idm_lmrs': 'IDM + LMRS', 'idm_lmrs_late': 'IDM + LMRS, late merge',
         'newell_mobil': 'Newell + MOBIL-style rule'}
COLOR = {'idm_mobil': '#2a78d6', 'idm_lmrs': '#1baf7a', 'idm_lmrs_late': '#eda100', 'newell_mobil': '#eb6834'}
ANALYTIC_VPH = {'idm_mobil': 3544, 'idm_lmrs': 3544, 'idm_lmrs_late': 3544, 'newell_mobil': 4114}   # two open lanes
SATURATED_FROM_VPH = 3900          # demands at or above this are saturated in every model


def read(path):
    return list(csv.DictReader(path.open(encoding='utf-8')))


def collect():
    sweep, modes = {}, {}
    for r in read(RESULTS / 'model_comparison/capacity_sweep.csv'):
        if r['model'] == 'newell':
            sweep.setdefault('newell_mobil', {})[int(r['main_demand_vph'])] = int(r['discharge_900m_vph'])
    for r in read(RESULTS / 'lane_change_comparison/capacity_sweep.csv'):
        key = {'mobil': 'idm_mobil', 'lmrs': 'idm_lmrs', 'lmrs_late': 'idm_lmrs_late'}[r['lane_change']]
        sweep.setdefault(key, {})[int(r['main_demand_vph'])] = int(r['discharge_900m_vph'])
    for r in read(RESULTS / 'model_comparison/modes.csv'):
        if r['model'] == 'newell':
            modes['newell_mobil', r['scenario'], r['mode']] = r
    for r in read(RESULTS / 'lane_change_comparison/modes.csv'):
        key = {'mobil': 'idm_mobil', 'lmrs': 'idm_lmrs', 'lmrs_late': 'idm_lmrs_late'}[r['lane_change']]
        modes[key, r['scenario'], r['mode']] = r
    return sweep, modes


def main():
    sweep, modes = collect()
    rows = []
    for key in LABEL:
        saturated = [v for d, v in sweep[key].items() if d >= SATURATED_FROM_VPH]
        discharge = sum(saturated) / len(saturated)
        onset = min((d for d, v in sorted(sweep[key].items()) if v < 0.97 * d), default=None)
        row = {'behaviour': LABEL[key], 'saturated_discharge_vph': round(discharge),
               'analytic_two_lane_capacity_vph': ANALYTIC_VPH[key],
               'share_of_analytic_capacity_percent': round(100 * discharge / ANALYTIC_VPH[key]),
               'lowest_demand_with_discharge_below_demand_vph': onset}
        for scenario in ('default', 'heavy'):
            closed, opened = modes[key, scenario, 'closure'], modes[key, scenario, 'open']
            row[f'{scenario}_delay_no_work_zone_veh_min'] = opened['total_delay_veh_min']
            row[f'{scenario}_delay_closure_veh_min'] = closed['total_delay_veh_min']
            row[f'{scenario}_left_on_road_closure_veh'] = closed['residual_on_road_veh']
            row[f'{scenario}_left_on_road_no_work_zone_veh'] = opened['residual_on_road_veh']
        rows.append(row)
    with (RESULTS / 'behaviour_summary.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = ['# Four behaviour models at the same work zone (RQ1)', '',
             '| Behaviour | Saturated discharge (veh/h) | Analytic two-lane capacity | Share | Default: delay open / closed (veh.min) | '
             'Default: left on road open / closed | Heavy: delay open / closed | Heavy: left on road open / closed |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['behaviour']} | {r['saturated_discharge_vph']} | {r['analytic_two_lane_capacity_vph']} | "
                     f"{r['share_of_analytic_capacity_percent']}% | {r['default_delay_no_work_zone_veh_min']} / {r['default_delay_closure_veh_min']} | "
                     f"{r['default_left_on_road_no_work_zone_veh']} / {r['default_left_on_road_closure_veh']} | "
                     f"{r['heavy_delay_no_work_zone_veh_min']} / {r['heavy_delay_closure_veh_min']} | "
                     f"{r['heavy_left_on_road_no_work_zone_veh']} / {r['heavy_left_on_road_closure_veh']} |")
    lines += ['', f'Saturated discharge: mean flow at 900 m for mainline demands of {SATURATED_FROM_VPH} veh/h and more (no ramp traffic).', '']
    (RESULTS / 'behaviour_summary.md').write_text('\n'.join(lines), encoding='utf-8')
    print('\n'.join(lines))

    plt = pyplot()
    if plt is None:
        return
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    demands = sorted(sweep['idm_mobil'])
    ax.plot([demands[0], demands[-1]], [demands[0], demands[-1]], color=MUTED, lw=1, ls=':')
    ax.text(demands[0] + 60, demands[0] + 200, 'discharge = demand', color=MUTED, fontsize=8, rotation=37)
    for key in LABEL:
        ax.plot(demands, [sweep[key][d] for d in demands], color=COLOR[key], lw=2, marker='o', ms=4.5, label=LABEL[key])
    ax.axhline(3544, color=MUTED, lw=0.9, ls='--')
    ax.text(demands[-1], 3544 + 35, 'IDM equilibrium capacity, two lanes: 3,544', color=TEXT, fontsize=7.5, ha='right')
    ax.axhline(4114, color=MUTED, lw=0.9, ls='--')
    ax.text(demands[-1], 4114 + 35, 'Newell triangular capacity, two lanes: 4,114', color=TEXT, fontsize=7.5, ha='right')
    ax.axvspan(3000, 3450, color='#e4e3df', alpha=0.6, lw=0, zorder=0)
    ax.text(3225, 2240, 'default peak:\n3,000 mainline\n(+ 450 ramp)', color=MUTED, fontsize=7, ha='center', va='bottom')
    ax.set_xlabel('Mainline demand (veh/h)')
    ax.set_ylabel('Discharge at 900 m (veh/h)')
    ax.set_ylim(2200, 4400)
    ax.legend(loc='upper left', fontsize=8)
    ax.set_title('The same work zone under four behaviour models (left lane closed, no ramp traffic)',
                 loc='left', color=TEXT)
    fig.tight_layout()
    fig.savefig(RESULTS / 'figures/fig15_capacity_four_models.png')
    plt.close(fig)


if __name__ == '__main__':
    main()
