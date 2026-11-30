# CsI2021_time_9x11 来源与配置记录

本目录保存 CsI2021 的 r2 时间分辨记录及 2026-11-17 诊断。[r3 重启的最新阶段进度](<../../../../../../../../261103Gitup1-CONUS-6/Gitup01/workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/00_MIGRATION_PROGRESS.md>)仍为物理审阅阶段。用户已选择原 data 中的 [RESPONSE](../../../../../../data/responses/responses_all.json)，核素键为 Cs133/I。

| 权威记录或数据 | 用途 |
|---|---|
| [P00_SOURCE_REGISTER.yaml](P00_SOURCE_REGISTER.yaml) | 直接来源、标准引文、原始网址、本地文件、SHA256与实际核验范围 |
| [P01_EVIDENCE_LEDGER.yaml](P01_EVIDENCE_LEDGER.yaml) | 每个值、数组、公式输入、转换、来源类型与核验检查 |
| [P02_MISSING_AND_CONFLICTS.md](P02_MISSING_AND_CONFLICTS.md) | 当前缺口、已取得数据与下一步能力 |
| [P03_PHYSICS_CONTRACT.yaml](P03_PHYSICS_CONTRACT.yaml) | 当前字段、原表调用映射、公式、配置差异和交接范围 |
| [DECISION_LOG.json](DECISION_LOG.json) | 用户实际选择与补充，包含原表直接复用 |
| [data/](data/README.md) | 两份NPZ、核响应逐值切片、ROOT轴域与全部99箱观测 |
| [sources/](sources/README.md) | 官方数值附件、NIST/PDG原表、作者固定提交的候选核结构材料 |
| [evidence/](evidence/README.md) | 原文提取位置、此前生成结果、算法快照与本次检查 |
| [旧修订处置](revisions/README.md) | 已删除草稿的路径及 SHA256 |
| [prepare_records.py](prepare_records.py) | 从已取得材料提取数组、原始事件重分箱，更新同一来源/证据/配置记录 |
| [export_physics_docs.py](export_physics_docs.py) | 从同一记录生成详细版、精简版、用户资料与P02，`--check`检查同源一致 |
| [validate_provenance.py](validate_provenance.py) | 来源指纹、实际数组、真实ResponseDB读取、依赖与用户选择的自动化检查 |
| [validate_readability.mjs](validate_readability.mjs) | 受影响文档的本地链接、真实渲染锚点、目录点击、公式与窄视口表格检查；验证依赖不进入物理Runtime |

人类阅读文件见[本地时间分析入口](../../../../../experiments/COHERENT/CsI2021/time_resolved/README.md)。修订从记录与生成器进入，避免手改 MD 后丢失出处。

从本目录运行，Python环境需要 numpy、uproot、jsonschema。

```powershell
python -B prepare_records.py --write
python -B export_physics_docs.py
python -B export_physics_docs.py --check
python -B validate_provenance.py
node validate_readability.mjs
```

阅读性检查复用工作区已有的 Markdown/KaTeX、Playwright 与 Edge 验证环境；可用 `CSI_MARKDOWN_MODULES`、`CSI_PLAYWRIGHT_MODULE`、`CSI_EDGE_EXECUTABLE` 指定其路径。默认位置和实际依赖写入 [READABILITY_CHECKS.json](evidence/READABILITY_CHECKS.json)。预览仅用于独立渲染验收，不代表 Codex 内部渲染器。

当前可交接原有 RESPONSE 资源复用和 nominal Detector 输入核对。下一轮逐箱预测需采用已声明的质量、效率和时间约定。背景归一和严格外部 benchmark 的剩余差异见P02。机器检查结果保存为 [evidence/PROVENANCE_CHECKS.json](evidence/PROVENANCE_CHECKS.json)，原文真实性仍由实际文献核查与人工审阅负责。

本轮验收、全局既有失败和文件到README的对应见 [验收记录](evidence/REVIEW_REPORT.md)；本轮来源记录、生成器、数据与阅读文件的指纹见 [交付清单](evidence/ARTIFACT_MANIFEST.json)。

2026-11-07按用户请求执行的[SM前向事例数基准](sm_benchmark_20261107/README.md)独立保存本轮参数来源、归一化台账、数值与绘图验收。它消费r2输入，不把旧九箱阶段记录或r2阅读性验收改写为本轮计算通过；论文统计与来源等价限制仍分别保留。

[CsI2021 主执行记录](../README.md)

2026-11-08的[NSI前向事例数基准](nsi_benchmark_20261108/README.md)沿用SM输入，按用户选项只做24个实对称u/d矢量NSI点与SM的比较；本轮核查不改变r2缺口或正式Fast/统计阶段状态。

<!-- timing-diagnostics-20261117:start -->

## 2026-11-17 可选νμ时间诊断

默认0ns、reference_window及raw背景保持；+75ns仅为对照。信号/BRN/NIN同步平移，观测效率、时间箱、零位移分母及SSB固定。新图按v4主题保留error bar、无斜线阴影。

[结果、逐箱CSV和限制](<../../../../../../../../261103Gitup1-CONUS-6/Gitup01/outputs/csi2021_timing_diagnostics_20261117/README.md>) · [复算与绘图入口](<../../../../../reproductions/COHERENT_CsI/time_resolved_sm/run_timing_diagnostics.py>) · [onboarding补充源](<timing_diagnostics_records.py>)。

修订层为`r2+timing-diagnostics-20261117`，P00/P01/P03保留原输入并新增诊断来源/字段。`prepare_records.py`在原r2构建后调用`timing_diagnostics_records.apply()`，`export_physics_docs.py`从同一记录生成补充，防止重生成丢失。旧evidence/验收文件仍属于各自历史修订。

<!-- timing-diagnostics-20261117:end -->
