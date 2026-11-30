# CsI2021 标准模型时间分辨事例数

用主项目 `ExperimentModel → predict(backend="slow")` 计算 Cs/I、三个DAR分量的PE事例数，再读取项目内 time_resolved_common/ 中原样迁入的 `time_profile.py` 和 `time_acceptance.py`。主项目通用预测器目前只支持一个观测轴，本示例没有宣称生产Runtime已支持原生二维likelihood。

输入来自[时间分析r2来源记录](../../../cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/README.md)，原核表仍为[data/responses/responses_all.json](../../../../data/responses/responses_all.json)。采用14.6kg、官方效率常数项−0.333322、论文解析DAR谱、sin²θW=0.23857及固定0–6μs时间分母。精确配置、来源和计算边界由本轮生成的[SM报告](../../../experiments/COHERENT/CsI2021/time_resolved/SM_BENCHMARK.md)说明。

| 文件 | 实际消费者及职责 |
|---|---|
| [run_benchmark.py](run_benchmark.py) | 从同一P00/P01取得配置，校验来源SHA，调用共享SM/RESPONSE、Slow与既有时间权重；每次只创建新的网格输出目录 |
| [validate_benchmark.py](validate_benchmark.py) | 分量/单位/归一化、原生SM一致性、各积分轴独立收敛、实际质量与注量缩放、背景原表诊断；创建逐箱CSV、NPZ和机器报告 |
| [plot_benchmark.py](plot_benchmark.py) | 只读已通过本轮数值检查的NPZ，生成投影、11个时间窗和99箱图的PNG/SVG；不拟合或重标定 |
| [plot_data_comparison.py](plot_data_comparison.py) | 从官方C/AC回读99箱；生成原始投影、11窗、仅扣SSB三味堆叠、扣全部背景四组图。导出C/AC部分计数协方差，明确区分De Romeri Fig.18与COHERENT Fig.1；不拟合或重标定 |
| [summarize_benchmark.py](summarize_benchmark.py) | 从同一配置、数据和实际验收结果生成主文档/执行记录/输出报告，保留数值来源、归一化台账和代码快照 |

计算环境需要numpy、scipy、uproot；绘图环境另需matplotlib。所有路径通过参数显式指定，默认读取项目内的time_resolved_common；显式--legacy-time-dir仅保留兼容覆盖。`--checked-sm`复用此前审计的SM能量求值办法：每个反冲/入射态用三点确定E²dσ/dT二次式、两点核验；失败回退原生计算。该方法仅限本次纯SM点，未构建EFT Fast缓存。P06缓存只复用原生响应在同一PE节点上的精确值，不增加插值。与原生逐能量计算的对照见本轮输出。

从项目根运行；时间模块默认使用项目内time_resolved_common，`$smRun`设为全新的结果目录：

```powershell
python -B workflows/reproductions/COHERENT_CsI/time_resolved_sm/run_benchmark.py --output-dir "$smRun/grid_128_240" --n-er 128 --n-enu 240 --n-pe-bin 64 --pe-step .25 --checked-sm --verify-root
python -B workflows/reproductions/COHERENT_CsI/time_resolved_sm/run_benchmark.py --output-dir "$smRun/grid_256_480" --n-er 256 --n-enu 480 --n-pe-bin 128 --pe-step .125 --checked-sm
python -B workflows/reproductions/COHERENT_CsI/time_resolved_sm/run_benchmark.py --output-dir "$smRun/grid_512_960" --n-er 512 --n-enu 960 --n-pe-bin 256 --pe-step .0625 --checked-sm
```

验收还需先生成原生及核验后求值的32/80小网格对照。完整逐命令顺序、验证、绘图与本轮环境由[本次输出](../../../../outputs/csi2021_time_sm_20261107/README.md)保存；上述三行不冒充完成全部验收。

BRN/NIN原始表保持默认未闭合归一化诊断；18.4/5.6只在明确命名的prior_posteff/prior_preeff独立对照中使用，不把它声称为已证明的原表修正。native SM采用项目既有vector/axial核；与2211.11905v2式(1)–(3)及其Klein–Nystrand核形状的逐项等价尚未认证。本轮只验证标准模型前向事例数，不自动冻结Slow、不推进Fast或参数拟合。

2026-11-15修订的[实验数据对照图与来源](../../../../outputs/csi2021_time_sm_data_comparison_20261109/README.md)直接读取原SM结果，保存修订前快照。2211.11905v2第35页Fig.18是含SSB的11窗原始计数图；2110.07730v2第4页Fig.1是仅扣SSB的两投影。新增后者的未拟合本地展示与C/AC部分计数误差，均未认证为论文曲线复现。脚本允许历史计算入口已有变动，逐项记录与旧快照的差异，并核对本次绘图前后代码不变；原NPZ和直接源指纹仍必须匹配。从项目根以有numpy/matplotlib的Python运行：

```powershell
python -B workflows/reproductions/COHERENT_CsI/time_resolved_sm/plot_data_comparison.py --run-dir outputs/csi2021_time_sm_20261107 --output-dir outputs/csi2021_time_sm_data_comparison_NEW
```

[上一级](../README.md)

<!-- latest-analyses:start -->

## 当前最新分析与处理方式

[五条实验最新入口](<../../../experiments/LATEST_EXPERIMENTS.md>)

| 分析 | 方法/版本 | 输入 | 结果与核对范围 |
|---|---|---|---|
| CsI-time：9PE×11时间箱 | [r2 / SM 20261107；NSI 20261108；处理方式](<../../../experiments/COHERENT/CsI2021/time_resolved/METHODS.md>) | [当前输入](<../../../../data/experiments/COHERENT_CsI/CsI2021/time_resolved/analysis_inputs.npz>) | [SM报告](<../../../experiments/COHERENT/CsI2021/time_resolved/SM_BENCHMARK.md>) / [NSI报告](<../../../experiments/COHERENT/CsI2021/time_resolved/NSI_BENCHMARK.md>) / [观测叠加](<../../../../outputs/csi2021_time_sm_data_comparison_20261109/README.md>) |

来源/审核状态、计算完成状态与默认Runtime注册分别记录；链接不授予新的科学批准。

<!-- latest-analyses:end -->

<!-- timing-diagnostics-20261117:start -->

## 2026-11-17 可选νμ时间诊断

默认0ns、reference_window及raw背景保持；+75ns仅为对照。信号/BRN/NIN同步平移，观测效率、时间箱、零位移分母及SSB固定。新图按v4主题保留error bar、无斜线阴影。

[结果、逐箱CSV和限制](<../../../../outputs/csi2021_timing_diagnostics_20261117/README.md>) · [复算与绘图入口](<run_timing_diagnostics.py>) · [onboarding补充源](<../../../cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/timing_diagnostics_records.py>)。

主计算CLI：`--timing-onset-shift-ns 75 --energy-fluence-scope reference_window --background-mode prior_posteff`。模式还包括`full_support`和`raw/bestfit_posteff/prior_preeff`；后两类中子约定与prior_posteff均不代表已认证作者完整模板。

<!-- timing-diagnostics-20261117:end -->

<!-- response-mainline-20261117:start -->

## 2026-11-17 RESPONSE主线继续计算

主线完整RESPONSE重新积分，并新增8通道有符号拆分与逐层闭合检查。默认0ns/reference_window/raw保持；+75ns及prior_posteff为明确标注的独立诊断。

[结果、图与逐箱表](<../../../../outputs/csi2021_response_mainline_20261117/README.md>) · [独立主线入口](<run_response_mainline.py>) · [通道拆分](<response_decomposition.py>) · [绘图器](<plot_response_mainline.py>) · [说明生成器](<summarize_response_mainline.py>)。

本次0ns信号353.465609事件；M以外合计0.019523518事件。新入口不导入KN计算代码；未改变共享振幅、核表或默认Runtime注册。

<!-- response-mainline-20261117:end -->
