"""Reproduce the figures and numerical tables for the CEE 281 final paper."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intersection.model import simulate as simulate_intersection


def run(*args):
    print('+ python ' + ' '.join(args), flush=True)
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


def export_geometry_run():
    config = json.loads((ROOT / 'intersection/configs/default.json').read_text())
    data = simulate_intersection(config)
    output = ROOT / 'results/westwood_leconte/data.json'
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-records', action='store_true',
                        help='use existing freeway results and complete intersection run archives')
    parser.add_argument('--workers', type=int, default=4,
                        help='parallel processes for the paired freeway and intersection simulations (default 4)')
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('--workers must be positive')

    if args.from_records:
        required = ('westwood_leconte/data.json', 'freeway_newell/closure/lane_changes.csv',
                    'model_comparison/modes.csv', 'lane_change_comparison/merge_positions.csv',
                    'lane_change_comparison/modes.csv', 'metering_study/grid.csv',
                    'rq2_paired_check/pairs.csv', 'rq2_two_lane_trace/peak.csv',
                    'intersection_study/summary.json', 'intersection_study/protocol.json',
                    'intersection_study/runs', 'intersection_study/ped_phase_summary.csv',
                    'intersection_study/rq4_control_summary.csv', 'intersection_study/rq4_control_design.json')
        missing = [path for path in required if not (ROOT / 'results' / path).exists()]
        if missing:
            parser.error('missing saved results: ' + ', '.join(missing)
                         + '. Run without --from-records to generate them.')
        run('tools/intersection_studies/intersection_ped_phase.py', '--from-records')
        run('tools/intersection_studies/intersection_rq4_control.py', '--from-records')
    else:
        export_geometry_run()
        run('run.py', 'freeway')
        run('run.py', 'freeway', '--config', 'freeway/configs/newell.json',
            '--output', 'results/freeway_newell')
        run('tools/freeway_studies/compare_models.py')
        run('tools/freeway_studies/compare_lane_change.py')
        run('tools/freeway_studies/metering_study.py')
        workers = str(args.workers)
        run('tools/freeway_studies/rq2_paired_check.py', '--workers', workers)
        run('tools/freeway_studies/rq2_two_lane_trace.py', '--workers', workers)
        run('tools/intersection_studies/intersection_study.py', '--all', '--workers', workers)
        run('tools/intersection_studies/intersection_clearance.py', '--workers', workers)
        run('tools/intersection_studies/intersection_diagonal.py', '--workers', workers)
        run('tools/intersection_studies/intersection_ped_phase.py', '--workers', workers)
        run('tools/intersection_studies/intersection_rq4_control.py', '--workers', workers)

    run('tools/freeway_studies/plot_rq2_paired_check.py')
    run('-m', 'intersection.render_review')
    run('tools/intersection_studies/intersection_results.py')
    run('tools/intersection_studies/intersection_followup_results.py')
    run('tools/intersection_studies/intersection_tables.py')
    run('tools/reporting/final_report_tables.py')


if __name__ == '__main__':
    main()
