"""Bounded forecast-assisted ramp meter; a project-defined teaching policy.

N_without_ramp = N_est + forecast(main_entries) - forecast(exits).
Desired rate = (target_road_vehicles - N_without_ramp) / horizon.
A soft ramp queue threshold can request faster service. Safe insertion still
belongs to the physical model and can delay an eligible release.

Mode 'alinea' is the published feedback meter ALINEA (Papageorgiou, Hadj-Salem &
Blosseville, 1991): r(k) = r(k-1) + K_R * (target - measured(k)), updated once per
new detector report and bounded to the same release rates. The original measures
occupancy downstream of the ramp; the loops here report no occupancy, so the
measured quantity is the estimated number of vehicles on the segment. The gain
converts the paper's 70 veh/h per percent occupancy (1% on three lanes over
1 km is about 4.3 vehicles, hence 16 veh/h per vehicle). A measured ramp queue
above the threshold overrides the meter with the fastest rate.
"""


class RampController:
    def __init__(self, config, mode, fixed_interval):
        self.c, self.mode, self.fixed = config, mode, fixed_interval
        self.last_release = None
        self.alinea_rate = 1 / fixed_interval        # veh/s, ALINEA's r(k-1)
        self.alinea_seen = None                      # end time of the last report used

    def decide(self, now, estimate, forecast):
        adaptive = self.mode in ('adaptive', 'adaptive_fault', 'alinea')
        needs_forecast = self.mode != 'alinea'
        fallback = adaptive and (estimate['quality_flag'] != 'ok' or (needs_forecast and forecast is None))
        interval = self.fixed
        projected, predicted_queue = None, None
        if self.mode in ('open', 'closure'):
            interval, reason = 0.0, 'unmetered'
        elif fallback:
            reason = 'fallback_fixed'
        elif not adaptive:
            reason = 'fixed_interval'
        elif self.mode == 'alinea':
            low, high = 1 / self.c['max_release_interval_s'], 1 / self.c['min_release_interval_s']
            if estimate['observation_end_s'] != self.alinea_seen:      # one update per new report
                self.alinea_seen = estimate['observation_end_s']
                gain = self.c.get('alinea_gain_vph_per_veh', 16) / 3600
                error = self.c['target_road_vehicles'] - estimate['road_vehicles']
                self.alinea_rate = max(low, min(high, self.alinea_rate + gain * error))
            rate, reason = self.alinea_rate, 'alinea_feedback'
            if estimate['ramp_queue'] > self.c['ramp_queue_threshold_veh']:
                rate, reason = high, 'ramp_queue_override'
            interval = 1 / rate
        else:
            h = self.c['forecast_horizon_s']
            counts = forecast['counts']
            if not self.c.get('use_forecast', True):
                # Ablation: same rule with every predicted count set to zero.
                counts = {k: 0 for k in counts}
            projected = max(0, estimate['road_vehicles'] + counts['main_entries'] - counts['exits'])
            rate = (self.c['target_road_vehicles'] - projected) / h
            rate = max(1 / self.c['max_release_interval_s'],
                       min(1 / self.c['min_release_interval_s'], rate))
            predicted_queue = max(0, estimate['ramp_queue'] + counts['ramp_arrivals'] - rate * h)
            reason = 'forecast_road_inventory'
            if predicted_queue > self.c['ramp_queue_threshold_veh']:
                needed = (estimate['ramp_queue'] + counts['ramp_arrivals']
                          - self.c['ramp_queue_threshold_veh']) / h
                rate = min(1 / self.c['min_release_interval_s'], max(rate, needed))
                reason = 'ramp_queue_relief'
            interval = 1 / rate
            predicted_queue = max(0, estimate['ramp_queue'] + counts['ramp_arrivals'] - rate * h)
        eligible = self.last_release is None or now - self.last_release >= interval - 1e-9
        return {'issue_time_s': now, 'apply_time_s': now, 'actuator_id': 'ramp',
                'action': 'permit' if eligible else 'hold', 'value': interval, 'units': 's',
                'reason': reason, 'fallback': fallback, 'quality_flag': estimate['quality_flag'],
                'estimated_road_vehicles': estimate['road_vehicles'],
                'estimated_ramp_queue': estimate['ramp_queue'],
                'forecast_road_without_ramp_veh': projected,
                'forecast_ramp_queue_veh': predicted_queue,
                'forecast_ramp_arrivals_veh': forecast['counts']['ramp_arrivals'] if forecast else None,
                'forecast_horizon_s': self.c['forecast_horizon_s'],
                'minimum_interval_s': self.c['min_release_interval_s'] if adaptive else interval,
                'maximum_interval_s': self.c['max_release_interval_s'] if adaptive else interval}

    def executed(self, now):
        self.last_release = now
