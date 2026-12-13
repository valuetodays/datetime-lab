# order-lab

EXP-10～EXP-14 独立订单业务实验工程，目前 EXP-10 B32～B35 已正式验收（[RPT-10](../docs/reports/RPT-10-order-time-persistence.md)），EXP-11 B36～B38 研究决策已确认，[正式方案](../docs/experiments/EXP-11-order-time-query-statistics.md)及[独立预期](../docs/experiments/EXP-11-order-time-query-statistics-expectations.md)已确认；第四阶段实现及prepare入口见 [EXP-11工具](../tools/order-query-timezone-matrix/README.md)，非正式候选；EXP-12～14 待开展。参阅 [正式方案](../docs/experiments/EXP-10-order-time-persistence.md)、[独立预期](../docs/experiments/EXP-10-order-time-persistence-expectations.md) 和 [执行工具](../tools/order-timezone-matrix/README.md)。

Java领域类与既有Handler从已验收源码原样复用，来源见 source-provenance.json；Evidence/Trace仅适配本实验。Spring Boot + MyBatis-Plus 显式XML Mapper、HikariCP、真实 MySQL；三种表分别使用 TIMESTAMP(6)、UTC DATETIME(6)、BIGINT微秒。应用时间与DATE业务结算独立建模，严格拒绝不可精确存储的事件输入；错误路径只用于隔离控制。EXP-10无HTTP、报表、真实支付、跨应用功能；EXP-11新增独立查询入口及XML，已编写正向查询矩阵、数据库分组比较及APP/精度/反例专项，待无数据库审查、正式清单冻结及验收。

必须通过独立工具在固定VM执行；不以本工程启动或Maven SUCCESS代替实验验收。旧工程不修改。
