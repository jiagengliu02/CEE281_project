# CEE C181/C281 Design Project: Detector-Based Traffic Control

Simulation and detector-based control experiments built around a shared Intelligent Driver Model (IDM), with optional Newell car following and LMRS lane changing for the freeway:

1. **Freeway work zone.** A 1 km, three-lane freeway with a left-lane closure (500 to 850 m), an on-ramp at 250 m and a ramp meter. The meter sees only 30 s detector counts.
2. **Signalized intersection (Pathway B).** Four 300 m approaches and two phases. Controllers are compared on identical arrivals: Webster fixed time, actuated, queue + forecast pressure with two ablations, exhaustive service, and spillback guard. The final-report studies extend the original four-controller comparison with additional controllers and an off-ramp scenario.

In both environments the controller never reads the simulated state. It estimates the state from detector reports, forecasts the next interval, and then acts.

**Authors:** Jiageng Liu (CEE C281) and Nasser Alsowyan (CEE C181)

## Important docs for Nasser

> - `intersection.html`: offline replay of the signal-control prototype. Pick a scenario and a controller, play the simulation, and see the phase timeline, true vs estimated queues, the decision trace at any moment, and the controller comparison table.
> - Final report: `docs/final_report_full.pdf` (full record with appendix; `.docx` beside it) and `docs/final_report_six_pages.docx` (condensed to the guide's six pages; `.pdf` beside it). These are snapshots of November 22. The living copy is a Claude doc kept by Jiageng: https://claude.ai/artifact/Q6t8PVkQiYbJUM4f9X5GLm. Export it again after any edit.
> - `docs/design_record_review3.md`: the design record for intermediate review 3 (English; `_zh` version in Chinese). It states our questions and predictions, the model, interfaces, verification, every experiment with its interpretation, and the current status of final pathway B.

---

## Quick start

Python 3.9+ and `matplotlib` are the only requirements. Run every command from the repository root.

    pip install matplotlib
    python3 run.py check all              # verification suite
    python3 run.py freeway                # default freeway experiments
    python3 run.py intersection           # default intersection experiments
    python3 tools/make_report_figures.py  # report figures 1-8 and quoted numbers

---

## Mid-report key results

These figures and percentages describe the mid-report experiments. The expanded final-report studies below use additional models, controllers and seeds; their results are recorded separately.

| | |
|---|---|
| ![Speed contour](results/figures/report/fig02_speed_contour.png) | **The closure creates a queue that outlasts the peak.** Without the work zone, speeds stay above 20 m/s. With the left lane closed, a low-speed region forms at the taper at about 300 s and its tail moves upstream at about 1 m/s. |
| ![Cumulative curves](results/figures/report/fig04_cumulative_curves.png) | **Ramp metering moves the queue but does not shrink it.** The exit curves of all three closure runs coincide, so the bottleneck discharges the same flow with or without metering. Metering only moves vehicles from the mainline to the ramp. |
| ![Intersection delay](results/figures/report/fig06_intersection_delay.png) | **Responsive control wins when demand shifts and loses when the intersection is saturated.** Actuated and adaptive control cut delay by 24% and 19% under the directional shift. Adaptive control is 35% worse than fixed time under heavy demand. |

---

## Reproducing the mid-report

`python3 run.py freeway` and `python3 run.py intersection` write all raw outputs to `results/`. `python3 tools/make_report_figures.py` reads those outputs, writes the figures below to `results/figures/report/`, and writes every number quoted in the report to `results/figures/report/report_numbers.json`. It never re-runs a simulation.

| Report item | Source file | Produced by |
|---|---|---|
| Fig. 1, layout of both environments | `results/figures/report/fig01_layout.png` | `tools/make_report_figures.py` |
| Fig. 2, freeway speed contour | `results/figures/report/fig02_speed_contour.png` | `tools/make_report_figures.py` |
| Fig. 3, flow-density diagram | `results/figures/report/fig03_fundamental_diagram.png` | `tools/make_report_figures.py` |
| Fig. 4, cumulative curves and ramp queue | `results/figures/report/fig04_cumulative_curves.png` | `tools/make_report_figures.py` |
| Fig. 5, estimate vs. hidden state | `results/figures/report/fig05_estimate_vs_truth.png` | `tools/make_report_figures.py` |
| Fig. 6, intersection delay | `results/figures/report/fig06_intersection_delay.png` | `tools/make_report_figures.py` |
| Fig. 7, adaptive phases, directional shift | `results/figures/report/fig07_phase_timeline_shift.png` | `tools/make_report_figures.py` |
| Fig. 8, adaptive phases, heavy demand | `results/figures/report/fig08_phase_timeline_heavy.png` | `tools/make_report_figures.py` |
| Freeway results table | `results/freeway/summary.csv`, `results/freeway/experiment_report.md` | `python3 run.py freeway` |
| Intersection results table | `results/intersection/summary.csv`, `results/intersection/experiment_report.md` | `python3 run.py intersection` |
| Verification claims | `results/freeway/verification.json`, `results/intersection/verification.json` | `python3 run.py check all` |

The freeway sensitivity runs (heavy demand, homogeneous drivers, merge at the taper, no forecast, Δt halved) use the configs in `freeway/configs/`. See `freeway/README.md` for the commands.

---

## Final-report studies

Study scripts for the final report (each writes tables to `results/<name>/` and figures to `results/figures/`; figures need matplotlib):

| Script | Research question | Output |
| --- | --- | --- |
| `tools/compare_models.py` | RQ1: IDM vs Newell (about four minutes) | `results/model_comparison/`, `fig6`, `fig7` |
| `tools/compare_lane_change.py` | RQ1: MOBIL-style rule vs LMRS (about ten minutes) | `results/lane_change_comparison/`, `fig8`, `fig9` |
| `tools/behaviour_figures.py` | RQ1: the four behaviour models side by side | `results/behaviour_summary.md`, `fig15` |
| `tools/metering_study.py` | RQ2: four metering policies × four behaviour models × three scenarios × driver seeds | `results/metering_study/`, `fig16`–`fig18` |
| `tools/observation_study.py` | RQ3: estimator and forecast accuracy, sensor coverage | `results/observation_study/`, `fig19`, `fig20` |
| `tools/signal_study.py` | RQ4: six signal controllers × four scenarios × five arrival seeds | `results/signal_study/`, `fig10`, `fig11` |
| `tools/offramp_study.py` | RQ5: off-ramp terminal under a diversion surge, spillback guard | `results/offramp_study/`, `fig12`–`fig14` |
| `tools/report_figures.py` | timeline and overview drawings | `figA_timeline.png`, `figB_overview.png` |
| `tools/make_figures.py` | review-3 figures from existing results | `fig1`–`fig5` |

For the intersection, all controllers of a scenario share one arrival table; red-light runs and simultaneous conflict-box occupancy must be zero and are asserted by `run.py check intersection`. Comparison results for one arrival seed are in `results/intersection/experiment_report.md`; the five-seed comparison of the final report is in `results/signal_study/report.md`, and the off-ramp study in `results/offramp_study/report.md`.

```bash
python3 run.py intersection --config intersection/configs/offramp.json --output results/intersection_offramp
```

runs the off-ramp scenarios (nominal, surge, large surge, large surge with an entrance-loop fault) with seven controllers.

---

## Repository structure

- `freeway/`: IDM freeway with an on-ramp and a work zone, including detection, estimation, forecasting, ramp metering and execution. Options: Newell car following, LMRS lane changing, and four metering policies (unmetered, fixed, forecast rule, ALINEA). See `freeway/README.md`.
- `intersection/`: isolated signalised intersection (final pathway B). Reuses the freeway IDM vehicle model; stop-line, advance and entrance loop detectors → queue estimates → arrival forecast → signal controllers (Webster fixed-time, actuated, pressure rule with two ablations, exhaustive service, spillback guard). Four standard scenarios plus the off-ramp scenario of `intersection/configs/offramp.json`. See `intersection/README.md`.
- `run.py`: Single entry point for simulations and verification checks.
- `tools/make_report_figures.py`: English report figures and quoted numbers (above).
- `tools/make_figures.py`: The earlier quick-look figure script (labels in Chinese), kept for reference.
- `results/`: Experiment data, metrics, logs, summary reports and figures.
- `docs/`: Course documents and design records (`docs/design_record_review3.md`).
- `view.html`, `freeway.html`, `intersection.html`: Interactive viewers (see below). The `.html.in` files are templates and cannot be opened directly.

---

## Verification

`python3 run.py check all` runs the following checks across both environments:

- Vehicle conservation at every step.
- Trajectory audits: no overlaps, negative speeds, closed-lane entries, red-light runs, or simultaneous conflict-box occupancy.
- Detector counts compared against counts recomputed from trajectories.
- Single-vehicle IDM tests.
- A time-step halving test.

Use `python3 run.py check freeway` or `python3 run.py check intersection` to run one environment.

---

## Interactive viewers

`freeway.html` and `intersection.html` replay the simulations, with true versus estimated queues, the signal phase timeline, controller decisions at every step, and the controller comparison table. `view.html` links to both pages. Each page embeds its own data and needs no server.

**GitHub shows `.html` files as source code instead of running them.** To use a viewer, download the repository (green **Code** button, then **Download ZIP**), unzip it, and double-click `freeway.html` or `intersection.html`.

A default run also refreshes the matching viewer page in this directory. Custom experiments with `--output` update only the given directory.
