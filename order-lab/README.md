# order-lab

EXP-10～EXP-14 独立订单业务实验工程，EXP-10 B32～B35 已验收（[RPT-10](../docs/reports/RPT-10-order-time-persistence.md)），EXP-11 B36～B38 已验收（[RPT-11](../docs/reports/RPT-11-order-time-query-statistics.md)），[EXP-11工具](../tools/order-query-timezone-matrix/README.md)。EXP-12 B39～40：原始字符串探索版预演已通过；恢复用户最后确认的精简设计（OffsetDateTime 请求、Instant UTC 响应、不保存原始文本、45 案例），精简版回归预演通过；完整矩阵待执行，尚未验收。

Java领域类与既有Handler从已验收源码原样复用，来源见 source-provenance.json；Evidence/Trace仅适配本实验。Spring Boot + MyBatis-Plus 显式XML Mapper、HikariCP、真实 MySQL；三种表分别使用 TIMESTAMP(6)、UTC DATETIME(6)、BIGINT微秒。应用时间与DATE业务结算独立建模，严格拒绝不可精确存储的事件输入；错误路径只用于隔离控制。EXP-10无HTTP、报表、真实支付、跨应用功能；EXP-11新增独立查询入口及XML，已完成正向查询矩阵、数据库分组比较及APP/精度/反例专项验收。EXP-11不涉及HTTP接口或跨应用写读。

必须通过独立工具在固定VM执行；不以本工程启动或Maven SUCCESS代替实验验收。旧工程不修改。
