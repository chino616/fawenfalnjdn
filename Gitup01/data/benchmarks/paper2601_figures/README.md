# 2601.19883v2 图 3/4 的本地复算输入

[统计入口](../../../workflows/reproductions/paper2601_chi2/README.md)读取此目录的拟合前固定输入和本项目已有太阳观测。原始工作记录在 `261103Gitup1-CONUS-6/Gitup01`，实际使用的文件、来源路径和 SHA256 见 [INPUT_MANIFEST.json](INPUT_MANIFEST.json)。地面与完整基底太阳核取自 2026-11-14 的前向计算，电子味太阳 NSI 核和传播输入取自 2026-11-12 的 SNuDD v3.4.1 计算。

| 输入 | 轴、用途与来源 |
|---|---|
| [OBSERVATIONS.json](OBSERVATIONS.json) | 19 个 CONUS+ 重建能箱、9 个 CsI PE 箱、12 个 Ar 平均误差箱的观测、背景、误差和标准模型回归量。字段摘自旧 `SUMMARY.json` 中的 `SM` 输入记录。旧 SM 预测用于校验核归一化。太阳三样本观测取自现有 [fitted_yields.json](../solar_b8_nsi_2601_19883/fitted_yields.json)。 |
| 地面 `*_baseline.npz` / `*_refined.npz` | 依次是靶核素、源分量、8 个响应通道、两个 22 算符轴、观测箱。拟合读取加密核，基线核用于收敛核对。 |
| [Solar_baseline.npz](Solar_baseline.npz) / [Solar_refined.npz](Solar_refined.npz) | `(3,22,3)`，依次是三样本、算符、系数的常数／线性／二次项。使用固定 SM 太阳态。 |
| `kernels/{PandaX_paired,PandaX_US2,XENONnT}.npz` | 核素、接受度表范围或尾段、6 个 NSI 单项式、144 个 MeV 能量节点；与逐点重算的电子味概率折叠。每个文件含坐标、单位和数组指纹。 |
| [propagation_source/source.npz](propagation_source/source.npz)、[传播来源表](propagation_source/manifest.json)、[制备参数卡](SNUDD_PRODUCER_CARD.json) | 1000 个径向权重/势参数以及振荡参数、PMNS。保留制备参数卡的原文件哈希；其数值与迁移后的参数卡一致，两个生产脚本路径键随项目结构迁移。 |
| [FULL22_INPUTS.json](FULL22_INPUTS.json)、[FULL22_NATIVE_VALIDATION.json](FULL22_NATIVE_VALIDATION.json)、[DIM8_PSD.json](DIM8_PSD.json) | 全基底核的实际物理模型、输入记录、独立原生检查及未闭合的 dim‑8 正定性点。 |

来源与范围对应 [arXiv:2601.19883v2](../../../docs/references/General_CEvNS/2601.19883v2.pdf) 第 20–23 页 Eqs. 84–95。核表、接受度尾段、LNV 味结构和似然采用已记录的本地约定，论文作者等价性待核实。此处提供复算输入，数值拟合、论文几何与图件由运行输出。
