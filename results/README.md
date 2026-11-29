# Results used in the final paper

| Question | Result | Supporting data |
| --- | --- | --- |
| RQ1 · Does merge location explain discharge at a freeway lane closure? | [Merge positions and downstream flow](final_report_tables/merge_discharge.tex) | [Lane-change locations](lane_change_comparison/merge_positions.csv), [lane-changing model runs](lane_change_comparison/modes.csv), [car-following model runs](model_comparison/modes.csv) |
| RQ2 · When do mainline time savings outweigh ramp delay? | [Completed-trip delay by paired trial](rq2_paired_check/completed_trip_effects.pdf) | [Paired trips by seed and scenario](rq2_paired_check/pairs.csv), [scenario means](rq2_paired_check/summary.csv), [two-to-one peak counts](rq2_two_lane_trace/peak.csv) |
| RQ3 · When does a direct diagonal crossing justify an exclusive pedestrian phase? | [Travel time by destination](intersection_study/rq3_diagonal_balance.png) | [Paired destination results](intersection_study/diagonal_pairs.csv), [fixed-plan comparisons](intersection_study/paired_effects.csv) |
| RQ4 · How do pedestrian arrival waves affect responsive signal timing? | [Phase timeline and vehicle queue](intersection_study/rq4_scramble_trace.png) | [Arrival-pattern comparisons](intersection_study/arrival_interactions.csv), [phase durations and service measures](intersection_study/appendix_tables.md) |

The [aerial comparison](westwood_leconte/westwood_site_comparison.pdf) and [geometry review](westwood_leconte/geometry_review.png) show the intersection used in the study. The [experimental protocol](intersection_study/protocol.json), [selected signal plans](intersection_study/fixed_plans.json), [per-run outcomes](intersection_study/summary.csv) and [approach-level measures](intersection_study/group_metrics.csv) support the [paper tables](final_report_tables/).

The [reproduction commands](../README.md#reproduce-the-final-paper) generate the vehicle trajectories, per-trip logs and other intermediate files used to build these results.
