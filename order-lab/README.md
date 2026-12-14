# order-lab

EXP-10～EXP-14 独立订单业务实验工程，EXP-10 B32～B35 已验收（[RPT-10](../docs/reports/RPT-10-order-time-persistence.md)），EXP-11 B36～B38 已验收（[RPT-11](../docs/reports/RPT-11-order-time-query-statistics.md)），[EXP-11工具](../tools/order-query-timezone-matrix/README.md)。EXP-12 B39～40 方案及独立预期已确认；新增独立 HTTP API 入口、三种存储契约 Mapper/DDL、原始支付字符串无损回显（paid_at_original）及 Python 独立模型/180 案例 manifest。当前进行无数据库准备工具实现，尚未执行 Maven/Python 测试或真实 HTTP/MySQL；不开发账户系统或浏览器页面。

Java领域类与既有Handler从已验收源码原样复用，来源见 source-provenance.json；Evidence/Trace仅适配本实验。Spring Boot + MyBatis-Plus 显式XML Mapper、HikariCP、真实 MySQL；三种表分别使用 TIMESTAMP(6)、UTC DATETIME(6)、BIGINT微秒。应用时间与DATE业务结算独立建模，严格拒绝不可精确存储的事件输入；错误路径只用于隔离控制。EXP-10无HTTP、报表、真实支付、跨应用功能；EXP-11新增独立查询入口及XML，已完成正向查询矩阵、数据库分组比较及APP/精度/反例专项验收。EXP-11不涉及HTTP接口或跨应用写读。

必须通过独立工具在固定VM执行；不以本工程启动或Maven SUCCESS代替实验验收。旧工程不修改。
