# Freeway and Ramp Environment

This branch owns the existing three-lane IDM model, ramp entry, work-zone merging, and detector outputs. It includes a five-stage forecast-assisted ramp TMC alongside fixed and unmetered baselines.

Run from the project root:

```bash
python3 run.py freeway
python3 run.py check freeway
open results/freeway/viewer.html
```

The viewer has five modes: forecast-assisted metering, adaptive metering with detector faults, and the three original baselines: Open road, Closure with an unmetered ramp, and Closure with fixed ramp metering. Compare the two closure cases to isolate ramp-control effects. Use Play, the time slider, and Watch a merge to inspect motion. Charts include trajectories, queues, detector flow, and speed. The intersection uses a different queue model and is documented in `intersection/README.md`.

## Freeway environment

The current freeway has three lanes. The left lane tapers from 500 to 650 m and is fully closed from 650 to 850 m, creating a three-to-two-lane merging bottleneck. There is no desired-speed reduction zone: slowing emerges from car following, merging, and queuing.

Five paired runs use identical arrivals, driver identities, IDM parameters, and initially empty roads:

- `open`: no work zone; all three lanes open; ramp vehicles enter whenever the gap rules permit.
- `closure`: left-lane closure; unmetered ramp.
- `fixed`: the same closure; at least 12 seconds between successful ramp releases.
- `adaptive`: the same closure; measured boundary counters and EMA forecasts set a 3–20 s release interval.
- `adaptive_fault`: identical adaptive policy and demand, with missing reports at 300–360 s and 45 s delivery delays at 420–480 s (fault windows use interval end times).

Vehicle identity is assigned at arrival, and desired speed follows from that identity. Differences in insertion order therefore do not change driver parameters.

Default demand is total mainline demand across all lanes: 1800 mainline + 300 ramp veh/h from 0–240 s; 3000 + 450 from 240–480 s; 1800 + 300 from 480–600 s. Mainline arrivals rotate across lane-entry queues.

## Vehicle motion: IDM

Position is the front-bumper location in meters; speed is in m/s. Net gap is the distance from the preceding vehicle rear to the following vehicle front. Vehicle length is 5 m. Each driver receives five independent truncated-Gaussian parameters at demand arrival, held fixed throughout mainline driving. The configuration's `driver_distribution.seed` and vehicle ID determine reproducible draws, independent of control mode or entry timing.

| Vehicle attribute | Mean | Standard deviation | Bounds | Units |
| --- | ---: | ---: | --- | --- |
| desired_speed | 28 | 2 | 22–34 | m/s |
| headway | 1.5 | 0.2 | 0.9–2.1 | s |
| max_accel | 1.2 | 0.2 | 0.6–1.8 | m/s² |
| comfortable_braking | 2 | 0.3 | 1.1–2.9 | m/s² |
| min_gap | 2 | 0.3 | 1.1–2.9 | m |

Out-of-range draws are rejected and resampled, not clipped. These distributions are teaching assumptions, not calibrated driver populations. Edit `driver_distribution` in the configuration to change means, standard deviations, bounds or seed; `std: 0` gives a constant. Each run exports `drivers.csv`, including drivers still waiting at the boundary. Legacy configurations without this section retain the former five speed classes and constant remaining parameters. `desired_speed_mps` and `speed_variation_mps` no longer select driver speeds when this section is present. The separate low-speed ramp IDM retains its existing fixed parameters; ramp-origin drivers receive their assigned random parameters upon mainline handoff.

```text
s* = s0 + max(0, v T + v (v - v_leader) / (2 sqrt(a b)))
acceleration = a [1 - (v / v0)^4 - (s* / s)^2]
```

Vehicles follow the leader in their current lane. All longitudinal accelerations are calculated from the same time snapshot before motion is updated. Ballistic integration handles stopping within a timestep to prevent negative speeds. Acceleration is additionally bounded to [-6, driver.max_accel] m/s², an explicit assumption of this prototype.

## How the work zone creates a bottleneck

Lane IDs are 0 = left, 1 = center, and 2 = right. Calling the left lane a passing lane does not imply a complete model of traffic law or passing-lane behavior.

1. After 350 m, drivers in lane 0 seek a merge into lane 1. Urgency grows linearly with distance toward the usable lane end; a quadratic urgency bonus (up to 2 m/s²) increases the lane-change incentive. At urgency 0.8, a safe merge can bypass the incentive threshold.
2. The work-zone boundary slopes across lane 0 from 500 to 650 m. With a 3.6 m lane, 1.8 m vehicle width and 0.2 m margin on each side, the remaining corridor becomes too narrow at 558.33 m. This conservative usable lane end is the stationary IDM obstacle; unmerged vehicles stop before it, rather than entering the narrowing area without adequate room.
3. Courtesy requests begin at urgency 0.35. Courtesy braking increases with urgency up to the existing 2 m/s² bound. A follower already alongside the merger is allowed to pass instead of being held in an unusable gap. Actual leader braking still takes precedence, and front/rear gap and unclipped IDM braking checks remain mandatory at every urgency.
4. Lane 0 is unavailable from the usable lane end through the work zone. A vehicle can return only when its entire body is beyond the closure.

This remains a discrete-lane model. The viewer draws a triangular taper and places closing-lane vehicles within the remaining corridor. Animated departing vehicles are kept clear of the taper visually. These lateral positions are display-only, not continuous steering or a two-dimensional collision model. Geometry, urgency thresholds, and courtesy strength are uncalibrated teaching assumptions. Configurations without `taper_start_m` retain the original abrupt lane-end behavior.

Low demand may produce little slowing. At higher demand, merging disturbances reduce effective discharge and queues extend upstream. Compare the open-road and closure cases under identical demand to identify this effect.

## Second car-following model: Newell

Setting `"car_following_model": "newell"` in a configuration replaces IDM on the mainline with Newell's simplified car-following model (Newell 2002). The default is `"idm"`; configurations without the key behave exactly as before.

```text
x_n(t + dt) = max( x_n(t),  min( x_n(t) + v0 dt,   x_lead(t + dt - tau) - d ) )
tau = the driver's time headway T          d = leader length (5 m) + the driver's standstill gap s0
```

A follower repeats its leader's trajectory shifted by tau in time and d in space; in free flow it drives at its desired speed. Speed is the distance covered in a step divided by `dt`. There are no acceleration or braking bounds, as in the original model, so `max_accel` and `comfortable_braking` are unused and `strongest_braking_mps2` is not meaningful for Newell runs. The implied fundamental diagram is triangular with capacity `v0 / (v0 tau + d)` per lane: 2,057 veh/h at the mean parameters, against 1,772 veh/h for the IDM equilibrium.

What stays the same in a Newell run: road, work zone, demand, arrival times, driver draws (`drivers.csv` is identical), detectors, estimator, forecasts and ramp controller. The lane end is the same standing obstacle. Lane-change, courtesy and entry-gap decisions keep their rules and still score gaps with the IDM acceleration function; this keeps the comparison to one changed component, and is a declared assumption. The 200 m ramp approach road keeps its low-speed IDM. A leader that has just entered the road is extended backward at its entry speed to supply its position one headway earlier.

```bash
python3 run.py freeway --config freeway/configs/newell.json --output results/freeway_newell
python3 tools/freeway_studies/compare_models.py        # IDM vs Newell tables and results/figures/fig6, fig7; about four minutes
python3 -m unittest freeway.test_newell
```

`python3 run.py check freeway` also audits the Newell runs (section `second_model_newell` of `verification.json`). Result tables are in `results/model_comparison/report.md`; the interpretation is in the final report.

## Lane-change model option: LMRS

Setting `"lane_change_model": "lmrs"` replaces the MOBIL-style rule and the courtesy yielding described below with LMRS, the Lane change Model with Relaxation and Synchronization (Schakel, Knoop & van Arem 2012). The default is `"mobil"`; configurations without the key behave exactly as before. LMRS needs an acceleration-based car-following model, so it runs with IDM and is rejected with Newell.

Each driver has one lane-change desire per neighbouring lane:

```text
d = d_route + theta * d_speed
d_route = max(1 - x / x0, 1 - t / t0, 0)       x, t: distance and time left to the lane end (closing lane only)
d_speed = a_gain * (v_ant_target - v_ant_here) / v_gain
theta   = 0..1, switches the speed incentive off when it opposes a strong route desire
```

`v_ant` is the anticipated speed of a lane: the driver's desired speed, lowered by every leader within `x0`, the nearer the stronger. `a_gain = (a - max(acceleration, 0)) / a` lowers the speed incentive while the vehicle is accelerating. Entering the closing lane has the negative of its route desire.

| Desire | What the driver does |
|---|---|
| below `d_free` = 0.365 | stays |
| 0.365 to 0.577 | free lane change, if the gap is accepted |
| 0.577 to 0.788 (`d_sync`) | also synchronises: follows the leader in the target lane, braking at most `b` |
| 0.788 and above (`d_coop`) | cooperative: the follower in the target lane also opens a gap, braking at most `b` |

A gap is accepted when the mover and its new follower would each brake no harder than `b * d`, computed with a headway shortened by desire, `T(d) = d * T_min + (1 - d) * T`. At the lane change both take that shortened headway, which then relaxes back to the driver's normal `T` with time constant `tau`. Parameters are the paper's calibrated values (`x0` 295 m, `t0` 43 s, `v_gain` 69.6 km/h, `T_min` 0.56 s, `tau` 25 s) and can be overridden in a `"lmrs": {...}` block.

Declared differences from the paper:

- No keep-right bias and no restriction on passing on the right.
- Car following stays IDM rather than IDM+, with the project's per-driver parameters.
- A lane change is instantaneous with the existing 5 s cooldown; the paper uses a 3 s manoeuvre.
- A new headway is the smaller of the current one and `T(d)`.
- The cooperating follower is the first vehicle in the target lane at least its own standstill gap behind the lane changer. A vehicle alongside or closer drives on. Without this, two standing vehicles blocked each other at the lane end in testing.
- No fixed clearance is added to gap acceptance beyond free space; the braking test rejects tight gaps.
- The ramp handoff rule at 250 m is unchanged.

With the paper's look-ahead of 43 s, a vehicle entering the closing lane at 28 m/s is about 20 s from the lane end and already wants to leave it, so most merges happen in the first 100 m of this 1 km road. `lmrs_late_merge.json` sets `x0` to 208 m and `t0` to 7.4 s, the same anticipation distance as the MOBIL-style rule, to separate the effect of where drivers merge from the effect of the decision rule.

```bash
python3 run.py freeway --config freeway/configs/lmrs.json --output results/freeway_lmrs
python3 tools/freeway_studies/compare_lane_change.py   # MOBIL-style rule vs LMRS tables and results/figures/fig8, fig9; about ten minutes
python3 -m unittest freeway.test_lmrs
```

`python3 run.py check freeway` also audits LMRS runs (section `lane_change_model_lmrs` of `verification.json`). LMRS runs add a `desire` column to `lane_changes.csv`; `yield_log.csv` then records cooperation.

## Lane changing: a simplified MOBIL-inspired rule

Lane changes are assessed every 0.2 s. Voluntary changes consider the driver acceleration gain and changes to affected followers, with a politeness weight of 0.2, an incentive threshold of 0.25 m/s², and a 0.15 m/s² right-lane bias. A driver waits at least 5 s between lane changes.

High-urgency work-zone merges can bypass the incentive threshold but not the safety checks. Front and rear net gaps must be at least 1.5 m. The raw IDM accelerations of both the merging driver and the target-lane follower must be no lower than -3 m/s². Safety checks use unclipped accelerations so a braking cap cannot conceal an unsafe gap.

Vehicles approaching the closure are considered first, then from downstream to upstream. Lane occupancy updates after every accepted move, preventing several vehicles from claiming the same old gap. Only adjacent-lane changes are allowed.

The rule borrows from MOBIL but adds project-specific work-zone priorities, exclusion areas, and keep-right assumptions. It is not a calibrated implementation of the complete original MOBIL model. There is no continuous lateral dynamics, reaction delay, communication, or CAV control.

A simplified alternating-yield rule lets the foremost closing-lane vehicle request space from a target-lane follower. The requested courtesy braking is scaled by urgency and limited to 2 m/s² with a 4 m extra gap buffer; stronger braking required by the actual leader is retained. After yielding to one merging vehicle, that follower receives its own passage opportunity. This is an uncalibrated behavioral assumption, not part of the original MOBIL specification.

A lane change instantly changes `lane_id`. Smooth lateral movement in the viewer is a display effect and cannot support collision-risk analysis.

## Ramp entry, observations, and metrics

The ramp is a 200 m single-lane IDM road with a desired speed of 12 m/s, entering lane 2 at 250 m. Vehicles enter the ramp at rest, follow their leader and slow at the downstream metering/merge point. The first vehicle transfers within 1 m of the endpoint only with meter permission and safe mainline gaps, keeping its identity. Entry speed follows the original mainline rule: the lesser of desired speed and the current leader speed (desired speed if no leader). The low ramp stopping speed is not carried onto the freeway; this is an explicit discrete handoff assumption, not a simulated acceleration lane. After entry, ordinary mainline IDM controls acceleration and braking. Ramp vehicles stay in the right lane for the first 45 m and respect the lane-change cooldown. Excess demand waits upstream of the ramp. All on-ramp and upstream vehicles count toward system time. Boundary storage is unlimited in this freeway version; there is no upstream spillback model.

Detectors at 200, 550, and 900 m report crossing counts and crossing-mean speeds for each lane every 30 s. Mean speed remains missing if no vehicle crosses. Combined-lane mean speed is weighted by crossing counts.

- Conservation is checked every timestep: generated = exited + on-road + boundary waiting.
- Total system time integrates all on-road and boundary-waiting vehicles over time.
- Total delay subtracts mainline traveled distance divided by each vehicle desired speed and ramp traveled distance divided by the 12 m/s ramp desired speed from system time. It includes unfinished trips and boundary waits, in veh·s.
- Throughput is the exit count divided by the analysis duration, converted to veh/h.
- The road queue is the count of vehicles below 5 m/s.
- Outputs include residual queues, lane changes, mandatory merges, minimum same-lane gap, strongest braking, and numerical guard interventions.

A numerical guard is recorded if a motion update would overlap a leader or cross a closed-lane boundary. No guards trigger in the default runs and verification scenarios. This does not establish improved real-world safety.

Watch a merge selects the next recorded work-zone merge and replays from 3 s before to 4 s after it at 1× speed. Yellow highlights the tracked vehicle; blue identifies yielding vehicles. Positions interpolate between snapshots; lateral interpolation does not affect physics.

Road replay and traffic-performance plots use simulator truth. The new estimate plots distinguish measured estimates from truth. Human drivers see neighboring vehicles and the closure; ramp TMC receives only boundary detector reports. Fixed control uses the clock; adaptive control uses estimates and forecasts. Physical insertion safety is enforced after the meter issues a permit.

## Code and outputs

Paths below are relative to the project root. Run commands from that root.

| File | Responsibility |
| --- | --- |
| `freeway/behavior.py` | Vehicle state, IDM car following, MOBIL-style lane changes, merge courtesy |
| `freeway/model.py` | Simulation loop (`FreewaySimulation`): arrivals, road entry, ramp control, detectors, metrics |
| `freeway/run.py` | The three paired experiments and CSV/HTML export |
| `freeway/verify.py` | Independent physical checks and timestep sensitivity |
| `freeway/configs/default.json` | Default road, ramp, work-zone, and demand settings |
| `freeway/configs/heavy_demand.json` | Higher-demand configuration |
| `freeway/configs/homogeneous_drivers.json` | Same demand, all driver standard deviations set to 0 (heterogeneity experiment) |
| `freeway/configs/no_forecast.json` | Same adaptive rule with `tmc.use_forecast: false`: every forecast count is zero (ablation) |
| `freeway/configs/ramp_heavy.json` | Peak demand 2400 mainline + 900 ramp veh/h (metering-favourable demand) |
| `freeway/configs/merge_at_taper.json` | Ramp joins at 500 m, the taper start, instead of 250 m |
| `freeway/configs/merge_at_taper_ramp_heavy.json` | Both changes above combined |
| `freeway/configs/two_lane.json` | Center lane removed (2 lanes, 2→1 work-zone merge). Own demand: 800 + 200 veh/h (0–60 s), 1000 + 500 (60–360 s), 600 + 100 (360–600 s), so the mainline alone stays near, and mainline + ramp above, the one-lane work-zone capacity; fixed release every 9 s, adaptive `target_road_vehicles` 18; runs `closure`, `fixed` and `adaptive` (optional `modes` list). Breakdown in this layout is seed-sensitive: with seed 281 both meters prevent it, but across 16 driver seeds the gain is not consistent (mean delay: unmetered 104, fixed 106, adaptive 67 veh·min; metering loses in seeds where the unmetered case never breaks down). Run automatically with the default config through `extra_scenarios`; appears in `freeway.html` as the "Two-lane freeway" scenarios and in `results/freeway/two_lane_*/` |
| `freeway/lmrs.py` | Optional lane-change model LMRS (Schakel et al. 2012): desire, gap acceptance, synchronisation, cooperation, headway relaxation |
| `freeway/test_lmrs.py` | Standalone checks of the LMRS rules |
| `freeway/configs/lmrs.json`, `lmrs_late_merge.json` | Default road and demand with `"lane_change_model": "lmrs"`; the second reacts to the lane end only 208 m ahead |
| `tools/freeway_studies/compare_lane_change.py` | Runs the MOBIL-style rule and both LMRS variants side by side; writes `results/lane_change_comparison/` and `results/figures/fig8`, `fig9` |
| `freeway/newell.py` | Second car-following model (Newell 2002) and the position history it needs |
| `freeway/test_newell.py` | Standalone checks of the Newell model: trajectory shift, queue discharge, lane end |
| `freeway/configs/newell.json` | Default road and demand with `"car_following_model": "newell"` |
| `tools/freeway_studies/compare_models.py` | Runs IDM and Newell side by side and writes `results/model_comparison/` and `results/figures/fig6`, `fig7` |
| `tools/freeway_studies/behaviour_figures.py` | The four behaviour models (IDM or Newell, MOBIL-style rule or LMRS) in one table and one capacity figure; writes `results/behaviour_summary.md` and `fig15` |
| `tools/freeway_studies/metering_study.py` | Four metering policies under four behaviour models, three scenarios and three driver seeds, plus the forecast ablation and the fault case; writes `results/metering_study/` and `fig16`–`fig18` |
| `archive/2026-11-28_before_pedestrian_redesign/tools/observation_study.py` | Estimator and forecast accuracy against withheld truth; writes `results/observation_study/` and `fig19`, `fig20` |
| `viewers/freeway/viewer_template.html.in` | Offline replay and plots |
| `results/freeway/` | Generated results; separate from source code |

The output contains `open/`, `closure/`, `fixed/`, `adaptive/`, and `adaptive_fault/` run folders, plus `data.json`, `viewer.html`, and `verification.json` after checks. Each run folder contains traces, observations, control logs, lane changes, yield logs, and metrics.

Useful parameters include `merge_anticipation_m`, `closure_start_m`, `closure_end_m`, `lane_change_safe_braking_mps2`, `politeness`, and `demand`. The prototype supports a left-lane closure; changes to road layout or lane count also require corresponding viewer changes.

## Historical fixed-parameter results and checks

The numerical results below predate Gaussian driver heterogeneity. Use the regenerated `results/freeway/experiment_report.md` and `verification.json` for the current configuration.

Default demand was reduced to make merging easier to inspect. To run the earlier higher-demand configuration:

```bash
python3 run.py freeway --config freeway/configs/heavy_demand.json --output results/freeway_heavy
```

The default 10-minute results are regenerated in `results/freeway/experiment_report.md`; they include all five control modes and can change substantially with taper geometry and merge behavior. Do not reuse the previous abrupt-closure result numbers for this version.

Independent checks cover IDM equilibrium, free motion, stopping, unsafe merge rejection at every urgency, taper usable-width geometry, increasing merge incentive, yielding and subsequent passage, lane-specific detector counts, overlaps, zero demand, and boundary overload. A finite arrival pulse must fully clear. Timestep sensitivity is reported in `results/freeway/verification.json`; it is not a convergence proof or empirical validation.

## Sources and AI disclosure

- IDM: Treiber, Hennecke & Helbing (2000), *Congested traffic states in empirical observations and microscopic simulations*, Physical Review E 62, 1805–1824. https://doi.org/10.1103/PhysRevE.62.1805
- MOBIL: Kesting, Treiber & Helbing (2007), *General Lane-Changing Model MOBIL for Car-Following Models*, Transportation Research Record 1999, 86–94. https://doi.org/10.3141/1999-10
- Author documentation: https://mtreiber.de/MicroApplet/IDM.html and https://mtreiber.de/MicroApplet/MOBIL.html
- LMRS: Schakel, W. J., Knoop, V. L., van Arem, B. (2012), *Integrated Lane Change Model with Relaxation and Synchronization*, Transportation Research Record 2316, 47–57. https://doi.org/10.3141/2316-06
- Newell: Newell, G. F. (2002), *A simplified car-following theory: a lower order model*, Transportation Research Part B 36(3), 195–205. https://doi.org/10.1016/S0191-2615(00)00044-8

| Design choice | Basis |
| --- | --- |
| Longitudinal following and parameter meanings | IDM paper and author documentation |
| Ballistic integration and within-step stopping | Author IDM documentation |
| Lane-change incentives and follower braking checks | MOBIL paper and author documentation |
| Optional lane-change model: desire, thresholds, gap acceptance, relaxation and all LMRS parameter values | Schakel, Knoop & van Arem (2012); the listed differences are project choices |
| Second model: trajectory shift by tau and d, triangular capacity | Newell (2002); tau = T and d = length + s0 are project choices so both models share drivers |
| Work-zone geometry, mandatory-merge priorities, demand, boundaries, and numerical values | Explicit, uncalibrated prototype assumptions |
| Simulation, detectors, accounting, and visualization | Project implementation; no third-party source code copied |

Codex assisted implementation, verification, English translation, and browser checks. Claude (Anthropic) wrote the Newell and LMRS options, the ALINEA metering mode, the study scripts under `tools/` and their figures in the revision of November 21–22; each addition was checked with `python3 run.py check freeway`, and the results of the existing modes were confirmed unchanged. Students must understand, verify, and extend the work and disclose their actual contributions. The freeway now includes boundary observation, conservation estimates, forecasts, adaptive ramp control and fault fallback. This is an uncalibrated teaching controller; video observations, component-exchange evidence, external validation, individual contributions and the final pathway requirements remain separate work.


## Five-stage ramp loop

1. **Detect** (`observation.py`, `BoundaryDetectors`): virtual event counters measure mainline demand arrivals, actual mainline entries, ramp demand arrivals, actual ramp entries and freeway exits. Reports are delivered every 30 s. Existing lane-specific crossing/speed detectors remain available in `observations.csv`. The boundary measurement bundle is in `boundary_observations.csv`; speed is explicitly unavailable there. Detector faults affect this bundle, not the independent loop-speed plots.
2. **Estimate** (`RampObservation.estimate`): road inventory = measured mainline entries + ramp entries - exits; ramp queue = ramp arrivals - ramp entries; mainline boundary queue = mainline arrivals - mainline entries. Counts are cumulative and recover across missed reports. Estimates are held between reports and compared with withheld simulator truth. They assume empty initial conditions and complete boundary detection. Road inventory is not a count of slow vehicles.
3. **Predict** (`RampObservation.forecast`): predict the next 30 s of each counter using EMA (alpha 0.35) and a 3-report moving-average baseline. Both use the same issue times and horizons. Forecast MAE is scored in vehicles from 120 s onward, only when the complete target horizon lies inside the simulation. Prediction truth is attached after the run. Missing/stale reports suppress forecasts. Old delayed reports never overwrite newer data.
4. **Decide** (`control.py`): estimate the road inventory after one horizon without further ramp entries, `N0 = max(0, N_est + main_entry_forecast - exit_forecast)`. Request `r = (N_target - N0) / H` vehicles/s, bounded by intervals of 3–20 s. The fixed target is 45 vehicles. If the predicted ramp queue exceeds a soft 15-vehicle threshold, request faster service within the same bounds. These are declared teaching parameters, not calibrated capacities. This is a project-defined conservation rule, not ALINEA or an optimized MPC implementation.
5. **Execute** (`model.py`, `control_ramp`): apply the interval since the last successful entry, then check the physical merge gap and IDM follower braking. A permit may remain unexecuted if no safe gap or no vehicle exists. Successful entry resets the meter clock. Once on the freeway, ramp vehicles follow the same IDM as mainline vehicles. The ramp uses IDM movement with finite road space and unlimited upstream FIFO storage; its 15-vehicle control threshold is not physical storage. The estimated ramp inventory includes moving vehicles as well as stopped and upstream vehicles.

### Second metering algorithm: ALINEA (`mode = 'alinea'`)

The guide asks for a simple baseline and a sophisticated metering algorithm. Besides the project-defined forecast rule above, `control.py` implements the published feedback law ALINEA (Papageorgiou, Hadj-Salem & Blosseville 1991, *Transportation Research Record* 1320, 58–64):

```
r(k) = r(k-1) + K * (N_target - N_est(k))        # once per 30 s report
```

ALINEA normally regulates the occupancy measured downstream of the ramp. The loops here report no occupancy, so the law regulates the estimated number of vehicles on the segment instead, with the same target as the forecast rule (45 vehicles on three lanes, 18 on two) and a gain of 16 veh/h per vehicle (`tmc.alinea_gain_vph_per_veh`; the paper's 70 veh/h per percent occupancy, with 1 % on three lanes over 1 km taken as about 4.3 vehicles). This is a declared adaptation. The rate is bounded by the same 3–20 s interval, jumps to the fastest rate when the measured ramp queue exceeds 15 vehicles (`ramp_queue_override`), and falls back to the fixed interval when information is missing or stale. ALINEA uses no forecast. It is run by `tools/freeway_studies/metering_study.py`, which also writes every interface file of one ALINEA run (traces, observations, estimates, forecasts, control log with reasons, metrics) to `results/metering_study/alinea_default/`; the replay page shows the five original modes only.

Measured result (`python3 tools/freeway_studies/metering_study.py`, `results/metering_study/report.md`): ALINEA reproduces the unmetered run wherever the segment stays under the target, because its rate then rises above the ramp demand, and ends within 2 % of the unmetered delay at default demand. Of 84 metered runs across four behaviour models, three scenarios and three driver seeds, 9 beat the matching unmetered run by 2 % or more; the gains are concentrated in the two-lane scenario with the MOBIL-style rule, where the meter prevents a merge-induced breakdown.

The signal pathway remains separate. Predictions here **actively affect** the meter. Healthy information drives the adaptive rule; unavailable, missing or older-than-45-s information triggers the 12-s fixed fallback. Startup also uses fallback. The full loop runs each simulation timestep, with sensor information changing only on delivery.

### Outputs and verification

- `boundary_observations.csv`: counts, cumulative counts, interval boundaries, delivery time and quality.
- `estimates.csv`: causal road inventory and boundary queue estimates, one row per estimated variable (`issue_time_s, target_time_s, segment_id, variable_name, estimated_state, units, quality_flag`).
- `forecasts.csv`: method, issue/target times, predicted counts, evaluation truth and absolute error.
- `control_log.csv`: permit/hold command, interval, reason, estimates/forecasts used, fallback, actual release/hold response and last successful release.
- `metrics.json`: `scenario_id`, `demand_id`, `seed`, model and controller versions, the car-following and lane-change model, total delay including all waits, residual queues, estimate MAE, matched forecast MAE, fallback duration and physical audits.
- The replay includes a five-stage trace, truth-versus-estimate plots, forecast comparison and meter interval history.

Run `python3 run.py check freeway`. Checks include independent trajectory/detector audits for all five modes, analytic estimator accounting, fault recovery, delivery causality, forecast-to-action sensitivity, queue relief and bounds, actual release spacing, equal-horizon forecast scoring, zero demand and future-demand noninterference. The default demand shift is built in. A separate stress run is `python3 run.py freeway --config freeway/configs/heavy_demand.json --output results/freeway_heavy`.

This first controller can perform worse than fixed metering. Inventory predictions extrapolate past measured rates and can react poorly to bottleneck changes; queue relief may trade mainline congestion for ramp waiting. Preserve negative results and evaluate parameter choices on separate development scenarios before claiming improvement. See `results/freeway/experiment_report.md` for the measured comparison.

Design reference: [FHWA Ramp Management and Control Handbook, Chapter 5](https://ops.fhwa.dot.gov/publications/ramp_mgmt_handbook/manual/manual/5_1.htm), for traffic-responsive metering and ramp queue management concepts. The equations above are explicitly project-defined. No external controller source code was copied.

## Ramp movement and replay

Orange vehicles travel along the ramp curve with recorded IDM positions and speeds, queue behind their leader, and enter the mainline with the same ID. Replay interpolates through the recorded entry timestamp, so a vehicle crosses from the ramp endpoint to the mainline without disappearing or appearing twice. The ramp waiting path ends one displayed lane width outside the mainline. After a successful entry, the vehicle blends toward the right-lane centre over the next 45 m; this lateral movement is display-only. The meter is drawn beside the merge point. The former queue icons and release flash are removed. `ramp_vehicles` and `ramp_upstream` are exported in replay frames; mainline vehicle arrays also include the entry timestamp and entry speed. The curve is a display mapping of longitudinal ramp distance, not a lateral steering model.

The default replay begins at 60 seconds. “Watch ramp cars” finds a frame with moving ramp vehicles. Ramp motion changes travel time and merge speeds, so experiment results have been regenerated and should not be compared with the previous point-queue results as though only styling changed.

Optional replay regression check: `node freeway/check_replay.cjs`. This checks orange vehicle polygon overlaps near the merge at quarter-second samples in all five generated runs (1200 px canvas); it complements, rather than replaces, simulation safety audits.
