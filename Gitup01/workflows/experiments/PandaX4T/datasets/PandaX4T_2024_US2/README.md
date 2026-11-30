# PandaX-4T US2 太阳 ⁸B 分析

## 多箱谱 v3.1

[详细版](experiment.physics.v3.1.md) · [精简版](experiment.physics.summary.v3.1.md) · [用户资料](EXPERIMENT_USER_INPUT.v3.1.md) · [两实验总览](../../../PandaX4T_XENONnT_SolarB8/SOLAR_B8_ONBOARDING.v3.1.md)

| 资料 | 用途 |
|---|---|
| [主线进度](<../../../../cevns-pyeft/runs/PandaX4T/PandaX4T_2024_US2/00_MIGRATION_PROGRESS.md>) | 实际Gate/科学接受保留 |
| [机器输入](<../../../../../data/experiments/PandaX4T/PandaX4T_2024_US2/experiment.input.yaml>) · [完整数组](<../../../../../data/experiments/PandaX4T/PandaX4T_2024_US2/experiment.resources.npz>) | 标准Runtime实际读取的YAML/NPZ |

PandaX原真实反冲诊断保留，SM简化Ne八箱已新增；完整US2 Ne响应仍MISSING。

**2026-11-10新增、已实际计算：PandaX SM简化平均映射八箱谱。** 采用R01 PDF p5式(11)–(13)、p6式(15)，nominal Qy来自R02 PDF p5 Fig.4下图；Total(US2)已含ROI且只乘一次，忽略分辨率。直接积分（项目c_i=1基线）为**25.851676事例**，SSM通量固定为5.46×10⁶。R02 PDF p6 Fig.5后验拟合谱乘5.46/8.4的历史参考为**48.654331事例**；它仍带实验拟合响应参数，不是同一基准响应下独立校准的SM预测，不作为验证。

[结果、逐步物理及标准文献引用](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/solar_b8_sm/20261110_pandax_simplified_run1/REPORT.md>) · [真正计算的八箱表](<../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/solar_b8_sm/20261110_pandax_simplified_run1/events_by_bin.tsv>) · [来源/方法参数卡](<../../../../../data/benchmarks/pandax_us2_simplified_v1/benchmark.input.json>)

## 单箱总率

[PandaX-4T US2 单箱资料](../../../PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/PandaX4T.singlebin.physics.v3.2.1.md) · [三样本单箱方法与版本](../../../PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/README.md)

[v2–v3.0 历史归档](<../../../../../../重构/20261118_SM_results/archived/README.md>)。
