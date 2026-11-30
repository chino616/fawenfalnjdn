# 公共绘图资源与文件架构

## 迁移归属

本目录仍提供当前可用入口。退役时先核对每个文件的去向、实际调用方、README 和替代命令。 公共主题、样式代码及加载所需资源迁入 `src/analysis/visualization/`，保持共享主题唯一。本次 SM 图集按需求集中在 `sm_figures/`，冻结数值由对应运行目录保存。禁止按实验另建可编辑公共主题副本。见[一级目录设置与文件准入](../../../workflows/_shared/policies/repository-layout.md)。

本目录管理跨实验、跨图型共用的绘图主题。当前唯一的新图主题是 [themes/](themes/README.md) 中的 **CEvNS-pyEFT v4.0**，直接采用用户提供的方案。后续绘图先读[主题规范](themes/PAPER_THEME_GUIDE.md)，再读取[参数 JSON](themes/PAPER_THEME.json)。

[sm_results.py](sm_results.py) 使用公共主题重画已保存的 CONUS+、COHERENT 和太阳 ⁸B SM 结果。运行命令、冻结输入和 PNG/PDF/SVG 文件见 [sm_figures/](sm_figures/README.md)。本图集用同一个实色分箱函数处理单层和堆叠柱图。分析版本见[实验索引](../../../workflows/experiments/LATEST_EXPERIMENTS.md)。

[CsI2021 图集](csi2021_figures/README.md)包括 SM 微分截面、+75 ns 理论事例数投影、弱混合角及二维 NSI 约束，还有 M 通道的 R、W、K 例图。[csi2021_results.py](csi2021_results.py) 与 [csi2021_supplement.py](csi2021_supplement.py)生成独立图，[csi2021_statistics.py](csi2021_statistics.py)复用同一绘图函数生成一维与二维统计合图。

## 在项目中的位置

```text
Gitup01/
├─ src/analysis/visualization/                         跨实验共用的视觉规范和调用入口
│  ├─ README.md                      本文件：职责、文件架构与导航
│  ├─ sm_results.py                 跨实验 SM 结果绘图入口
│  ├─ sm_figures/                    六张当前 SM 图、图注、哈希和验证
│  ├─ csi2021_results.py             CsI2021 截面、事例数和参数约束
│  ├─ csi2021_supplement.py          CsI2021 二维约束与 M 通道 R、W、K
│  ├─ csi2021_statistics.py           一维与二维统计合图
│  ├─ csi2021_figures/               CsI2021 独立图、合图及绘图凭据
│  └─ themes/
│     ├─ README.md                   版本、来源、文件说明与调用方式
│     ├─ PAPER_THEME_GUIDE.md         v4 通用绘图规范
│     ├─ PAPER_THEME.json             唯一权威主题参数
│     ├─ theme_styles.py              原方案的多系列线/柱样式接口
│     ├─ plot_template.py             完整主题配置、轴格式化、导出及最小示例
│     ├─ MIGRATION.md                 旧入口移除、引用更新与验证记录
│     └─ previews/
│        ├─ Palette_v4.pdf/.svg/.png
│        ├─ Figure_Theme_Preview.pdf/.svg/.png
│        └─ Extended_12_Series.pdf/.svg/.png
├─ 论文图NoteBook/
│  ├─ generate_*.py                   具体研究图生成器
│  └─ <图集或新运行>/                 图件、数值、图注、主题快照和来源记录
├─ workflows/reproductions/                         具体分析和历史图集的运行/发布脚本
├─ outputs/                          数值运行结果或独立绘图验证输出
├─ src/                      物理、预测、探测器及统计实现
├─ README.md                         项目导航与目录职责
└─ AGENTS.md                         后续执行者使用公共主题的约定
```

## 为什么独立放置

主题由多个实验和图型共享，需要稳定路径，不随编号图集、论文案例或运行日期变化。`src/analysis/visualization/` 保存视觉规则、SM 绘图入口及这组展示图。历史图集和运行产物各随原任务保存。主题由绘图消费者显式读取，物理计算包不导入本目录。

`themes` 使用稳定目录名，版本由 JSON 的 `version` 和来源记录标识。不要为每个实验复制一套可修改的公共主题。各运行可保存采用参数的只读快照用于复现，快照不成为新主题入口。

## 现有主题维护与任务输出

| 内容 | 归属 |
|---|---|
| 全文共用的字体、色板、线宽、图例与导出参数 | `themes/PAPER_THEME.json`，同步其规范 |
| 主题接口或通用最小示例 | `themes/`，由该目录 README 说明 |
| 某个实验或物理量的具体绘图代码 | 在对应 `workflows/` 任务登记可复现入口，迁移前沿用已验证的现有入口 |
| 正式图件、绘图数组、图注与输入/主题快照 | 新的图集或运行目录，由该目录 README 说明 |

旧图集中的 `STYLE.json`、旧模块与色板只说明历史输出。新图采用公共 v4，历史原样复现显式选择对应历史生成器和快照。当前接入状态见[迁移记录](themes/MIGRATION.md)。

[项目总览](../../../README.md) · [实验索引](../../../workflows/experiments/LATEST_EXPERIMENTS.md)
