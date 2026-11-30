# dataset-layout

## 8.1 PER_EXPERIMENT_DATASET_DIRECTORY

每个正式 dataset 使用“可读实验目录 + 唯一 dataset 子目录”的两级隔离：

```text
<experiment_slug>/<dataset_id>/
```

三个身份字段不得混用：

```yaml
experiment_name: "供文档和用户界面显示的正式实验名称"
experiment_slug: "稳定、可读、文件系统安全的实验目录名"
dataset_id: "程序、registry 和 Physics Gate 使用的唯一数据集标识"
```

`experiment_slug` 应清楚表达实验，例如 `CONUS_Plus`、`COHERENT_CsI`，并只使用
ASCII 字母、数字、下划线或连字符。同一实验的多个 dataset 可以共用
`experiment_slug` 父目录，但每个 `dataset_id` 必须有独立子目录；不得混放 evidence、
decision、数据表、cache、阶段报告或验证结果。

新 dataset 的规范目录为：

```text
workflows/experiments/<experiment_slug>/datasets/<dataset_id>/
workflows/cevns-pyeft/runs/<experiment_slug>/<dataset_id>/
physics_docs/experiments/<experiment_slug>/<dataset_id>/
data/experiments/<experiment_slug>/<dataset_id>/
```

通用模板仍只保存在 `workflows/_shared/templates/`，不得写入任何实验
专属值。正式目录只能在 Dataset Identity、`experiment_slug` 和 Scope Gate 获批，且
对应 `[WRITE PLAN]` 获得 `APPROVE WRITE` 后创建。

已有平铺目录属于 legacy compatibility。不得仅因本规则自动移动或重命名；迁移时必须
在 implementation manifest 中登记旧、新路径，并为移动、loader/registry 更新和回归
验证单独取得写入批准。

<a id="onboarding-file-placement"></a>

## 8.2 Onboarding 文件归属、进度与文件清单

每个 dataset 的 `data/experiments/<experiment_slug>/<dataset_id>/README.md` 是 Onboarding 文件和数值输入的统一阅读入口。具有独立分箱或计算口径的分析使用该数据目录下对应的分析子目录。dataset README 链接各分析子目录的 README。`workflows/experiments/` 下的实验索引链接对应的数据目录 README，并保留任务和复现导航。

| 文件或记录 | 归属 |
|---|---|
| 通用空白模板 | `workflows/_shared/templates/onboarding/` |
| 填写后的 `EXPERIMENT_USER_INPUT.md`、详细版 `experiment.physics.md`、精简版 `experiment.physics.summary.md` | 放在 `data/experiments/<experiment_slug>/<dataset_id>/` 或对应分析子目录，与所说明的数值文件及 README 同目录。草稿、待审、部分完成和已完成版本均按此归档。 |
| 数值输入与正式输入包 | 放在上表对应的数据目录。正式包的 `experiment.input.yaml`、`experiment.resources.npz` 和 `experiment.physics.md` 必须同目录。 |
| P00 来源、P01 证据、P02 缺失与冲突、P03 物理合同，以及其他阶段记录 | 放在 `workflows/cevns-pyeft/runs/<experiment_slug>/<dataset_id>/` 或已登记的分析子路径，在数据目录 README 中链接。 |
| 按流程交付的 LaTeX 物理说明 | `physics_docs/experiments/<experiment_slug>/<dataset_id>/experiment_physics.tex`。 |

数据目录 README 须记录下列信息，并为目录内的每个文件建立一条可点击的清单记录。内容共用同一修订和日期时，可在 README 顶部声明共用版本，并在逐文件清单中标出例外或历史版本。

- **进度和完成范围**。标明草稿、待审、部分完成、已完成或历史，写清具体能力的完成情况、待补内容和审核范围。
- **修订和日期**。写明实际修订号及版本日期（`YYYY-MM-DD`），分别标明当前版本和历史版本。
- **细节版本和文件用途**。写明对应分析、分箱或关键配置差异。逐文件注明内容、来源或生成方式，以及适用范围或实际读取方。

同一版本的物理报告只维护一套可编辑来源。两份 Physics MD 从同一输入生成，历史草稿与冻结快照标明各自版本和用途。正式注册状态以注册表为准。现有兼容布局的清单链接实际位置。迁移时同步 dataset README、导航、生成器及检查器，核对生成目标和实际文件位置。
