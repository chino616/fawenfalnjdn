# EFT 匹配与演化

`match_and_run_uv` 按各重媒介子的质量建立有量纲 SMEFT 边界，运行到共同的顶夸克和电弱阈值，匹配到 LEFT，再运行到强子尺度。默认电弱阈值是 160 GeV，强子尺度是 2 GeV。结果保留 `smeft_at_ew`、`left_at_ew` 和 `left_at_hadronic`。`to_theory_point()` 转为现有实验运行器接收的味矩阵，并由运行器加入 SM。

```python
from analysis.statistics.uv_scan import scan_uv
from experiments.loader import load_experiment
from physics.theory.eft import match_and_run_uv

def point_at(mass_gev):
    uv = {"S12": {"M": mass_gev, "DS12ld": 1.0}}
    return match_and_run_uv(uv, flavor="e").to_theory_point()

exp = load_experiment("CsI2021")
result = scan_uv([exp], point_at, [300, 450, 700, 1200])
print(result.intervals, result.touches_scan_edge)
```

二维扫描传入第二根网格轴，回调接收两个实参数。每个网格点调用完整匹配链，因此同一个 UV 模型产生的 Wilson 系数会同时变化。区间和接受区域使用项目的名义似然比阈值，`touches_scan_edge` 标记扫描边界截断。扫描双参数前应确认两个方向在所选数据中可辨识。

## 运行公式和约定

- [uv_dim6.py](uv_dim6.py) 实现表 VI 的 28 个媒介子在 CEνNS 相关 dim-6 扇区的树级匹配。无量纲 `smeft_hat` 仅作为输出约定。有量纲系数与 `LambdaNP` 无关。实矢量的 `DV1DH`、`DV4DH2` 是厄米 Higgs 流的实物理耦合，实矢量的费米子参数也按拉格朗日量中物理实流的耦合输入。S1、S5 实标量使用规范动能和直接写在相互作用项前的系数，例如 `DS12H2` 乘 `S1²(H†H)`。S6 的两个门户耦合分别对应 `S†·S(H†H)` 和式 (104) 的有序 Pauli 缩并。按该矩阵次序，后者在中性背景的贡献为零。
- 电弱匹配先构造左右手征流。接触项直接进入手征系数，Z 交换取 `−δ[(gZ²/MZ²) Zν Zq]`，最后取 `(R+L)/2` 和 `(R−L)/2`。运行轴流的约定与项目 SM 模块一致。`EWInputs()` 采用固定拉格朗日量输入与指定的参考弱混合角。`EWInputs(scheme="alpha_mz_gf", LambdaEW=160)` 在树级以电荷、Z 质量和缪子衰变的费米常数作输入，包含由 `OHl(3)` 和 `OllMuonDecay` 给出的位移。
- [running.py](running.py) 实现分阈值一环 QCD 耦合及论文式 (13)–(16)、(98)–(102) 中已指定的演化块。含运行光夸克质量的 LNV 标量和张量分别使用 `0` 和 `8 C_F`。对胶子 dim-8 算符，结果用 `unevolved_gluonic_dim8` 标出论文所缺的演化。
- [matching.py](matching.py) 支持任意多个带匹配尺度的 SMEFT 边界。除 dim-6 中性流外，内置 `QuLLH` 和显式下型标量及张量的手征投影、`LHB/LHW` 的过渡偶极和 dim-8 四费米导数流。偶极使用含 `g1/g2` 的电弱算符定义和有序味求和，以 `4π²v²(C_LHB−C_LHW)_antisym` 输出。dim-8 导数流使用 SMEFT 和 LEFT 相同的导数定义。表 VIII 的 `T1` 内置式 (113) 的右手 u 流通道，`gT1l2`、`gT1u2` 的单位是 `GeV⁻¹`。
- 表 VII 双媒介子、表 VIII 的其他自旋及胶子通道可以通过 `extra_boundaries` 提供已匹配的 SMEFT 边界。对于论文命名的 `OdLQLH1/2`、夸克 Z 偶极等尚缺内置阈值投影的项，`match_remaining(name, coefficient, ew)` 逐个提供已核实的有量纲 LEFT 味矩阵。缺少这一步会明确报错，其中 `OdLQLH2` 需要先解决表 V 和附录 (E24) 的基底冲突。若高尺度匹配直接给出显式标量和张量，可使用 `OdQLLHScalar`、`OdQLLHTensor`。这两个算符采用 Liao–Ma–Wang 表 1 的下型 `dQLLH1/2` 定义及其本身的对角 QCD 演化。
- UV 标量接口使用指定的味 `e`、`mu`、`tau` 或 `all`。夸克顶角及电弱普适位移作用于三味。通用 SMEFT 边界接口接受半轻子流和 `OHl` 的厄米三味矩阵。LNV 张量和偶极的对角元为零，LNV 标量允许同味分量。由演化生成的 `C5q(8)`、`C6q(8)` 在 Slow 按 `−q²` 乘原矢量和轴矢流的核振幅。原有 22 算符 Fast 核对这些额外系数会报超出基底的错误。
- [集成测试](../../../../tests/test_eft_app_integration.py) 核验 S12 符号和归一化、F1 的 Z 顶角、QCD 混合、味矩阵和 CsI2021 的一维及二维扫描。S12 在 5 TeV 和单位耦合时满足 `C1d = C2d = −1e-8 GeV⁻²`。

[上一级理论模块](../README.md) · [UV 参数扫描](../../../analysis/statistics/uv_scan.py) · [论文 v2](https://arxiv.org/abs/2601.19883v2) · [树级匹配字典](https://arxiv.org/abs/1711.10391) · [显式下型 LNV 基底](https://cpc.ihep.ac.cn/article/doi/10.1088/1674-1137/abf72e)
