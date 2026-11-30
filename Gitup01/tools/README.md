# 构建工具

[package_build.py](package_build.py) 使用当前 [实验注册表](../src/experiments/dataset_registry.json) 收录已启用实验的正式 YAML、NPZ 和说明。wheel 将这些文件、资源清单及共享响应表放入 `common/_data`，与[资源解析入口](../src/common/foundation/paths.py)一致。[构建配置](../pyproject.toml)在 wheel 和 sdist 构建时调用该模块。
