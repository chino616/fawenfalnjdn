# 当前实验版本与 SM 结果

更新于 2026-11-18。下表同时登记分析路线和当前图集入口。[v4 图集、逐箱数据与复现命令](<../../src/analysis/visualization/sm_figures/README.md>) · [历史归档与原路径](<../../../重构/20261118_SM_results/archived/README.md>)。

| 实验和分析 | 本轮选用的已有计算 | 当前文档与结果 |
|---|---|---|
| CONUS+ KKL Run 1 | 核 RESPONSE，19 个 10 eVee 能量箱，149.419400 事例 | [v3 onboarding](CONUS_Plus/datasets/conusplus_kkl_run1/experiment.physics.md) · [方法](CONUS_Plus/datasets/conusplus_kkl_run1/METHODS.md) · [19 箱图](<../../src/analysis/visualization/sm_figures/SM_CONUS_Plus.pdf>) |
| COHERENT CsI2021 能谱 | 九个 PE 箱，2026-11-13 保存核采用的 SM，328.384641 事例 | [注册输入说明](../../data/experiments/COHERENT_CsI/CsI2021/README.md) · [弱混合角约束](../../src/analysis/visualization/csi2021_figures/CsI2021_Weak_Angle.pdf) |
| COHERENT CsI2021 时间谱 | 2026-11-17 一体流 RESPONSE，9 PE × 11 时间箱，+75 ns、参考窗注量，351.500630 事例 | [时间分析](COHERENT/CsI2021/time_resolved/README.md) · [r3 草稿进度](<../../../../261103Gitup1-CONUS-6/Gitup01/workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/00_MIGRATION_PROGRESS.md>) · [投影图](../../src/analysis/visualization/csi2021_figures/CsI2021_Theoretical_Events.pdf) |
| COHERENT Ar2020 | 12 箱最细保存核，139.914559 事例；图按箱序处理 PE/keVee 差异 | [输入说明](../../data/experiments/COHERENT_Ar/Ar2020/README.md) · [方法](COHERENT/Ar2020/METHODS.md) · [12 箱图](<../../src/analysis/visualization/sm_figures/SM_Ar2020.pdf>) |
| PandaX-4T ⁸B 单箱 | SNuDD 支持的连续接受度，paired 2.487830，US2 47.043420 事例 | [配对与 US2 单箱输入](PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/PandaX4T.singlebin.physics.v3.2.1.md) · [单箱图](<../../src/analysis/visualization/sm_figures/SM_SolarB8_Singlebin.pdf>) |
| PandaX-4T ⁸B 多箱 | v3.1 核 RESPONSE，Qy 平均映射，US2 八箱共 25.861998 事例 | [多箱 onboarding](PandaX4T/datasets/PandaX4T_2024_US2/README.md) · [多箱图](<../../src/analysis/visualization/sm_figures/SM_SolarB8_Multibin.pdf>) |
| XENONnT ⁸B 单箱 | SNuDD 支持的连续接受度与平坦尾段，11.857363 事例 | [单箱输入](PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/XENONnT.singlebin.physics.v3.2.1.md) · [单箱图](<../../src/analysis/visualization/sm_figures/SM_SolarB8_Singlebin.pdf>) |
| XENONnT ⁸B 多箱 | v3.1 核 RESPONSE，SR0/SR1 的三个有序 cS2 箱，12.319861 事例 | [多箱 onboarding](XENONnT/datasets/XENONnT_2024_SolarB8/README.md) · [多箱图](<../../src/analysis/visualization/sm_figures/SM_SolarB8_Multibin.pdf>) |
| COHERENT CsI2017 | 独立早期测量，25 个 PE 箱，冻结网格为 167.558550 事例 | [方法](COHERENT/CsI2017/METHODS.md) · [25 箱补充图](<../../src/analysis/visualization/sm_figures/SM_CsI2017.pdf>) |

## 分析范围

- CsI2021 的能量与时间口径使用重叠观测。11 月 18 日的 r3 仍是审阅草稿，现图采用 11 月 17 日保存的 +75 ns 前向结果。背景、时间与核响应的可比性见 [CsI2021 时间入口](COHERENT/CsI2021/time_resolved/README.md)。
- 太阳单箱以前向接受度积分计算信号总数，多箱采用各自的探测器观测量。单箱的后来版本还包括已运行的 [SNuDD v3.4.1 统计 benchmark](PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_FULL_BENCHMARK.v3.4.1.md) 和待执行的 [v3.5 完整密度矩阵合同](PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_FULL_TRACE_ONBOARDING.v3.5.md)。
- 原数据与运行文件的位置见 [正式数据索引](../../data/experiments/README.md)。[旧五路线登记](latest_analysis_index.json)与[旧目录说明](LATEST_FOLDER_LAYOUT.md)保存当时的实验/统计范围。

[实验文档总目录](README.md) · [绘图主题与入口](../../src/analysis/visualization/README.md)
