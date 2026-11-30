# CsI2021 截面、事例数与参数约束

| 图 | 导出 | 物理口径 |
|---|---|---|
| SM 微分截面 | [PNG](CsI2021_Cross_Section.png) · [PDF](CsI2021_Cross_Section.pdf) · [SVG](CsI2021_Cross_Section.svg) | 固定 SNS prompt νμ 能量 29.792 MeV，用现有一体流 RESPONSE 计算每个 Cs-133、I-127 核的 `dσ/dT`。两种核各自画到运动学端点。 |
| 理论事例数 | [PNG](CsI2021_Theoretical_Events.png) · [PDF](CsI2021_Theoretical_Events.pdf) · [SVG](CsI2021_Theoretical_Events.svg) | 已保存的 +75 ns、0–6 μs 参考窗注量前向计算。将 9 PE × 11 时间箱分别投影，除以各自箱宽，得到每 PE 和每 μs 的事例数。 |
| 弱混合角约束 | [PNG](CsI2021_Weak_Angle.png) · [PDF](CsI2021_Weak_Angle.pdf) · [SVG](CsI2021_Weak_Angle.svg) | 既有九箱能谱 Gaussian profile。最佳拟合 0.227058，68% 区间 [0.198044, 0.258213]，95% 区间 [0.171001, 0.291674]。阈值为一参数惯例。 |
| 二维 NSI 约束 | [PNG](CsI2021_Chi2_2D.png) · [PDF](CsI2021_Chi2_2D.pdf) · [SVG](CsI2021_Chi2_2D.svg) | 九箱能谱中同时扫描电子味的 `εeeᵘⱽ` 和 `εeeᵈⱽ`，并对信号和背景归一化作 profile。图中两条坐标轴均为物理耦合，范围为 [−1, 1]。 |
| 一维与二维统计合图 | [PNG](CsI2021_Statistics_1D_2D.png) · [PDF](CsI2021_Statistics_1D_2D.pdf) · [SVG](CsI2021_Statistics_1D_2D.svg) | 左栏为弱混合角的一维曲线，右栏为电子味 NSI 的二维等高线。两个面板的 Δχ² 各自相对相应扫描的最小值。 |
| M 通道的 R、W、K | [PNG](CsI2021_R_W_K_MM.png) · [PDF](CsI2021_R_W_K_MM.pdf) · [SVG](CsI2021_R_W_K_MM.svg) | Cs-133、29.792 MeV prompt νμ，绘制 SM 的 `R_MM`、`W_MM` 和收缩后的 `K^(M)`。 |

## 英文图注

**Cross section.** Standard Model differential CEvNS cross sections per nucleus for Cs-133 and I-127 at the SNS prompt neutrino energy of 29.792 MeV. The existing one-body RESPONSE calculation uses the p/n basis and `sin²θW = 0.23857`. Curves use true nuclear recoil energy and end at their respective elastic kinematic endpoints.

**Theoretical event counts.** Photoelectron and time projections of the saved CsI2021 forward prediction with the +75 ns timing shift. From the bottom, the filled bins show BRN + NIN, prompt νμ, delayed anti-νμ and delayed νe. The solid outline gives the sum, with **351.500630** SM events and **23.905539** beam-related background events in the full joint window. Points show the local beam-on residual after subtraction of estimated steady-state background, with projected counting errors. The dashed line shows the digitized best-fit prediction in COHERENT Fig. 1. The timing and background settings are the selected local benchmark. [COHERENT Fig. 1, arXiv:2110.07730v2](../../../../docs/references/COHERENT/2110.07730v2.pdf)

**Weak mixing angle.** Profile of the existing approximate nine-bin energy likelihood at fixed reference flux, with signal and background normalization nuisances profiled. The dashed vertical line marks the scan's SM reference, `sin²θW = 0.2387`. The plot shows the neighborhood containing the 68%, 90% and 95% intervals. Minimization used the full physical scan domain [0, 1]. This profile and the preceding +75 ns projection use separate analysis definitions with overlapping CsI2021 observations. [原统计合同](<../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/one_d_benchmark_20261113_run1/STATISTICS_CONTRACT.md>)

**Two-dimensional NSI constraint.** Profile of the saved local nine-bin energy likelihood in the two real electron-flavor vector couplings. The nominal 68%, 90%, and 95% contours use Δχ² = 2.30, 4.61, and 5.99 relative to the full-domain minimum χ² = 3.67450234. Both axes display physical couplings from −1 to 1. The open circle marks the SM point. The degenerate minima near (−7.913, 7.466) and (7.550, −6.785) lie outside the plotted range. [原二维统计合同](<../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/two_d_benchmark_20261113_run1/STATISTICS_CONTRACT.md>)

**One- and two-dimensional statistics.** Panel (a) shows the profiled weak mixing angle with one-parameter confidence thresholds. Panel (b) shows the electron-flavor vector NSI contours in the physical up- and down-quark couplings with two-parameter thresholds. Each panel uses its own scan minimum to define Δχ².

**M-channel responses.** Particle response, nuclear response and contracted kernel for Cs-133, at the same SM weak angle and prompt νμ energy as the cross-section figure. R and W show the pp, pn and nn entries in the p/n basis. The SM pn and np entries agree and share a single visible curve. Both enter the contraction `K^(M)_μμ = Σ_NN′ R^(NN′)_(MM,μμ) W^(NN′)_MM`. R and K are in GeV⁻². W is dimensionless.

## 配色与复现

νμ、反νμ、νe 和 BRN + NIN 分别使用 v4 的 `blue`、`green`、`vermillion`、`purple` 填充。Cs-133 和 I-127 分别使用 `amber`、`magenta` 线型及标记。参考线采用 `neutral`，误差棒和总量轮廓采用 `ink`。颜色、柱填充、线宽和误差棒尺寸均由[公共主题](../themes/README.md)读取。

从 Gitup01 根目录运行。重画时请选择新的输出目录。

```powershell
$env:PYTHONPATH = (Resolve-Path -LiteralPath 'src').Path
python -B -m analysis.visualization.csi2021_results `
  --counts-input-dir '../重构/20261118_SM_results/inputs' `
  --profile-run '../../261103Gitup1-CONUS-6/Gitup01/outputs/one_d_benchmark_20261113_run1' `
  --output-dir '../重构/20261118_SM_results/csi2021_figures_rerun'
```

[绘图代码](../csi2021_results.py) · [截面与完整扫描数值](plot_data.npz) · [输入、主题和导出文件 SHA256](MANIFEST.json) · [验收记录](VALIDATION.json)

二维图使用主题的蓝色及 16% 区域填充，实线、虚线和点线对应三个置信水平。R、W、K 的蓝色标识同一个 M 通道；在 R 和 W 中用线型区分 pp、pn、nn。

在同一 Python 环境中重画两张补充图。

```powershell
python -B -m analysis.visualization.csi2021_supplement `
  --two-d-run '../../261103Gitup1-CONUS-6/Gitup01/outputs/two_d_benchmark_20261113_run1' `
  --output-dir '../重构/261119_csi2021_supplement_rerun'
```

[补充图代码](../csi2021_supplement.py) · [扫描网格、轮廓与响应数组](supplement_data.npz) · [补充图输入、哈希与收缩检查](SUPPLEMENT_MANIFEST.json)

统计合图读取本目录保存的 [一维扫描数值](plot_data.npz)与[二维轮廓数组](supplement_data.npz)。使用前述 Python 环境可直接重画。

```powershell
python -B -m analysis.visualization.csi2021_statistics `
  --output-dir '../重构/csi2021_statistics_rerun'
```

[合图代码](../csi2021_statistics.py) · [合图输入与导出哈希](STATISTICS_MANIFEST.json)
