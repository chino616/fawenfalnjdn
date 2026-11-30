# SM 结果图

本目录的跨实验六图对应原次导出清单。当前 CsI2021 的统一配色版和三项结果见 [CsI2021 专题图集](../csi2021_figures/README.md)。重新运行绘图脚本会使用修订后的主题角色接口。

六张图由 [sm_results.py](../sm_results.py) 使用同一套 [v4 主题](../themes/README.md)生成。分箱填充均调用同一函数，使用满箱宽实色、主题细分隔线和统一总量轮廓。虚线表示参考谱，实心点和误差棒表示观测量。

| 图 | 图件 | 口径 |
|---|---|---|
| CONUS+ 19 箱 | [PDF](SM_CONUS_Plus.pdf) · [SVG](SM_CONUS_Plus.svg) · [PNG](SM_CONUS_Plus.png) | 19 个 10 eVee 箱。未拟合 SM 合计 149.419400 事例，叠加实验超额及其不对称误差，参考 arXiv:2501.17843v3 Fig. 1 的数字化 SM。 |
| CsI2021 时间分析 | [PDF](SM_CsI2021_Time_Projections.pdf) · [SVG](SM_CsI2021_Time_Projections.svg) · [PNG](SM_CsI2021_Time_Projections.png) | 同一 9 PE × 11 时间箱计算的 PE 和时间投影。选用参考窗注量、+75 ns、`prior_posteff` 的已保存方案。 |
| Ar2020 12 箱 | [PDF](SM_Ar2020.pdf) · [SVG](SM_Ar2020.svg) · [PNG](SM_Ar2020.png) | 最细保存网格的 SM 合计 139.914559 事例，和官方初始 CV 信号及项目旧观测减名义背景比较。横轴用箱序处理尚存的 PE/keVee 坐标差异。 |
| 太阳 ⁸B 单点 | [PDF](SM_SolarB8_Singlebin.pdf) · [SVG](SM_SolarB8_Singlebin.svg) · [PNG](SM_SolarB8_Singlebin.png) | PandaX paired、US2 与 XENONnT 的连续接受度 SM 分别为 2.487830、47.043420、11.857363 事例。各样本使用独立纵轴。 |
| 太阳 ⁸B 多箱 | [PDF](SM_SolarB8_Multibin.pdf) · [SVG](SM_SolarB8_Multibin.svg) · [PNG](SM_SolarB8_Multibin.png) | PandaX US2 八箱与 XENONnT SR0/SR1 三个有序 cS2 箱，SM 分别为 25.861998 和 12.319861 事例。各实验的参考背景分量分别堆叠。虚线是 arXiv:2411.11749v1 Fig. 1 的数字化总量。数据条是中心 68.27% Garwood 区间。 |
| CsI2017 25 箱 | [PDF](SM_CsI2017.pdf) · [SVG](SM_CsI2017.svg) · [PNG](SM_CsI2017.png) | 独立早期测量的冻结网格，SM 合计 167.558550 事例，叠加已有数字化参考与有符号残差。 |

## CsI2021

两幅投影按 [COHERENT arXiv:2110.07730v2，第 4 页 Fig. 1](../../../../docs/references/COHERENT/2110.07730v2.pdf) 从下到上堆叠 BRN + NIN、νμ、反νμ、νe。紫色底层是既有本地束流相关背景模板，BRN 和 NIN 分别为 18.340058 和 5.565481 事例。黑点是本地束流开启观测减估计的稳态背景，计数误差由各投影的协方差给出。虚线是论文数字化最佳拟合总量。

源及束流相关背景采用同一个 +75 ns 移位，观测箱和稳态背景固定。由保存的 99 箱逐味数组投影后再除以各箱宽。SM 合计 **351.500630** 事例，其中 prompt νμ **50.431902** 事例。+75 ns 是选定的前向诊断口径，11 月 18 日的 r3 仍在物理审阅。

## 太阳 ⁸B 单点与多箱

单点图读取 [2026-11-13 冻结结果](<../../../../../重构/20261118_SM_results/inputs/README.md>)。蓝柱为继承旧版 SNuDD 传播结果的连续接受度 SM，虚线为在参考输入条件下独立计算的 SM，点和误差棒为实验拟合信号及采用的 1σ。XENONnT 的连续接受度方案含平坦尾段。多箱图读取 2026-11-10 的味无关 SM 核响应结果，使用两实验各自的分箱与响应。当前图集直接绘制已有数值。

## 重画

从 Gitup01 根目录使用带 NumPy、Matplotlib 和 SciPy 的 Python。首次生成可省略 `--output-dir`，默认输出到 `src/analysis/visualization/sm_figures/`。复跑请选择新目录。

```powershell
$env:PYTHONPATH = (Resolve-Path -LiteralPath 'src').Path
python -B -m analysis.visualization.sm_results `
  --input-dir '../重构/20261118_SM_results/inputs' `
  --output-dir 'src/analysis/visualization/sm_figures_rerun'
```

[冻结输入](<../../../../../重构/20261118_SM_results/inputs/README.md>) · [数值、主题、源码和图件哈希](MANIFEST.json) · [绘图验证](VALIDATION.json)
