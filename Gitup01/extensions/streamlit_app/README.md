# Streamlit APP

本目录提供 CEvNS-pyEFT 的可选实验界面。[Home.py](Home.py) 注册页面并管理资源和输出路径，[adapters](adapters/__init__.py) 负责输入、核读写、统计调用和结果导出。独立 [EFT 模块](../../src/physics/theory/eft/README.md)随基础计算包安装。APP 源码和扩展实验所需的数据位于 Gitup01 检出目录和 sdist 中，使用独立依赖文件。

## 安装与运行

在 Gitup01 根目录中使用 Python 3.11 或更新版本。Windows 可以从其他工作目录调用绝对路径的 [run_streamlit.ps1](run_streamlit.ps1)，用 `-Python` 指定环境内的解释器。

```powershell
python -m pip install -e .
python -m pip install -r .\extensions\streamlit_app\requirements.txt
.\extensions\streamlit_app\run_streamlit.ps1
```

默认地址为 `http://127.0.0.1:8610`，输出目录为用户目录下的 `CEvNS-pyEFT/app_outputs`。在侧栏可以改资源与输出路径。实验资源路径指向包含 `experiments/` 的项目 `data/` 目录，核响应也可单独选择。

## 页面

| 页面 | 操作与产物 |
| --- | --- |
| [Overview](app_pages/app_overview.py) | 导航、资源路径和能力概览。 |
| [UV dim-6](app_pages/app_uv_dim6.py) | 输入中介 JSON、尺度和 EW 设置，查看各级系数与警告，导出 JSON/CSV，或将复数 Wilson 文本发送到 Fast 页。 |
| [Cross section](app_pages/app_cross_section.py) | 用共享核响应扫 (E_ν) 或反冲能，按核素或混合靶生成 SM／NP 曲线。输出为 cm²/keV。 |
| [Differential event rate](app_pages/app_differential_event.py) | 使用实验数据包的 SNS 通量，积分提示谱线和延迟连续谱。输出分源和总事例率，支持每千克或整台探测器的 CSV。 |
| [Fast scan](app_pages/app_fast_scan.py) | 为 CsI2021、CsI2017、Ar2020 构建、发现和读入核，重建 events/bin，查看各源及靶分量并导出 CSV/PNG。 |
| [Other experiments](app_pages/app_other_experiments.py) | 计算 CONUS+ 能谱和 profile χ²，以及 PandaX-4T/XENONnT 的太阳 ⁸B 多箱或单箱结果。 |
| [2D χ²](app_pages/app_chi2_2d.py) | 任选两个 Wilson 算符、线性轴变换或 NSI 轴，扫描单组和联合 profile χ²。完整 NSI 模式生成 14 个平面。可重新打开当前和源版 NPZ/JSON。 |
| [Cutoff limits](app_pages/app_cutoff_from_existing_kernel.py) | 支持单组和联合、手动或扩展范围、Ar IRLS/有界 profile。查看带符号的置信区间、SM 连通分支和 GeV/TeV 能标，导出或重新打开结果。 |

## 其他实验

| 实验 | 计算入口与统计覆盖 |
| --- | --- |
| CONUS+ KKL Run 1 | SM 或六个实数矢量 NSI 坐标，19 个 10 eVee 箱，Slow 或四算符 Fast。已有数字化残差与平均误差进入 16.9% 信号归一化 pull。子进程复用复现目录的核响应装配并验证实际读取的数值输入，输出包含当前实现指纹。[复现程序](../../workflows/reproductions/CONUS_Plus/conusplus_kkl_run1/README.md) |
| PandaX-4T | SM 核响应及名义 Qy 平均映射给出 US2 八个 Ne 箱，另可计算原 KN 轻矢量的真实反冲投影。独立单箱页支持 paired、US2 的 SM 与电子味矢量 NSI，并使用各自的拟合信号和 Eq. (88) 近似似然。[实验输入](../../data/experiments/PandaX4T/PandaX4T_2024_US2/README.md) |
| XENONnT | SM 核响应给出 SR0/SR1 的三个有序 cS2 箱，可用原 KN 轻矢量作对照。单箱 SM/NSI 默认计算可验证响应范围的事例上下界。选择平坦尾段敏感性假设时，可另看完整单箱近似 χ²。[实验输入](../../data/experiments/XENONnT/XENONnT_2024_SolarB8/README.md) |

太阳电子味 NSI 的 Fast 使用能量分辨核，每个参数点仍计算相应的太阳传播概率。多箱路线提供前向预测，当前统计适用于独立的拟合信号单箱。CONUS+ 默认使用现有 benchmark 的 81×161 基网格，结果记录实验来源审阅状态 `PARTIAL`。扩展实验通过各自入口运行，基础包的默认注册和 COHERENT 扫描组合沿用原有定义。

当前实现用 161×641 网格得到 CONUS+ SM 149.419399803 事例，复现了索引中记录的 149.419400。独立非零 NSI 点的 19 箱 Fast/Slow 结果与 profile χ² 一致。[实验结果索引](../../workflows/experiments/LATEST_EXPERIMENTS.md)

## 计算约定

- 直接截面在电子入射态下求值。APP 使用显式味选择将标量系数转为 (3×3) 矩阵。LNV 输入需选择过渡味，例如 `e->mu`。Fast/统计的 `mu` 和 `mub` 选项分别只替换提示中微子或延迟反中微子成分。`all` 使用对角全味系数。
- 算符及响应约定采用 Gitup01。直接计算页的旧 `paper`、`flavor` 选项映射到目标等轻夸克质量与分味夸克质量模式。Fast 使用各实验包的 C10、曝光、分箱和统计定义。
- CsI2021 核使用单 NPZ 的 [interface_kernel_v1](../../src/analysis/kernels/interface_storage.py)。CsI2017 和 Ar2020 核使用 JSON/NPZ 的 [package_profile_kernel_v1](../../src/experiments/package_profiles.py)。旧版三份参考 JSON 只有元数据且基底为 20 项，页面会提示缺数组或格式不兼容。先在 **Fast scan → Build kernel** 用正式数据包重建。
- 二维联合 χ² 在相同坐标相加绝对 profile χ²，再减联合网格最小值。14 平面覆盖三个单组、三个两两组合及一个三组组合；每组包含 ((ε_{ee}^{dV}, ε_{ee}^{uV})) 和 ((ε_{ee}^{uV}, ε_{μμ}^{uV}))。截止尺度页对每个置信水平保留所有检出的系数区间，触及扫描边界的区间标为开放。置信水平为名义阈值，实验间采用独立 pulls。
- 导出的核和扫描结果记录数据集、物理/分析指纹、数值设置和参数模式。新计算写入独立运行目录。CsI2021 等实验使用 Gitup01 已登记的近似统计。

## 模块定位

[启动脚本](run_streamlit.ps1) · [依赖](requirements.txt) · [核适配](adapters/kernels.py) · [Wilson 解析与味映射](adapters/wilson.py) · [扫描适配](adapters/statistics.py) · [产物读写](adapters/artifacts.py) · [集成测试](../../tests/test_eft_app_integration.py) · [MIT 许可](../../LICENSE)

[其他实验适配](adapters/other_experiments.py) · [CONUS+ 点计算入口](adapters/conus_point.py) · [其他实验集成测试](../../tests/test_app_other_experiments.py)
