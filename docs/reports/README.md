# 实验结果报告

| 编号 | 报告 | 结果 |
|---|---|---|
| RPT-01 | [Java 原生时间机制实验](RPT-01-java-native-time.md) | 五种指定 JVM 时区 70/70 通过 |
| RPT-02 | [Java 业务时间计算实验](RPT-02-java-business-time.md) | 五种指定 JVM 时区 150/150（含回归），39 个业务输出一致 |
| RPT-03 | [Spring Boot 框架时间处理实验](RPT-03-spring-boot-time.md) | 五种指定 JVM 时区 75/75，45 个业务输出一致 |
| RPT-04 | [Java 时间边界条件实验](RPT-04-java-time-boundaries.md) | 五种指定 JVM 时区 225/225（含回归），114 个新增业务输出一致 |
| RPT-05 | [Java 多 JVM 时区自动化及综合验收](RPT-05-java-timezone-automation.md) | 300/300 Java、38/38 Python、990 RESULT 一致，OBJ-01-A 通过 |
| RPT-06 | [MySQL 原生时间机制](RPT-06-mysql-native-time.md) | 12/12 基础组、384/384 正式记录、25/25 Python，B01～B08 通过 |
| RPT-07 | [MySQL 原生字段类型与时间语义](RPT-07-mysql-field-types.md) | 12/12 基础组、2090写、11984读、25/25 Python、10/10注入，B09～B15通过 |
| RPT-08 | [JDBC 驱动原生时间机制及时间类型映射](RPT-08-jdbc-native-time.md) | 7457/7457键、15环境、12/12 NEG、13/13注入，B16～B24通过 |
| RPT-09 | [持久化框架时间处理机制及连接池时区一致性](RPT-09-persistence-framework-time.md) | 18/18 AC、4842核心键、215补充行、18收尾行、31注入，B25～B31通过 |
| RPT-10 | [订单业务生命周期与时间持久化](RPT-10-order-time-persistence.md) | 13/13 AC、45组合、1551检查点、3230 MAP、19注入，B32～B35通过 |
| RPT-11 | [数据库时间查询与业务统计](RPT-11-order-time-query-statistics.md) | 16/16 AC、15环境/45存储/225业务区、29/29注入，B36～B38通过 |
| RPT-12 | [HTTP API 时间传输与运行环境时区配置](RPT-12-http-time-api.md) | 11/11 AC、45组合、137 HTTP、5/5注入，B39～B40通过 |
| RPT-13 | [跨运行环境数据写读与多应用 MySQL Session 隔离](RPT-13-cross-environment.md) | 12/12 AC、652动作、49 JVM、6/6注入，B41～B42通过 |
| RPT-14 | [订单综合业务运行环境时区无关性最终矩阵](RPT-14-integrated-timezone-acceptance.md) | 10/10 AC、15环境/45契约、20143动作、10/10注入，B43～B49通过 |

实验结果以实际运行记录为依据，保留限制及待验证内容。
