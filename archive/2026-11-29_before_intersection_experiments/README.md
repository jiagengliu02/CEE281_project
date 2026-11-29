# CEE281 — Westwood and Le Conte pedestrian signal study

The project is being rebuilt around one question: **under what pedestrian demand, vehicle demand and turning proportions is an exclusive pedestrian scramble preferable to crossings served alongside compatible vehicle phases?** The reference site is the UCLA south entrance at Westwood Boulevard / Westwood Plaza and Le Conte Avenue.

## Current stage: road and simulation reconstruction

Open **[intersection.html](intersection.html)** in a browser. It works offline and includes the reference aerial and simulated trajectories. `view.html` now opens this one active intersection.

- Asymmetric layout: north 4 inbound / 2 outbound lanes; south 3 / 2; east and west each 2 / 1 including left-turn pockets.
- Four side crossings and two diagonal pedestrian connections.
- Street-view reconstruction with the south median/refuge, north bicycle/right-turn mixing, curb parking and one outlined X-shaped crossing.
- Play, pause, scrub, zoom, pan, and select lanes. A separate geometry view shows paths; the retained aerial is context only.
- The webpage and Python simulator use the same metric road graph.

Only one synthetic baseline is active. **The comparative pedestrian-signal experiments and report rewrite have not started.** The user reviews this reconstruction before the next stage.

```bash
python3 run.py intersection
python3 run.py check intersection
```

Python 3.9+ and the standard library are sufficient for the simulation and webpage. The optional static geometry review requires matplotlib and Pillow:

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

The existing reports in `docs/final_report*` are the previous research snapshots, **not reports of this reconstruction**. They are unchanged pending the later experiment and report stage.
