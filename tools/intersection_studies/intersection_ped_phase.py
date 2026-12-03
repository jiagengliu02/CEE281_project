"""RQ3: pedestrian phase arrangement and vehicle delay at Westwood and Le Conte.

Run from the project root:
    python3 tools/intersection_studies/intersection_ped_phase.py --workers 8

Three fixed-time arrangements share the frozen 120 s common-cycle timing:
    C   concurrent crossings (no exclusive phase)
    S   scramble served every cycle (9 s WALK + diagonal clearance)
    SD  scramble served on demand: WALK and clearance are omitted when no
        pedestrian request was sampled since the previous WALK
Every arrangement sees the same vehicle arrivals, pedestrian identities,
destinations and walking speeds within a seed. Writes ped_phase_summary.csv,
ped_phase_cells.csv, rq3_ped_phase.png and final_report_tables/ped_phase.tex
under results/.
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
from intersection_study import OUT, ROOT, SEEDS, config, run_jobs, task, write_csv  # noqa: E402

VEHICLE = (.5, 1., 1.5)            # multiples of the 1,260 veh/h base demand
PEDESTRIAN = (30, 60, 150, 600, 1200)
SCHEMES = ('C', 'S', 'SD')
RIGHT, DIAGONAL = .2, .35
BASE_VPH = 1260
LABEL = {'C': 'Concurrent', 'S': 'Scramble every cycle', 'SD': 'Scramble on demand'}
COLOR = {'C': '#15736e', 'S': '#bf712f', 'SD': '#37577b'}


def jobs():
    plans = json.loads((OUT / 'fixed_plans.json').read_text())['plans']
    out = []
    for vehicle in VEHICLE:
        for ped in PEDESTRIAN:
            for scheme in SCHEMES:
                timing = plans['C' if scheme == 'C' else 'S']['common_cycle']
                for seed in SEEDS:
                    c = config(scheme, 'fixed', seed, vehicle, ped, RIGHT, DIAGONAL,
                               cycle_s=timing['cycle_s'], ns_split=timing['ns_split'])
                    out.append(task(f'pedphase_{vehicle}_{ped}_{scheme}_{seed}', 'ped_phase', c,
                                    vehicle_multiplier=vehicle, pedestrian_vph=ped, right_share=RIGHT,
                                    diagonal_share=DIAGONAL, cycle_s=timing['cycle_s'],
                                    ns_split=timing['ns_split'], dt_s=c['dt_s']))
    return out


def per_person(r):
    return float(r['person_time_s']) / (float(r['evaluation_vehicles']) + float(r['evaluation_pedestrians']))


def cells(rows):
    """Mean and seed range per (vehicle, pedestrian, scheme), plus paired contrasts against C."""
    by = defaultdict(dict)
    for r in rows:
        by[(float(r['vehicle_multiplier']), int(float(r['pedestrian_vph'])), r['scheme'])][int(r['seed'])] = r
    out = []
    for vehicle in VEHICLE:
        for ped in PEDESTRIAN:
            base = by[(vehicle, ped, 'C')]
            for scheme in SCHEMES:
                runs = by[(vehicle, ped, scheme)]
                assert sorted(runs) == sorted(SEEDS), (vehicle, ped, scheme)
                veh = [float(runs[s]['mean_vehicle_delay_s']) for s in SEEDS]
                diff = [per_person(runs[s]) - per_person(base[s]) for s in SEEDS]
                veh_diff = [float(runs[s]['mean_vehicle_delay_s']) - float(base[s]['mean_vehicle_delay_s']) for s in SEEDS]
                served = [int(runs[s]['ped_phases_served_eval']) for s in SEEDS]
                skipped = [int(runs[s]['ped_phases_skipped_eval']) for s in SEEDS]
                out.append({
                    'vehicle_vph': round(BASE_VPH * vehicle), 'pedestrian_vph': ped, 'scheme': scheme,
                    'mean_vehicle_delay_s': round(mean(veh), 1),
                    'vehicle_delay_min_s': round(min(veh), 1), 'vehicle_delay_max_s': round(max(veh), 1),
                    'vehicle_delay_minus_C_s': round(mean(veh_diff), 1),
                    'mean_pedestrian_delay_s': round(mean(float(runs[s]['mean_pedestrian_delay_s']) for s in SEEDS), 1),
                    'p95_pedestrian_wait_s': round(mean(float(runs[s]['p95_pedestrian_wait_s']) for s in SEEDS), 1),
                    'unfinished_vehicles': round(mean(int(runs[s]['unfinished_vehicles']) for s in SEEDS), 1),
                    'unfinished_pedestrians': round(mean(int(runs[s]['unfinished_pedestrians']) for s in SEEDS), 1),
                    'vehicle_exits_in_window': round(mean(float(runs[s]['throughput_during_evaluation']) for s in SEEDS), 1),
                    'person_time_minus_C_s': round(mean(diff), 1),
                    'person_time_minus_C_min_s': round(min(diff), 1), 'person_time_minus_C_max_s': round(max(diff), 1),
                    'walk_phases_served': round(mean(served), 1), 'walk_phases_omitted': round(mean(skipped), 1),
                    'share_cycles_with_walk': round(mean(a / (a + b) if a + b else 0. for a, b in zip(served, skipped)), 3),
                })
    return out


def figure(rows):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not installed: figure skipped')
        return
    plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.labelcolor': '#233845', 'axes.grid': True, 'grid.color': '#e4e3df',
                         'grid.linewidth': .6, 'axes.axisbelow': True, 'legend.frameon': False})
    fig, axes = plt.subplots(1, len(VEHICLE), figsize=(9.6, 3.2))
    for ax, vehicle in zip(axes, VEHICLE):
        vph = round(BASE_VPH * vehicle)
        for scheme in SCHEMES:
            pts = [r for r in rows if r['vehicle_vph'] == vph and r['scheme'] == scheme]
            x = [r['pedestrian_vph'] for r in pts]
            ax.fill_between(x, [r['vehicle_delay_min_s'] for r in pts], [r['vehicle_delay_max_s'] for r in pts],
                            color=COLOR[scheme], alpha=.15, lw=0)
            ax.plot(x, [r['mean_vehicle_delay_s'] for r in pts], marker='o', ms=3.5, lw=1.8,
                    color=COLOR[scheme], ls='--' if scheme == 'SD' else '-', label=LABEL[scheme])
        ax.set_xscale('log')
        ax.set_xticks(PEDESTRIAN)
        ax.set_xticklabels([str(p) for p in PEDESTRIAN])
        ax.minorticks_off()
        ax.set_title(f'{vph:,} vehicles/h', loc='left')
        ax.set_xlabel('Pedestrians per hour')
    axes[0].set_ylabel('Mean vehicle delay (s)')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=3, bbox_to_anchor=(.5, -.02))
    fig.tight_layout(rect=(0, .07, 1, 1))
    fig.savefig(OUT / 'rq3_ped_phase.png', dpi=195, bbox_inches='tight', facecolor='white')
    plt.close(fig)


def latex_table(rows):
    """Vehicle delay and WALK use for the report (one row per load pair)."""
    pick = {(r['vehicle_vph'], r['pedestrian_vph'], r['scheme']): r for r in rows}
    lines = [r'\begin{tabular}{@{}rrrrrrrrr@{}}', r'\toprule',
             r'& & \multicolumn{3}{c}{Vehicle delay (s)} & \multicolumn{3}{c}{Vehicles left} & SD WALK \\',
             r'\cmidrule(lr){3-5}\cmidrule(lr){6-8}',
             r'Veh/h & Ped/h & C & S & SD & C & S & SD & cycles \\', r'\midrule']
    for vehicle in VEHICLE:
        vph = round(BASE_VPH * vehicle)
        for ped in PEDESTRIAN:
            c, s, d = (pick[(vph, ped, k)] for k in SCHEMES)
            lines.append(f"{vph:,} & {ped:,} & {c['mean_vehicle_delay_s']:.1f} & {s['mean_vehicle_delay_s']:.1f} & "
                         f"{d['mean_vehicle_delay_s']:.1f} & {c['unfinished_vehicles']:.0f} & {s['unfinished_vehicles']:.0f} & "
                         f"{d['unfinished_vehicles']:.0f} & {100 * d['share_cycles_with_walk']:.0f}\\% \\\\")
        if vehicle != VEHICLE[-1]:
            lines.append(r'\addlinespace')
    lines += [r'\bottomrule', r'\end{tabular}']
    folder = ROOT / 'results/final_report_tables'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'ped_phase.tex').write_text('\n'.join(lines) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--from-records', action='store_true', help='rebuild outputs from ped_phase_summary.csv')
    args = parser.parse_args()
    if args.from_records:
        with (OUT / 'ped_phase_summary.csv').open() as f:
            rows = list(csv.DictReader(f))
    else:
        rows = run_jobs(jobs(), args.workers)
        write_csv(OUT / 'ped_phase_summary.csv', rows)
    table = cells(rows)
    with (OUT / 'ped_phase_cells.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    figure(table)
    latex_table(table)
    for r in table:
        print(f"{r['vehicle_vph']:5d} {r['pedestrian_vph']:5d} {r['scheme']:3s} veh {r['mean_vehicle_delay_s']:7.1f} "
              f"(C{r['vehicle_delay_minus_C_s']:+7.1f}) ped {r['mean_pedestrian_delay_s']:6.1f} left {r['unfinished_vehicles']:6.1f} "
              f"walk {100 * r['share_cycles_with_walk']:5.1f}% person-C {r['person_time_minus_C_s']:+7.1f}")


if __name__ == '__main__':
    main()
