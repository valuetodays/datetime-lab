# order-lab

EXP-10～EXP-14 独立订单业务实验工程，EXP-10 B32～B35 已验收（[RPT-10](../docs/reports/RPT-10-order-time-persistence.md)），EXP-11 B36～B38 已验收（[RPT-11](../docs/reports/RPT-11-order-time-query-statistics.md)），[EXP-11工具](../tools/order-query-timezone-matrix/README.md)。EXP-12 B39～40：原始字符串探索版预演已通过；恢复用户最后确认的精简设计（OffsetDateTime 请求、Instant UTC 响应、不保存原始文本、45 案例），精简版45组合正式验收通过，详见 [RPT-12](../docs/reports/RPT-12-http-time-api.md)；EXP-13 B41～42 已正式验收（[RPT-13](../docs/reports/RPT-13-cross-environment.md)）；EXP-14 B43～49 九项研究决策已确认，[正式方案](../docs/experiments/EXP-14-integrated-timezone-acceptance.md)与[独立预期](../docs/experiments/EXP-14-integrated-timezone-acceptance-expectations.md)已获用户确认；[Java 集成候选](exp14-java-integration.md)已新增，完整工具及固定VM正式矩阵已通过，详见 [RPT-14](../docs/reports/RPT-14-integrated-timezone-acceptance.md)（B43～49）。

Java领域类与既有Handler从已验收源码原样复用，来源见 source-provenance.json；Evidence/Trace仅适配本实验。Spring Boot + MyBatis-Plus 显式XML Mapper、HikariCP、真实 MySQL；三种表分别使用 TIMESTAMP(6)、UTC DATETIME(6)、BIGINT微秒。应用时间与DATE业务结算独立建模，严格拒绝不可精确存储的事件输入；错误路径只用于隔离控制。EXP-10无HTTP、报表、真实支付、跨应用功能；EXP-11新增独立查询入口及XML，已完成正向查询矩阵、数据库分组比较及APP/精度/反例专项验收。EXP-11不涉及HTTP接口或跨应用写读。

必须通过独立工具在固定VM执行；不以本工程启动或Maven SUCCESS代替实验验收。旧工程不修改。
