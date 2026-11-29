"""RQ3: what limits the control loop, estimator accuracy or sensor coverage?

Run from the project root:
    python3 tools/observation_study.py

Scores the cumulative-count estimators and the two forecast methods against
withheld truth in both environments, with and without detector faults, and
measures how many waiting vehicles lie outside what each sensor layout covers.
Writes results/observation_study/*.csv and report.md (about two minutes), and
Figures 19-20 when matplotlib is installed.
"""
import copy
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from freeway.model import simulate as simulate_freeway  # noqa: E402
from intersection.model import simulate as simulate_signal  # noqa: E402
from intersection.observation import APPROACHES  # noqa: E402
from plot_style import GRID, MUTED, TEXT, pyplot  # noqa: E402

OUT = ROOT / 'results' / 'observation_study'
FIGURES = ROOT / 'results' / 'figures'
FREEWAY = json.loads((ROOT / 'freeway/configs/default.json').read_text(encoding='utf-8'))
FREEWAY.pop('extra_scenarios', None)
SIGNAL = json.loads((ROOT / 'intersection/configs/default.json').read_text(encoding='utf-8'))
EVALUATE_FROM_S = 120
SIGNAL_SCENARIOS = ('balanced', 'directional_shift', 'detector_fault', 'heavy')


def mae(pairs):
    pairs = [(a, b) for a, b in pairs if a is not None]
    return round(sum(abs(a - b) for a, b in pairs) / len(pairs), 2) if pairs else None


def freeway_part():
    rows, series = [], {}
    for mode, label in (('adaptive', 'normal'), ('adaptive_fault', 'detector faults')):
        run = simulate_freeway(FREEWAY, mode)
        frames = [f for f in run['frames'] if f['time'] >= EVALUATE_FROM_S]
        m = run['metrics']
        row = {'environment': 'freeway', 'case': label,
               'segment_count_mae_veh': mae([(f['estimate']['road_vehicles'], len(f['vehicles'])) for f in frames]),
               'mean_true_segment_count_veh': round(sum(len(f['vehicles']) for f in frames) / len(frames), 1),
               'ramp_queue_mae_veh': mae([(f['estimate']['ramp_queue'], f['ramp_queue']) for f in frames]),
               'fallback_time_s': m['fallback_time_s']}
        for channel in ('main_entries', 'ramp_arrivals', 'exits'):
            for method in ('moving_average', 'ema'):
                row[f'forecast_mae_{channel}_{method}_veh'] = round(m['forecast'][method][channel]['mae_veh'], 2)
        rows.append(row)
        series[label] = [(f['time'], f['estimate']['road_vehicles'], len(f['vehicles'])) for f in run['frames']]
    return rows, series


def signal_part():
    rows, heavy = [], None
    for scenario in SIGNAL_SCENARIOS:
        run = simulate_signal(SIGNAL, scenario, 'exhaustive')
        frames = [f for f in run['frames'] if f['time'] >= EVALUATE_FROM_S]
        m = run['metrics']
        n = len(frames) * len(APPROACHES)
        waiting = sum(f['approach_truth'][i] + f['boundary'][i] for f in frames for i in range(4)) / n
        outside_zone = sum(f['approach_truth'][i] + f['boundary'][i] - f['zone_truth'][i] for f in frames for i in range(4)) / n
        outside_approach = sum(f['boundary'][i] for f in frames for i in range(4)) / n
        rows.append({'environment': 'intersection', 'case': scenario,
                     'zone_estimate_mae_veh': m['queue_estimate_mae_mean_veh'],
                     'approach_estimate_mae_veh': m['approach_estimate_mae_veh'],
                     'mean_vehicles_per_approach': round(waiting, 2),
                     'mean_vehicles_outside_100m_zone': round(outside_zone, 2),
                     'share_outside_zone_percent': round(100 * outside_zone / waiting, 1),
                     'mean_vehicles_outside_entrance_loop': round(outside_approach, 2),
                     'share_outside_entrance_loop_percent': round(100 * outside_approach / waiting, 1),
                     'max_zone_vehicles': max(m['max_zone_vehicles_by_approach'].values()),
                     'forecast_mae_moving_average_veh': round(m['forecast']['moving_average']['mae_veh'], 2),
                     'forecast_mae_ema_veh': round(m['forecast']['ema']['mae_veh'], 2),
                     'fallback_time_s': m['fallback_time_s']})
        if scenario == 'heavy':
            heavy = run['frames']
        print('signal', scenario, rows[-1]['share_outside_zone_percent'], flush=True)
    return rows, heavy


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_report(freeway, signal):
    lines = ['# Observation, estimation and forecasting (RQ3)', '',
             f'All scores use frames from {EVALUATE_FROM_S} s onward and truth the controller never sees.', '',
             '## Freeway (default demand, forecast-rule meter)', '',
             '| Case | Segment count MAE (veh) | Mean true count | Ramp queue MAE (veh) | Fallback (s) |', '|---|---:|---:|---:|---:|']
    for r in freeway:
        lines.append(f"| {r['case']} | {r['segment_count_mae_veh']} | {r['mean_true_segment_count_veh']} | "
                     f"{r['ramp_queue_mae_veh']} | {r['fallback_time_s']} |")
    lines += ['', 'Forecast of the next 30 s count, MAE in vehicles (moving average / exponential smoothing):', '',
              '| Case | Mainline entries | Ramp arrivals | Exits |', '|---|---:|---:|---:|']
    for r in freeway:
        lines.append(f"| {r['case']} | " + ' | '.join(
            f"{r[f'forecast_mae_{c}_moving_average_veh']} / {r[f'forecast_mae_{c}_ema_veh']}"
            for c in ('main_entries', 'ramp_arrivals', 'exits')) + ' |')
    lines += ['', '## Intersection (exhaustive service)', '',
              '| Scenario | Zone estimate MAE (veh) | Whole-approach estimate MAE (veh) | Vehicles per approach (mean) | '
              'Outside the 100 m zone | Outside the entrance loop | Forecast MAE, moving average / smoothing (veh per 30 s) |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for r in signal:
        lines.append(f"| {r['case']} | {r['zone_estimate_mae_veh']} | {r['approach_estimate_mae_veh']} | {r['mean_vehicles_per_approach']} | "
                     f"{r['mean_vehicles_outside_100m_zone']} ({r['share_outside_zone_percent']}%) | "
                     f"{r['mean_vehicles_outside_entrance_loop']} ({r['share_outside_entrance_loop_percent']}%) | "
                     f"{r['forecast_mae_moving_average_veh']} / {r['forecast_mae_ema_veh']} |")
    lines += ['', 'Vehicles per approach counts those on the approach and those waiting at its boundary. The estimators are '
              'accurate for what lies between their loops; the last two columns are what no estimate between those loops can contain.', '']
    (OUT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    print('\n'.join(lines))


def draw(freeway, series, signal, heavy):
    plt = pyplot()
    if plt is None:
        return
    FIGURES.mkdir(parents=True, exist_ok=True)
    faults = FREEWAY['tmc']['faults']
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), gridspec_kw={'width_ratios': [1.25, 1.25, 1]})
    for ax, label in zip(axes[:2], ('normal', 'detector faults')):
        t = [p[0] for p in series[label]]
        ax.plot(t, [p[2] for p in series[label]], color=MUTED, lw=1.6, label='truth (withheld)')
        ax.step(t, [p[1] if p[1] is not None else float('nan') for p in series[label]], color='#2a78d6', lw=1.4,
                where='post', label='estimate from boundary counts')
        if label != 'normal':
            for fault in faults:
                ax.axvspan(fault['start_s'], fault['end_s'], color='#c8372d', alpha=0.12, lw=0)
                ax.text((fault['start_s'] + fault['end_s']) / 2, 3, fault['kind'], color='#c8372d', fontsize=7.5, ha='center')
        score = next(r for r in freeway if r['case'] == label)['segment_count_mae_veh']
        ax.set_title(f'Vehicles on the segment, {label} (MAE {score} veh)', loc='left', color=TEXT)
        ax.set_xlabel('Time (s)')
    axes[0].set_ylabel('Vehicles')
    axes[0].legend(loc='upper left', fontsize=7.5)
    normal = freeway[0]
    channels = ('main_entries', 'ramp_arrivals', 'exits')
    for i, channel in enumerate(channels):
        axes[2].bar(i - 0.18, normal[f'forecast_mae_{channel}_moving_average_veh'], width=0.34, color=MUTED,
                    label='moving average (baseline)' if i == 0 else None)
        axes[2].bar(i + 0.18, normal[f'forecast_mae_{channel}_ema_veh'], width=0.34, color='#2a78d6',
                    label='exponential smoothing' if i == 0 else None)
    axes[2].set_xticks(range(3))
    axes[2].set_xticklabels(['mainline\nentries', 'ramp\narrivals', 'exits'], fontsize=8)
    axes[2].set_ylabel('Forecast MAE (veh per 30 s)')
    axes[2].set_title('30 s forecasts, normal case', loc='left', color=TEXT)
    axes[2].set_ylim(0, 4.4)
    axes[2].legend(fontsize=7.5, loc='upper center')
    axes[2].grid(axis='x', visible=False)
    fig.suptitle('Freeway: the count estimate against withheld truth, and the two forecast methods',
                 x=0.01, ha='left', color=TEXT, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig19_freeway_estimation.png')
    plt.close(fig)

    i = APPROACHES.index('N')
    t = [f['time'] for f in heavy]
    zone = [f['zone_truth'][i] for f in heavy]
    approach = [f['approach_truth'][i] for f in heavy]
    total = [a + f['boundary'][i] for a, f in zip(approach, heavy)]
    fig, ax = plt.subplots(figsize=(9.5, 4))
    ax.fill_between(t, zone, color='#1baf7a', alpha=0.55, lw=0, label='truth: in the last 100 m')
    ax.fill_between(t, zone, approach, color='#eda100', alpha=0.5, lw=0, label='truth: rest of the 300 m approach')
    ax.fill_between(t, approach, total, color='#c8372d', alpha=0.6, lw=0, label='truth: waiting outside the approach')
    ax.step(t, [f['estimate'][i] if f['estimate'][i] is not None else float('nan') for f in heavy], color=TEXT, lw=1.3,
            where='post', label='zone estimate (advance loop)')
    ax.step(t, [f['approach_estimate'][i] if f['approach_estimate'][i] is not None else float('nan') for f in heavy],
            color='#2a78d6', lw=1.3, where='post', label='whole-approach estimate (entrance loop)')
    ax.axvline(600, color=MUTED, lw=0.8, ls='--')
    ax.set_xlabel('Time (s); demand drops from 800 to 300 veh/h at 600 s')
    ax.set_ylabel('Vehicles, north approach')
    ax.legend(loc='upper left', fontsize=7.5, ncol=2)
    ax.set_title('Heavy demand: what each loop layout can and cannot see (exhaustive service)',
                 loc='left', color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES / 'fig20_sensor_coverage.png')
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    freeway, series = freeway_part()
    signal, heavy = signal_part()
    write_csv(OUT / 'freeway.csv', freeway)
    write_csv(OUT / 'intersection.csv', signal)
    write_report(freeway, signal)
    draw(freeway, series, signal, heavy)
    print('Wrote', OUT)


if __name__ == '__main__':
    main()
