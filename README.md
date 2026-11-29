# Freeway bottlenecks and pedestrian signal control near UCLA

This CEE C181/C281 final project compares concurrent crossings with an exclusive pedestrian scramble at Westwood Boulevard / Westwood Plaza and Le Conte Avenue. It asks when direct diagonal trips save enough pedestrian time to offset the loss of vehicle green, and whether queue-responsive timing helps when the same travelers arrive in waves. Two independent freeway experiments evaluate work-zone discharge and the system-wide effect of entrance-ramp metering. The signal-control pathway uses reconstructed road geometry, synthetic demand, and a fixed observation horizon. [Research questions](docs/research_questions.md) · [English design record and additional results](docs/reports/project_design_record.md)

## 项目导航

看演示可以直接打开[高速公路回放](freeway.html)、[路口回放](intersection.html)或[两种过街方案的同步对照](results/intersection_study/comparison.html)。阅读项目可以从[四个研究问题](docs/research_questions.md)和[六页报告](docs/reports/final_report_six_pages.pdf)开始。

| 入口或目录 | 用途 |
| --- | --- |
| [run.py](run.py) | 运行或校验仿真。在项目根目录执行 `python3 run.py --help` 查看命令。 |
| [freeway/](freeway/README.md) | 高速公路模型、匝道控制、配置和测试，对应 RQ1、RQ2。 |
| [intersection/](intersection/README.md) | 路口几何、信号控制、参考资料和测试，对应 RQ3、RQ4。 |
| [tools/](tools/) | [高速公路实验](tools/freeway_studies/)、[路口实验](tools/intersection_studies/)和[报告图表工具](tools/reporting/)。[论文复现脚本](tools/reproduce_final_report.py)串联各步。 |
| [final/](final/README.md) | 独立的论文复现包，包含 Westwood 路口航拍与仿真对照图的生成步骤。 |
| [viewers/](viewers/) | 离线回放的 HTML 模板、JavaScript 和共用样式。生成好的演示页面位于项目根目录。 |
| [docs/](docs/) | [报告及其 Markdown 源稿](docs/reports/)、[进展汇报](docs/progress/)和[课程要求](docs/course/)。 |
| [results/](results/README.md) | 按研究问题查找仿真输出、配对数据、图和表。 |
| [archive/](archive/) | 按日期保存的历史版本，以及早期试跑和回放测试文件。 |

中期汇报的八张图和数值摘要见[中期汇报图表](results/figures/report/)。其运行命令和对应版本见[中期复现说明](https://github.com/jiagengliu02/CEE281_project/blob/381107a3ae1aed2d444b0ee4f1a35993d5e4ecbd/README.md#reproducing-the-mid-report)。

## Reproduce the final paper

Run the commands from the repository root. The version pins below reproduce the tested Python 3.9.6 plotting environment. The simulation and figures use NumPy, Matplotlib and Pillow.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install numpy==2.0.2 matplotlib==3.9.4 Pillow==11.3.0
python tools/reproduce_final_report.py
```

The last command generates trips, reruns the freeway comparisons, selects fixed signal plans, runs the 785 formal intersection evaluations and 60 follow-ups, and writes publication figures and table values under `results/`. It requires no external traffic data or web services. The intersection defaults to four worker processes. Use `--workers 2` to run it on two workers. Rerunning reuses intersection simulations whose source and configuration fingerprints still match.

To rebuild **from a completed local run**, use `python tools/reproduce_final_report.py --from-records`. This faster path requires the original `results/intersection_study/runs/*.json.gz` logs, freeway result tables, and geometry export produced by the full command. Raw logs are generated locally and excluded from version control. A fresh checkout uses the full command. Both paths write the same figures and numerical paper tables; the measured runtime field varies between machines.

### Figure and table sources

| Paper evidence | Generated files under `results/` | Calculation |
| --- | --- | --- |
| Freeway merge position and discharge | `final_report_tables/merge_discharge.tex`, `lane_change_comparison/{modes,merge_positions}.csv`, `model_comparison/modes.csv`, `freeway_newell/closure/lane_changes.csv` | `tools/freeway_studies/compare_lane_change.py`, `tools/freeway_studies/compare_models.py`, then `tools/reporting/final_report_tables.py` |
| Ramp release, system delay and completed vehicles | `metering_study/grid.csv`, `metering_study/information_tests.csv`, `freeway/data.json` | `tools/freeway_studies/metering_study.py` compares each policy with its corresponding unmetered run. The simulator's one-second exit histories are in `freeway/data.json`. |
| Reconstructed intersection and lane paths | `westwood_leconte/geometry_review.png` | The driver exports the baseline simulation from `intersection/model.py`, then calls `python -m intersection.render_review`. The static figure uses the metric geometry and extent metadata. |
| Direct diagonal access and outcomes by traveler | `intersection_study/rq3_diagonal_balance.png`, `diagonal_pairs.csv`, `paired_effects.csv` | `tools/intersection_studies/intersection_followup_results.py` pairs completed trips by person and destination. `tools/intersection_studies/intersection_results.py` computes the fixed-cycle contrasts. |
| Signal timing, pedestrian waves and vehicle queues | `intersection_study/rq4_scramble_trace.png`, `arrival_interactions.csv`, `appendix_tables.md` | `tools/intersection_studies/intersection_results.py` draws the central pulsed scramble trace for seed 281, offset 0. `tools/intersection_studies/intersection_tables.py` sums realized green durations over the 30-minute arrival window. |
| Signal pathway tests, delay by approach and storage | `final_report_tables/pathway_tests.tex`, `intersection_study/group_metrics.csv` and `summary.csv` | `tools/reporting/final_report_tables.py` aggregates total person-delay, vehicle outflow and queues. `tools/intersection_studies/intersection_results.py` gives N/S/E/W means and service metrics. |
| Sensitivity, residual queues and fixed-plan selection | `final_report_tables/sensitivity.tex`, `final_report_tables/drain.tex`, `intersection_study/paired_effects.csv`, `clearance_pairs.csv`, `fixed_plans.json` | `tools/intersection_studies/intersection_study.py --all` selects timing on two development seeds. `tools/intersection_studies/intersection_clearance.py` and `tools/intersection_studies/intersection_followup_results.py` compare the ten- and sixty-minute drains. `tools/reporting/final_report_tables.py` computes the printed sensitivity ranges and drain means from the five seed pairs. |

To update the numerical tables in the separate LaTeX source tree, run `python tools/reporting/final_report_tables.py --output ../FinalReport/tables` when that checkout is adjacent. Copy the named figure files into its `figures/` directory. Source-to-design and contribution tables are documentary and are maintained in the manuscript.

### Verification and interpretation

```sh
python run.py check freeway
python -m intersection.test_study
python -m intersection.test_study --audit-evaluation
```

The last command requires `results/intersection_study/protocol.json` from the full pipeline. It audits 40,503 individual frames from three scored runs. The figure reduction checks paired demand, trip completion accounting, compatible signal entries and cached configuration identities. Each seed receives equal weight. For arrival-wave comparisons, three starting signal offsets are averaged within each seed. The formal runs share a 300 s warm-up, 1,800 s evaluation arrival window and 600 s drain. Unfinished trips contribute their time up to the common cutoff. The 40 diagonal-demand follow-up runs use five separate seeds and every traveler finishes.

## Geometry and replay

Open **[intersection.html](intersection.html)** in a browser. It works offline and includes the reference aerial and simulated trajectories. `view.html` now opens this one active intersection.

- Asymmetric layout: north 4 inbound / 2 outbound lanes; south 3 / 2; east and west each 2 / 1 including left-turn pockets.
- Four side crossings and two diagonal pedestrian connections.
- Street-view reconstruction with the south median/refuge, north bicycle/right-turn mixing, curb parking and one outlined X-shaped crossing.
- Play, pause, scrub, zoom, pan, and select lanes. A separate geometry view shows paths; the retained aerial is context only.
- The webpage and Python simulator use the same metric road graph.

For the paired comparison of concurrent crossings and an exclusive scramble, open the [synchronized experiment replay](results/intersection_study/comparison.html). The geometry viewer above shows the original baseline.

```bash
python3 run.py intersection
python3 run.py check intersection
```

Python 3.9+ and the standard library are sufficient for the geometry demonstration and its webpage. The optional static geometry review requires matplotlib and Pillow:

```bash
python3 -m intersection.render_review
```

The default run writes to `results/westwood_leconte/` and refreshes `intersection.html`. A custom `--output` writes only to that directory. The output contains the shared `network.json`, simulation `data.json`, config, metrics and viewer. Verification produces `verification.json`; the optional renderer produces `geometry_review.png`.

See [intersection/README.md](intersection/README.md) for model assumptions, provenance, limitations and review status. `intersection/configs/default.json` is the single source of geometry and demonstration parameters; `intersection/reference/` retains the aerial, geographic extent and OSM evidence.

## Accuracy and current limits

The geometry is reconstructed from Google Street View (May 2024 at north/south/west; October 2025 at east), the user’s street-level references and OSM, with regularized metric dimensions. It is not a survey or a pixel-registered aerial trace. Some shared-right lane permissions, curb details and pocket lengths remain inferred. The exclusive scramble crossing is documented, but current official phase order and timing have not been obtained. The replay uses explicitly provisional fixed timing and synthetic demand. Turning conflicts are conservatively reserved; this stage is a geometric and movement demonstration, not a calibrated performance study.

The revised scene, lane selection, geometry view and pedestrian replay have been visually checked in Microsoft Edge. Independent verification now also checks full vehicle footprints against medians and parking areas and bounds path heading jumps.

## Prior work and course foundation

Prior intersection sources, viewer, configurations, and study scripts are preserved under [archive/2026-11-28_before_pedestrian_redesign/](archive/2026-11-28_before_pedestrian_redesign/), with its manifest recording the retained files. Old `results/intersection/` remains historical output. The [previous README](archive/2026-11-28_before_pedestrian_redesign/README.md) records the prior study and report links.

The freeway common foundation remains in `freeway/` and `freeway.html`; `python3 run.py freeway` still runs it. It is not part of the new intersection scenario selection.

Both offline viewers embed `viewers/viewer_theme.css` for shared headers, colors, buttons, and typography. The freeway shows the road and replay controls first, followed by current state, ramp decisions, and full-run analysis. Its vehicle proportions and separate longitudinal/lateral drawing scales are unchanged. The intersection keeps its lane sidebar and places playback directly beneath the shorter map. Each branch's `run.write_viewer(payload, output)` can rebuild the HTML from saved `data.json` without rerunning the simulation.

## Supporting material

[Six-page design record](docs/reports/final_report_six_pages.pdf) · [Expanded design record](docs/reports/final_report_full.pdf) · [Paired seed effects](results/intersection_study/paired_effects.csv)

The frozen signal configuration overrides and seeds are in `results/intersection_study/protocol.json`. Selected plans are in `fixed_plans.json`. To refresh the synchronized replay after the full pipeline, run `python tools/intersection_studies/intersection_replay.py`. The [November 22 reports](archive/2026-11-29_reports_before_intersection_experiments/) preserve the earlier freeway and historical intersection analyses.
