# Reproducing the final report

The CEE 281 signal-control project evaluates a pedestrian scramble against concurrent crossings on a reconstruction of Westwood Boulevard and Le Conte Avenue near UCLA. It also tests how work-zone merge behavior changes discharge and when ramp metering reduces total delay. The two road environments are independent.

## Run the experiments

Start in this directory, `final/`. Use Python 3.9 and install the tested plotting dependencies. The full pipeline uses the metric geometry, configuration files and random seeds included here. All simulation inputs are generated locally.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tools/reproduce_final_report.py
```

The driver exports geometric paths, runs the freeway experiments, searches fixed signal timings on separate development seeds and evaluates matched vehicle and pedestrian demand. It processes 785 formal intersection runs and 60 follow-up runs. Each vehicle and pedestrian is matched across the applicable scenarios. Four simulation workers are used by default. Pass `--workers 2` to use two. Cached intersection records carry a source and configuration fingerprint. The full command can resume from completed runs.

After the first full run, `python tools/reproduce_final_report.py --from-records` regenerates the output figures and tables using the existing raw logs and freeway results. Generated records are kept under `results/` on your machine.

## Report figures and tables

| Evidence | Output under `results/` | Reproduction code |
| --- | --- | --- |
| Real intersection and simulation (Fig. 1) | `westwood_leconte/westwood_site_comparison.pdf` | `python -m intersection.site_comparison` |
| Road layout and vehicle paths | `westwood_leconte/geometry_review.png` | `tools/reproduce_final_report.py` exports baseline geometry, then `intersection/render_review.py` draws it. |
| Freeway discharge and median merge position | `final_report_tables/merge_discharge.tex`, `lane_change_comparison/{merge_positions,modes}.csv`, `model_comparison/modes.csv` | `tools/compare_models.py`, `tools/compare_lane_change.py` and `tools/final_report_tables.py` |
| Two-to-one ramp metering and three-to-two comparisons on matched drivers | `rq2_paired_check/{completed_trip_effects.pdf,pairs.csv,summary.csv}`, `rq2_two_lane_trace/peak.csv` | `tools/rq2_paired_check.py`, `tools/rq2_two_lane_trace.py` and `tools/plot_rq2_paired_check.py` |
| Ramp policy outcomes and detector faults | `metering_study/grid.csv`, `metering_study/information_tests.csv`, `freeway/data.json` | `tools/metering_study.py` and `freeway/run.py` |
| Direct diagonal access by trip type | `intersection_study/rq3_diagonal_balance.png`, `intersection_study/diagonal_pairs.csv` | `tools/intersection_followup_results.py` |
| Scramble under pedestrian arrival waves | `intersection_study/rq4_scramble_trace.png`, `intersection_study/arrival_interactions.csv` | `tools/intersection_results.py` |
| Required signal tests | `final_report_tables/pathway_tests.tex`, `intersection_study/group_metrics.csv` | `tools/final_report_tables.py` and `tools/intersection_results.py` |
| Model sensitivity, finite-horizon bias and green time | `final_report_tables/sensitivity.tex`, `final_report_tables/drain.tex`, `intersection_study/{paired_effects,clearance_pairs}.csv`, `intersection_study/appendix_tables.md`, `intersection_study/fixed_plans.json` | `tools/intersection_study.py`, `tools/intersection_clearance.py`, `tools/intersection_tables.py` and `tools/intersection_followup_results.py` |

The LaTeX tables can be written to another directory with `python tools/final_report_tables.py --output PATH` after a full run. The manuscript's source attribution and named contribution tables are documentary.

### Real intersection and simulation (Figure 1)

From `final/`, run the following in the same Python environment:

```sh
python -m intersection.site_comparison
```

This command downloads the 1,400 × 1,400 Esri World Imagery export for Westwood and Le Conte, pairs it with the baseline simulation at 84 s and writes `results/westwood_leconte/westwood_site_comparison.pdf`. It uses the saved baseline run when present and otherwise runs that simulation alone. The full numerical pipeline can run offline. To build the comparison offline, pass `--aerial /path/to/aerial.jpg` with the original export. The script checks the image fingerprint and reports if Esri's live imagery has changed since the January 2026 Vantor image used in the report.

### Reproduce the ramp-metering analysis on its own

```sh
python tools/rq2_paired_check.py --workers 4
python tools/rq2_two_lane_trace.py --workers 4
python tools/plot_rq2_paired_check.py
```

The two-to-one closure is the primary RQ2 case. The three-to-two default and heavy demand profiles provide comparisons. Within each profile, the forecast meter and free entry receive identical arrivals and drivers for each of ten seeds (11–20). Requests stop at 600 s. The simulator records both delay at 600 s and the completed-trip total after every vehicle exits. A positive metered-minus-unmetered difference indicates additional delay. The two-to-one peak audit reports actual ramp releases, downstream vehicle counts at 900 m, and the maximum number of slow mainline vehicles observed on the one-second snapshots during the 60–360 s peak. Demand and controller targets differ across the two geometries.

## Model inputs and verification

- [Intersection configuration](intersection/configs/default.json) defines metric lane and crossing paths, expected demand and walking speeds. [Experiment design](tools/intersection_study.py) defines timing candidates, demand scenarios, seed lists and the pulse windows. [Signal and traveler model](intersection/study_model.py) implements detector reports, pedestrian routing, turn yielding and signal logic.
- [Freeway configurations](freeway/configs/) and [driver behavior](freeway/behavior.py) define the work-zone geometry, alternative car-following and lane-changing rules, and ramp control. The freeway run exports a local replay at `results/freeway/viewer.html`.
- `results/intersection_study/protocol.json` records the evaluated cases, `summary.csv` records per-run outcomes and `runs/*.json.gz` contains the trip records, observations and phase events for each case. The geometry PNG and the optional paired replay are drawn from the computed paths. The image extent metadata is sufficient for their generation.

```sh
python -m intersection.test_study
python run.py check freeway
python -m intersection.test_study --audit-evaluation
python tools/intersection_replay.py
```

The last two commands require the completed intersection study. The evaluation audit independently checks three runs against 40,503 recorded model steps. The synchronized five-minute comparison opens locally at `results/intersection_study/comparison.html`.

The geometric reference comes from [OpenStreetMap](https://www.openstreetmap.org/way/763033296), imagery and street-level views. UCLA documented the [scramble at this intersection](https://healthy.ucla.edu/do-scramble-crosswalks-really-save-lives/) in 2017. Demand, turning shares and timings are simulated. Opposite-corner travel counts once per person under both plans. Trips still in progress contribute their time through the common cutoff, including time spent waiting to enter. The results describe operational tradeoffs under these assumptions.
