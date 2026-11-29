# Westwood and Le Conte intersection reconstruction

The demonstration and the comparative study use one reconstructed intersection at the UCLA south entrance. The demonstration replays geometry and motion. The [experiment study](../docs/reports/project_design_record.md) compares concurrent crossings, an exclusive perimeter phase and an exclusive scramble. Open the [synchronized C/S replay](../results/intersection_study/comparison.html) for a matched five-minute excerpt.

Open [`../intersection.html`](../intersection.html) directly in a browser. The page embeds the simulation and reference aerial; no network or server is required. Switch between the street scene, lane geometry and original reference aerial. The aerial is context only: the regularized scene is not overlaid as a pixel-accurate reconstruction. Play or scrub the replay, inspect an inbound lane, show paths, and zoom or pan.

```bash
python3 run.py intersection
python3 run.py check intersection
python3 -m intersection.render_review
```

Outputs are written to `results/westwood_leconte/`; the default run also refreshes the root `intersection.html`. `--output` writes only to that output directory. This entry point replays the geometry baseline. The separate study runner generates C, E and S experiments.

## Geometry and provenance

`configs/default.json` now defines a local metric scene, rather than tracing every boundary from blurry aerial pixels. The **same metric network drives vehicles, pedestrian paths, paint, medians and parking areas**. The offline HTML embeds `viewers/intersection/viewer.js` and the replay.

The November 29 revision uses the user's May 2024 Google Street View references and independently inspected panoramas on all approaches, including an October 2025 view on the east. Visible features include the planted north median, the south median nose/refuge, green bicycle/right-turn mixing blocks, curbside parking, four zebra crossings and the single outlined X-shaped diagonal crossing. [The evidence record](reference/streetview_review.json) retains the panorama links and capture dates; the page links them individually. UCLA's [2023 paving/markings update](https://adminvc.ucla.edu/westwood-plaza-receives-much-needed-upgrades) corroborates enhanced bicycle markings and delineators.

Lane widths, corner radii, bay lengths, parking extents and receiving-lane positions are regularized estimates, not surveyed dimensions. The available Street View images do not establish all details as of November 2026. Counts still use the retained OSM interpretation where arrows are obscured; some shared right-turn permissions are inferred. Road continuation beyond the simulation boundary is contextual drawing only.

| Physical approach | Inbound, driver’s left to right | Outbound | Evidence |
| --- | --- | --- | --- |
| North, Westwood Plaza southbound | left / through / through / right | 2 | OSM way 763033296 and aerial |
| South, Westwood Boulevard northbound | left / through / through + right | 2 | OSM way 398422367 and aerial; outer shared-right permission inferred |
| East, Le Conte westbound | left pocket / through + right | 1 | Aerial; shared-right permission inferred |
| West, Le Conte eastbound | left pocket / through + right | 1 | Aerial; shared-right permission inferred |

Le Conte has a shared upstream lane that diverges smoothly into the left pocket; it is not represented as two independent entering lanes all the way upstream. The north approach also opens its left/right bays from two shared upstream lanes. Medians and parking areas are excluded from every vehicle route footprint. The isolated simulation ends about 65–72 m from the junction center; vehicles unable to enter remain in counted boundary queues. Adjacent intersections and parking access are outside this step.

Retained evidence is under `reference/`:

- `aerial.jpg` and `aerial_extent.json`: Esri World Imagery export used for digitization and the webpage. Use the returned extent, not the requested bounding box.
- `openstreetmap.xml`: OSM snapshot with lane tags and crossing topology.
- `ucla_reference_metadata.json`: source-image identification metadata, the retained JPEG export extent, and a separate research-image extent. The research PNG’s extent is **not** the extent used for digitization.
- `ucla_geometry_recommendations.json`: evidence, lane interpretations and uncertainty notes.

Imagery metadata identifies 2026-01-09 imagery, Vantor / Vivid Advanced, 0.34 m resolution and 8.47 m reported absolute accuracy. This is a **relative layout reconstruction, not a survey**. The retained aerial is now a separate context view; it is not used to imply precise registration of the revised scene. OSM lane tags are community-maintained evidence, not an official traffic-control plan.

Sources:

- [OSM north approach](https://www.openstreetmap.org/way/763033296), [south approach](https://www.openstreetmap.org/way/398422367).
- [UCLA’s description of the existing scramble crossing](https://healthy.ucla.edu/do-scramble-crosswalks-really-save-lives/), May 9, 2017.
- [2021 city-filed council minutes concerning requested left-turn arrows](https://cityclerk.lacity.org/onlinedocs/2009/09-0969-s3_CIS_04022021083126_04-02-2021.pdf). This historical record does not establish today’s precise phase plan.
- [Esri World Imagery](https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer). Attribution: Esri, Vantor; OpenStreetMap contributors.

## Motion and signal assumptions

Vehicles follow the project’s IDM along 14 continuous lane-to-lane routes. Twelve directional pedestrian paths represent four side crossings and two diagonals. Incoming turns are chosen before entry; no general discretionary lane changing is modeled. Physical leader checks include shared upstream lanes, diverging paths and receiving lanes.

Only the existing **scramble layout** is demonstrated. The provisional sequence is north–south vehicles, yellow/clearance, east–west vehicles, yellow/clearance, pedestrian WALK, pedestrian clearance. Green durations and the synthetic arrivals are project assumptions; the current official signal plan has not been obtained. The page does not claim that these seconds reproduce the actual signal.

Left turns are permissive and yield to opposing through/right arrivals within a six-second horizon. Right-on-red is disabled. Geometrically conflicting vehicle connectors are conservatively reserved until the rear clears; parallel nonconflicting connectors can operate together. This reservation mechanism is an explicit stage-one simplification and must be assessed before performance comparisons. Yellow commitments, all-red clearance extensions, receiving-lane space, and pedestrians still clearing are respected. No simultaneous pedestrian/vehicle mode has been implemented yet.

Pedestrians enter only during WALK and can finish during clearance. A simple walking-speed distribution is used, without pedestrian collision avoidance or calibrated crowd flow. Stable waiting positions lie on the sidewalk extension of each walking path, so the start of WALK no longer teleports people from a decorative waiting grid. Cycle facilities are spatial context only. Bus-specific operation, bikes, parking maneuvers, and pedestrians’ real route choices are not included.

## Verification and review boundary

`verify.py` independently checks lane counts, path containment, conflict-matrix symmetry, every vehicle’s oriented footprint at every 0.1 s step, vehicle overlaps, phase order, signal crossings, pedestrian clearance, conservation including boundary demand, and zero-demand behavior. Results are in `results/westwood_leconte/verification.json`. The PNG review uses the same exported network.

The revised HTML was inspected in Microsoft Edge: street scene, lane selection, geometry mode, zoom and the pedestrian WALK replay. `verify.py` also audits every route at 0.25 m spacing for oriented-footprint intersections with medians and parking areas, and checks heading discontinuities. The rendered `geometry_review.png` now shows the current scene and trajectories without an inaccurate aerial overlay.

The immediate pre-revision source and HTML are retained in `archive/2026-11-29_before_streetview_revision/`.

The comparison uses `intersection/study_model.py` and `tools/intersection_studies/intersection_study.py`. It retains pedestrian origin and destination through both legs of an indirect trip and tracks vehicles waiting at the external boundaries. Run commands, fixed-plan selection, the download locations for paired results, and model assumptions are in the [project README](../README.md#reproduce-the-final-paper).

## Archived work

The prior intersection sources, configs, viewer, and intersection study scripts are preserved in `archive/2026-11-28_before_pedestrian_redesign/`. Old `results/intersection/` is retained as historical output; active runs use the separate `results/westwood_leconte/` directory. The freeway course foundation is unchanged by this reconstruction.
