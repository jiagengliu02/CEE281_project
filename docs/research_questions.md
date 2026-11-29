# Research questions

四个问题分属两个独立场景。RQ1 和 RQ2 研究高速公路施工区。RQ3 和 RQ4 研究以 UCLA 南入口 Westwood Boulevard 与 Le Conte Avenue 为原型的信号交叉口。英文问句与报告正文一致。原始假设、计划的实验及课程要求映射保存在[实验前研究设计](../archive/2026-11-29_before_intersection_experiments/RQ.md)。

## RQ1 施工区的合流位置能解释放行能力吗？

**Can merge location alone explain how much traffic a freeway work zone serves?**

在相同跟驰规则下，提前准备合流使车辆更早驶离封闭车道，也提高了下游放行量。但换一组跟驰规则，两组车都在车道尽头附近合流，合流位置中位数仅差 6 米，下游流量却相差约 800 辆/小时。因此，用现场合流位置校准模型之后，还需要用独立的下游计数核验它能否重现放行能力。实验同时调整了预期距离与时间，无法从中推算标志该放在何处。[跟驰模型对照](../results/model_comparison/modes.csv) · [换道模型对照](../results/lane_change_comparison/modes.csv)

## RQ2 匝道限流什么时候真的节省了出行时间？

**When does holding vehicles at a freeway entrance save more time on the mainline than it adds at the ramp?**

三车道减为两车道的基准工况里，限流给主线省下约 40 车·分钟，却在入口多花了 45 车·分钟。两种方案的累计驶出数在整个十分钟内始终相差不超过三辆。换成两车道减为一车道，同一控制规则在无控制时放行受阻的两次运行中增加了驶出量，也节省了总时间。原本就能顺利放行的那次运行中，总延误反而翻倍。评价匝道控制要同时看累计驶出曲线和两边的等待。[计量实验](../results/metering_study/grid.csv) · [预测和检测故障对照](../results/metering_study/information_tests.csv)

## RQ3 行人直达对角街角，什么时候值得让全部车辆停下来？

**When do direct diagonal crossings save enough time to justify stopping all vehicles?**

比较两种过街安排。一种让行人随相容车流过街，到对角街角需走两段。另一种设全行人相位，允许一次斜穿。判断标准是所有出行者的平均时间，每辆车先按一人计。

在同样的每小时 630 辆车、1,200 名行人和 20% 右转设定下，当对角出行的设定比例为 35% 时，五组配对都支持随车流过街。提高到 65% 后，五组都支持全行人相位。50% 时结果分化。在 65% 工况中，全行人相位让去对角的行人平均少花 33 秒，让去相邻街角的人多花 13 秒，也让司机多花 19 秒。现场调查应跟踪行人的起终点，单数横道上的过街人次会把两段行程重复计入。上述比例来自低车流工况，车辆载客量也会影响权衡。[逐种子与分人群结果](../results/intersection_study/diagonal_pairs.csv)

## RQ4 同样多的行人成批到达，响应式配时更有用吗？谁从中受益？

**Does queue-responsive timing help more when the same pedestrians arrive in waves, and who gains under each crossing plan?**

在相同到达总量、行人目的地和车辆到达记录下，只改变行人到达的时刻。对角出行设为 35% 时，成批到达没有改变所测固定配时下的过街方案排序。随车流过街时，成批到达对响应式配时收益的影响在不同种子间有正有负。全行人方案下，行人较长的等待确实缩短，但控制器更早结束车辆绿灯，每次重回行人相位都要留足清空时间。中心需求的脉冲实验里，车辆绿灯占比从 56% 降到 41%，车辆积压增加。对角需求接近两方案打平时，波峰能否改变选择仍待检验。[到达波形的配对效应](../results/intersection_study/arrival_interactions.csv) · [相位与服务指标](../results/intersection_study/appendix_tables.md)

研究结论针对合成需求下的运行效率。正文第 2 页给出高速公路证据，第 4–5 页回答两个路口问题，第 6 页说明方向需求变化、检测失效以及现场决策需要的观测。[六页报告](reports/final_report_six_pages.pdf) · [完整设计记录](reports/project_design_record.md)
