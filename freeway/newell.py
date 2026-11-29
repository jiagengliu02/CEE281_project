"""Newell's simplified car-following model, used as a second model beside IDM.

Newell (2002): a follower repeats its leader's trajectory, shifted by tau in
time and by d in space,

    x_n(t + tau) = x_{n-1}(t) - d_n        (congested)
    x_n(t + dt)  = x_n(t) + v0 * dt        (free flow)

and takes whichever is further back. Here tau is the driver's time headway T
and d_n = leader length + the driver's standstill gap s0, so both models read
the same per-driver parameters. Acceleration and braking are unbounded, as in
the original model; max_accel and comfortable_braking are not used.
"""


class TrajectoryHistory:
    """Past positions of every vehicle on the road, to look up x(t - tau)."""

    def __init__(self, dt):
        self.dt = dt
        self.tracks = {}

    def record(self, step, vehicles):
        """Store each vehicle's position at the start of this step."""
        for car in vehicles:
            track = self.tracks.get(car.id)
            if track is None:
                track = self.tracks[car.id] = {'first_step': step, 'x': [],
                                               'entry_speed': car.entry_speed}
            track['x'].append(car.x)

    def position(self, vehicle_id, step):
        """Position at a (possibly fractional) past step.

        Between samples the position is interpolated linearly. Before the
        vehicle entered the road it is extended backward at its entry speed,
        as if it had been cruising toward its entry point.
        """
        track = self.tracks[vehicle_id]
        k = step - track['first_step']
        xs = track['x']
        if k <= 0:
            return xs[0] + k * self.dt * track['entry_speed']
        i = int(k)
        if i >= len(xs) - 1:
            return xs[-1]
        return xs[i] + (k - i) * (xs[i + 1] - xs[i])


def newell_position(car, dt, leader_past_x=None, leader_length=0.0, obstacle_x=None):
    """New front-bumper position of `car` after one step of Newell's model.

    leader_past_x is the leader's front-bumper position one headway before the
    new time, x_lead(t + dt - tau). obstacle_x is a standing obstacle such as
    the end of a closing lane. A vehicle never moves backward.
    """
    limit = car.x + car.desired_speed * dt
    if leader_past_x is not None:
        limit = min(limit, leader_past_x - leader_length - car.min_gap)
    if obstacle_x is not None:
        limit = min(limit, obstacle_x - car.min_gap)
    return max(car.x, limit)


def triangular_capacity_vph(desired_speed, headway, min_gap, vehicle_length):
    """Capacity of the triangular fundamental diagram implied by Newell's model."""
    return 3600 * desired_speed / (desired_speed * headway + min_gap + vehicle_length)
