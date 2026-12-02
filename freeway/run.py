"""Run paired freeway cases and export CSV, JSON, and the HTML viewer."""
import csv
import json
from pathlib import Path

from .model import simulate, validate

ROOT = Path(__file__).resolve().parent
MODES = ('open', 'closure', 'fixed', 'adaptive', 'adaptive_fault')

CSV_FIELDS = {
    'traces': ['time_s', 'vehicle_id', 'origin', 'lane_id', 'position_m', 'speed_mps',
               'acceleration_mps2'],
    'observations': ['sensor_id', 'position_m', 'lane_id', 'interval_start_s', 'interval_end_s',
                     'count', 'mean_speed_mps', 'quality_flag'],
    'yield_log': ['time_s', 'yielding_vehicle_id', 'merging_vehicle_id', 'position_m',
                  'requested_acceleration_mps2', 'applied_acceleration_mps2'],
    'lane_changes': ['time_s', 'vehicle_id', 'position_m', 'from_lane', 'to_lane', 'reason',
                     'self_acceleration_after_mps2', 'target_follower_acceleration_after_mps2'],
}
# Large logs stay in CSV only; the viewer gets frames, observations, and metrics.
NOT_IN_VIEWER = ('traces', 'control_log', 'lane_changes', 'yield_log', 'estimates')


def selected_modes(config, override=None):
    """Optional config['modes'] (or an explicit override) limits which paired cases are run."""
    modes = tuple(override if override is not None else config.get('modes', MODES))
    unknown = set(modes) - set(MODES)
    if not modes or unknown:
        raise ValueError(f'modes must be a non-empty subset of {MODES}; unknown: {sorted(unknown)}')
    return modes


def write_csv(path, rows, fields):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def long_estimates(rows):
    """One row per estimated variable, in the guide's estimate format."""
    out = []
    for row in rows:
        for name in ('road_vehicles', 'ramp_queue', 'main_queue'):
            out.append({'issue_time_s': row['issue_time_s'], 'target_time_s': row['target_time_s'],
                        'segment_id': row['segment_id'], 'variable_name': name,
                        'estimated_state': row[name], 'units': row['units'],
                        'quality_flag': row['quality_flag'],
                        'observation_end_s': row['observation_end_s']})
    return out


def run_case(config, mode, folder):
    """Simulate one mode, write its CSV/JSON files, and return the viewer payload."""
    run = simulate(config, mode)
    folder.mkdir(exist_ok=True)
    for key, fields in CSV_FIELDS.items():
        if key == 'lane_changes' and any('desire' in row for row in run[key]):
            fields = fields + ['desire']          # LMRS runs also record the lane-change desire
        write_csv(folder / f'{key}.csv', run[key], fields)
    for key in ('control_log', 'boundary_observations', 'estimates', 'forecasts', 'drivers'):
        rows = run[key]
        if key == 'estimates':
            rows = long_estimates(rows)
        if rows:
            write_csv(folder / f'{key}.csv', rows, list(rows[0]))
        else:
            (folder / f'{key}.csv').write_text('')
    (folder / 'metrics.json').write_text(json.dumps(run['metrics'], indent=2))
    viewer = {k: v for k, v in run.items() if k not in NOT_IN_VIEWER}
    viewer['merge_events'] = [r for r in run['lane_changes'] if r['reason'] == 'closure_merge']
    m = run['metrics']
    print(f"{folder.name}: {m['exited_vehicles']} exits, delay {m['total_delay_vehicle_s']:.2f} veh.s")
    return viewer


def run_experiments(config, output):
    """Run paired modes with identical demand and export the results.

    Optional config['extra_scenarios'] adds runs from another configuration
    (e.g. the two-lane road or the LMRS lane-change model) to the same viewer.
    Each entry names a config file in freeway/configs/ and may list the
    'modes' to run; its runs are keyed '<name>_<mode>' and carry their own
    config, so the viewer redraws the road for them. config['viewer_menu']
    groups the runs by research question for the scene picker.
    """
    validate(config)
    modes = selected_modes(config)
    output.mkdir(parents=True, exist_ok=True)
    runs, order = {}, []
    for mode in modes:
        runs[mode] = run_case(config, mode, output / mode)
        order.append(mode)
    for extra in config.get('extra_scenarios', []):
        sub = json.loads((ROOT / 'configs' / extra['config']).read_text(encoding='utf-8'))
        validate(sub)
        for mode in selected_modes(sub, extra.get('modes')):
            key = f"{extra['name']}_{mode}"
            runs[key] = run_case(sub, mode, output / key)
            runs[key].update(config=sub, base_mode=mode, group=extra['name'], group_label=extra['label'])
            order.append(key)

    for item in (i for g in config.get('viewer_menu', []) for row in g['rows'] for i in row['items']):
        if item['run'] not in runs:
            raise ValueError(f"viewer_menu refers to run '{item['run']}', which was not simulated")
    (output / 'config.json').write_text(json.dumps(config, indent=2))
    payload = {'config': config, 'modes': order, 'runs': runs}
    data = json.dumps(payload, separators=(',', ':'))
    (output / 'data.json').write_text(data)
    write_viewer(payload, output)
    write_report(output, payload)
    return payload


def write_viewer(payload, output):
    """Rebuild the offline page from an existing payload without rerunning traffic."""
    template = (ROOT.parent / 'viewers/freeway/viewer_template.html.in').read_text()
    template = template.replace('__SHARED_THEME__', (ROOT.parent / 'viewers/viewer_theme.css').read_text())
    data = json.dumps(payload, separators=(',', ':')).replace('<', '\\u003c')
    (output / 'viewer.html').write_text(template.replace('__SIMULATION_DATA__', data))


def write_report(output, payload):
    """Keep the measured comparison, including negative results, beside each run."""
    fields = ['mode', 'generated_vehicles', 'exited_vehicles', 'total_delay_vehicle_s',
              'remaining_on_road', 'remaining_main_queue', 'remaining_ramp_queue',
              'road_estimate_mae_veh', 'ramp_estimate_mae_veh', 'fallback_time_s']
    modes = payload['modes']
    metrics = [{**payload['runs'][mode]['metrics'], 'mode': mode} for mode in modes]
    write_csv(output / 'summary.csv', [{k:m[k] for k in fields} for m in metrics], fields)
    lines = [f"# Five-stage ramp-control experiment ({payload['config']['lanes']} lanes)", '',
             'Same deterministic demand and per-vehicle driver parameters in all modes of one road layout '
             '(extra layouts such as the two-lane road use their own scaled demand). '
             'Only open has no lane closure; compare closure/fixed/adaptive for control effects.', '',
             '| Mode | Departures | Total delay (veh.min) | Residual main / ramp / road (veh) | Fallback (s) |',
             '|---|---:|---:|---:|---:|']
    for m in metrics:
        lines.append(f"| {m['mode']} | {m['exited_vehicles']} | {m['total_delay_vehicle_s']/60:.2f} | "
                     f"{m['remaining_main_queue']} / {m['remaining_ramp_queue']} / {m['remaining_on_road']} | {m['fallback_time_s']} |")
    delay = {mode: payload['runs'][mode]['metrics']['total_delay_vehicle_s'] for mode in modes}
    groups = [('', f"{payload['config']['lanes']}-lane")] + [
        (e['name'] + '_', e['label']) for e in payload['config'].get('extra_scenarios', [])]
    for prefix, label in groups:
        d = {m[len(prefix):]: v for m, v in delay.items()
             if m.startswith(prefix) and m[len(prefix):] in MODES}
        if 'closure' in d:
            for mode in ('fixed', 'adaptive'):
                if mode in d:
                    lines += ['', f'{label}: {mode} metering delay minus unmetered closure delay: '
                              f"{(d[mode]-d['closure'])/60:.2f} veh.min (positive means worse)."]
        if 'fixed' in d and 'adaptive' in d:
            lines += ['', f"{label}: adaptive delay minus fixed delay: {(d['adaptive']-d['fixed'])/60:.2f} veh.min (positive means worse)."]
    lines += ['', 'Forecasts actively change adaptive release intervals. Conservation estimates use measured cumulative '
              'boundary counters; the controller never sees true queues or future demand. '
              'Forecasts are evaluated on matched issue times and complete 30-second horizons, after the declared evaluation start.',
              '', 'The initial adaptive rule is not guaranteed to outperform fixed control. Inventory extrapolation, '
              'queue-relief overrides and merge timing can produce adverse feedback. '
              'A fault run performing better is not evidence that missing data are beneficial: fallback changes the timing policy.',
              '', 'Ramp vehicles use IDM along a finite ramp with unlimited upstream FIFO storage. '
              'The queue threshold is soft, all residual queues and their accrued waiting are included. '
              'No physical ramp-storage or spatial spillback claim is made.',
              '', 'Parameters were declared for a teaching prototype. This is neither empirical validation nor '
              'a safety-effectiveness claim. Preserve these results when developing and testing another controller.']
    (output / 'experiment_report.md').write_text('\n'.join(lines)+'\n')
