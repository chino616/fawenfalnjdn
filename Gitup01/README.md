# CEvNS-pyEFT：从实验定义到事件数

[GitHub 上传范围与排除规则](GITHUB_UPLOAD.md)：同级 `重构/` 不上传；缓存、环境、备份和本地运行输出的排除项见说明。本次仅配置规则，不执行上传。

[论文图公共主题 v4.0](src/analysis/visualization/themes/README.md) · [绘图文件架构](src/analysis/visualization/README.md)：新图统一读取 `src/analysis/visualization/themes/PAPER_THEME_GUIDE.md` 与 `PAPER_THEME.json`，支持 12 色和多图型；编号图集中的旧样式仅用于历史复现。

[多实验统计与论文图 3 / 图 4 复算](workflows/reproductions/paper2601_chi2/README.md)：通过一份组合配置选择独立样本和联合组，复用既有 χ² 拟合、NSI 轮廓和有符号 Wilson 系数能标换算。

[截断能标独立统计Part（2026-11-14）](workflows/reproductions/cutoff_scales/README.md)：已完成24条dim-6主路线及176条完整算符控制路线、90/95%结果和独立图集；固定太阳传播与dim-8正定性缺口明确标记，原一维/二维及实验结果保持原样。

[当前实验版本与 SM 结果](workflows/experiments/LATEST_EXPERIMENTS.md) · [本地 v4 图集](<src/analysis/visualization/sm_figures/README.md>)。入口按实验和分析口径列出已有数值、绘图来源与审阅状态。

<!-- solar-singlebin-v321:start -->

## 太阳⁸B主线：单 bin与多 bin分别计算

[单bin v3.2.1：输入、来源、代码与SM结果](<workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/README.md>) · [多bin v3.1（保留）](<workflows/experiments/PandaX4T_XENONnT_SolarB8/SOLAR_B8_ONBOARDING.v3.1.md>)。

单bin采用2601.19883v2 Eqs.(87),(88)：paired/US2/XENONnT三个信号总数；[独立数据](<data/benchmarks/solar_b8_singlebin_2601_19883/README.md>)、[独立入口](<../../261103Gitup1-CONUS-6/Gitup01/tools/run_solar_b8_singlebin_benchmark.py>)、[独立结果](<../../261103Gitup1-CONUS-6/Gitup01/outputs/solar_b8_singlebin/20261111_response_run2/README.md>)。多bin继续原Qy平均映射/响应基底及Ne/cS2分箱。只共享底层物理，不交叉数据、统计和缓存。旧文档中的“当前v3.1”仅指多bin分支。

<!-- solar-singlebin-v321:end -->

<!-- solar-nuclear-v31:start -->

## 当前太阳⁸B SM：v3.1 原子核Response

[当前新版本与两实验实际计算](<workflows/experiments/PandaX4T_XENONnT_SolarB8/SOLAR_B8_ONBOARDING.v3.1.md>)。核表→振幅→截面→事例数；旧KN文档/计算保留。

<!-- solar-nuclear-v31:end -->

<!-- solar-onboarding-v3:start -->

## 历史v3.0太阳⁸B onboarding：v3.0完整整合版（2026-11-09）

[单文件阅读PandaX与XENONnT：全部输入、来源、SM/V/B−L结果及交接](<../重构/20261118_SM_results/archived/workflows/experiments/PandaX4T_XENONnT_SolarB8/SOLAR_B8_ONBOARDING.v3.0.md>)。本版合并v2.0–v2.3的有效内容；旧版本保留。

<!-- solar-onboarding-v3:end -->

本项目用 Python 计算相干弹性中微子–原子核散射（CEvNS）。发行包提供 CsI2021、CsI2017、Ar2020 的计算定义；本地已安装和可默认加载的状态见 [Dataset 注册与安装清单](src/experiments/DATASETS.md)。唯一登记数据在 [dataset_registry.json](src/experiments/dataset_registry.json)，[manifest.py](src/experiments/manifest.py)提供运行时兼容视图。

**检查、整理或接入实验输入，先读[共同输入规范](workflows/_shared/INPUT_STANDARD.md)。** 所有实验以此核对文件身份、字段/单位、坐标、归一化、来源与实际读取结果；具体资料、数据和审核结论按 dataset 独立保存。

仓库有哪些 Skill、各自产出什么、由哪个流程调用，以及怎样增减维护，统一查看 [Skill 库总表与增减规则](workflows/skills/README.md)。总表由 catalog 和实际流程引用生成，结构检查会发现遗漏或过期。

**安装、卸载、归档、恢复和回滚实验，使用 [Dataset 管理命令](src/experiments/MANAGEMENT.md)。** 默认先展示计划，显式 `--apply` 执行；事务同步文件、登记、资源、README 与备份，保留共享物理库。下面的示例需要所用 dataset 已安装且为 active。

## 先跑通一次计算

需要 Python 3.11 及以上版本。以下安装和命令均在 `Gitup01` 根目录执行，`python` 应指向安装本项目依赖的解释器：

```powershell
python -m pip install -e .
python workflows/reproductions/experiment_modularization/run_experiments.py --resources .
```

示例实际调用三个实验的预测接口；CsI2021 还会输出近似 χ²，并演示将 POT 加倍。它使用小积分网格检查接口，不代表数值已经收敛。等价的单实验入口如下，也从根目录运行：

```python
from pathlib import Path
from experiments.loader import ResourceCatalog, load_experiment
from experiments.runtime import predict_experiment, evaluate_experiment

resources = ResourceCatalog(Path.cwd())  # 必须是包含 data/ 的目录
experiment = load_experiment("CsI2021", resources=resources)
prediction = predict_experiment(
    experiment, numerics={"n_er": 5, "n_enu": 12, "n_pe_bin": 3}
)
fit = evaluate_experiment(experiment, prediction)
print(prediction.counts.shape)  # (9,)，每箱事件数
print(prediction.combined_prediction.unit)  # events/bin
print(fit.chi2)  # 当前实验绑定的近似统计模型
```

`parameters=None` 使用实验定义中的复现默认值；显式传入 `TheoryPoint` 时以调用方参数为准。`cevns-pyeft` 命令对应 [cli.py](src/experiments/cli.py)，目前只打印版本，计算应使用上面的 Python API 或示例脚本。

## 代码实际怎样运行

```text
dataset_id + ResourceCatalog
  → experiments/catalog.py：从 manifest 找到活动定义
  → experiments/loader.py：解析物理资源，definition.prepare 装配 model/executor
  → experiments/runtime.py：predict_experiment 校验参数并调用 executor
      CsI2021 → core/predict.py → rates/recoil.py → rates/folding.py
      CsI2017 / Ar2020 → coherent/ 下各自的 Slow 或 legacy Fast 执行器
  → ExperimentPrediction：每箱计数、轴、分量和实际运行记录
  → evaluate_experiment：加载统计输入、核对身份并计算近似 χ²
```

相互作用计算还会进入 `theory/li2026/` 和 `nuclear/`：Wilson 系数匹配到核子系数，粒子响应 R 与核响应 W 收缩为味空间核，再与入射密度矩阵收缩。源注量、真实核数、探测器效率在后续层加入，避免同一个归一化因子被重复计算。

| 实验 | 实际预测路径 | Fast 和统计边界 |
|---|---|---|
| CsI2021 | 9 个 PE 箱；组合式模型、gamma 响应与效率折叠 | `interface_kernel_v1`；评价时由 events/bin 除一次箱宽得到 counts/PE，使用近似 Gaussian |
| CsI2017 | 25 个箱；固定 251 个 PE 节点的确定性映射 | legacy Fast；Slow 仅接受 `n_enu`；外部观测表、近似 Gaussian |
| Ar2020 | 12 个箱；sigma 依赖观测值的专用 Gaussian 折叠 | legacy Fast；Slow 不接受 `pe_step`；非对称 IRLS |

统一入口保留了这些算法差异。CsI2017/Ar2020 的 legacy Fast 不支持任意组件替换；CsI2021 的组合式 Fast 要求可用的双线性系数表示和固定、与扫描参数无关的入射态。对应实现见 [package_profiles.py](src/experiments/package_profiles.py)。

## 七个正式一级目录

| 目录 | 正式承载内容及设置理由 |
|---|---|
| [`src/`](src/README.md) | 可安装的物理、实验装配、分析和基础代码。将核心计算入口聚在源码树中，供任务与测试复用。 |
| [`data/`](data/README.md) | 正式输入、核响应和冻结数值参考。统一登记资源及消费者，便于核验来源和复现。 |
| [`workflows/`](workflows/README.md) | 任务计划、接入说明、执行记录和审阅证据。用引用连接实际源码、数据与文献。 |
| [`docs/`](docs/README.md) | 原始论文、补充材料和文献索引。同一原件供不同实验链接引用。 |
| [`extensions/`](extensions/README.md) | 可选的第三方软件适配与 [Streamlit APP](extensions/streamlit_app/README.md)。按需安装和调用。 |
| [`tools/`](tools/README.md) | 基础包的构建钩子和正式数据收录规则。 |
| [`tests/`](tests/README.md) | 运行时合同、数值回归与验证所需的测试夹具。冻结基准独立维护。 |

源代码位于 `src/`。安装后使用 `physics`、`experiments`、`analysis`、`common` 的公开入口。 命令 `cevns-pyeft` 使用新的实验管理入口。目录和文件规则见[一级目录设置与文件准入](workflows/_shared/policies/repository-layout.md)。

## 当前计算与复现入口

| 目录 | 在实际运行中的职责 | 这样拆分的原因 |
|---|---|---|
| [src/](src/README.md) | 被 Python 导入的实现，包括实验装配、物理、积分、缓存、统计 | 算法可以复用，实验的默认参数和专用策略仍有明确归属 |
| [data/](data/README.md) | 由定义中的 `ResourceRef` 指定并经 `ResourceCatalog` 解析的输入 | 数据根可独立于源码和安装位置；资源变动能通过哈希追踪 |
| [配置模板](workflows/_shared/templates/analysis_selection/README.md) | `load_selection` 读取本次启用的实验、后端和数值设置 | 本次运行选择与实验的物理默认定义分开 |
| [研究复现](workflows/reproductions/README.md) | 调用公共接口的运行脚本与 synthetic 扩展示例 | 用户从最小调用学习，不必从旧兼容接口拼接流程 |
| [tests/](tests/README.md) | 核对接口、单位、组件替换、冻结数值和缓存失效 | 工程重构需要证明旧结果没有被意外改写 |
| [tools/](tools/README.md) | wheel / sdist 构建和输入包收录 | 构建时按当前实验注册表查找正式资源 |
| [docs/](docs/README.md) | 论文文献库及具体实验／数据集的身份说明 | 文献按主要研究对象保存一份 PDF，数据集说明链接真实代码与输入 |
| [workflows/](workflows/README.md) | 共同输入规范、[实验输入格式](workflows/_shared/schemas/experiment-input/README.md)、接入流程、授权记录和结构 QA | 使用者与执行者共用检查依据；运行时读取显式 data，不导入工作流 |
| [公共可视化](src/analysis/visualization/README.md) | 跨实验共用的论文主题 v4、样式接口、模板和预览 | 公共视觉规则有稳定入口，不随编号图集和运行日期复制 |

根目录的 [pyproject.toml](pyproject.toml) 管理包名、依赖、`cevns-pyeft` 命令和包发现；[requirements.txt](requirements.txt) 提供运行依赖列表；[AGENTS.md](AGENTS.md) 规定仓库维护边界。wheel 安装四个 Python 包及注册的运行资源。

## 新增文件放在哪里，怎样接入

新增受版本管理的文件先按[目录准入规则](workflows/_shared/policies/repository-layout.md)确认归属。下表给出当前入口。

文件与说明按[联动维护规则](workflows/_shared/policies/file-lifecycle.md)在同一次任务中更新：新增文件说明归属，移动/重命名更新入口，删除文件清理对应 README 条目和上级导航。目录仍在使用时保留 README；完成前核对文档、程序绑定与实际检查结果。

大幅删减或移动后，可直接使用[仓库结构与 README 维护](workflows/cevns-pyeft/definitions/repository-maintenance/WORKFLOW.md)：按 Git 提交或文件快照生成影响清单，按目录同步说明与自动清单区，再验收链接和残留引用。Git 不可用时明确使用快照，不自动初始化仓库。

| 要新增的内容 | 创建位置与接入方法 |
|---|---|
| 通用物理公式或算法 | 放入 `src/physics/theory/`、`rates/`、`detectors/` 等对应职责目录，由调用方显式导入；添加文件本身不会改变预测路径 |
| 某实验的默认参数或专用算法 | 放入 `src/experiments/<实验族>/`，通过 `ExperimentDefinition.prepare` 绑定 model/executor，避免在通用积分层增加实验名分支 |
| 新的真实数据集 | 先按[实验接入入口](workflows/cevns-pyeft/skills/router/cevns-experiment/SKILL.md)明确数据和物理范围；代码、数据、说明、测试分别进入对应目录。先用 custom catalog 验证，正式激活时维护 `experiments/manifest.py` |
| 新数据文件 | 先按共同输入规范核对适用格式、单位、坐标、归一化和证据，再放入 `data/experiments/<实验族>/<dataset_id>/` 的相应子目录；声明资源 ID、role、路径和真实消费者，维护资源清单；单放一个 CSV 不会被加载 |
| 新运行组合 | 按任务归入 `workflows/`。迁移期可参考现有 `workflows/_shared/templates/analysis_selection/analysis_selection.example.yaml`，配置由 `load_selection` 或 `--selection` 显式读取 |
| 公共论文绘图主题 | 在 `src/analysis/visualization/themes/` 维护规范、唯一参数和接口；具体绘图脚本读取此处，新运行可保存参数快照 |
| 新使用示例、测试或说明 | 复现入口随任务归 `workflows/`，可复用实现归源码，自动验收归 `tests/`。论文归 `docs/references/`，任务专属说明归其 Workflow |
| 新报告、缓存或图表 | 执行产物写入项目外的任务工作区，需长期留存的审阅结论由 Workflow 索引出处、命令和参数 |

每个一级、二级目录的 README 进一步说明文件归属、真实消费者、创建步骤及应检查的行为。新增模块若需要包级导出，还需维护相应 `__init__.py`；并不存在“扫描所有新文件自动启用”的插件机制。

## 修改后如何检查

从根目录运行与改动相关的检查：

```powershell
python -B -m pytest -q -p no:cacheprovider tests
python tools/validate_resource_manifest.py --root .
python tools/validate_docs.py --scope docs
```

共享理论、核响应、积分或 Fast 的改动需要覆盖三个已有实验的回归；不能通过改写冻结数组或放宽容差获得通过。新增 README 也属于历史工作流保护清单的文件管理范围，具体见 [tools/workflow_validation](<../../261103Gitup1-CONUS-6/Gitup01/tools/workflow_validation/README.md>)。

通用反中微子处理及核响应外部源表的科学核验仍有未闭合问题；整理文档不改变现有输入的审查状态。论文和数据集身份见[资料目录](docs/README.md)。

<!-- readme-inventory:start -->
**当前活动目录内容（自动维护区）**

备份、生成结果和历史/冻结证据不列入此区；用途见人工说明。

| 路径 | 类型 |
|---|---|
| [src/](src/README.md) | 目录 |
| [配置模板](workflows/_shared/templates/analysis_selection/README.md) | 目录 |
| [data/](data/README.md) | 目录 |
| [docs/](docs/README.md) | 目录 |
| [研究复现](workflows/reproductions/README.md) | 目录 |
| [tests/](tests/README.md) | 目录 |
| [tools/](tools/README.md) | 目录 |
| [workflows/](workflows/README.md) | 目录 |
| [论文图NoteBook/](<../../261103Gitup1-CONUS-6/Gitup01/论文图NoteBook/README.md>) | 目录 |
| [.gitignore](.gitignore) | 文件 |
| [AGENTS.md](AGENTS.md) | 文件 |
| [pyproject.toml](pyproject.toml) | 文件 |
| [requirements.txt](requirements.txt) | 文件 |
<!-- readme-inventory:end -->

## Onboarding 与两份 Physics MD

前期 H0–H3 分别审阅身份/目标、材料、证据及实验配置。Interaction 与 Nuclear Structure
独立记录，P00–P03 模板位于 workflows/_shared/templates/onboarding/。
报告遵循唯一的[共享规范](workflows/_shared/references/onboarding/experiment-physics-report-contract.md)，
现有[编译入口](docs/software/onboarding-package-compiler.md)生成精简版与详细版。

CsI2021：[快速阅读](data/experiments/COHERENT_CsI/CsI2021/experiment.physics.summary.md) ·
[详细实现](data/experiments/COHERENT_CsI/CsI2021/experiment.physics.md)。
本次集成范围见[任务说明](workflows/CODEX_ONBOARDING_REPORT_INTEGRATION.md)。


## CONUS+ onboarding v3

已整合来源标注的 CONUS+ 资料，采用天然 Ge、Nuclear Response 和参考 PDF Flux。当前阶段为输入与路线审阅，原始来源待补项见数据集说明。

[详细主文件](workflows/experiments/CONUS_Plus/datasets/conusplus_kkl_run1/experiment.physics.md) · [资料入口](workflows/experiments/CONUS_Plus/datasets/conusplus_kkl_run1/README.md) · [数据与来源](data/experiments/CONUS_Plus/conusplus_kkl_run1/README.md)

<!-- solar-onboarding-history:start -->

## 历史记录（v3.0时期）

[2026-11-07 SM执行记录](<workflows/experiments/PandaX4T_XENONnT_SolarB8/SOLAR_B8_SM_BENCHMARK_20261107.md>) · [2026-11-08 V/B−L执行记录](<workflows/experiments/PandaX4T_XENONnT_SolarB8/SOLAR_B8_VECTOR_BENCHMARK_20261108.md>)。旧实验报告与数值保留，各版本链接集中在dataset版本导航；当前SM以页首v3.1为准，旧矢量结果仍按历史版本解释。

<!-- solar-onboarding-history:end -->

<!-- solar-nsi-v33:start -->

## 太阳⁸B NSI：v3.3（2026-11-12）

新增太阳⁸B电子味矢量NSI，已完成传播+散射及三样本单bin联合区域；论文Fig.4绿色中间禁区仍不一致。

[完整新onboarding：实际输入、标准引文、物理与程序](<workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/NSI_EE_VECTOR_ONBOARDING.v3.3.md>) · [独立NSI数据](<data/benchmarks/solar_b8_nsi_2601_19883/README.md>) · [实际结果与核对](<../../261103Gitup1-CONUS-6/Gitup01/outputs/solar_b8_nsi/20261112_fig4_run2/README.md>)

<!-- solar-nsi-v33:end -->

<!-- solar-snudd-v34:start -->

## 太阳传播可选扩展：SNuDD v3.4

[已安装并接入主线的新onboarding](<workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_EXTERNAL_ONBOARDING.v3.4.md>) · [独立安装/API](<extensions/snudd/README.md>) · [三样本实际对照](<../../261103Gitup1-CONUS-6/Gitup01/outputs/external/solar_rho_snudd/20261112_run1/README.md>)。只更换传播源，旧B16-MSW/SM/多bin入口保留；不改变全局默认注册。

<!-- solar-snudd-v34:end -->

<!-- solar-snudd-v341:start -->

## 太阳完整统计：SNuDD v3.4.1

[三样本全流程、联合区域和论文比较](<workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_FULL_BENCHMARK.v3.4.1.md>) · [实际结果、图与验收](<../../261103Gitup1-CONUS-6/Gitup01/outputs/external/solar_rho_snudd/20261112_fig4_run2/README.md>)。已计算601×601面与各方案联合最小值；2601 Fig.4绿色精确复现未成立，旧结果保留。

<!-- solar-snudd-v341:end -->

<!-- solar-full-rho-trace-onboarding-v35:start -->

## 当前太阳onboarding：完整ρ与Tr(ρK) v3.5

[微分/总截面、事例数积分与三样本差别](<workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_FULL_TRACE_ONBOARDING.v3.5.md>) · [明确合同与待改程序](<workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_FULL_TRACE_CONTRACT.v3.5.json>)。按用户要求先更新文档；旧投影程序尚未改成新版trace，旧结果保留。

<!-- solar-full-rho-trace-onboarding-v35:end -->
