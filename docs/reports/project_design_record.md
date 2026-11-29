# CEE 181/281 final design record

## Freeway bottlenecks and a pedestrian scramble near UCLA

Jiageng Liu and Nasser Alsowyan  |  CEE 181/281  |  November 29, 2026

At Westwood Boulevard and Le Conte Avenue, a pedestrian headed to the opposite corner can cross once during an all-pedestrian phase or cross twice alongside traffic. At low vehicle demand, the simulated scramble saved time overall when enough pedestrians wanted the opposite corner. Grouping arrivals into waves did not change which fixed plan performed better in our tests. Serving the scramble more frequently shortened long pedestrian waits while leaving drivers in a longer queue.

### Four research questions

**RQ1.** Can merge location alone explain how much traffic a freeway work zone serves?

**RQ2.** When does holding vehicles at a freeway entrance save more time on the mainline than it adds at the ramp?

**RQ3.** When do direct diagonal crossings save enough time to justify stopping all vehicles?

**RQ4.** Does queue-responsive timing help more when the same pedestrians arrive in waves, and who gains under each crossing plan?

### Study setting

We use a 1 km freeway lane closure to study merging and ramp control. The intersection study uses a separate reconstruction of the UCLA south entrance. Both models count vehicles waiting outside the road boundary.

![Westwood Boulevard and Le Conte Avenue. An opposite-corner trip uses either one diagonal or two perimeter crossings.](../../results/westwood_leconte/geometry_review.png)

## Freeway merging and ramp metering

### RQ1  Similar merge locations can produce different discharge rates

With the same drivers, demand and car-following rule (Intelligent Driver Model, IDM), we changed how far ahead drivers anticipate a lane closure in the LMRS lane-change model. Earlier anticipation moved the median merge upstream and increased flow through the work zone. A second comparison held the MOBIL-style lane-change rule fixed. Both models placed the median merge within 8 m of the usable lane end, yet their downstream flows differed by about 800 vehicles per hour.

| Car-following and lane-change rules | Median merge position (m) | Downstream flow (veh/h) |
|---|---:|---:|
| IDM with LMRS, earlier anticipation | 11 | 3,360 |
| IDM with LMRS, shorter anticipation | 501 | 2,863 |
| IDM with MOBIL-style lane changes | 556 | 2,674 |
| Newell with MOBIL-style lane changes | 550 | 3,480 |

The left lane becomes too narrow for a vehicle at 558 m. Flow is measured at 900 m from 300 to 510 s in the default unmetered run, seed 281. A model calibrated to observed merge positions therefore needs a separate check against downstream vehicle counts. The LMRS settings change both distance and time anticipation. A short approach and unlimited external storage limit what the experiment can say about placing early-merge signs.

### RQ2  The meter paid off when it helped traffic clear the bottleneck

In the default three-to-two closure, the forecast-based meter saved about 40 vehicle-minutes on the mainline and added 45 at the ramp. Its cumulative exit count stayed within three vehicles of the unmetered count throughout the ten-minute run. Drivers saw a smoother mainline, but the system spent five extra vehicle-minutes in delay.

A two-to-one closure illustrates when that judgment changes. Under the same demand schedule and baseline driver model, the meter increased completed trips and reduced total delay in two of three random seeds. In the third, 180 vehicles already exited without control. Metering produced the same 180 exits and more than doubled delay. A credible claim of benefit needs both the exit history and the waiting time on each side of the merge. Adding the forecast helped the metering rule slightly in the default case. Free entry still gave less total delay.

## Comparing crossing plans on the same road

The approaches from the north, south, east and west have four, three, two and two incoming lanes, respectively. Vehicles follow lanes and turning paths with IDM at 0.2 s intervals. Permissive left turns yield to opposing arrivals. Turning vehicles yield at the crosswalks they would traverse. Vehicles in a shared lane queue in order until their paths diverge.

| Plan | When pedestrians may start | Trip to the opposite corner |
|---|---|---|
| C • Concurrent crossings | With compatible vehicle green | Two perimeter crossings |
| E • Exclusive perimeter crossings | While all vehicles are stopped | Two perimeter crossings |
| S • Pedestrian scramble | While all vehicles are stopped | One diagonal crossing |

Plan E separates two design choices. Moving from C to E removes conflicts with moving traffic and reallocates green time to an exclusive WALK and clearance. Moving from E to S opens the diagonal with identical signal timing. This second comparison measures the value of a shorter route and the opportunity to avoid a second wait.

### Signal timing and matched demand

For RQ3, both principal plans use a 120 s nominal cycle and give north–south traffic 55% of the available vehicle green. C has 60 and 49 s of north–south and east–west green. E and S have 33.6 and 27.4 s, plus 9 s of WALK and 39 s for pedestrians to clear. For RQ4, each plan has its own fixed-time benchmark. We tested candidate cycles and green splits on two separate development seeds at two loads. Both selected cycles were 140 s, with north–south shares of 65% for C and 55% for S.

Within each comparison, the same travelers receive the same destinations, walking speeds and vehicle paths. The grid varies vehicle demand (630 to 1,890 per hour), pedestrian demand (150 to 1,200 per hour) and the share of vehicles turning right (10% to 30%). Left turns account for 18%. A trip to the opposite corner counts as one person under both plans.

### What counts as time saved

We count elapsed time for every requested traveler, including vehicles waiting to enter. Each car carries one person in the main analysis. After five minutes of warm-up and 30 minutes of new trips, both plans get ten minutes to clear. A trip still in progress contributes its time up to that cutoff. Every evaluation pedestrian finished, but 388 of 785 formal runs still had vehicles in the system. The measure in those runs is time accrued so far. We average paired differences across five seeds. With completed trips, both plans use the same free-flow reference, so the travel-time difference also equals the delay difference.

## RQ3  Pedestrian destinations can change the crossing decision

At 630 vehicles and 1,200 pedestrians per hour, the preferable plan depended on which corner people wanted to reach. With a 35% chance of an opposite-corner trip, concurrent crossings saved time across all travelers in each of five new paired runs. At 65%, the scramble saved time in all five. At 50%, the runs disagreed. Every trip finished in this comparison.

![Fixed-time comparison at 630 vehicles and 1,200 pedestrians per hour, with 20% right turns. Each share was tested on the same five new seeds. A positive net change means the scramble took longer.](../../results/intersection_study/rq3_diagonal_balance.png)

At 65%, an opposite-corner pedestrian saved 33 seconds per trip on average with a scramble. An adjacent-corner pedestrian took 13 seconds longer, and a driver took 19 seconds longer. The average saving across everyone was about five seconds at one person per car. At 1.5 people per car it fell to about one second, and one of the five runs favored concurrent crossings. A field count that follows each walker to their destination would capture this distinction. Counting crosswalk entries would count some two-leg trips twice.

### What the exclusive phase costs

At 630 vehicles and 600 pedestrians per hour, with 35% opposite-corner demand and 20% right turns, stopping all traffic while keeping perimeter routes added 28 seconds per person. Opening diagonals with the same timing recovered 20 of those seconds. Under these timings the benefit of removing turn conflicts was smaller than the cost of reserving the phase. At 35% opposite-corner demand, concurrent crossings had the lower mean in all 27 volume and right-turn combinations. Even 60% opposite-corner demand favored concurrent crossings in the two higher-traffic mechanism tests. The observed switch at low vehicle demand supports measuring destinations and vehicle demand together.

## RQ4  Arrival waves and the cost of shorter waits

At 1,260 vehicles and 600 pedestrians per hour, we compared dispersed arrivals with the same pedestrians arriving in two-minute waves every ten minutes. With fixed timing, waves widened the scramble’s disadvantage from 110 to 114 seconds per person. All five seeds favored concurrent crossings under both patterns, averaging three starting signal offsets per seed. The fixed-time ranking also held at the two other loads. All wave tests used 35% opposite-corner demand. Whether a wave could tip the close 50% case in RQ3 remains open.

### Who gained when the controller responded to queues

Under concurrent crossings, responsive timing saved about eight seconds per person with dispersed arrivals and nine with waves. The extra benefit from bunching varied in sign across seeds. Under the scramble, responsive timing increased mean accrued time for every seed with either arrival pattern. A wave alone gave little reason to expect a system-wide gain from this controller.

In the pulsed scramble, the 95th-percentile pedestrian wait fell from 128 to 97 seconds with responsive timing. Mean vehicle delay accrued by the cutoff rose from 224 to 508 seconds per driver. The phase records explain the tradeoff. Ending vehicle greens earlier brought back the pedestrian phase about five more times per half-hour. Each return required a full crossing clearance. Vehicle green fell from 56% of the half-hour to 41%. At the cutoff, the responsive scramble still had 137 vehicles waiting or traveling, compared with 12 under fixed timing.

![One matched scramble run during a pedestrian wave, seed 281. The shaded interval spans the wave. Teal and blue show vehicle greens, dark orange is pedestrian WALK, and light orange is clearance. The queue includes vehicles waiting outside the approaches.](../../results/intersection_study/rq4_scramble_trace.png)

Every five seconds the controller reads vehicle queues, the number of waiting pedestrians and their requests. An empty served queue, a larger competing queue or an old pedestrian request can end an eligible green. Under the tested scramble rule, each cycle serves the pedestrian phase. If limiting long pedestrian waits is the objective, the rule delivered that benefit here at a measurable cost to drivers.

## Where responsive timing helped

### A shift in vehicle demand rewarded a different green split

When demand shifted from north–south toward east–west, concurrent responsive timing reduced mean vehicle delay on the west approach from 614 to 105 seconds. North and south drivers incurred about 13 and 21 additional seconds of delay, respectively. Across all travelers, accrued excess time fell from 191 to 67 seconds per person. This is a case where reallocating green relieved a particular queue and lowered total delay. Under heavy demand the same controller left more vehicles at cutoff than the fixed plan (225 versus 201).

![Concurrent responsive timing during a detector outage, seed 281. The phase strip and approach queues show how service continued on a fixed fallback until fresh reports returned.](../../results/intersection_study/rq4_detector_trace.png)

A 30-second reporting delay and a 240-second outage both made the data older than the controller’s 12-second freshness limit. It reverted to fixed timing and completed each clearance. All formal runs recorded zero incompatible stop-line entries.

### What to measure at Westwood and Le Conte

For Westwood and Le Conte, the first field measurements to collect are pedestrian origins and final corners, turning traffic by approach, and discharge during usable green. The first two indicate who could gain from a direct crossing. The last shows whether vehicles can clear the queue left by an exclusive phase. Measure long waits separately for pedestrians and for drivers on each approach before choosing a timing rule.

The reconstruction uses synthetic demands, assumed timings and conservative vehicle path reservations. Walkers can pass one another without crowd interference. We therefore interpret the results as operational comparisons for the tested geometry and loads. Injury risk and crowd capacity would require separate evidence.

Signal design sources include the [FHWA Traffic Signal Timing Manual](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm), [Ma, Liu and Head (2014)](https://doi.org/10.1002/atr.1256) and [Kim, Lee and Kwon (2020)](https://doi.org/10.12815/kits.2020.19.3.116). Driver models follow Treiber et al. (2000), Newell (2002), Kesting et al. (2007) and Schakel et al. (2012).

## Source assumptions and replication

### From a drawing to an experiment

The geometry file records the lane permissions, sidewalks, crosswalks, raised median and simulated metric paths. Reviewers can compare the road drawing against the retained aerial, OpenStreetMap metadata and street-level review notes in intersection/reference. The study uses an approximate site layout. The test demand is a scenario choice. It has no fitted site OD matrix.

### From a detector report to a signal change

The simulated detector reports the queued vehicles visible on the modeled approaches and the waiting pedestrians at each corner every 5 s. Vehicles still outside the modeled boundary contribute to delay but remain outside the detector count. The pedestrian sensor supplies counts and request ages. This assumes more information than a push button alone. The bounded control rule uses opposing queue > max(3, 1.5 × served queue) as one trigger. Minimum and maximum vehicle greens are 12 and 75 s under actuation, subject to pedestrian clearance. A request age of 120 s is a trigger. Realized waits can exceed it while the signal completes clearance or serves an intervening phase.

Fixed plans have 3.5 s of yellow and at least 2 s of all-red between vehicle phases. The fixed exclusive WALK lasts 9 s. Clearance uses the longest relevant crossing at the slowest modeled speed, rounded up with one second of margin. Physical clearance and the time grid can lengthen a nominal cycle. In a permissive phase, vehicle and pedestrian arc positions identify local conflict zones. The first user committed to the zone clears it before a conflicting user enters.

### Sources and design decisions

| Source | Role in this project |
|---|---|
| Treiber, Hennecke and Helbing (2000) | IDM acceleration on vehicle paths |
| Newell (2002), Kesting et al. (2007), Schakel et al. (2012) | Freeway following and lane-change comparisons |
| Papageorgiou et al. (1991), ALINEA | Feedback ramp control adapted to estimated vehicle count |
| FHWA, Traffic Signal Timing Manual (2008), chapters 4 and 5 | Concurrent and exclusive permissions, bounded green and clearance |
| Ma, Liu and Head (2014), Journal of Advanced Transportation 48, 1138–1152 | Joint evaluation of pedestrian phasing and timing |
| Kim, Lee and Kwon (2020), Journal of Korean Society of ITS 19, 116–128 | Demand and phase sequence in scramble delay comparisons |

Source data, code and configuration are retained locally. Codex assisted in developing and checking the intersection simulations, producing the figures and drafting this revision. The earlier design record documents AI assistance with freeway implementation and reporting. Individual ownership of the new components awaits confirmation by the two authors.

## Experimental checks and paired comparisons

Seven checks covered pairing, diagonal trips, empty demand, cohort accounting, detector recovery, future-data access and all 14 vehicle routes. Five additional runs checked 3,601 frames each. Three scored pulse and heavy-demand runs contributed another 40,503 audited frames with zero detected overlaps. Development exposed a mutual-yield deadlock. Vehicles and pedestrians now use one crossing commitment line. Across all 785 formal runs the longest phase was 84.2 s. Cohort counts balanced and all stop-line entries had compatible signals.

### Interpreting the recorded time

Vehicle delay uses a free-flow trip on the same route. The pedestrian reference uses the direct path between the same corners at the assigned walking speed. ID follows the person through both legs. Each unfinished traveler contributes elapsed time up to the common cutoff. Outflow counts vehicle exits in the evaluation window, including departures from the warm-up cohort.

The plotted queues count stopped vehicles below 0.5 m/s plus the external backlog. Detectors count vehicles below 2 m/s upstream of the stop line. The shared-lane blockage measure counts stopped through vehicles immediately behind turning leaders yielding to pedestrians. A queue can propagate further than this measure captures.

### Queue response in one paired run

At 1,010 s in the dispersed responsive scramble run for seed 281 and offset 0, the sampled north–south queue was 7 and the east–west queue was 13. The controller ended north–south green. By 1,032.2 s, the newest counts were 14 and 7, and the opposing-queue rule ended east–west green. Across this run, 51 vehicle greens ended on the competing-queue trigger and three on an empty served queue. Frequent returns to a mandatory exclusive phase can consume a large share of the cycle.

![Average contrasts across three signal offsets for each of five seeds at the central load. Positive values on the left favor concurrent crossings. Negative values on the right favor responsive timing. Horizontal marks give the means.](../../results/intersection_study/rq4_patterns.png)

## Reproducing the experiment and the report

The study selected fixed plans using 64 feasible development runs (seeds 101 and 102). The frozen evaluation contains 785 run records across the blocks below. Cases drawn from the same seed are matched comparisons. The 60 exploratory follow-up runs address changes in diagonal demand or clearance length. Motion audits are additional verification runs.

| Evaluation block | Run records | Experimental contrast |
|---|---:|---|
| Main demand grid | 270 | Three vehicle loads × three pedestrian loads × three right-turn shares × two plans × five seeds |
| Mechanism | 135 | Three demand settings × three diagonal shares × three plans × five seeds |
| Arrival timing | 120 | Two arrival patterns × three offsets × two plans × two policies × five seeds |
| Signal stress cases | 100 | Balanced, shift, heavy, missing or delayed inputs, paired across plans and policies |
| Model sensitivity | 50 | Five parameter settings × two plans × five seeds |
| Independent cycle | 10 | Two plans and five seeds at a representative demand point |
| Arrival pattern by load | 80 | Two vehicle loads × two arrival patterns × two plans × two policies × five seeds |
| Shorter arrival wave | 20 | A 60 s arrival window within each 600 s block |

### Output files

From the project root, run python3 tools/intersection_studies/intersection_study.py --all, followed by python3 tools/intersection_studies/intersection_results.py and python3 tools/intersection_studies/intersection_replay.py. The experiment requires NumPy and the figure script requires Matplotlib. Verification runs with python3 -m intersection.test_study. To rebuild the Word editions from this design record, run python3 tools/reporting/render_project_report.py with python-docx available.

A second diagnostic runs python3 -m intersection.test_study --audit-evaluation against the saved protocol. The follow-up comparisons use tools/intersection_studies/intersection_clearance.py, tools/intersection_studies/intersection_diagonal.py and tools/intersection_studies/intersection_followup_results.py. Run tools/intersection_studies/intersection_tables.py for the appendix tables and the phase counts. The original November 22 PDFs and Word documents are retained in archive/2026-11-29_reports_before_intersection_experiments.

The results/intersection_study directory contains the configuration overrides and frozen seed lists in protocol.json, chosen timings in fixed_plans.json, individual runs in summary.csv and effects for each independent seed in paired_effects.csv. The compressed run records retain arrivals, completed trips, observations and phase transitions. Group and approach measures are in group_metrics.csv. The two synchronized trajectories in comparison.html reproduce five minutes from the central fixed-plan experiment.


## Diagonal demand and the time needed to clear queues

### Diagonal demand in a lower-traffic case

The 27 primary demand cells suggested the closest comparison at 630 veh/h and 1,200 pedestrians/h. The exploratory follow-up kept those hourly demands and 20% right turns, then varied the share of pedestrians headed to the opposite corner. Five independent seeds (1103, 1217, 1301, 1423 and 1553) paired C and S within each share. Negative values favor the scramble.

| Diagonal demand | Mean S minus C (s/person) | Range across seeds | Seeds favoring S |
|---|---:|---:|---:|
| 20% | +9.60 | +7.4 to +11.3 | 0 of 5 |
| 35% | +5.37 | +3.7 to +7.6 | 0 of 5 |
| 50% | −0.13 | −1.9 to +2.1 | 3 of 5 |
| 65% | −4.83 | −6.3 to −3.0 | 5 of 5 |

At 65%, increasing assumed car occupancy from one to 1.5 reduces the mean scramble advantage from 4.83 to 1.22 s/person. Four of five seeds still favor it at this weight. Occupancy matters to a site decision because each stopped vehicle can carry more than one traveler.

### Completion-time sensitivity

A separate follow-up repeated ten C/S seed pairs at 600 pedestrians/h and 20% right turns. Requested arrivals, timings and vehicle behavior were identical. The extra clearance period grew from 600 s to 3,600 s after arrivals ended. All evaluation travelers completed their journeys in the longer runs. Residual entries below are mean counts of unfinished vehicles across five seeds.

| Vehicles/h | Clearance after demand | Residual C | Residual S | S minus C (s/person) |
|---|---|---:|---:|---:|
| 1,260 | 10 min | 0 | 41 | +185.1 |
| 1,260 | 60 min | 0 | 0 | +194.0 |
| 1,890 | 10 min | 29 | 278 | +261.8 |
| 1,890 | 60 min | 0 | 0 | +426.5 |

The initial cutoff understated the scramble penalty by 164.7 s/person at the higher vehicle load. This follow-up provides completed-trip comparisons for these two demand points. Across the 785 formal runs, every evaluation pedestrian completed the trip, and 388 runs retained at least one evaluation vehicle at cutoff. Other censored cases retain their common-cutoff interpretation.

Run tools/intersection_studies/intersection_clearance.py and tools/intersection_studies/intersection_diagonal.py with Python, followed by tools/intersection_studies/intersection_followup_results.py, to regenerate clearance_pairs.csv and diagonal_pairs.csv. Each difference can be traced to one demand table and two run records.

## Vehicle and pedestrian service by demand

The common-cycle fixed plans use 20% right turns and 35% diagonal demand. Rows report means across five seeds. Vehicle and pedestrian delay are accrued seconds per evaluation traveler of that mode. P95 is the mean of five within-run pedestrian waiting percentiles. Residual is the number of evaluation vehicles still present after the 600 s drain.

| Vehicles/h | Peds/h | Plan | Vehicle delay (s) | Ped. delay (s) | Ped. P95 (s) | Residual (veh) |
|---|---|---|---|---|---|---|
| 630 | 150 | C | 25.4 | 56.7 | 106.6 | 0.0 |
| 630 | 150 | S | 45.7 | 56.2 | 104.9 | 0.0 |
| 630 | 600 | C | 27.5 | 55.3 | 113.2 | 0.0 |
| 630 | 600 | S | 45.7 | 53.7 | 106.7 | 0.0 |
| 630 | 1200 | C | 28.4 | 56.1 | 114.6 | 0.0 |
| 630 | 1200 | S | 45.7 | 52.8 | 106.4 | 0.0 |
| 1260 | 150 | C | 50.5 | 60.4 | 112.6 | 0.0 |
| 1260 | 150 | S | 334.7 | 56.7 | 108.9 | 41.0 |
| 1260 | 600 | C | 60.5 | 56.3 | 116.5 | 0.0 |
| 1260 | 600 | S | 334.7 | 55.3 | 110.6 | 41.0 |
| 1260 | 1200 | C | 74.7 | 57.4 | 117.2 | 0.0 |
| 1260 | 1200 | S | 334.7 | 53.3 | 109.8 | 41.0 |
| 1890 | 150 | C | 232.7 | 61.5 | 121.0 | 11.4 |
| 1890 | 150 | S | 620.7 | 55.2 | 107.7 | 278.0 |
| 1890 | 600 | C | 272.8 | 58.8 | 120.8 | 29.0 |
| 1890 | 600 | S | 620.7 | 54.7 | 109.2 | 278.0 |
| 1890 | 1200 | C | 309.0 | 57.0 | 118.6 | 32.8 |
| 1890 | 1200 | S | 620.7 | 53.9 | 109.9 | 278.0 |

![Mean increase in accrued time with a scramble across all 27 volume and right-turn combinations at 35% opposite-corner demand. Each cell averages five paired runs.](../../results/intersection_study/rq3_demand.png)


## What changes when diagonal crossings open

All entries are paired differences in accrued seconds per person. Each row averages five seeds. The 630 veh/h cases use 20% right turns, while the other two cases use 30%. The intermediate plan E uses the scramble timing with perimeter crossings. Both components depend on this choice of intermediate plan.

| Vehicles/h | Peds/h | Diagonal share | E minus C | S minus E | S minus C |
|---|---|---|---|---|---|
| 630 | 600 | 0% | 17.4 | 0.0 | 17.4 |
| 630 | 600 | 35% | 28.2 | -19.8 | 8.4 |
| 630 | 600 | 60% | 36.0 | -33.8 | 2.2 |
| 1260 | 1200 | 0% | 128.3 | 0.0 | 128.3 |
| 1260 | 1200 | 35% | 133.3 | -19.8 | 113.5 |
| 1260 | 1200 | 60% | 139.1 | -35.0 | 104.1 |
| 1890 | 1200 | 0% | 171.4 | 0.0 | 171.4 |
| 1890 | 1200 | 35% | 173.9 | -15.8 | 158.1 |
| 1890 | 1200 | 60% | 175.8 | -27.9 | 147.9 |

![Changes in accrued time for the same five seed pairs. Error bars span the smallest to largest seed difference.](../../results/intersection_study/rq3_mechanism.png)


## Signal service under changes in demand and observation

Each row averages five seeds. Outflow is the number of vehicle exits in 30 minutes. Boundary is the maximum total external vehicle queue. Residual counts evaluation vehicles after the drain. Long waits count pedestrians whose longest single wait exceeded 120 s. Nominal demand has an unequal split by axis. The balanced case requests 315 veh/h on each arm. The shift transfers half the north and south demand to the side streets at 900 s.

| Case | Plan | Excess (s/person) | Outflow (veh) | Boundary (veh) | Residual (veh) | Long waits |
|---|---|---|---|---|---|---|
| balanced | C fixed | 189.1 | 512.4 | 95.4 | 30.8 | 8.6 |
| balanced | C responsive | 56.5 | 597.2 | 21.0 | 0.0 | 0.2 |
| balanced | S fixed | 273.9 | 475.4 | 143.8 | 78.4 | 25.8 |
| balanced | S responsive | 453.8 | 363.4 | 253.2 | 169.0 | 0.0 |
| direction shift | C fixed | 190.7 | 483.2 | 127.4 | 69.4 | 10.4 |
| direction shift | C responsive | 67.3 | 572.4 | 37.0 | 0.0 | 0.8 |
| direction shift | S fixed | 252.9 | 476.6 | 146.0 | 99.4 | 28.8 |
| direction shift | S responsive | 425.8 | 362.0 | 255.2 | 166.6 | 1.0 |
| heavy | C fixed | 354.7 | 769.2 | 381.4 | 201.2 | 23.4 |
| heavy | C responsive | 359.4 | 752.2 | 389.8 | 225.4 | 6.4 |
| heavy | S fixed | 446.3 | 683.4 | 486.4 | 375.8 | 65.0 |
| heavy | S responsive | 520.8 | 610.2 | 562.4 | 494.8 | 58.2 |
| missing | C fixed | 61.6 | 614.6 | 21.4 | 0.0 | 11.4 |
| missing | C responsive | 49.8 | 619.0 | 10.0 | 0.0 | 2.8 |
| missing | S fixed | 168.8 | 551.2 | 83.2 | 9.4 | 30.4 |
| missing | S responsive | 330.9 | 449.2 | 179.2 | 109.4 | 6.8 |
| delayed | C fixed | 61.6 | 614.6 | 21.4 | 0.0 | 11.4 |
| delayed | C responsive | 49.8 | 619.0 | 10.0 | 0.0 | 2.8 |
| delayed | S fixed | 168.8 | 551.2 | 83.2 | 9.4 | 30.4 |
| delayed | S responsive | 330.9 | 449.2 | 179.2 | 109.4 | 6.8 |


## Green allocation and delay by approach

At 1,260 vehicles/h and 600 pedestrians/h arriving in waves, each row below averages five seeds and three signal offsets per seed. WALK starts count exclusive pedestrian phases that began during the 30-minute arrival window. Vehicle green share is the fraction of that window spent on either vehicle green.

| Scramble timing | WALK starts per 30 min | Vehicle green share |
|---|---|---|
| Fixed | 12.5 | 55.9% |
| Responsive | 17.2 | 40.5% |

Accrued seconds of delay per requested vehicle, by entrance direction, averaged across five paired runs. The east and west approaches each have a shared through and right-turn lane. Additional queue maxima, pedestrian waiting, service counts and unmet demand appear in group_metrics.csv.

| Case | Plan | North | South | East | West |
|---|---|---|---|---|---|
| balanced | C fixed | 23.4 | 26.3 | 185.4 | 841.9 |
| balanced | C responsive | 52.4 | 42.1 | 47.4 | 86.9 |
| balanced | S fixed | 182.9 | 62.1 | 348.9 | 1001.4 |
| balanced | S responsive | 396.4 | 105.5 | 756.3 | 1453.2 |
| direction shift | C fixed | 32.8 | 26.5 | 275.6 | 614.1 |
| direction shift | C responsive | 45.8 | 47.1 | 83.5 | 105.1 |
| direction shift | S fixed | 159.3 | 64.3 | 491.1 | 559.2 |
| direction shift | S responsive | 400.8 | 119.7 | 574.5 | 1243.8 |
| heavy | C fixed | 569.7 | 164.1 | 756.0 | 861.3 |
| heavy | C responsive | 611.2 | 167.8 | 642.5 | 948.0 |
| heavy | S fixed | 750.9 | 346.7 | 893.1 | 833.6 |
| heavy | S responsive | 718.7 | 229.0 | 1210.1 | 1469.0 |


## Sensitivity to model and arrival assumptions

The outcome is S minus C in accrued seconds per person. The range covers five independent paired seeds. The time-step comparison uses 0.10 s against 0.20 s. Short pedestrian and left-turn gaps change 1.5 to 0.75 s and 6 to 4 s respectively. Slow walkers travel at 0.9–1.2 m/s, with longer signal clearance. The selected-cycle row uses the independently selected fixed plans.

| Change | Veh/h | Peds/h | Arrivals | Timing | Mean | Seed range |
|---|---|---|---|---|---|---|
| Selected cycle | 1260 | 1200 | dispersed | fixed | 63.2 | 9.7 to 102.8 |
| Base timing | 1260 | 1200 | dispersed | fixed | 113.5 | 101.2 to 124.0 |
| Half time step | 1260 | 1200 | dispersed | fixed | 120.1 | 114.3 to 136.1 |
| Left-turn gap | 1260 | 1200 | dispersed | fixed | 118.2 | 104.7 to 136.3 |
| Pedestrian gap | 1260 | 1200 | dispersed | fixed | 117.3 | 102.1 to 128.4 |
| Slow walkers | 1260 | 1200 | dispersed | fixed | 170.6 | 161.3 to 188.6 |
| Load | 630 | 1200 | dispersed | fixed | 6.7 | 5.6 to 8.0 |
| Load | 630 | 1200 | dispersed | responsive | 6.7 | -0.1 to 13.9 |
| Load | 630 | 1200 | pulse | fixed | 5.0 | 1.8 to 6.5 |
| Load | 630 | 1200 | pulse | responsive | 7.8 | 3.0 to 16.2 |
| Load | 1890 | 1200 | dispersed | fixed | 126.7 | 118.1 to 132.1 |
| Load | 1890 | 1200 | dispersed | responsive | 191.7 | 176.7 to 204.5 |
| Load | 1890 | 1200 | pulse | fixed | 133.2 | 121.1 to 145.5 |
| Load | 1890 | 1200 | pulse | responsive | 218.9 | 186.3 to 265.7 |
| 60 s wave | 1260 | 600 | pulse | fixed | 107.3 | 43.0 to 154.6 |
| 60 s wave | 1260 | 600 | pulse | responsive | 305.5 | 257.4 to 335.0 |

## Evidence for the freeway comparisons

### What an observed merge position can tell us

The default unmetered comparison holds the arrival schedule and driver seed (281) fixed. The MOBIL-style rule places the median closure merge at 556 m under IDM and 550 m under Newell. The following rules differ in how they model speed recovery and in their equilibrium capacity. Matching merge locations across these models leaves substantial uncertainty in downstream discharge.

A separate sweep removes ramp traffic and holds demand steady for ten minutes. At 2,400 requested vehicles/h the two IDM–LMRS settings passed nearly all arriving traffic. Across four loads from 3,900 to 4,800 requested vehicles/h, earlier and shorter anticipation averaged 3,312 and 3,096 veh/h, respectively, at the 900 m detector over the final five minutes. The retained runs do not isolate distance from time anticipation or estimate queue recovery after a peak.

### Waiting and departures with a two-to-one closure

Each pair uses the same arrival schedule and driver draw for metered and unmetered traffic. Exits and total accrued delay are measured over ten minutes. Ramp-side delay includes both the external ramp queue and travel on the ramp. The mainline component includes external mainline waiting.

| Driver seed | Exits without meter | Exits with meter | Delay without meter (veh·min) | Delay with meter (veh·min) |
|---|---:|---:|---:|---:|
| 281 | 173 | 180 | 109.9 | 49.6 |
| 1 | 162 | 180 | 186.9 | 46.6 |
| 2 | 180 | 180 | 23.4 | 52.2 |

Across the broader set of scenarios, nine of 84 metered comparisons reduced total delay by at least 2% against their matched unmetered run. This count describes the chosen scenarios and policies. In the default three-to-two closure, disabling the forecast term raised total delay from 208.4 to 210.7 vehicle-minutes. Detector faults increased segment-count error from 2.20 to 4.28 vehicles and delay to 215.4 vehicle-minutes. The matched unmetered run accrued 203.4 vehicle-minutes.

The comparison scripts are tools/freeway_studies/compare_lane_change.py, tools/freeway_studies/compare_models.py and tools/freeway_studies/metering_study.py. Their summaries are in the lane_change_comparison, model_comparison and metering_study folders under results. Closure-merge positions for Newell come from results/freeway_newell/closure/lane_changes.csv. The one-second exit histories for the default policies are in results/freeway/data.json.

