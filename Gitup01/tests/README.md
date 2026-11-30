# 测试与数值回归

[pyproject.toml](../pyproject.toml) 将本目录设为 pytest 入口，并将 `src/` 和项目根加入导入路径。

## 运行

从项目根目录使用 Python 3.11 或更新版本。测试需要 NumPy、SciPy、pytest 和 jsonschema。发布规则测试需要 Git 可执行文件，会在 pytest 临时目录初始化仓库，可以在无 `.git` 的项目副本中运行。SNuDD 扫描的三个用例需要可选的 Numba，SNuDD 文件协议测试可以独立运行。

```powershell
python -B -m pip install -r requirements.txt pytest jsonschema
python -B -m pytest -q -p no:cacheprovider tests
python -B -m pytest -q -p no:cacheprovider tests/test_interface_contracts.py
python -B -m unittest discover -s tests/workflows -v
```

pytest 默认使用系统临时目录。显式指定 `--basetemp` 时使用项目外的专用目录。报告记录实际环境、命令、范围和结果。

## 当前测试清单

| 职责 | 文件和实际覆盖 |
|---|---|
| 核物理、单位与逐点运动学 | [test_li2026_amplitude_flavor.py](test_li2026_amplitude_flavor.py)、[test_li2026_units_contract.py](test_li2026_units_contract.py)、[test_nuclear_response_convention.py](test_nuclear_response_convention.py)、[test_physics_core_step1.py](test_physics_core_step1.py)、[test_rates_differential_flavor.py](test_rates_differential_flavor.py) 核对味矩阵、单位、响应收缩、运动学端点和已知核表归一化。 |
| 入射态、曝光、探测器和组件替换 | [test_source_state_p2.py](test_source_state_p2.py)、[test_interface_contracts.py](test_interface_contracts.py)、[test_component_replacement.py](test_component_replacement.py) 核对逐能量密度矩阵、粒子标签、真实核数、响应与替换组件消费。 |
| COHERENT 冻结数值与兼容接口 | [test_refactor_csi2021_regression.py](test_refactor_csi2021_regression.py)、[test_legacy_coherent_scalar_regression.py](test_legacy_coherent_scalar_regression.py)、[test_fast_model_contract.py](test_fast_model_contract.py) 保留三实验的冻结计数、源/核素分量、旧返回语义、Fast–Slow、缓存保存加载和失效检查。 |
| COHERENT 当前正式数据包 | [test_csi2021_input_package.py](test_csi2021_input_package.py)、[test_csi2021_package_fast.py](test_csi2021_package_fast.py)、[test_experiment_package_loader.py](test_experiment_package_loader.py)、[test_package_runtime_migration.py](test_package_runtime_migration.py)、[test_project_package_migration.py](test_project_package_migration.py) 核对三文件审计、仅凭 YAML/NPZ 装配、旧资源回退拒绝、独立统计身份、22 算符和复味矩阵重建。 |
| 输入合同、模型绑定与编译 | [test_input_package_schema.py](test_input_package_schema.py)、[test_physics_model_registry.py](test_physics_model_registry.py)、[test_package_compiler.py](test_package_compiler.py) 核对角色、单位、派生值、真实消费者、报告同步、MD-only 保留机器文件字节和写入失败恢复。 |
| 目录、选择与实验隔离 | [test_experiment_modularization.py](test_experiment_modularization.py)、[test_refactor03_contracts.py](test_refactor03_contracts.py)、[test_runtime_migration_contracts.py](test_runtime_migration_contracts.py)、[test_experiment_archive_isolation.py](test_experiment_archive_isolation.py)、[test_experiment_specs.py](test_experiment_specs.py) 核对活动清单、资源作用域和别名、外置说明、统计身份、保留的兼容接口以及管理 CLI 的显式根目录。 |
| Dataset 分发与完整生命周期 | [test_dataset_package_distribution.py](test_dataset_package_distribution.py) 验证正式三文件归属、登记哈希、导出和 Git 排除规则。[test_dataset_management.py](test_dataset_management.py) 在隔离副本检查计划、依赖、锁、事务与回滚，并在新进程比较另外两个实验的预测与统计。 |
| 太阳 ⁸B SM、轻矢量与多 bin | [test_solar_b8_sm_contract.py](test_solar_b8_sm_contract.py)、[test_solar_b8_vector_contract.py](test_solar_b8_vector_contract.py)、[test_solar_mean_map.py](test_solar_mean_map.py)、[test_solar_nuclear_response.py](test_solar_nuclear_response.py) 核对通量标度、干涉与退耦、解析变量变换、核表绝对收缩和组件身份。 |
| 太阳 ⁸B 单 bin 与本地 NSI | [test_solar_singlebin.py](test_solar_singlebin.py)、[test_solar_nsi.py](test_solar_nsi.py) 核对分箱与数据隔离、独立统计优化、尾部限制、径向传播、Slow/Fast 一致性与缓存拒绝。 |
| SNuDD 扩展 | [test_solar_snudd.py](test_solar_snudd.py) 用临时密度包核对耦合映射、复味相干项、精确能量子集、ee 投影、损坏和生产器身份变化。[test_solar_snudd_inference.py](test_solar_snudd_inference.py) 用合成求积数据核对编译后的精确传播、固定 SM 对照与来源哈希。真实上游和 601×601 扫描的历史验收见[论文复现记录](../workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_FULL_BENCHMARK.v3.4.1.md)。 |
| 参数空间搜索与截断能标 | [test_paper2601_joint_minimum.py](test_paper2601_joint_minimum.py) 用四个远处零卡方解回归狭长谷漏搜；[test_cutoff_scales.py](test_cutoff_scales.py)、[test_cutoff_joint.py](test_cutoff_joint.py) 核对 d=5–8 缩放、允许区间、联合重求极小值和独立最小二乘。[test_paper2601_groups.py](test_paper2601_groups.py) 验证二维组合的极小值及样本重复检查。 |
| EFT 与可选 Streamlit 前端 | [test_eft_app_integration.py](test_eft_app_integration.py) 核对 UV 匹配与 Wilson 输入解析、界面适配器的 Fast 保存读取、源选择与统计一致性、截断能标区间。 |
| EFT 与 APP | [test_eft_app_integration.py](test_eft_app_integration.py) 核对 UV 基线、Wilson 味映射、Fast 文件往返、逐源成分注入、扫描二次重建和开放边界。 |
| APP 的其他实验 | [test_app_other_experiments.py](test_app_other_experiments.py) 核对 CONUS+ 的快慢逐箱预测及 χ²、PandaX-4T/XENONnT 的多箱轴与分量、XENONnT 单箱尾段限制及太阳能量分辨核。 |
| 工作流 QA | [workflows/](workflows/README.md) 核对当前路由、Schema、链接检查器和阶段交接。 |

[helpers/](helpers/README.md) 保存共用输入；[reference/](reference/README.md) 保存修改前数值基线。实验与论文共用的数值参考由 [data/](../data/README.md) 管理。

## 维护规则

与现有职责相同的回归追加到对应文件。新的独立行为使用 `tests/test_<主题>.py` 和 `test_*` 函数。临时资源用 `tmp_path`，共用输入放 helpers。正式数据与冻结 reference 只读，运行结果写临时工作区。

优先验证可独立判定的量，如解析积分、源缩放、单位、分量闭合、过期缓存拒绝。共享物理或内核改动需覆盖 CsI2017、CsI2021、Ar2020。已有科学基准与容差按其原记录维护。[一级目录设置与文件准入](../workflows/_shared/policies/repository-layout.md)

[上一级](../README.md)
