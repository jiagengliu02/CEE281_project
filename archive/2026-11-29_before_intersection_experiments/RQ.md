# Research Questions and Experiment Design

**Discussion draft — revised November 29, 2026**

本文提出四条研究问题：两条针对 freeway work zone，两条针对 Westwood / Le Conte intersection。英文问题可用于后续报告，中文部分说明研究意义、机制假设和实验设计。后续图表与网页使用英文。

**状态：仅修订研究设计；未修改原报告、仿真代码或实验结果。下文假设均待检验，需求、配时和控制参数均为拟议实验设定，不代表现场测量。**

| RQ | Focus | 希望得到的知识 |
| --- | --- | --- |
| RQ1 | Merge anticipation and freeway breakdown | 提前合流如何改变拥堵形成与消散，结论在什么驾驶行为假设下成立 |
| RQ2 | System benefits of ramp metering | 控制何时改善瓶颈服务，何时主要重新分配等待，以及信息质量何时会改变判断 |
| RQ3 | Mechanisms and applicability of pedestrian scrambles | 人车分时与对角线直达各产生什么作用，何种需求下值得承担车辆全停的时间代价 |
| RQ4 | Arrival concentration and responsive signal timing | 小时流量相同时，两种方案的排序是否因到达时间结构改变，响应式配时能否改善这种影响 |

Freeway 和交叉口是独立实验环境。交叉口沿用已重建的一处道路；不恢复出口匝道交叉口场景。检测、估计与预测进入 RQ2 和 RQ4，作为检验控制机制与可靠性的实验内容，不另列研究问题。

## RQ1 — Merge anticipation and freeway breakdown

> **How does merge anticipation affect the onset and persistence of congestion at a freeway work zone, and how robust are these effects to car-following and lane-changing assumptions?**
>
> **提前合流在什么需求条件下能够抑制施工区拥堵？什么时候会因车道利用不足或扰动转移而失效？这些结论对驾驶行为假设是否稳定？**

### Research value

“某个模型的平均延误较小”不足以解释施工区运行。这里关心的是行为如何改变合流位置、车道利用和车辆放行，进而影响拥堵是否出现、维持多久，以及需求下降后多久能够恢复。

如果提前合流的效果随需求或模型假设改变，研究应指出适用条件；如果效果稳定，则应给出相应的微观机制证据。提前合流参数代表模拟中的驾驶预期，不能直接等同于真实标志、强制早合流或 zipper merge 管理措施的实施效果。

### Competing hypotheses

- **H1a — Smoother merging:** 较早准备合流可能减少车道末端的急减速和集中换道，保持更连续的放行，并缩短高需求结束后的排队恢复时间。
- **H1b — Underused space:** 过早放弃即将封闭的车道可能减少上游可用储存与车道利用；排队位置提前并不必然意味着瓶颈服务改善。
- **H1c — Behavioral dependence:** 合流后的短时跟驰间距、让行与加速恢复可能决定收益是否存在。仅改变合流位置，未必足以复现另一行为模型的放行表现。

三项均为待检验的解释。不能预设本模型必然出现现实中的 capacity drop，也不能把所有排队都称为容量下降。

### Identification and comparisons

基础道路为现有 1 km、三车道变两车道施工区，渐变段始于 500 m，完全封闭段为 650–850 m。实际可用车道终点按车宽与净空规则确定，不能直接当作 650 m。

1. **先隔离施工区机制。** 使用无入口匝道流量的工况，设置开放道路对照；对恒定需求扫描，覆盖低负荷、拥堵出现附近和持续排队。随后用一次升高再降低的需求过程研究恢复。
2. **在同一模型内改变提前程度。** 以 IDM + LMRS 为主，比较默认与较短预期设置。当前两个配置同时改变 `x0_m` 和 `t0_s`，因此初步对比只能归因于这一组设置；在关键工况分别改变一个参数，辨别距离与时间预期的作用。
3. **用第二模型检验解释。** 对照 IDM + MOBIL-style 与 Newell + 同一 MOBIL-style，考察跟驰假设；对照 IDM + MOBIL-style 与 IDM + LMRS，考察完整换道规则。后一对照包含多项机制差异，不能把全部差值归因于提前合流。
4. **做有限的外推检查。** 在少量代表工况加入入口匝道，检验施工区机制是否仍成立。不构造当前实现不支持的 Newell × LMRS 组合。

跨模型同时报告相同绝对需求和相对于独立参考容量的需求水平。参考容量在独立开发运行中测量，并说明定义；不把某模型天然较低的容量误解释为提前合流策略本身无效，也不通过归一化隐藏绝对性能差异。

### Evidence and interpretation

| Evidence | 支持的判断 |
| --- | --- |
| 合流位置、各车道流量与占用分布 | 驾驶行为是否真的改变，封闭车道是否过早空置 |
| 合流附近减速度、速度时空图、跟驰间距 | 扰动是否减弱，是否只是移向上游；这些量不直接代表碰撞风险 |
| 持续排队出现的需求区间、排队持续时间 | 拥堵形成条件是否改变 |
| 排队状态下的下游放行率、累计驶出曲线 | 是否产生可辨认的服务能力变化 |
| 全系统延误、边界外等待、需求回落后的恢复时间 | 改善是否覆盖整个系统，而不仅是画面内某一段 |

事前固定排队的速度阈值、持续时间、检测位置和统计窗口。需求不足时的低流量不能被解释为低容量；未观察到稳定排队时，不报告“拥堵后放行能力”。

**能够回答 RQ1 的结果：**建立“提前预期 → 合流与跟驰变化 → 放行和排队变化”的证据链，并明确在哪些需求和模型条件下成立。若提前合流只移动队列位置而未减少总延误，也是一项完整结果。

**Planned figures:** *Merge anticipation and breakdown*；*Lane use and merge locations*；*Congestion recovery after a demand peak*。

## RQ2 — System benefits of ramp metering

> **Under what demand and merging conditions does ramp metering reduce total system delay, and how do detector errors and short-term prediction affect the reliability of those benefits?**
>
> **入口匝道控制在什么条件下能通过改善合流与瓶颈放行减少总延误？什么时候主要把等待留在匝道？检测误差和短期预测会不会改变这一判断？**

### Research value

管理者可以通过限制入口车辆使主线看起来顺畅，但匝道和模型边界外的等待仍然存在。该问题要求把控制的物理收益、等待分配和信息需求一起解释清楚，给出采用控制的条件，而非简单排列控制器名次。

RQ1 解释未计量条件下的行为与瓶颈机制；RQ2 保持对应行为条件，研究主动限制入口需求是否改变系统结果。

### Competing hypotheses

- **H2a — Discharge protection:** 若计量能够减少不利合流扰动并改善瓶颈放行，总延误可能下降。
- **H2b — Waiting redistribution:** 若累计完成过程基本不变，主线延误下降可能被匝道及边界等待抵消。
- **H2c — Information matters selectively:** 预测可能在需求转折附近有价值，在稳定需求或瓶颈无法增加服务时收益有限；延迟或缺失的信息也可能使控制过度限制或放行。

不能仅凭主线速度上升支持 H2a；也不能仅凭某个短窗口的平均放行率相近就断言 H2b。

### Identification and comparisons

比较四种现有方案：无计量、合理固定间隔、预测驱动规则、基于估计路段车辆数的 ALINEA variant。最后一种不是原始占有率 ALINEA 的完整复现。

- 在同一三变二车道施工区，分别改变总需求和入口匝道比例；相同总需求下改变来源比例，用于识别合流负荷的作用。
- 选取低于、接近和超过参考服务能力的条件；同时保留需求升降过程，观察控制对恢复的影响。
- 对关键收益或反转工况，使用 RQ1 的行为模型对照；两变一车道只作为单独的结构性压力测试。
- 固定间隔、反馈阈值、队列保护等参数在独立开发集上确定。跨模型采用统一的基线建立规则与相同调参预算，说明哪些参数重新确定、哪些保持不变。

不对需求、模型、信息错误、预测器全部做完整组合。先辨认控制有收益、无收益和失效的代表条件，再在这些点检验信息作用。

### Information experiments within RQ2

| Comparison | 需要回答的问题 |
| --- | --- |
| 估计状态与仅用于评分的真值 | 估计目标、检测覆盖范围和误差是否明确 |
| 同一控制器开启/关闭短期预测 | 预测是否实际改变动作和总延误 |
| EMA 与 moving-average，统一 30 s 时域 | 预测准确度改善是否转化为控制收益 |
| 正常、缺失、延迟报告 | 错误是否跨越关键控制阈值，备用控制何时进入与恢复 |

信息消融保留相同控制结构和其他参数，避免同时更换整个算法。预测关闭的含义必须明示；目前把预测项设为零的实验，与改用当前测量外推的实验并不等价。扩大检测覆盖只作为必要时的补充，并清楚定义新增可观测车辆。

估计 MAE 使用 veh，流量预测误差使用 veh / 30 s。记录观测、估计、预测、决策和实际动作的时间戳；控制器只能使用当时已收到的信息，不能使用未来需求表或未观测真值。

### Evidence and interpretation

全系统延误按互不重叠的空间状态统计：

`D_total = D_mainline_road + D_ramp_road + D_external_boundary_wait`

边界等待必须区分主线与匝道来源，并避免在匝道分项和边界分项中重复相加。旧脚本的统计口径须先核查，不能仅因字段名相似直接拼接。

除总延误外，输出分项延误、累计到达与驶出、排队状态下的放行、匝道储存使用、最大与剩余队列、备用控制时长。入口受阻时保留所有外部请求，不把实际插入流量当作全部需求。

**能够回答 RQ2 的结果：**划分有净收益、主要转移等待和明显恶化的条件，并用合流与累计完成过程解释。若预测 MAE 更低但总延误没有改善，应明确其控制价值有限；若收益依赖某个行为模型或理想观测，应明确这一依赖。

**Planned figures:** *Where the delay goes*；*Cumulative departures with and without metering*；*Prediction accuracy versus control benefit*。

## RQ3 — Why and when a pedestrian scramble helps

> **Under what demand and turning conditions does an exclusive pedestrian scramble reduce total person travel time, and how much of its benefit comes from separating pedestrians from turning vehicles versus providing direct diagonal crossings?**
>
> **在什么人车需求和转弯条件下，全行人过街能减少总人员出行时间？收益主要来自人车分时后解除转弯阻塞，还是来自对角线直达减少绕行与二次等待？**

### Research value

两种过街组织同时改变行人路径和车辆服务方式，仅比较平均延误无法说明为什么出现差异。这里要解释：为行人增加一个车辆全停阶段所付出的时间，是否被更顺畅的车辆放行和更直接的行人行程补偿。

特别关注当前不对称路口中的共享直行/右转车道：队首右转车让行时，后方直行车也可能等待。由此提出一个可被否定的假设：在某些条件下，全行人过街虽然增加车辆红灯时间，却可能降低车辆总延误。

### Competing hypotheses

- **H3a — Separation benefit:** 较多转弯与行人相遇时，人车分时可能降低车辆绿灯期间的让行阻塞，并解除共享车道内对直行车的连带影响。
- **H3b — Route benefit:** 对角线 OD 较多时，直接过街可缩短步行路径并减少第二次等待；即使车辆侧无收益，总人员时间也可能下降。
- **H3c — Phase cost dominates:** 当上述收益不足时，独立行人阶段占用的车辆服务时间及行人等待该阶段的时间，可能使全向方案更差。

研究同时允许“车辆和行人都改善”“一方改善、一方承担代价”“无明显差异”等结果，不预设赢家。

### Strategies and mechanism comparison

所有方案使用同一处已重建道路，保留相同车道、横道端点、进口储存空间与车辆运动规则。

| Strategy | Pedestrian service | Diagonal OD |
| --- | --- | --- |
| C — Concurrent crossings | 随相容车辆相位过街，冲突转弯车辆让行 | 沿两条侧边横道完成 |
| E — Exclusive perimeter crossings | 独立行人阶段，仅开放四边横道 | 沿两条侧边横道完成 |
| S — Pedestrian scramble | 独立行人阶段，开放四边及对角线 | 可以直接对角线过街 |

**C 与 S 是实际研究的主比较；E 是少量代表工况中的机制对照，不增加另一处道路。** “分方向”指 concurrent crossings，不是四个方向各自轮流占用专用行人阶段。

分两层分析，避免把机制分解和实际方案比较混在一起：

1. **Mechanism comparison:** E 与 S 使用相同车辆相位、WALK 及满足 S 的清空时间，使路径许可成为主要差异；C 与 E 在共同可行周期下比较人车分时及其时间成本。对 E 中的两段过街，若到达中间街角时许可仍有效，应允许继续，不能人为强制等下一周期。
2. **Operational comparison:** C 与 S 分别在开发需求上选择合理配时，采用相同候选范围和调参预算。在代表点允许独立选择周期，检验结论是否只是共同周期约束的产物。

在第一层同一组需求与固定计划下，可报告 `D(S)-D(E)` 与 `D(E)-D(C)`，两者之和等于 `D(S)-D(C)`。这是一种依赖对照设置的顺序分解，不能当作唯一、可普遍迁移的机制贡献比例。E 保留较长清空时间产生的机会成本，在第二层的合理配时检查中单独说明。

### Demand design and fairness

先用分散、稳定的到达研究基本适用条件；时间集中性留给 RQ4。

- **Vehicle demand:** 以当前 N/S/E/W = 420/400/220/220 veh/h 为合成基准，初拟 0.5×、1.0×、1.5×，由独立 pilot 检查是否覆盖低负荷与饱和附近。
- **Pedestrian demand:** 初拟整个路口总量 150、600、1,200 persons/h；不是每条横道的流量。
- **Turning and diagonal OD:** 主比较先固定右转 20%、左转 18%、对角线 OD 35%；在低负荷、策略差异较小及高负荷的预定代表点，改变右转比例与对角线 OD 比例，并加入 E 对照。仅关键交互点扩展组合。
- 同一种子内，C/E/S 复用车辆到达、转向、驾驶参数，以及行人到达、起终点和步速。对角线行人走两段时保留同一个 ID，计入全部步行、街角衔接与第二次等待。
- 绕行路线使用预定规则分配，不读取未来信号或试验结果。没有现场 OD 数据时，明确这些比例是情景假设。

先筛选再深入的设计，在 pilot 后固定代表点和评价网格；不依据最终测试结果只挑有利点补图。

### Evidence and decision rule

**机制指标：**车辆因行人让行的阻塞时间、共享车道内受队首转弯车影响的时间、各转向放行率、有效绿灯利用、行人步行距离及第一次/第二次等待。阻塞原因须用预先定义的互斥分类或清楚标注的重叠分类记录；日志归因是机制证据，不能自动当作反事实因果贡献。

**结果指标：**全系统总人员时间、车辆和行人分项、各进口延误、行人等待分布及 P95、最大与剩余队列、未完成行程。车辆载客先按 1 人/车，代表点检验 1.5 人/车权重；本阶段不声称包含公交乘客效益。

对完整完成的同一批行程，采用共同的 OD 参考时间计算人员额外时间：

`Delta_D = D_person(S) - D_person(C)`

负值表示 S 的总人员额外时间较小。两方案共同参考相同 OD、步速和车辆转向路径；不能为 C 单独使用更长绕行路径作零延误基准。同步展示原始 OD 旅行时间及各群体分项。

服务约束包括行人等待目标、次要进口服务和储存限制，具体值在实验前冻结。整体平均更低但某群体明显恶化时，应报告代价；违反预定约束时，不能仅凭总量宣布方案可取。

**能够回答 RQ3 的结果：**给出有证据支持的适用区间，解释分时、路径缩短和车辆全停成本如何共同决定排序。若只有对角线行人受益、车辆未改善，应直接报告；若共享车道阻塞未形成，也应否定相应机制假设。

**Planned figures:** *When does the scramble help?*；*Separation benefit versus diagonal access*；*Who benefits and who waits?*；同一行人 OD 的两方案时间线及网页并排回放。

## RQ4 — Arrival concentration and responsive signal timing

> **At equal hourly demand, can concentrated pedestrian arrivals reverse the relative performance of scramble and concurrent crossings, and can detector-responsive timing limit the resulting delay without excessive pedestrian or minor-approach waiting?**
>
> **小时人车流量相同时，行人集中到达会不会改变两种过街方案的优劣？基于当前检测和等待信息调整配时，能否改善这种影响，同时避免行人或次要进口等待过久？**

### Research value

小时流量无法描述一批人何时到达、持续多久、与车辆绿灯如何重叠。校园下课后的集中到达可作为有解释力的假设情景，但目前没有证据将其称为该路口的实测规律。

这个问题检验按平均需求选方案是否可靠，并明确响应式控制应解决什么：在需求总量不变时，适应时间分布造成的服务错配。它与 RQ3 的区别是研究时间结构和控制响应，而非再次扫描更大的流量。

### Competing hypotheses

- **H4a — Concentration penalty:** 同一批行人在短窗口到达，可能造成较长的转弯阻塞和共享车道排队，使 S 相对 C 更有利。
- **H4b — Gap benefit:** 集中到达也可能在两波人流之间留下较完整的转弯机会，使 C 更有利；所以不能预设集中性一定增加某方案的延误。
- **H4c — Timing mismatch:** 差异可能主要由人流与信号的相对时刻引起。若响应式配时有效，两种组织的排序或差距可能发生变化；若只能通过过度牺牲次要进口改善总量，收益应受到约束。

### Controlled arrival experiment

选取 RQ3 中预先确定的低负荷、接近方案分界和高负荷代表需求，构造两类到达表：

- **Dispersed:** 行人分散在评价时段内到达。
- **Concentrated:** 相同人数集中在若干窗口到达，改变集中窗口宽度，保持总人数和最终 OD 分布不变。

例如 600 persons/h 可构造为分散到达，或每 10 min 一组 100 人；这只是需求生成示例。两类到达共享相同个体、OD 和步速，车辆到达表保持不变，只改变行人的到达时刻。

用多个预定信号起始偏移及独立种子检验相对时刻，避免所有脉冲刚好与某周期锁定。集中窗口、组间隔和评价长度需覆盖多组到达；先固定人数再重排时间，不能仅令两类随机过程的期望流量相同。行人密度过高时，须核查模型的横道通行与人群相互作用能力；若尚不能表示拥挤，限定实验范围并说明局限。

### Crossing strategy × timing policy

| | Fixed timing | Detector-responsive timing |
| --- | --- | --- |
| Concurrent | C-Fixed | C-Responsive |
| Scramble | S-Fixed | S-Responsive |

固定方案在开发需求上合理确定，测试时保持不变。响应式方案在各自既定过街组织内调整相位时间，主实验不逐周期切换 C/S，也不在仿真中途改变行人的目的地或路径许可制度。

实现一个可解释的有界策略：使用当前车辆计数/队列估计、行人请求和等待年龄调整绿灯分配；规定最小/最大绿灯、请求服务、最大等待触发与备用计划。若加入行人人数输入，明确计数传感器假设；普通按钮只表示请求，不能当作真实人数。决策不能知道下一次人流脉冲何时出现。

两种组织采用相同信息条件与调参预算，始终满足车辆、行人清空规则。等待目标在高需求下不一定可行，须记录违反情况和原因，不能靠不合理压缩清空时间来达标。

### Mechanism and robustness checks

首先比较每种组织内响应式相对固定配时的变化，再比较相同控制类别下 S 与 C 的变化，避免将组织变化和算法变化合并成一个原因。

使用与 RQ3 相同的人员时间指标，可定义：

`Benefit(pattern) = D_fixed(pattern) - D_responsive(pattern)`

`Extra_benefit_for_concentration = Benefit(concentrated) - Benefit(dispersed)`

此差值分别在 C 和 S 内计算。如果响应式在两种到达模式下改善相近，应报告一般配时收益，不能将其全部归因于解决集中到达。

最少覆盖稳定均衡需求、方向需求转移、行人脉冲、检测故障或延迟、高需求。方向转移与高需求属于外部压力测试，不混入“同一小时总量、只改变时间结构”的主要因果比较。

在代表条件加入预定缺失/延迟窗口，记录错误观测如何影响相位动作及恢复；备用为该组织对应的固定配时。物理层保持清空约束，故障切换不能截断正在过街的人或黄灯/全红。再用较慢步速及相应清空时间、让行间隙、启动放行行为和较小时间步检验主要排序。

### Evidence and interpretation

除 RQ3 的结果指标外，记录行人到达曲线、横道占用、各进口队列、最长等待、服务约束违反次数与持续时间、相位时间线、备用和恢复时刻。

**能够回答 RQ4 的结果：**判断 `Delta_D` 在分散与集中到达之间是否出现跨种子与偏移仍可辨认的符号变化；若排序不变，则量化其稳定程度和代价变化。进一步说明响应式收益是否来自及时服务集中到达，是否依赖可靠计数，以及是否以某群体长期等待为代价。

**Planned figures:** *Same hourly demand, different arrival patterns*；*Does arrival concentration change the preferred crossing strategy?*；*Responsive timing, queues, and waiting constraints*。

## Shared experimental protocol

### Development, evaluation, and uncertainty

- 几何核对、模型调试、参考容量和配时选择使用独立 pilot / development 数据；最终需求点、代表工况、控制规则、指标和种子在评价前冻结。
- 每次运行保存模型版本、配置、完整需求表与种子，明确哪些比较共享到达时刻，哪些仅共享个体而有意改变到达时刻。
- 每个条件初始使用 5 个配对评价种子，展示全部配对差值。RQ4 的信号偏移属于实验因素，与随机种子分开记录。
- 若差值与随机波动相当，报告证据不足；后续增加样本须采用事先声明的规则，不反复运行直到得到期望符号。有限网格只能支持区间判断，不能宣称精确连续临界线。

### Time accounting and unfinished trips

交叉口初拟 300 s 初始运行期、1,800 s 评价需求期，长度须在 pilot 中检查。RQ4 另需覆盖多组脉冲。方案从相同初始状态与相应配对需求出发，评价开始时不清空已由策略形成的队列。

以评价需求期内到达的同一批行人为单位追踪完整行程，车辆同理。停止新增需求后继续运行，直到所有比较方案的评价群体完成或达到预先声明的共同截止时间。存在未完成行程时：

- 报告残余车辆、行人、道路与边界等待，并保留初始运行期遗留需求的单独标记。
- 用同一评价群体在共同截止时刻前的累计系统内人员时间统计已发生的时间，外部等待也在系统边界内。
- 标明右删失；不把已完成者平均值当作全体表现，也不将尚未发生但必然存在的后续等待视为零。

Freeway 同样包含外部请求和边界等待，并核对已有指标与上述定义是否一致。清空需要的尾段和完整群体定义必须一致，不能让一个方案的拥堵在统计时被提前截掉。

### Verification and limits

- 检查车辆/行人守恒、路径衔接、车道接收空间、停止线许可、转弯让行、相位顺序与清空。
- Concurrent 模式检查相交的人车冲突区域是否被不相容运动同时占用，不能采用“有任何行人就禁止所有车辆”的全路口锁定规则。
- 两种组织共用车辆动力学与接收规则；检查目前保守连接路径预约是否人为压低放行，尤其是共享车道阻塞。
- 安全逻辑验证用于发现模型错误。没有事故模型或经过验证的冲突指标时，结果只支持运行效率与服务评价，不声称降低现实碰撞率。
- 目前是参考真实几何的合成实验。车流、OD、步速和配时未经现场标定，结论须带假设与敏感性范围，不能直接作为该真实路口的最终改造建议。

## Implementation readiness and staged work

| Work | Current basis | Required before experiments |
| --- | --- | --- |
| RQ1 | 已有 IDM、Newell、MOBIL-style、LMRS 及比较脚本 | 核查版本和参数差异，补齐受控的提前程度、需求回落与车道利用指标 |
| RQ2 | 已有计量策略、观测/估计/预测日志和研究脚本 | 核查全系统延误分解，落实独立基线选择与代表信息实验 |
| RQ3 | 已有同一道路的几何与 scramble 演示 | 实现 concurrent、完整 OD 与两段行程、局部让行、机制日志及 E 对照 |
| RQ4 | 已有固定演示相位 | 实现可控脉冲到达、响应式配时、故障与备用、服务约束和配对评价 |

当前展示是道路与运动演示，不是四条问题的实验证据。旧结果只有在模型版本、配置和评价口径一致时才复用；旧报告数字不是预定结论。

下一阶段先完成交叉口比较所需机制与同需求的 C/S 网页演示，供逐步检查；随后冻结实验协议、运行实验和英文图表，最后重写报告。本轮停留在 RQ 文档修订。

## Course requirements and research positioning

课程要求通过以下内容落实，而研究问题以机制和决策为中心：

| Requirement | Location in this design |
| --- | --- |
| 微观驾驶行为、CEE281 第二模型与敏感性 | RQ1，及 RQ2 关键控制结论的跨模型检查 |
| 观测、估计、短期预测与 TMC 闭环 | RQ2 的信息实验和完整决策日志 |
| 固定配时与感应/自适应信号比较 | RQ4 的 C/S × Fixed/Responsive 对照 |
| 均衡需求、方向变化、检测故障、高需求 | RQ4 主比较与压力测试，保持因果比较边界清楚 |
| 延误、通过量、最大/剩余队列、方向服务差异 | RQ2–RQ4 与统一全系统统计协议 |
| 消融与机制验证 | RQ1 参数隔离、RQ2 预测消融、RQ3 中间对照、RQ4 时间结构与控制交互 |

过街组织选择与配时优化已有研究；本项目不把比较 C 与 S 本身宣称为新方法。拟争取的贡献是：在明确的路口与行为假设下，通过受控实验解释适用条件、收益来源及到达时间结构如何影响判断。是否具有更广泛的文献新颖性，需要进一步完整检索，当前不作首创声明。

Sources:

- [Course project guide](docs/CEE181281_Fall2026_Design_Project_Guide_Revised%202.pdf)：课程要求与交付格式；正式重写报告时遵守六页正文要求。
- [Freeway implementation notes](freeway/README.md)，以及 `tools/compare_models.py`、`tools/compare_lane_change.py`、`tools/metering_study.py`：现有能力与可复用工作的起点。
- [Reconstructed intersection notes](intersection/README.md)：几何来源、演示假设与实现边界。
- [Ma, Liu & Head (2014), Optimization of pedestrian phase patterns at signalized intersections: A multi-objective approach](https://experts.arizona.edu/en/publications/optimization-of-pedestrian-phase-patterns-at-signalized-intersect/)：已有过街组织与配时联合优化研究。
- [Kim, Lee & Kwon (2020), Analysis of Traffic Delays at Scramble Crosswalks Considering Signal Phase Sequence and Traffic Volume](https://doi.org/10.12815/kits.2020.19.3.116)：已有需求、相位顺序及对角线需求相关的适用性分析。

课程的视频练习、人工标注审查、同伴组件交换、个人贡献等交付另行核对，不因本文覆盖研究设计就视为完成。原有 `docs/final_report_full.*` 和 `docs/final_report_six_pages.*` 保持不变。
