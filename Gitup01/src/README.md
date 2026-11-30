# src：可安装的科学计算源码

| 包 | 职责 |
|---|---|
| [physics](physics/README.md) | EFT、源与靶、核响应、传播和反冲率 |
| [experiments](experiments/README.md) | 实验定义、探测器、预测装配和 CLI |
| [analysis](analysis/README.md) | 统计、计算核和公共可视化 |
| [common](common/README.md) | 共享契约、单位和资源访问 |

安装后，使用 `experiments.loader.load_experiment` 读取已注册实验，再使用
`experiments.runtime.predict_experiment` 和 `evaluate_experiment` 计算或评价。
源码安装读取根 [data/](../data/README.md)，wheel 读取随包资源，用户也可显式传入资源根。
目录准入及历史迁移边界见[仓库政策](../workflows/_shared/policies/repository-layout.md)。
源码只维护可复用实现和加载所需的公共样式。正式输入、报告、试跑脚本及冻结参考各自归属
数据、工作流或测试目录。

**查看完整 [Skill 库总表与增减规则](../workflows/skills/README.md)。** 表中列出仓库内全部 Skill 的职责、产物、调用流程和文件入口，并说明新增、修改、移动、停用、删除及同步检查。本页与总表供用户导航，实际 Skill 指令仍由 `workflows/` 管理。

## 运行时职责分工

| 子目录 | 真实对象或函数 | 输入 → 输出 |
|---|---|---|
| [experiments](experiments/README.md) | `load_experiment`、`predict_experiment`、`evaluate_experiment` | dataset ID、资源、参数 → 装配实例、预测、统计评价 |
| [contracts](common/contracts/README.md) | `TheoryPoint`、`DetectorFluence`、`Prediction` 等 | 定义并校验跨模块传递的数据形状、单位和语义 |
| [core](experiments/prediction/README.md) | `ExperimentModel`、`predict` | 已装配组件 → 通用一维预测 |
| [sources](physics/sources/README.md) | `SNSLegacySource.for_run` | 源设置和曝光 → 探测器位置的积分注量、谱线、入射态 |
| [targets](physics/targets/README.md) | `inventory_from_mass_fractions` | 探测器质量与组成 → 各核素真实核数 |
| [theory](physics/theory/README.md) | Li2026 匹配、粒子响应、截面；Helm 实现 | Wilson 系数和运动学 → 相互作用核/截面 |
| [nuclear](physics/nuclear/README.md) | `ResponseDB`、`ResponseW` | 核响应 JSON → 给定动量处的核响应矩阵 |
| [rates](physics/rates/README.md) | `integrate_recoil_yield`、折叠函数 | 注量和截面 → 反冲产额、观测箱积分 |
| [detectors](experiments/detectors/README.md) | 响应、效率和选择对象 | 真实反冲 → 观测概率或响应密度 |
| [kernels](analysis/kernels/README.md) | `compile_fast`、`CompiledKernel.predict` | 固定物理装配 → 预积分核 → 多个理论点的计数 |
| [statistics](analysis/statistics/README.md) | observable 转换、profiling、scans | 预测和观测 → χ²、扫描与区间 |
| [propagation](physics/propagation/README.md) | `PropagationState`、SNuDD 适配 | 外部传播计算 → 味密度矩阵；不自动接入内置实验 |
| [foundation](common/foundation/README.md) | 常量、单位、资源路径与有限别名 | 被上述模块共享的基础定义 |

具体装配由 [coherent/execution.py](experiments/coherent/execution.py) 完成。CsI2021 走 `experiments.prediction.predict.predict`；CsI2017/Ar2020 走各自专用执行器。`sources/sns.py` 和旧探测器效率适配仍依赖 COHERENT 实现，不能把这份目录拆分理解为所有具体实验依赖都已消除。

## 为什么这样拆分

实验定义回答“这次计算用哪一组输入”，公共模块回答“这一类量怎样计算”。例如更换 CsI2021 的曝光进入 definition/run，更换响应对象进入 observation，修改所有实验共享的 R 多项式则进入 theory。三者的数值影响和需要重建的缓存不同，因而分开维护。

## 管理与新增文件

先按上表定位责任，再在相应目录创建 Python 模块；新子包需要 `__init__.py`。通过现有调用方显式导入或装配新对象，需要包级公共接口时才补相应导出。不要只创建文件就假设 runtime 会自动发现它。

新增实验使用 `experiments/` 的 custom catalog 路径；新增理论、源或响应实现相应合同后，通过 `load_experiment(..., components=...)` 或新的 definition 接入。数据表放项目外置 `data/`，测试放根 `tests/`，新运行产物写入项目外的任务工作区。公共物理行为变化需检查已有实验回归和 Fast 失效规则。

## Dataset 安装与生命周期

[实验注册和文件归属](experiments/DATASETS.md)汇总每个dataset的安装状态、版本、独占代码/data和共享依赖。[完整管理命令](experiments/MANAGEMENT.md)通过现有CLI完成计划、导出、拆装、归档、启用、验证与回滚；正常预测仍走原接口，管理模块只在显式调用时导入。

---

[上一级](../README.md)
