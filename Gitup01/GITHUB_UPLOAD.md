# GitHub 上传范围与排除规则

本文件仅说明规则；本次不执行提交、推送或文件上传。文件排除由 [.gitignore](.gitignore) 实施，项目入口见 [README](README.md)。

## 对应项目与上传边界

- 本地正式项目：`261118Gitup1-CONUS-7/Gitup01/`。
- 对应仓库：`chino616/fawenfalnjdn`。
- 预留分支：`07-New-Gitup01-20261118`。
- 以后收到明确上传指令时，仅将本目录的内容作为仓库根目录，不夹带相邻版本或其他项目，不改动其他云端分支。
- 同级的 `261118Gitup1-CONUS-7/重构/` 整个目录不上传。它在本项目根目录之外，父目录另有 `.gitignore` 防止误加入；本项目也保留 `/重构/` 规则，避免以后误复制进来。
- 同级 `.github-publish/` 仅为本地发布辅助工作区，不上传其中的项目副本或 Git 元数据。

## 不用上传的文件和目录

下表中的项目相对路径以 `Gitup01/` 为根；目录规则包含其所有后代。

| 排除项 | 具体路径或匹配规则 | 原因 |
|---|---|---|
| 重构材料 | 同级 `../重构/`，以及误放入项目的 `/重构/` | 只在本地保留的重构工作材料 |
| 发布辅助工作区 | 同级 `../.github-publish/`，以及 `/.github-publish/` | 防止发布副本、内部 Git 记录混入正式项目 |
| Python 缓存 | `__pycache__/`、`*.py[cod]`、`*$py.class` | 可由解释器重新生成 |
| 测试与工具缓存 | `.pytest_cache/`、`.pytest-tmp/`、`.mypy_cache/`、`.ruff_cache/`、`.cache/`、`pip_cache/` | 临时测试、检查和下载缓存 |
| Notebook 检查点 | `.ipynb_checkpoints/` | 编辑器自动保存文件；不排除正式 Notebook 本身 |
| 打包产物 | `/build/`、`/dist/`、`*.egg-info/`、`*.whl` | 可从源码重新构建 |
| 本机依赖与虚拟环境 | `/.externals/`、`/.venvs/`、`.venv/`、`venv/`、`node_modules/` | 依赖按声明重新安装 |
| 恢复副本 | `backup/`、`compiler-backup-*/` | 本地恢复材料，不作为正式源码或输入发布 |
| 根目录运行输出 | `/outputs/` | 运行报告、临时构建和计算缓存；需要发布某项结果时另行明确选择和调整规则 |
| 本地参考复现输入 | `/data/benchmarks/solar_b8_reference_2601_19883/` | 沿用现有“仅限本地，不向上游分发”规则 |
| 外部传播计算缓存 | `/outputs/external/solar_rho_snudd/**/rho_cache/` | 沿用既有缓存规则，同时被 `/outputs/` 覆盖 |
| 本机环境和私钥 | `.env`、`.env.*`、`/.aws/`、`/.ssh/`、`*.key`、`*.pem`、`*.pfx`、`*.p12`、`id_rsa`、`id_ed25519` | 不发布本机配置或访问凭据；保留可共享的 `.env.example`、`.env.sample`、`.env.template` 模板 |

## 正式项目中保留的内容

代码、配置、依赖声明、测试、工具、README、工作流说明，以及未命中排除规则的正式数据和文献均保留在候选范围。正式实验包的 `experiment.input.yaml`、`experiment.resources.npz`、`experiment.physics.md` 不按扩展名整体排除；也不使用 `*.pdf`、`*.csv`、`*.npz`、`*.png` 等笼统规则屏蔽正式资料。

保留目录中的来源、数值可用性和科学审阅状态按原记录解释；配置上传规则不代表完成了额外科学核验。历史说明若链接到本地 `outputs/`，GitHub 上不会自动获得这些被排除的结果。

## 规则的作用与检查

`.gitignore` 只影响未跟踪文件，不删除本地文件，也不会自动移除已经被 Git 跟踪的文件。以后上传前应检查实际待提交清单；不能仅凭这份说明认定没有排除项混入。单个超过 GitHub 普通 Git 文件限制的文件，应先另行确定发布方式。

本次文件与说明对应关系：父目录 `README.md` 说明父目录 `.gitignore` 和目录边界；本说明解释项目 `.gitignore`；项目 `README.md` 提供本说明的导航入口。仅变更这些规则和说明，不改变运行时代码、实验输入、数据登记或工作流执行。
