"""Physical checks and independent audits for the multi-lane work-zone model."""
from pathlib import Path
import copy
import json

from .behavior import (VEHICLE_LENGTH_M, Vehicle, courtesy_requests, idm_acceleration,
                       lane_change_candidate, motion, lane_end, merge_urgency, blocked)
from .model import simulate
from .test_tmc import verify_tmc
from .test_ramp import audit_ramp_frames, RampMotionTests
from .test_newell import NewellTests
from .test_lmrs import LMRSTests
from .newell import triangular_capacity_vph
import unittest

ROOT = Path(__file__).resolve().parent


def check_idm_basics():
    """Equilibrium gap, free-road acceleration, desired-speed cruise, exact stop."""
    v = 20.0
    equilibrium_gap = (2 + v * 1.5) / (1 - (v / 28) ** 4) ** .5
    assert abs(idm_acceleration(v, equilibrium_gap, 0, 28)) < 1e-10
    assert idm_acceleration(0, 1e9, 0, 28) > 0
    assert abs(idm_acceleration(28, 1e9, 0, 28)) < 1e-10
    assert motion(0, 1, -2, 1) == (.25, 0.0)
    return 'passed'


def check_lane_change_rules(config):
    """A fast follower with a short gap blocks even a mandatory merge."""
    car = Vehicle(0, 'main', 0, 0, 500, 5, 0)
    fast_follower = Vehicle(1, 'main', 0, 0, 490, 28, 1)
    assert lane_change_candidate(car, 1, [car, fast_follower], config, True, True) is None
    assert lane_change_candidate(car, 1, [car], config, True, True) is not None
    in_work_zone = Vehicle(2, 'main', 0, 0, 700, 20, 1)
    assert lane_change_candidate(in_work_zone, 0, [in_work_zone], config, True) is None
    return 'passed'


def check_courtesy(config):
    """A follower yields once, then gets its own turn; no yielding without closure."""
    merger = Vehicle(10, 'main', 0, 0, lane_end(config) - 10, 5, 0)
    follower = Vehicle(11, 'main', 0, 0, lane_end(config) - 50, 20, 1)
    assert courtesy_requests([merger, follower], config, True) == {11: merger}
    assert courtesy_requests([merger, follower], config, True, {11}) == {}
    assert courtesy_requests([merger, follower], config, False) == {}
    return 'passed'


def check_taper(config):
    end = lane_end(config)
    assert config['taper_start_m'] < end < config['closure_start_m']
    remaining = config['lane_width_m'] * (config['closure_start_m'] - end) / (config['closure_start_m'] - config['taper_start_m'])
    assert abs(remaining - config['vehicle_width_m'] - 2 * config['taper_clearance_m']) < 1e-10
    start = config['merge_anticipation_m']
    values = []
    for fraction in (0, .25, .5, .8, .99):
        car = Vehicle(0, 'main', 0, 0, start + fraction * (end - start), 0, 0)
        values.append(merge_urgency(car, config, True))
        fast = Vehicle(1, 'main', 0, 0, car.x - 10, 28, 1)
        assert lane_change_candidate(car, 1, [car, fast], config, True, True) is None
    assert values == sorted(values) and values[0] == 0 and values[-1] > .98
    assert blocked(config, 0, end) and not blocked(config, 1, end)
    assert not blocked(config, 0, end, False)
    # Identical stopped-vehicle gaps: urgency changes the incentive, not safety.
    decisions = []
    for fraction in (0, .9):
        car = Vehicle(0, 'main', 0, 0, start + fraction * (end-start), 0, 0)
        lead = Vehicle(1, 'main', 0, 0, car.x + 7.5, 0, 1)
        decisions.append(lane_change_candidate(car, 1, [car, lead], config, True, True))
    assert decisions[0] is None and decisions[1] is not None
    stopped = Vehicle(10, 'main', 0, 0, end - 2, 0, 0)
    alongside = Vehicle(11, 'main', 0, 0, stopped.x - 5, 0, 1)
    assert courtesy_requests([stopped, alongside], config, True) == {}
    behind = Vehicle(12, 'main', 0, 0, stopped.x - 15, 0, 1)
    assert courtesy_requests([stopped, behind], config, True) == {12: stopped}
    return {'usable_end_m': end, 'geometry_and_increasing_urgency': 'passed',
            'unsafe_gap_rejected_at_all_urgencies': 'passed'}


def audit_run(config, mode, run):
    """Re-derive detector counts and safety facts from the raw trajectories."""
    assert run['metrics']['safety_interventions'] == 0
    counts = {(p, lane): 0 for p in config['detectors_m'] for lane in range(config['lanes'])}
    previous, occupancy = {}, {}
    for row in run['traces']:
        vid, lane, x = row['vehicle_id'], row['lane_id'], row['position_m']
        start = config['merge_position_m'] if row['origin'] == 'ramp' else 0
        old = previous.get(vid, start)
        assert x >= old - 1e-4, 'Vehicle moved backward'
        assert row['speed_mps'] >= 0
        if mode != 'open':
            assert not (lane == config['closed_lane']
                        and lane_end(config) - 1e-4 <= x < config['closure_end_m'])
        for p in config['detectors_m']:
            counts[(p, lane)] += int(old < p <= x)
        previous[vid] = x
        occupancy.setdefault((row['time_s'], lane), []).append(x)

    for positions in occupancy.values():
        positions.sort()
        assert all(b - a >= VEHICLE_LENGTH_M - 1e-3 for a, b in zip(positions, positions[1:])), \
            'Same-lane overlap'
    for (p, lane), count in counts.items():
        measured = sum(o['count'] for o in run['observations']
                       if o['position_m'] == p and o['lane_id'] == lane)
        assert count == measured, (p, lane, count, measured)

    safe_braking = config['lane_change_safe_braking_mps2']
    for lc in run['lane_changes']:
        assert abs(lc['to_lane'] - lc['from_lane']) == 1
        assert lc['target_follower_acceleration_after_mps2'] >= -safe_braking - 1e-4
        if lc['reason'] == 'closure_merge':
            # LMRS drivers may leave the closing lane as soon as they enter the road.
            earliest = 0 if config.get('lane_change_model') == 'lmrs' else config['merge_anticipation_m']
            assert earliest <= lc['position_m'] < config['closure_start_m']

    return {'conservation': 'passed every time step',
            'same_lane_overlap': 'none', 'negative_speed': 'none', 'closed_lane_violation': 'none',
            'detector_counts_by_lane': {f'{p}_lane_{lane}': n for (p, lane), n in counts.items()},
            'guard_interventions': run['metrics']['safety_interventions']}


def check_pulse_clears(config):
    """A finite arrival pulse must merge and exit; no vehicle stays trapped."""
    pulse = copy.deepcopy(config)
    pulse['demand'] = [{'start_s': 0, 'main_vph': 1800, 'ramp_vph': 300},
                       {'start_s': 120, 'main_vph': 0, 'ramp_vph': 0}]
    m = simulate(pulse, 'closure')['metrics']
    assert m['generated_vehicles'] == m['exited_vehicles'] == 70
    assert m['remaining_on_road'] == 0
    assert m['mandatory_merges'] > 0
    return m


def check_time_step(config, coarse_run):
    """Halve dt and report how the closure case changes (not forced to match)."""
    fine = copy.deepcopy(config)
    fine['dt_s'] /= 2
    fine_run = simulate(fine, 'closure')
    assert fine_run['metrics']['safety_interventions'] == 0
    keys = ['exited_vehicles', 'total_delay_vehicle_s', 'minimum_gap_m',
            'remaining_main_queue', 'remaining_ramp_queue', 'mandatory_merges']
    return {k: {f'dt_{config["dt_s"]}': coarse_run['metrics'][k],
                f'dt_{fine["dt_s"]}': fine_run['metrics'][k]} for k in keys}


def check_zero_demand(config):
    empty = copy.deepcopy(config)
    empty['duration_s'] = 60
    empty['demand'] = [{'start_s': 0, 'main_vph': 0, 'ramp_vph': 0}]
    run = simulate(empty)
    assert run['metrics']['generated_vehicles'] == run['metrics']['total_delay_vehicle_s'] == 0
    assert all(o['mean_speed_mps'] is None for o in run['observations'])
    return 'passed'


def check_overload(config):
    """Extreme demand must stay in boundary queues without unsafe insertions."""
    stress = copy.deepcopy(config)
    stress['duration_s'] = 120
    stress['demand'] = [{'start_s': 0, 'main_vph': 12000, 'ramp_vph': 1200}]
    m = simulate(stress)['metrics']
    assert m['remaining_main_queue'] > 0
    assert m['safety_interventions'] == 0
    return m


def check_newell(config):
    """Second model: the same audits with Newell's car-following law.

    Unit tests cover the trajectory shift and the triangular-diagram capacity.
    The full runs repeat the trajectory, detector and ramp audits for every
    mode, the finite-pulse test and the time-step comparison.
    """
    tests = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(NewellTests))
    assert tests.wasSuccessful()
    newell = copy.deepcopy(config)
    newell['car_following_model'] = 'newell'
    newell.pop('extra_scenarios', None)
    report = {'trajectory_shift_capacity_and_obstacle_tests': 'passed'}
    runs = {}
    for mode in ['open', 'closure', 'fixed', 'adaptive', 'adaptive_fault']:
        runs[mode] = simulate(newell, mode)
        assert runs[mode]['metrics']['car_following_model'] == 'newell'
        report[mode + '_audit'] = audit_run(newell, mode, runs[mode])
        audit_ramp_frames(runs[mode], newell)
    # Same arrivals and the same drivers as the IDM runs.
    idm = simulate(config, 'closure')
    assert idm['metrics']['car_following_model'] == 'idm'
    assert idm['drivers'] == runs['closure']['drivers']
    assert idm['metrics']['generated_vehicles'] == runs['closure']['metrics']['generated_vehicles']
    report['same_arrivals_and_drivers_as_idm'] = 'passed'
    pulse = check_pulse_clears(newell)
    report['finite_demand_pulse_clears'] = {k: pulse[k] for k in ('generated_vehicles', 'exited_vehicles')}
    report['closure_time_step_sensitivity'] = check_time_step(newell, runs['closure'])
    d = newell['driver_distribution']
    report['analytic_capacity_per_lane_vph_at_mean_parameters'] = round(triangular_capacity_vph(
        d['desired_speed']['mean'], d['headway']['mean'], d['min_gap']['mean'], VEHICLE_LENGTH_M), 1)
    return report


def check_lmrs(config):
    """Lane-change model LMRS: unit tests plus the same audits on full runs.

    Two parameter sets are audited: the paper's values, and the late-merge
    variant in which drivers react to the lane end only 208 m ahead. The
    two-lane late-merge case once stalled at the lane end and is kept as a
    regression test.
    """
    tests = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(LMRSTests))
    assert tests.wasSuccessful()
    report = {'desire_headway_gap_and_cooperation_tests': 'passed'}
    variants = {'paper_parameters': 'lmrs.json', 'late_merge': 'lmrs_late_merge.json'}
    for name, file in variants.items():
        lmrs = json.loads((ROOT / 'configs' / file).read_text(encoding='utf-8'))
        section = {}
        modes = ['open', 'closure', 'fixed', 'adaptive', 'adaptive_fault'] if name == 'paper_parameters' else ['closure']
        for mode in modes:
            run = simulate(lmrs, mode)
            assert run['metrics']['lane_change_model'] == 'lmrs'
            section[mode + '_audit'] = audit_run(lmrs, mode, run)
            audit_ramp_frames(run, lmrs)
            if mode == 'closure':
                closure_run = run
        pulse = check_pulse_clears(lmrs)
        section['finite_demand_pulse_clears'] = {k: pulse[k] for k in ('generated_vehicles', 'exited_vehicles')}
        section['closure_time_step_sensitivity'] = check_time_step(lmrs, closure_run)
        report[name] = section
    two_lane = json.loads((ROOT / 'configs' / 'two_lane.json').read_text(encoding='utf-8'))
    two_lane.update(lane_change_model='lmrs', lmrs=lmrs['lmrs'])
    m = simulate(two_lane, 'adaptive')['metrics']
    assert m['remaining_on_road'] < 20, 'Traffic stalled at the lane end'
    report['two_lane_late_merge_does_not_stall'] = {k: m[k] for k in (
        'generated_vehicles', 'exited_vehicles', 'remaining_on_road')}
    return report


def verify():
    """Run all checks and write results/freeway/verification.json."""
    from .test_drivers import DriverTests
    driver_tests = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(DriverTests))
    assert driver_tests.wasSuccessful()
    config = json.loads((ROOT / 'configs/default.json').read_text())
    report = {
        'equilibrium_free_motion_and_stop': check_idm_basics(),
        'taper_geometry_and_behavior': check_taper(config),
        'unsafe_merge_rejected_safe_merge_accepted_closed_target_rejected': check_lane_change_rules(config),
        'courtesy_request_and_yielding_vehicle_turn': check_courtesy(config),
    }
    runs = {}
    for mode in ['open', 'closure', 'fixed', 'adaptive', 'adaptive_fault']:
        runs[mode] = simulate(config, mode)
        report[mode + '_audit'] = audit_run(config, mode, runs[mode])
        report[mode + '_ramp_audit'] = audit_ramp_frames(runs[mode], config)
    ramp_tests = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(RampMotionTests))
    assert ramp_tests.wasSuccessful()
    report['ramp_motion_storage_and_clearing'] = 'passed'
    report['five_stage_loop'] = verify_tmc()
    report['finite_demand_pulse_clears_through_construction'] = check_pulse_clears(config)
    report['closure_time_step_sensitivity'] = check_time_step(config, runs['closure'])
    report['time_step_note'] = 'Lane/gap event timing is discrete; sensitivity is reported, not forced to match.'
    report['zero_demand_and_missing_measurements'] = check_zero_demand(config)
    report['overload_boundary_accounting'] = check_overload(config)
    report['second_model_newell'] = check_newell(config)
    report['lane_change_model_lmrs'] = check_lmrs(config)

    output = ROOT.parent / 'results/freeway'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'verification.json').write_text(json.dumps(report, indent=2))
    print('Freeway physical audits and timestep sensitivity passed.')
    return True
