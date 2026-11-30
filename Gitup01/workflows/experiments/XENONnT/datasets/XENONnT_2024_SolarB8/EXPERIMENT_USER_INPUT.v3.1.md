# XENONnT_2024_SolarB8 — onboarding v3.1 用户资料

**新版本：采用振幅中的原子核Response。** 核表→共享SM振幅→截面→原有探测器处理→事例数；固定SSM，无c_i校准。

[完整输入、数据来源、算法和结果](<experiment.physics.v3.1.md>) · [实际计算](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/solar_b8_sm/20261110_nuclear_response_run2/XENONnT_2024_SolarB8/RESULT.json>) · [旧KN v3.0](<../../../../../../重构/20261118_SM_results/archived/workflows/experiments/XENONnT/datasets/XENONnT_2024_SolarB8/experiment.physics.v3.0.md>)

| 输入/结果 | 已确定 |
|---|---|
| 核表 | responses_all.json；7个Xe核素，99.8158%数丰度，不重归一 |
| SM | sin²θW=.23857；Φ=5.46×10⁶ cm⁻²s⁻¹固定；R01参数，核模型按D0004切换 |
| 探测器 | 官方早期YBe重铸基底；原生每run PE箱 |
| 实际信号 | 12.3198606885事例；同范围KN 12.2592719088事例 |
| 数据/决定出处 | R01/R02/R04/R09/R16/R17/R20及D0004；详细版同节提供完整标准引文和原文定位 |

| 能力 | 状态 | 剩余输入/边界 |
|---|---|---|
| 本地核表SM事例数 | 已算；本地ResponseDB/Li2026约定 | 数值资源已具备；科学结果接受NOT_REVIEWED |
| 完整天然Xe九核素 | PARTIAL | MISSING：Xe124、Xe126核响应系数；未用KN/邻核补齐，七核素不重归一 |
| 核表外部作者/生成认证 | UNRESOLVED | R16原始作者发布、转换与外部绝对归一化；不阻断用户明确选择的本地复用 |
| 探测器读出 | R17早期YBe重铸基底 | 严格原2024模型版本等价性待核 |
| 2411.11749v1 Fig.1等价 | 未认证 | 该文采用KN且含作者c_i/拟合约定；本轮按用户要求改用核表，论文蓝线只作参考 |
| Fig.2/4统计 | 未计算 | 适用的背景与响应nuisance、拟合/置信区间约定仍需完成 |
| V/B−L旧结果 | 保留KN历史结果 | 本轮只重算SM；不得把旧矢量结果标为核表Response计算 |
