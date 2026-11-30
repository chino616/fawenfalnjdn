# CsI2021 时间分辨分析（9 PE × 11 时间箱）

- **进度**　部分完成。已整理 99 箱数值输入并完成既有 SM 和 NSI 前向基准。完整论文统计仍待核对 BRN/NIN 绝对归一化和时间效率口径。
- **修订与日期**　当前本地报告为 `r2+timing-diagnostics-20261117`（2026-11-17）。下表数值输入采用 r2 的来源快照，日期以来源记录为准。
- **细节版本**　分析标识为 `CsI2021_time_9x11`，PE 和时间为独立轴。0 ns、0–6 μs 参考窗注量和 raw 背景为名义配置，+75 ns 是单独记录的诊断。父目录保存默认注册的九箱能谱。
- **历史和后续修订**　2026-11-18 的 r3 草稿仍在审阅，由[时间分析导航](../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/README.md)链接。

<a id="onboarding-catalog"></a>

## 文件清单

| 文件 | 进度和版本 | 内容、来源及用途 |
|---|---|---|
| [README.md](README.md) | 当前索引 | 汇总本目录和关联报告的状态、版本、来源及读取入口。 |
| [analysis_inputs.npz](analysis_inputs.npz) | r2 已采用 | 含 PE 边界（10 点）、时间边界（12 点）、C/AC/SS 的 `9×11` 矩阵和 ROOT 谱的数值轴。时间分辨复现入口使用其中的观测及时间谱。 |
| [observed_99bins.csv](observed_99bins.csv) | r2 已整理 | 逐行保存 PE 箱、时间箱、C/AC 原始计数及派生 SS。用于阅读及逐箱复查。 |
| [nuclear_response_CsI.npz](nuclear_response_CsI.npz) | r2 核对材料 | 从共享核响应原表摘取 Cs-133、I-127 的 16 组系数。计算使用共享原表，此文件用于逐值核对。 |
| [nuclear_response_inventory.json](nuclear_response_inventory.json) | r2 核对材料 | 登记 16 组系数的原 JSON key、NPZ key、矩阵轴、系数阶数、范围及代表值。 |
| [ROOT_inventory.json](ROOT_inventory.json) | r2 核对材料 | 登记官方 ROOT 四个味分量直方图的轴、形状、代表值及参考窗权重，供时间谱核验。 |
| [EXPERIMENT_USER_INPUT.md](../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/EXPERIMENT_USER_INPUT.md) | r2 加 2026-11-17 诊断，草稿 | 现有兼容路径。记录 H0–H3、逐项证据、用户补充及交接。 |
| [experiment.physics.md](../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/experiment.physics.md) | r2 加 2026-11-17 诊断，草稿 | 现有兼容路径。详细记录公式、实验配置、全部 99 箱观测和依赖缺口。 |
| [experiment.physics.summary.md](../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/experiment.physics.summary.md) | r2 加 2026-11-17 诊断，草稿 | 现有兼容路径。汇总主要数值、证据及当前限制。 |

本目录的 5 个数值文件与[来源快照](../../../../../workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/data/README.md)逐字节一致。复现入口对当前 `analysis_inputs.npz` 与快照进行哈希比对。实际计算加载[共享核响应](../../../../responses/responses_all.json)。

[方法与数值口径](../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/METHODS.md) · [P00–P03 来源与合同](../../../../../workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/README.md)

<!-- latest-analyses:start -->

## 当前最新分析与处理方式

[五条实验最新入口](<../../../../../workflows/experiments/LATEST_EXPERIMENTS.md>)

| 分析 | 方法/版本 | 输入 | 结果与核对范围 |
|---|---|---|---|
| CsI-time：9PE×11时间箱 | [r2 / SM 20261107；NSI 20261108；处理方式](<../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/METHODS.md>) | [当前输入](<analysis_inputs.npz>) | [SM报告](<../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/SM_BENCHMARK.md>) / [NSI报告](<../../../../../workflows/experiments/COHERENT/CsI2021/time_resolved/NSI_BENCHMARK.md>) / [观测叠加（历史运行）](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/csi2021_time_sm_data_comparison_20261109/README.md>) |

来源/审核状态、计算完成状态与默认Runtime注册分别记录；链接不授予新的科学批准。

<!-- latest-analyses:end -->
