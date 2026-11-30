# 工作流结构与阶段交接测试

| 文件 | 覆盖 |
|---|---|
| [test_workflow_structure.py](test_workflow_structure.py) | 当前 catalog 和路由图、phase 映射、请求 schema 与路由枚举一致性、重复 ID、循环调用、失效链接。使用临时配置验证保护哈希发现修改、删除和新增。 |
| [test_phase_contracts.py](test_phase_contracts.py) | 选择与通道去重、响应密度/概率区分、Fast 状态限制、冻结 Slow 引用、统计输入、可选能力、报告的产物哈希与路径越界、共享阶段参考的源码符号。 |

所有批准值、输入和结果都为合成用例，测试写入限于临时目录。安装 [QA 依赖](../../workflows/cevns-pyeft/qa/requirements.txt) 后，从项目根运行：

```powershell
python -B -m unittest discover -s tests/workflows -v
```

完整 Skill pack 校验另依赖 `tools/update_skill_library.py` 和 `tools/workflow_validation/config/`，当前副本缺少这些文件。阶段校验器与自然语言场景的位置见 [QA 说明](../../workflows/cevns-pyeft/qa/README.md)。

[上一级](../README.md) · [项目总览](../../README.md)
