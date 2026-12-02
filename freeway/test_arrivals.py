"""Arrival-process checks: uniform default, Poisson rate, reproducibility and pairing.

Run from the project root: python -m freeway.test_arrivals
"""
import copy
import json
import math
from pathlib import Path
import random
import unittest
from .model import FreewaySimulation, next_poisson_arrival, validate

CONFIG = json.loads((Path(__file__).parent / 'configs/default.json').read_text())


def poisson(config, seed=None):
    c = copy.deepcopy(config)
    c['arrival_process'] = 'poisson'
    if seed is not None:
        c['driver_distribution']['seed'] = seed
    return c


def requests(config, mode='closure', until=600):
    """(step time, origin, queue, vehicle_id) for every boundary request up to `until`."""
    sim = FreewaySimulation(config, mode)
    rows = []
    for step in range(round(until / sim.dt)):
        t = round(step * sim.dt, 8)
        sizes = {q: len(v) for q, v in sim.queues.items()}
        sim.generate_arrivals(t)
        for q, v in sim.queues.items():
            rows += [(t, 'ramp' if q == 'ramp' else 'main', q, vid) for _, vid in v[sizes[q]:]]
    return rows


class ArrivalTests(unittest.TestCase):
    def test_uniform_is_default_and_evenly_spaced(self):
        rows = requests(CONFIG)
        ramp = [t for t, o, _, _ in rows if o == 'ramp']
        peak = [b - a for a, b in zip(ramp, ramp[1:]) if 250 <= a and b < 470]
        # 450 veh/h -> one ramp request every 8 s, to within one 0.05 s step.
        self.assertTrue(peak and all(abs(h - 8) <= 0.05 + 1e-9 for h in peak))
        self.assertEqual(FreewaySimulation(CONFIG, 'closure').arrival_process, 'uniform')

    def test_poisson_rate_and_headways(self):
        c = poisson(CONFIG)
        c['demand'] = [{'start_s': 0, 'main_vph': 3600, 'ramp_vph': 900}]
        rng = random.Random(1)
        t, gaps = 0.0, []
        while len(gaps) < 20000:
            nxt = next_poisson_arrival(c, 'main', t, rng)
            gaps.append(nxt - t)
            t = nxt
        mean = sum(gaps) / len(gaps)
        var = sum((g - mean) ** 2 for g in gaps) / len(gaps)
        self.assertAlmostEqual(mean, 1.0, delta=0.03)                 # 3600 veh/h -> 1 s
        self.assertAlmostEqual(math.sqrt(var) / mean, 1.0, delta=0.05)  # exponential: CV = 1
        long_share = sum(g >= 3.5 for g in gaps) / len(gaps)
        self.assertAlmostEqual(long_share, math.exp(-3.5), delta=0.01)

    def test_poisson_counts_follow_demand_periods(self):
        totals = {'main': [], 'ramp': []}
        for seed in range(40):
            rows = requests(poisson(CONFIG, seed))
            for origin in totals:
                totals[origin].append(sum(o == origin for _, o, _, _ in rows))
        # Expected counts from the piecewise demand table (default: 380 main, 60 ramp).
        for origin, expected in (('main', 380), ('ramp', 60)):
            mean = sum(totals[origin]) / len(totals[origin])
            self.assertAlmostEqual(mean, expected, delta=4 * math.sqrt(expected / 40))
            self.assertGreater(len(set(totals[origin])), 5)           # counts really vary

    def test_zero_demand_tail_stops_arrivals(self):
        c = poisson(CONFIG)
        c['demand'].append({'start_s': 600, 'main_vph': 0, 'ramp_vph': 0})
        c['duration_s'] = 900
        self.assertTrue(all(t < 600 for t, *_ in requests(c, until=900)))

    def test_poisson_is_reproducible_and_paired_across_modes(self):
        c = poisson(CONFIG, 11)
        first = requests(c, 'closure')
        self.assertEqual(first, requests(c, 'adaptive'))              # same cohort for both policies
        self.assertEqual(first, requests(c, 'closure'))
        self.assertNotEqual(first, requests(poisson(CONFIG, 12)))
        lanes = {q for _, o, q, _ in first if o == 'main'}
        self.assertEqual(lanes, {f'main_{i}' for i in range(CONFIG['lanes'])})

    def test_full_poisson_run_conserves_vehicles(self):
        for mode in ('closure', 'adaptive'):
            sim = FreewaySimulation(poisson(CONFIG, 281), mode)
            metrics = sim.run()
            m = metrics.get('metrics', metrics)
            self.assertEqual(m['arrival_process'], 'poisson')
            self.assertEqual(m['generated_vehicles'],
                             m['exited_vehicles'] + m['remaining_on_road']
                             + m['remaining_main_queue'] + m['remaining_ramp_queue'])

    def test_validation(self):
        for key, value in (('arrival_process', 'gaussian'), ('arrival_seed', 1.5)):
            bad = copy.deepcopy(CONFIG)
            bad[key] = value
            with self.assertRaises(ValueError):
                validate(bad)


if __name__ == '__main__':
    unittest.main()
