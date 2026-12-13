# EXP-09 persistence timezone matrix — core slice

**第一批实现，非正式运行入口。** 参见 [实验方案](../../docs/experiments/EXP-09-persistence-framework-time.md)、[独立预期](../../docs/experiments/EXP-09-persistence-framework-time-expectations.md)。

本批实现 G09 设计级普通样本（756写/3006读）、G04 普通样本（180写/900读），合计4842键；15组单池复用污染/softEvict探针（另30次写读），两CLI观察共1932行。包含初始 G01 单测、MP 默认 insert/selectById、实际 JDBC 调用记录和独立 CLI、同源离线重放、18项阶段性归档故障注入（未实现 MICRO/FILL_EVENT）。这些是设计/实现数量，不是实测结果。所有 Java、Maven、MySQL 与真实归档注入仍待验证。

目前仅供后续实施者检查，不要求用户现在执行：
- run.py selftest：独立 Python 模型单测。
- run.py manifest：生成本批键清单（不是完整正式 manifest）。
- run.py core-slice：原 Ubuntu VM 上运行本批，复用原 m01 资源所有权检查；仅能返回 SLICE_PASS/FAIL，不得作为正式验收。
- run.py verify ARCHIVE：在原被测提交的干净工作树重放本批，重复故障注入，不修改原档。
- 无参数入口明确拒绝：正式 G01～G10 runner 尚未实现。

## 未实现/未完整覆盖

G01 注册/覆盖/NULL/自动映射专项；G02 9×5双向能力普查及独立 JDBC 对照、独立种子；G03 update、Wrapper、特殊 Handler、XML；G04 精度/DST/NULL/范围、MP 特殊映射；G05/G06 应用填充与 DB 时间；G07 P01～08；G08 KILL、Global新旧连接、双池、失败 init、检查/修复；无代理对照；完整协议/边界与 ODT/ZDT Reader 表示验收；全量17 NEG、20注入及完整 manifest。G09 普通路径也需真实构建及实测审查，不能宣称通过。

本批原始证据由 CLI 与 Java 真实调用生成，Python 独立预期不向 Java 传输。仅允许 local Docker、指定镜像/端口/测试账号；失败保留资源与归档。所有脚本与 POM 未在 AI 环境完成编译及真实运行（本环境无 Maven/依赖网络），不假定兼容。
