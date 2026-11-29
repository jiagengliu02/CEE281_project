"""Small standalone checks of the LMRS lane-change model.

Run from the project root:  python3 -m unittest freeway.test_lmrs
"""
import json
import unittest
from pathlib import Path

from .behavior import Vehicle, lane_end
from .lmrs import LMRS

CONFIG = json.loads((Path(__file__).parent / 'configs' / 'default.json').read_text(encoding='utf-8'))
END = lane_end(CONFIG)             # usable end of the closing lane 0 (about 558 m)


def car(vehicle_id, lane, x, v=0.0, **parameters):
    return Vehicle(vehicle_id, 'main', 0, 0, x, v, lane, **parameters)


def lanes_of(vehicles):
    out = {}
    for lane in range(CONFIG['lanes']):
        cars = sorted((c for c in vehicles if c.lane == lane), key=lambda c: c.x)
        out[lane] = ([c.x for c in cars], cars)
    return out


class LMRSTests(unittest.TestCase):
    def setUp(self):
        self.model = LMRS(CONFIG, closure=True)

    def test_headway_shortens_with_desire_and_relaxes_back(self):
        me = car(1, 1, 100, 20)                                  # normal headway 1.5 s
        self.assertAlmostEqual(self.model.headway_at_desire(me, 0.0), 1.5)
        self.assertAlmostEqual(self.model.headway_at_desire(me, 1.0), 0.56)
        self.assertAlmostEqual(self.model.headway_at_desire(me, 0.5), 0.5 * 0.56 + 0.5 * 1.5)
        self.model.start_relaxation(me, None, 1.0)
        self.assertAlmostEqual(self.model.current_headway(me), 0.56)
        self.assertAlmostEqual(self.model.headway_at_desire(me, 0.0), 0.56)   # never longer than now
        dt = 0.05
        for _ in range(round(25 / dt)):                          # one relaxation time tau
            self.model.relax([me], dt)
        remaining = (1.5 - self.model.current_headway(me)) / (1.5 - 0.56)
        self.assertAlmostEqual(remaining, (1 - dt / 25) ** round(25 / dt), places=9)
        self.assertTrue(0.36 < remaining < 0.37)                 # about 1/e of the gap is left

    def test_route_desire_grows_toward_the_lane_end(self):
        standing = car(1, 0, END - 295 / 2, 0.0)                 # distance rule: half of x0 left
        self.assertAlmostEqual(self.model.route_desire(standing, 0), 0.5)
        fast = car(2, 0, END - 400, 28.0)                        # time rule: 400 m at 28 m/s
        self.assertAlmostEqual(self.model.route_desire(fast, 0), 1 - (400 / 28) / 43)
        self.assertEqual(self.model.route_desire(fast, 1), 0.0)
        self.assertGreater(self.model.route_desire_toward(fast, 1), 0)      # leave the closing lane
        beside = car(3, 1, END - 400, 28.0)
        self.assertLess(self.model.route_desire_toward(beside, 0), 0)       # do not enter it
        self.assertEqual(LMRS(CONFIG, closure=False).route_desire(fast, 0), 0.0)

    def test_anticipation_speed_weights_a_leader_by_distance(self):
        me = car(1, 1, 100, 25, desired_speed=30)
        lead = car(2, 1, 100 + 5 + 295 / 2, 10)                  # gap of x0 / 2
        speed = self.model.anticipation_speed(me, 1, lanes_of([me, lead]))
        self.assertAlmostEqual(speed, 0.5 * 10 + 0.5 * 30)
        self.assertEqual(self.model.anticipation_speed(me, 2, lanes_of([me, lead])), 30)

    def test_strong_route_desire_ignores_a_speed_loss(self):
        me = car(1, 0, END - 40, 5.0)                            # 40 m before the lane end
        slow = car(2, 1, END - 20, 1.0)                          # the open lane is slower
        d_route = self.model.route_desire_toward(me, 1)
        self.assertGreaterEqual(d_route, self.model.d_coop)
        total = self.model.total_desire(me, 1, lanes_of([me, slow]), self.model.anticipation_speed(
            me, 0, lanes_of([me, slow])))
        self.assertAlmostEqual(total, d_route)
        work_zone = car(3, 1, END + 50, 20.0)                    # beside the closed section
        self.assertEqual(self.model.total_desire(work_zone, 0, lanes_of([work_zone]), 20.0), float('-inf'))

    def test_higher_desire_accepts_a_tighter_gap(self):
        me = car(1, 0, 400, 20.0)
        follower = car(2, 1, 400 - 5 - 16, 20.0)                 # 16 m behind the mover's rear
        vehicles = [me, follower]
        self.assertIsNone(self.model.gap_accepted(me, 1, 0.40, vehicles))
        self.assertIsNotNone(self.model.gap_accepted(me, 1, 1.00, vehicles))
        alongside = car(3, 1, 398, 20.0)                         # overlaps the mover: never accepted
        self.assertIsNone(self.model.gap_accepted(me, 1, 1.00, [me, alongside]))

    def test_cooperation_asks_the_first_follower_that_can_stop_behind(self):
        merger = car(1, 0, END - 2.0, 0.0)                       # standing at the lane end
        alongside = car(2, 1, merger.x - 3, 0.0)                 # overlaps the merger
        too_close = car(3, 1, merger.x - 5 - 0.5, 0.0)           # 0.5 m behind its rear, less than s0
        behind = car(4, 1, merger.x - 5 - 8, 3.0)
        self.model.desire = {1: (1, 0.95)}
        _, coop = self.model.interactions([merger, alongside, too_close, behind])
        self.assertEqual(list(coop), [4])
        self.assertGreaterEqual(self.model.following(behind, merger, 1), -behind.comfortable_braking)
        self.model.desire = {1: (1, 0.60)}                       # synchronised only: nobody yields
        sync, coop = self.model.interactions([merger, alongside, too_close, behind])
        self.assertEqual(coop, {})
        self.assertEqual(sync, {})                               # no leader ahead in the target lane


if __name__ == '__main__':
    unittest.main()
