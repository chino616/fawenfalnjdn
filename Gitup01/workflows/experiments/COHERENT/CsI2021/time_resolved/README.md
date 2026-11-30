# CsI2021 时间分析的溯源草稿

[最新 r3 重启草稿](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/docs/experiments/COHERENT/CsI2021/time_resolved/experiment.physics.md>) · [r3 阶段进度](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/00_MIGRATION_PROGRESS.md>) · [本地 SM 图集](<../../../../../src/analysis/visualization/sm_figures/README.md>)。

[99 箱数据与逐文件清单](../../../../../data/experiments/COHERENT_CsI/CsI2021/time_resolved/README.md#onboarding-catalog)

Gitup01 本目录保存 r2 与 2026-11-17 时间诊断的记录。用户已选择直接调用原 `data/responses/responses_all.json`。11 月 18 日重启的 r3 尚在物理审核，本轮时间图采用 11 月 17 日已保存的 +75 ns、参考窗注量前向计算。

| 阅读入口 | 内容 |
|---|---|
| [详细 Physics MD](experiment.physics.md) | 各章实际输入、数值文件、原文定位、公式符号、核验范围、全部99箱观测与交接表 |
| [精简 Physics MD](experiment.physics.summary.md) | 主要数值、直接出处与当前缺口 |
| [用户资料和补充问答](EXPERIMENT_USER_INPUT.md) | H0–H3材料、实际用户补充及本版处理 |
| [来源、证据、配置和生成器](../../../../cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/README.md) | 同一P00/P01/P02/P03、实际数组、来源指纹和修订归档 |
| [本轮验收与限制](../../../../cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/evidence/REVIEW_REPORT.md) | 同源生成、来源/数组检查、链接/公式/目录及全局工作流结果 |
| [SM事例数基准计算（2026-11-07）](SM_BENCHMARK.md) | 按r2整理输入计算的99箱、PE/时间投影、11个时间窗、收敛与独立验证；未拟合的前向结果 |
| [SM与官方实验数据叠加（2026-11-09）](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/csi2021_time_sm_data_comparison_20261109/README.md>) | 原始C数据、SM与背景诊断的投影和11窗图；附程序位置、Fig.18准确定位、逐箱数据及误差说明 |

采用的直接来源、外部原文核验和适用性分别显示。用户对原表复用的选择已回填 r2，外部作者生成链保留为未核实的可选溯源事项。

[CsI2021 主说明](../README.md)

[NSI事例数与SM对照（2026-11-08）](NSI_BENCHMARK.md)保存24个有限测试点的未拟合信号、逐箱对照和精度验收；各点来源与当前不能认证的论文/统计主张明确保留。

<!-- latest-analyses:start -->

## 当前最新分析与处理方式

[当前实验索引](../../../LATEST_EXPERIMENTS.md)

| 分析 | 方法/版本 | 输入 | 结果与核对范围 |
|---|---|---|---|
| CsI-time：9PE×11时间箱 | [r2 处理方式](METHODS.md)，2026-11-17 RESPONSE 前向 | [本地时间输入](../../../../../data/experiments/COHERENT_CsI/CsI2021/time_resolved/analysis_inputs.npz) | [11 月 17 日计算](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/csi2021_response_mainline_20261117/README.md>) · [11 月 8 日 NSI 前向](NSI_BENCHMARK.md) |

来源/审核状态、计算完成状态与默认Runtime注册分别记录；链接不授予新的科学批准。

<!-- latest-analyses:end -->

<!-- timing-diagnostics-20261117:start -->

## 2026-11-17 可选νμ时间诊断

默认0ns、reference_window及raw背景保持；+75ns仅为对照。信号/BRN/NIN同步平移，观测效率、时间箱、零位移分母及SSB固定。新图按v4主题保留error bar、无斜线阴影。

[结果、逐箱CSV和限制](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/csi2021_timing_diagnostics_20261117/README.md>) · [复算与绘图入口](<../../../../reproductions/COHERENT_CsI/time_resolved_sm/run_timing_diagnostics.py>) · [onboarding补充源](<../../../../cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/timing_diagnostics_records.py>)。

<!-- timing-diagnostics-20261117:end -->
