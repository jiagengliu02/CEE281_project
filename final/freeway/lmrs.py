"""LMRS lane-change model: Lane change Model with Relaxation and Synchronization.

Schakel, Knoop & van Arem (2012), Transportation Research Record 2316, 47-57.

Each driver has one number per neighbouring lane, the lane-change desire d:

    d = d_route + theta * d_speed

    d_route  grows from 0 to 1 as the end of a closing lane approaches
    d_speed  is the anticipated speed gain on the other lane, divided by v_gain
    theta    switches the speed incentive off when it fights a strong route need

What the driver does depends on how large d is:

    d < d_free             stay
    d_free <= d < d_sync   free lane change: move if the gap is acceptable
    d_sync <= d < d_coop   synchronise: also follow the leader in the target lane
    d >= d_coop            cooperative: the follower in the target lane also opens a gap

A larger desire accepts harder braking (up to b * d) and a shorter headway
(from T down to T_min). After a lane change the shortened headway relaxes back
to the driver's normal T with time constant tau.

Declared differences from the paper: no keep-right bias and no ban on passing
on the right (US freeway); the car-following model stays IDM rather than IDM+;
lane changes are instantaneous with the project's cooldown instead of taking
3 s; a new headway is the smaller of the current one and T(d).
"""
import bisect

from .behavior import blocked, lane_end, lane_neighbors, raw_acceleration

# Calibrated values from Table 1 of the paper (SI units).
DEFAULTS = {
    'x0_m': 295.0,             # look-ahead distance
    't0_s': 43.0,              # look-ahead time
    'v_gain_mps': 69.6 / 3.6,  # speed gain that gives full desire
    'd_free': 0.365,
    'd_sync': 0.577,
    'd_coop': 0.788,
    't_min_s': 0.56,           # headway accepted at full desire
    'tau_s': 25.0,             # relaxation time of the headway
}


class LMRS:
    def __init__(self, config, closure):
        self.c, self.closure = config, closure
        p = {**DEFAULTS, **config.get('lmrs', {})}
        self.x0, self.t0, self.v_gain = p['x0_m'], p['t0_s'], p['v_gain_mps']
        self.d_free, self.d_sync, self.d_coop = p['d_free'], p['d_sync'], p['d_coop']
        self.t_min, self.tau = p['t_min_s'], p['tau_s']
        self.desire = {}     # vehicle id -> (target lane, desire), from the latest evaluation
        self.headway = {}    # vehicle id -> current headway T while it is relaxing

    # ------------------------------------------------------------ headway relaxation

    def current_headway(self, car):
        return self.headway.get(car.id, car.headway)

    def headway_at_desire(self, car, d):
        """Eq. 13: T(d) = d * T_min + (1 - d) * T, never longer than the current headway."""
        d = min(max(d, 0.0), 1.0)
        shortened = d * min(self.t_min, car.headway) + (1 - d) * car.headway
        return min(self.current_headway(car), shortened)

    def relax(self, vehicles, dt):
        """Eq. 14: T(t) = T(t - dt) + (T_normal - T(t - dt)) * dt / tau."""
        for car in vehicles:
            if car.id in self.headway:
                self.headway[car.id] += (car.headway - self.headway[car.id]) * dt / self.tau

    def acceleration(self, car, lead, lane, headway=None):
        """Car-following acceleration with the driver's current (or a given) headway."""
        if headway is None:
            headway = self.current_headway(car)
        return raw_acceleration(car, lead, lane, self.c, self.closure, headway=headway)

    # ------------------------------------------------------------ desire

    def route_desire(self, car, lane):
        """Eq. 8 with one lane change needed: how badly `lane` must be left."""
        if not self.closure or lane != self.c['closed_lane'] or car.x >= lane_end(self.c):
            return 0.0
        remaining = lane_end(self.c) - car.x
        time_left = remaining / car.v if car.v > 0 else float('inf')
        return max(1 - remaining / self.x0, 1 - time_left / self.t0, 0.0)

    def route_desire_toward(self, car, target):
        """Eq. 9: positive to leave a closing lane, negative to enter one."""
        here, there = self.route_desire(car, car.lane), self.route_desire(car, target)
        if there < here:
            return here
        if there > here:
            return -there
        return 0.0

    def anticipation_speed(self, car, lane, lanes):
        """Eq. 4-5: the speed the driver expects on `lane`.

        Every leader closer than x0 counts, the nearer the stronger. Vehicles
        in the lanes beside `lane` that are about to move into it (desire at
        least d_coop) count too, except those in the driver's own lane.
        """
        speed = car.desired_speed
        for source in (lane - 1, lane, lane + 1):
            if source not in lanes or (source != lane and source == car.lane):
                continue
            xs, cars = lanes[source]
            for other in cars[bisect.bisect_right(xs, car.x):]:
                gap = max(0.0, other.x - other.length - car.x)
                if gap >= self.x0:
                    break
                if other is car:
                    continue
                if source != lane:
                    target, desire = self.desire.get(other.id, (None, 0.0))
                    if target != lane or desire < self.d_coop:
                        continue
                weight = gap / self.x0
                speed = min(speed, (1 - weight) * other.v + weight * car.desired_speed)
        return speed

    def total_desire(self, car, target, lanes, speed_here):
        """Eq. 1 and 11: d = d_route + theta * d_speed for a move to `target`."""
        if target not in lanes or blocked(self.c, target, car.x, self.closure):
            return float('-inf')
        d_route = self.route_desire_toward(car, target)
        gain = (car.max_accel - max(car.a, 0.0)) / car.max_accel       # Eq. 6: less desire while accelerating
        d_speed = gain * (self.anticipation_speed(car, target, lanes) - speed_here) / self.v_gain
        theta = 1.0
        if d_route * d_speed < 0:
            if abs(d_route) >= self.d_coop:
                theta = 0.0
            elif abs(d_route) > self.d_sync:
                theta = (self.d_coop - abs(d_route)) / (self.d_coop - self.d_sync)
        return d_route + theta * d_speed

    def evaluate(self, vehicles, may_change):
        """Store every driver's strongest positive desire as {id: (target lane, desire)}."""
        lanes = {}
        for lane in range(self.c['lanes']):
            cars = sorted((c for c in vehicles if c.lane == lane), key=lambda c: c.x)
            lanes[lane] = ([c.x for c in cars], cars)
        desire = {}
        for car in vehicles:
            if not may_change(car):
                continue
            speed_here = self.anticipation_speed(car, car.lane, lanes)
            d, target = max((self.total_desire(car, t, lanes, speed_here), t)
                            for t in (car.lane - 1, car.lane + 1))
            if d > 0:
                desire[car.id] = (target, d)
        self.desire = desire

    # ------------------------------------------------------------ gap acceptance

    def gap_accepted(self, car, target, d, vehicles):
        """Eq. 12: the mover and its new follower may brake at most b * d.

        Both accelerations use the headway shortened by the mover's desire.
        Returns (new follower, mover acceleration, follower acceleration) or None.
        """
        new_lead, new_follow = lane_neighbors(vehicles, target, car.x, car)
        # The space must be free. No fixed clearance is added, as in the paper:
        # a gap that is too tight fails the braking test below, and a follower
        # that cooperates stops exactly one standstill gap behind the mover.
        if new_lead and new_lead.x - new_lead.length - car.x <= 0:
            return None
        if new_follow and car.x - car.length - new_follow.x <= 0:
            return None
        limit = -car.comfortable_braking * min(d, 1.0)
        mover = self.acceleration(car, new_lead, target, self.headway_at_desire(car, d))
        follower = 0.0
        if new_follow:
            follower = self.acceleration(new_follow, car, target, self.headway_at_desire(new_follow, d))
        if mover < limit or follower < limit:
            return None
        return new_follow, mover, follower

    def start_relaxation(self, car, new_follow, d):
        """At the lane change, the mover and its new follower take the shortened headway."""
        for vehicle in (car, new_follow):
            if vehicle is not None:
                self.headway[vehicle.id] = self.headway_at_desire(vehicle, d)
        self.desire.pop(car.id, None)

    # ------------------------------------------------------------ synchronisation and cooperation

    def interactions(self, vehicles):
        """Who adapts speed to a vehicle in the next lane during this step.

        sync: {id: leader in the target lane}       for desire >= d_sync
        coop: {follower id: [vehicles wanting in]}  for desire >= d_coop
        The cooperating follower is the first vehicle in the target lane that
        is at least its own standstill gap behind the lane changer. A vehicle
        alongside, or too close to stop behind it, drives on and leaves the
        gap to the next one; otherwise two standing vehicles could block each
        other at the lane end.
        """
        by_id = {c.id: c for c in vehicles}
        sync, coop = {}, {}
        for vehicle_id, (target, d) in self.desire.items():
            car = by_id.get(vehicle_id)
            if car is None or d < self.d_sync:
                continue
            lead, _ = lane_neighbors(vehicles, target, car.x, car)
            if lead:
                sync[vehicle_id] = lead
            if d >= self.d_coop:
                behind = [c for c in vehicles
                          if c.lane == target and c.x <= car.x - car.length - c.min_gap]
                if behind:
                    coop.setdefault(max(behind, key=lambda c: c.x).id, []).append(car)
        return sync, coop

    def following(self, car, other, lane):
        """Eq. 15: follow `other` as if it were the leader, braking at most b."""
        return max(-car.comfortable_braking, self.acceleration(car, other, lane))
