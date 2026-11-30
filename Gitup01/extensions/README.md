# 显式可选扩展

## 一级目录的职责与禁戒

[SNuDD](snudd/README.md) 是第三方扩展。[太阳 ⁸B 对照模型](../tools/reference_models/README.md)由工程参考工具维护。

- 存放外部软件适配代码、上游来源和固定版本，以及显式安装、验证、调用与环境清理说明。适配器负责连接外部工具与项目接口。
- 外部源码检出、虚拟环境、下载缓存和运行结果使用项目外或已登记的本地位置。禁止将外部 checkout 或已安装环境纳入正式项目。
- 禁止在普通导入过程中隐式下载安装外部软件，或复制一套主线物理算法到扩展。实验计算与报告按其用途归属源码或 Workflow。

仓库级规则见[一级目录设置与文件准入](../workflows/_shared/policies/repository-layout.md)。

[solar_rho_snudd：已安装的太阳传播源](<snudd/README.md>)。基础包不自动发现或导入扩展；扩展通过独立入口及数值文件契约使用原Runtime。

[Streamlit APP](streamlit_app/README.md)提供独立界面，按需安装并调用 EFT、COHERENT、CONUS+ 及 PandaX-4T/XENONnT 的现有实验入口。

<!-- solar-snudd-v341:start -->

## 太阳完整统计：SNuDD v3.4.1

[三样本全流程、联合区域和论文比较](<../workflows/experiments/PandaX4T_XENONnT_SolarB8/singlebin_2601_19883/SNUDD_FULL_BENCHMARK.v3.4.1.md>) · [实际结果、图与验收](<../outputs/external/solar_rho_snudd/20261112_fig4_run2/README.md>)。已计算601×601面与各方案联合最小值；2601 Fig.4绿色精确复现未成立，旧结果保留。

<!-- solar-snudd-v341:end -->
