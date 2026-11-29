# 实验结果索引

| 研究问题 | 先看什么 | 对应的运行记录 |
| --- | --- | --- |
| RQ1 · 施工区合流与放行量 | [换道模型对照](lane_change_comparison/modes.csv)、[跟驰模型对照](model_comparison/modes.csv) | `freeway/` 是基准工况，`freeway_*/` 保存模型、交通需求及合流位置的变体。 |
| RQ2 · 匝道限流与总延误 | [限流策略比较](metering_study/grid.csv)、[完成出行的配对结果](rq2_paired_check/summary.csv) | `rq2_two_lane_trace/` 保存两车道高峰诊断，`metering_study/` 包含预测和检测故障对照。 |
| RQ3 · 对角过街与行人专用相位 | [按出行方向配对的结果](intersection_study/diagonal_pairs.csv)、[路口几何图](westwood_leconte/geometry_review.png) | `westwood_leconte/` 保存几何演示，`intersection_study/` 保存信号方案的比较实验。 |
| RQ4 · 行人到达波动与响应式配时 | [到达波形的配对效应](intersection_study/arrival_interactions.csv)、[信号相位统计](intersection_study/appendix_tables.md) | [实验协议](intersection_study/protocol.json)记录配置和种子，本地生成的逐次运行日志在 `intersection_study/runs/`。 |

汇报用图集中在 `figures/`，路口实验图与其数据同放在 `intersection_study/`。论文的 LaTeX 数值表位于 `final_report_tables/`。旧版路口模型的输出保存在 `intersection/`、`intersection_offramp/`、`signal_study/` 和 `offramp_study/`。

部分结果只在本地生成。新检出项目时，可按[论文复现说明](../README.md#reproduce-the-final-paper)生成论文所需数据。
