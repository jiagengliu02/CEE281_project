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

![Changes in accrued time for the same five seed pairs. Error bars span the smallest to largest seed difference.](../results/intersection_study/rq3_mechanism.png)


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

At 1,260 vehicles/h and 600 pedestrians/h arriving in waves, each row below averages five seeds and three signal offsets per seed. WALK starts count exclusive pedestrian phases that began during the 30-minute arrival window. Vehicle green share is the fraction of that window spent on either vehicle green.

| Scramble timing | WALK starts per 30 min | Vehicle green share |
|---|---|---|
| Fixed | 12.5 | 55.9% |
| Responsive | 17.2 | 40.5% |


## Which approaches absorb delay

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

