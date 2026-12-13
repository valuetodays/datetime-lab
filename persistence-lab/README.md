# persistence-lab

EXP-09 持久化框架时间处理实验。正式设计见 [EXP-09](../docs/experiments/EXP-09-persistence-framework-time.md) 和[独立预期](../docs/experiments/EXP-09-persistence-framework-time-expectations.md)。

当前为**第二批阶段性实现，未完成正式实验交付，未运行 Maven/数据库**。

- mybatis-lab：独立非池化 MyBatis、9 默认路径及6种显式 Handler，结构化 JDBC 实际方法/绑定/读取证据。
- mybatis-plus-lab：Spring Boot 3、MP BaseMapper 默认九路径（真实 insert/selectById，自动 ResultMap），HikariCP，应用/数据库审计字段探针。
- connection-pool-lab：单物理连接确定性复用、Session 污染、softEvict、Global切换、KILL重建、八配置与双池检查探针。
- [工具](../tools/persistence-timezone-matrix/README.md)：独立模型、15环境矩阵、CLI 观察、归档与离线重放。

版本保持正式方案。旧实验不修改。仅阶段性代码，不标记 B25～31 通过；用户正式执行需等专项、完整 manifest、无代理对照与验收工具补齐。禁止将 SLICE_PASS 视为 EXP-09 PASS。
