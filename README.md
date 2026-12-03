# Freeway Work Zones and Urban Intersection Control

Jiageng Liu and Nasser Alsowyan · CEE C181/C281

本仓库包含最终论文的代码、复现说明和实验结果。论文正文在团队的 Overleaf 项目中维护。[按研究问题查看结果](results/README.md)

The freeway experiments measure discharge at a lane closure and compare mainline time savings with ramp delay. The intersection experiments use reconstructed geometry at Westwood Boulevard and Le Conte Avenue near UCLA to compare pedestrian crossing plans and signal timing under matched synthetic demand.

## Read the results or open a replay

The [results index](results/README.md) maps the four research questions to the figures, tables and paired measurements used in the paper. For an offline demonstration, download the repository and open the [freeway replay](freeway.html), or the [intersection replay](intersection.html) in a browser. The intersection page has a geometry demo tab and an RQ3 tab that replays concurrent crossings, the every-cycle scramble and the on-demand scramble for every tested load, with the five-seed results.

## Reproduce the final paper

Run these commands from the repository root with Python 3.9. The numerical pipeline uses locally generated trips. The aerial image for the site comparison is included.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tools/reproduce_final_report.py
python -m intersection.site_comparison --aerial intersection/reference/aerial.jpg
```

The driver runs the freeway model comparisons, ten-seed ramp-metering comparisons, intersection timing selection, 785 formal signal evaluations and 60 follow-ups. Four workers are used by default. Pass `--workers 2` to reduce parallelism. Outputs are written under `results/`. After a complete run, `python tools/reproduce_final_report.py --from-records` rebuilds figures and tables from saved records. A fresh checkout starts with the full command above.

## Models and verification

| Area | Model and inputs | Experiments |
| --- | --- | --- |
| Freeway | [Model guide](freeway/README.md) and [configurations](freeway/configs/) | [Car-following, lane-changing and metering studies](tools/freeway_studies/) |
| Intersection | [Geometry and signal assumptions](intersection/README.md) and [configuration](intersection/configs/default.json) | [Study design, evaluation and paired comparisons](tools/intersection_studies/) |

```sh
python run.py check all
python -m intersection.test_study
python -m intersection.test_study --audit-evaluation
```

To regenerate an individual demonstration, run `python run.py freeway` or `python run.py intersection`. After `python tools/intersection_studies/intersection_ped_phase.py`, `python tools/intersection_studies/intersection_replay.py` adds the RQ3 replays to `intersection.html`. After `python tools/intersection_studies/intersection_rq4_control.py`, `python tools/intersection_studies/intersection_rq4_replay.py` adds the RQ4 replays. Later `python run.py intersection` runs keep both. To export the numerical tables to a manuscript checkout, run `python tools/reporting/final_report_tables.py --output PATH` after the full pipeline.
