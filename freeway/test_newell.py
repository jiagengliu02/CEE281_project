"""Small standalone checks of Newell's car-following model (the second model).

Run from the project root:  python3 -m unittest freeway.test_newell
"""
import unittest

from .behavior import VEHICLE_LENGTH_M, Vehicle
from .newell import TrajectoryHistory, newell_position, triangular_capacity_vph

DT = 0.05
V0, TAU, S0 = 28.0, 1.5, 2.0
D = VEHICLE_LENGTH_M + S0          # Newell's space shift: leader length + standstill gap


def driver(vehicle_id, x, v=0.0):
    return Vehicle(vehicle_id, 'main', 0, 0, x, v, 1, desired_speed=V0, headway=TAU,
                   min_gap=S0, entry_speed=v)


def run_platoon(cars, steps, leader_speed=None):
    """Advance a single-lane platoon (front car first) and return all positions.

    leader_speed(t) prescribes the first car's speed; without it the first car
    is free and follows Newell's free-flow branch.
    """
    history = TrajectoryHistory(DT)
    positions = [[c.x for c in cars]]
    for step in range(steps):
        history.record(step, cars)
        new = []
        for i, car in enumerate(cars):
            if i == 0 and leader_speed is not None:
                new.append(car.x + leader_speed(step * DT) * DT)
                continue
            past = history.position(cars[i - 1].id, step + 1 - TAU / DT) if i else None
            new.append(newell_position(car, DT, past, VEHICLE_LENGTH_M))
        for car, x in zip(cars, new):
            car.v, car.x = (x - car.x) / DT, x
        positions.append(new)
    return positions


class NewellTests(unittest.TestCase):
    def test_follower_repeats_leader_shifted_by_tau_and_d(self):
        """After catching up, x_follower(t + tau) = x_leader(t) - d, through a stop and restart."""
        def leader_speed(t):                       # cruise, stand still, drive on
            return 20.0 if t < 12 else 0.0 if t < 18 else 15.0
        cars = [driver(0, 0.0, 20.0), driver(1, -100.0, V0)]
        positions = run_platoon(cars, round(40 / DT), leader_speed)
        shift = round(TAU / DT)
        caught_up = round(9 / DT)                  # the free follower closes the gap by about 7.9 s
        for k in range(caught_up, len(positions) - shift):
            self.assertAlmostEqual(positions[k + shift][1], positions[k][0] - D, places=6)
        # Never closer than the standstill gap, and never moving backward.
        self.assertTrue(all(lead - VEHICLE_LENGTH_M - follow >= S0 - 1e-6 for lead, follow in positions))
        self.assertTrue(all(b[1] >= a[1] for a, b in zip(positions, positions[1:])))

    def test_queue_discharges_at_triangular_capacity(self):
        """A standing queue leaves with headway tau + d / v0, the triangular-diagram capacity."""
        cars = [driver(i, -D * i) for i in range(10)]
        positions = run_platoon(cars, round(40 / DT))
        line = 50.0
        crossings = [next(k for k, row in enumerate(positions) if row[i] >= line) * DT
                     for i in range(len(cars))]
        headways = [b - a for a, b in zip(crossings, crossings[1:])]
        expected = TAU + D / V0
        for headway in headways:
            self.assertAlmostEqual(headway, expected, delta=DT + 1e-9)
        mean_flow = 3600 * (len(headways)) / (crossings[-1] - crossings[0])
        capacity = triangular_capacity_vph(V0, TAU, S0, VEHICLE_LENGTH_M)
        self.assertAlmostEqual(capacity, 3600 / expected)
        self.assertLess(abs(mean_flow - capacity) / capacity, 0.01)

    def test_stops_at_a_standing_obstacle(self):
        """A free car stops its front bumper s0 before a lane end and stays there."""
        car = driver(0, 0.0, V0)
        for _ in range(round(10 / DT)):
            x = newell_position(car, DT, obstacle_x=100.0)
            self.assertGreaterEqual(x, car.x)
            car.x = x
        self.assertAlmostEqual(car.x, 100.0 - S0)

    def test_close_cut_in_never_moves_the_follower_backward(self):
        """If a new leader appears closer than d, the follower waits; it does not reverse."""
        car = driver(0, 50.0, 20.0)
        self.assertEqual(newell_position(car, DT, leader_past_x=52.0, leader_length=VEHICLE_LENGTH_M), 50.0)

    def test_history_extends_back_before_entry_at_entry_speed(self):
        history = TrajectoryHistory(DT)
        car = driver(7, 250.0, 20.0)
        history.record(100, [car])
        self.assertAlmostEqual(history.position(7, 100 - 1.5 / DT), 250.0 - 20.0 * 1.5)
        car.x = 251.0
        history.record(101, [car])
        self.assertAlmostEqual(history.position(7, 100.5), 250.5)


if __name__ == '__main__':
    unittest.main()
