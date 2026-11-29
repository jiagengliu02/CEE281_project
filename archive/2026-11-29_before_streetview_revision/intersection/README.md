# Westwood and Le Conte intersection reconstruction

This is stage one of the pedestrian-signal redesign. The active model contains **one baseline intersection** based on the UCLA south entrance at Westwood Boulevard / Westwood Plaza and Le Conte Avenue. It reconstructs the geometry and demonstrates vehicle and pedestrian motion. It does not yet compare pedestrian signal strategies or provide validated capacity estimates.

Open [`../intersection.html`](../intersection.html) directly in a browser. The page embeds the simulation and reference aerial; no network or server is required. Switch between the vector road, aligned aerial overlay, and original aerial. Play or scrub the replay, inspect an inbound lane, show paths, and zoom or pan.

```bash
python3 run.py intersection
python3 run.py check intersection
python3 -m intersection.render_review
```

Outputs are written to `results/westwood_leconte/`; the default run also refreshes the root `intersection.html`. `--output` writes only to that output directory. The only active scenario is `baseline`.

## Geometry and provenance

`configs/default.json` retains explicit digitization coordinates against the 1400×1400 reference image. `geometry.py` transforms them using the actual Web Mercator export extent and the local latitude scale. **The simulator and webpage consume the same metre-based paths, stop lines, crosswalks, and pavement boundary.** Vehicle positions are front-bumper arc lengths, not decorative browser animations.

| Physical approach | Inbound, driver’s left to right | Outbound | Evidence |
| --- | --- | --- | --- |
| North, Westwood Plaza southbound | left / through / through / right | 2 | OSM way 763033296 and aerial |
| South, Westwood Boulevard northbound | left / through / through + right | 2 | OSM way 398422367 and aerial; outer shared-right permission inferred |
| East, Le Conte westbound | left pocket / through + right | 1 | Aerial; shared-right permission inferred |
| West, Le Conte eastbound | left pocket / through + right | 1 | Aerial; shared-right permission inferred |

Le Conte has a shared upstream lane that diverges into the left pocket; it is not represented as two independent entering lanes all the way upstream. Lane widths, pocket lengths and curb details are approximately digitized rather than surveyed. The isolated simulation ends about 65–72 m from the junction center; vehicles unable to enter remain in counted boundary queues. Adjacent intersections and parking access are outside this step.

Retained evidence is under `reference/`:

- `aerial.jpg` and `aerial_extent.json`: Esri World Imagery export used for digitization and the webpage. Use the returned extent, not the requested bounding box.
- `openstreetmap.xml`: OSM snapshot with lane tags and crossing topology.
- `ucla_reference_metadata.json`: source-image identification metadata, the retained JPEG export extent, and a separate research-image extent. The research PNG’s extent is **not** the extent used for digitization.
- `ucla_geometry_recommendations.json`: evidence, lane interpretations and uncertainty notes.

Imagery metadata identifies 2026-01-09 imagery, Vantor / Vivid Advanced, 0.34 m resolution and 8.47 m reported absolute accuracy. This is a **relative layout reconstruction, not a survey**. Local alignments are checked against the retained image. OSM lane tags are community-maintained evidence, not an official traffic-control plan.

Sources:

- [OSM north approach](https://www.openstreetmap.org/way/763033296), [south approach](https://www.openstreetmap.org/way/398422367).
- [UCLA’s description of the existing scramble crossing](https://healthy.ucla.edu/do-scramble-crosswalks-really-save-lives/), May 9, 2017.
- [2021 city-filed council minutes concerning requested left-turn arrows](https://cityclerk.lacity.org/onlinedocs/2009/09-0969-s3_CIS_04022021083126_04-02-2021.pdf). This historical record does not establish today’s precise phase plan.
- [Esri World Imagery](https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer). Attribution: Esri, Vantor; OpenStreetMap contributors.

## Motion and signal assumptions

Vehicles follow the project’s IDM along 14 continuous lane-to-lane routes. Twelve directional pedestrian paths represent four side crossings and two diagonals. Incoming turns are chosen before entry; no general discretionary lane changing is modeled. Physical leader checks include shared upstream lanes, diverging paths and receiving lanes.

Only the existing **scramble layout** is demonstrated. The provisional sequence is north–south vehicles, yellow/clearance, east–west vehicles, yellow/clearance, pedestrian WALK, pedestrian clearance. Green durations and the synthetic arrivals are project assumptions; the current official signal plan has not been obtained. The page does not claim that these seconds reproduce the actual signal.

Left turns are permissive and yield to opposing through/right arrivals within a six-second horizon. Right-on-red is disabled. Geometrically conflicting vehicle connectors are conservatively reserved until the rear clears; parallel nonconflicting connectors can operate together. This reservation mechanism is an explicit stage-one simplification and must be assessed before performance comparisons. Yellow commitments, all-red clearance extensions, receiving-lane space, and pedestrians still clearing are respected. No simultaneous pedestrian/vehicle mode has been implemented yet.

Pedestrians enter only during WALK and can finish during clearance. A simple walking-speed distribution is used, without pedestrian collision avoidance or calibrated crowd flow. Cycle facilities are spatial context only. Bus-specific operation, bikes, parking maneuvers, and pedestrians’ real route choices are not included.

## Verification and review boundary

`verify.py` independently checks lane counts, path containment, conflict-matrix symmetry, every vehicle’s oriented footprint at every 0.1 s step, vehicle overlaps, phase order, signal crossings, pedestrian clearance, conservation including boundary demand, and zero-demand behavior. Results are in `results/westwood_leconte/verification.json`. The PNG review uses the same exported network.

The HTML JavaScript has been syntax-checked and its controls/drawing code exercised with a DOM/canvas test adapter. Automated browser visual inspection was unavailable in this session: the browser host was unavailable and Edge computer-control permission was not granted. The local webpage remains the user review artifact; the PNG is a separately rendered geometry audit, not a browser screenshot.

**Stop after this stage for user review.** Next work, only after review: agree the concurrent-versus-scramble phase definitions and fairness constraints, implement pedestrian/turning interactions, design and run the comparison experiments, then rewrite the report. Existing report files are historical and unchanged.

## Archived work

The prior intersection sources, configs, viewer, and intersection study scripts are preserved in `archive/2026-11-28_before_pedestrian_redesign/`. Old `results/intersection/` is retained as historical output; active runs use the separate `results/westwood_leconte/` directory. The freeway course foundation is unchanged by this reconstruction.
