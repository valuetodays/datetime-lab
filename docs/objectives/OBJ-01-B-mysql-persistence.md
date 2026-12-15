# OBJ-01-B：MySQL 持久化级时区无关性

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 目标编号 | OBJ-01-B |
| 目标名称 | MySQL 持久化级时区无关性 |
| 英文名称 | MySQL Persistence Time Zone Independence |
| 上级目标 | [OBJ-01](OBJ-01-timezone-independence.md) |
| 前置依赖 | [OBJ-01-A](OBJ-01-A-java-application.md) |
| 当前状态 | 已通过（指定范围，B01～B49 49/49，AC-B01～16 16/16；[综合验收记录](OBJ-01-B-acceptance.md)） |
| 建议实验工程 | mysql-lab、jdbc-lab、spring-boot-lab |

## 2. 研究背景

Java 应用自身具备时区无关性，并不意味着应用引入数据库后仍然具备时区无关性。

Java 时间对象在写入及读取数据库的过程中，可能经过以下组件：

- Java 时间 API；
- 持久化框架；
- JDBC 驱动；
- MySQL Session；
- MySQL 数据库字段。

这些组件可能具有不同的时间语义及转换规则。

此外，MySQL 服务端通常由运维人员负责安装和管理，应用开发人员不一定具有修改 MySQL 全局时区配置的权限。

同一个 MySQL 实例也可能同时服务于多个应用，各应用具有不同的时间处理需求。

因此，应用不应将 MySQL 服务端统一配置为 UTC 作为正确运行的必要前提。

## 3. 研究目标

在 OBJ-01-A 已经验证 Java 应用自身时区无关性的基础上，引入真实 MySQL 服务端，验证完整持久化链路的时区无关性。

在真实时间点、业务配置、输入数据及初始数据保持一致的情况下，改变 JVM 默认时区或 MySQL 服务端默认时区，不应导致：

- 数据库存储时间语义发生变化；
- 数据库读取结果发生错误；
- 事件发生的真实时间点发生偏移；
- 数据库查询结果发生变化；
- 业务日期及统计结果发生变化；
- API 业务响应发生变化。

应用应在自身可控制的范围内建立稳定的数据库时间处理机制。

## 4. 研究范围

### 4.1 技术范围

- MySQL；
- MySQL Connector/J；
- JDBC；
- Spring Boot；
- HikariCP；
- MyBatis；
- MyBatis-Plus；
- TypeHandler；
- Jackson；
- Testcontainers 或独立 MySQL 测试实例。

实验必须使用真实 MySQL 服务端，不使用 H2 模拟 MySQL 的时间处理行为。

### 4.2 持久化链路

研究以下完整链路：

Java 时间对象 → 持久化框架 → JDBC 驱动 → MySQL Session → MySQL 数据字段。

同时验证相反方向的数据读取过程。

## 5. 运行环境与控制边界

### 5.1 时区配置层级

| 配置项 | 含义 | 主要控制方 |
|---|---|---|
| 操作系统默认时区 | MySQL 所在服务器的默认时区 | 运维 |
| MySQL System Time Zone | MySQL 获取的系统时区 | 运维 |
| MySQL Global Time Zone | 新建会话的默认时区 | 运维 |
| MySQL Session Time Zone | 当前数据库连接的会话时区 | 应用通常可控制 |
| JDBC Connection Time Zone | JDBC 驱动使用的时间转换配置 | 开发 |
| JVM 默认时区 | Java 运行环境默认时区 | 开发或运维 |
| 业务时区 | 业务时间计算所依据的时区 | 应用 |

### 5.2 外部环境属性

正式验收实验允许以下配置发生变化：

- JVM 默认时区；
- MySQL Global Time Zone。

MySQL System Time Zone 作为补充实验变量进行研究。

### 5.3 应用时间契约

应用应明确以下时间处理规则：

- JDBC Connection 时区；
- MySQL Session 时区；
- Java 与 MySQL 时间类型映射；
- 数据库存储的时间语义；
- 事件时间与业务日期的区别；
- API 时间传输标准；
- 业务时区。

正式验收实验中，上述规则应保持稳定。

应用允许在建立数据库连接时配置自身的 Session 时区，但不得以修改 MySQL Global Time Zone 作为正常运行的必要条件。

## 6. 研究问题

| 编号 | 研究问题 |
|---|---|
| Q01 | MySQL System、Global、Session 时区之间是什么关系？ |
| Q02 | MySQL 新建连接的默认 Session 时区如何确定？ |
| Q03 | 普通数据库账号能否控制自身的 Session 时区？ |
| Q04 | JDBC Connection 时区与 MySQL Session 时区有什么区别？ |
| Q05 | JDBC URL 中的时区参数如何影响实际连接？ |
| Q06 | DATETIME 与 TIMESTAMP 的时间语义有什么区别？ |
| Q07 | 不同 Java 时间类型如何映射至 MySQL 时间字段？ |
| Q08 | JDBC 驱动在写入及读取过程中是否进行时区转换？ |
| Q09 | MyBatis 是否引入额外的时间转换行为？ |
| Q10 | 连接池重新建立连接后，Session 时区是否保持正确？ |
| Q11 | MySQL NOW() 和 CURRENT_TIMESTAMP 是否受 Session 时区影响？ |
| Q12 | 数据库生成的时间是否符合应用的存储约定？ |
| Q13 | 不同环境中的应用能否正确读取彼此写入的数据？ |
| Q14 | 如何保证数据库时间范围查询及统计结果一致？ |
| Q15 | 如何识别 JDBC 时区配置与实际 Session 时区不一致的问题？ |

## 7. 时间类型研究范围

### 7.1 Java 时间类型

| Java 类型 | 研究内容 |
|---|---|
| java.util.Date | 传统时间点映射 |
| java.sql.Timestamp | JDBC 时间类型映射 |
| Instant | 真实时间点映射 |
| LocalDateTime | 无时区日期时间映射 |
| OffsetDateTime | 带 UTC 偏移量的时间映射 |
| ZonedDateTime | 带时区规则的时间映射 |
| LocalDate | 业务日期映射 |
| LocalTime | 当地时间映射 |
| Long | Unix 时间戳存储 |

### 7.2 MySQL 时间类型

| MySQL 类型 | 研究内容 |
|---|---|
| DATETIME | 无时区日期时间及存储语义 |
| DATETIME(3) | 毫秒精度 |
| DATETIME(6) | 微秒精度 |
| TIMESTAMP | Session 时区转换 |
| TIMESTAMP(3) | 毫秒精度及时间转换 |
| TIMESTAMP(6) | 微秒精度及时间转换 |
| DATE | 业务日期 |
| TIME | 当地时间及时间间隔 |
| BIGINT | Unix 时间戳及单位约定 |

### 7.3 类型组合实验

研究不同 Java 时间类型与 MySQL 字段类型的组合。

重点区分：

- JDBC 原生类型映射；
- MyBatis 默认类型映射；
- 自定义 TypeHandler 映射；
- 应用显式时间转换。

不预先认定所有类型组合均受到 JDBC 原生支持。

不支持的映射、精度损失、时间范围限制及无法保留的时区信息，均应作为实验结果记录。

## 8. JDBC 时区配置研究范围

重点研究 MySQL Connector/J 中与时间处理相关的配置，包括：

| 参数 | 研究方向 |
|---|---|
| serverTimezone | 历史配置及兼容行为 |
| connectionTimeZone | JDBC 连接时区 |
| forceConnectionTimeZoneToSession | JDBC 时区与 Session 时区的关联 |
| preserveInstants | 时间点保持机制 |

同时研究 JDBC 驱动的以下时区配置方式：

- LOCAL；
- SERVER；
- UTC；
- Asia/Shanghai；
- 固定 UTC 偏移量。

不同 Connector/J 版本可能具有不同的配置支持及转换行为，因此实验必须记录 JDBC 驱动版本。

具体参数取值及组合由实验方案进一步定义。

## 9. 实验清单及进度

### 9.1 MySQL 原生时间机制（已验收）

B01～B08 在 EXP-06 指定范围通过，详见 [RPT-06](../reports/RPT-06-mysql-native-time.md)。B09～B15 已由 EXP-07 验收，B16～B24 已由 EXP-08 验收，B25～B31 已由 EXP-09 验收，B32～B35 已由 EXP-10 验收，B36～B38 已由 EXP-11 验收，B39～B40 已由 EXP-12 验收，B41～B42 已由 EXP-13 验收，B43～B49 已由 [RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md) 验收。

| 实验编号 | 实验内容 |
|---|---|
| B01 | MySQL System Time Zone 验证 |
| B02 | MySQL Global Time Zone 验证 |
| B03 | MySQL Session Time Zone 验证 |
| B04 | 新建连接的 Session 时区继承行为 |
| B05 | 普通数据库账号修改 Session 时区 |
| B06 | 不同 Session 时区之间的隔离性 |
| B07 | NOW() 与 UTC_TIMESTAMP() 对比 |
| B08 | CURRENT_TIMESTAMP 默认值行为 |

### 9.2 MySQL 字段类型（已验收）

B09～B15 在 EXP-07 指定范围通过，详见 [RPT-07](../reports/RPT-07-mysql-field-types.md)。

| 实验编号 | 实验内容 |
|---|---|
| B09 | DATETIME 写入及读取 |
| B10 | TIMESTAMP 写入及读取 |
| B11 | DATE 与 TIME 写入及读取 |
| B12 | BIGINT 时间戳写入及读取 |
| B13 | 毫秒及微秒精度 |
| B14 | 时间字段取值范围 |
| B15 | 不同 Session 时区下的字段读取 |

### 9.3 JDBC 驱动行为（已验收）

B16～B24 在 EXP-08 指定范围通过，详见 [RPT-08](../reports/RPT-08-jdbc-native-time.md)。15环境原生JDBC矩阵通过，不等于第10节完整业务矩阵已通过。

| 实验编号 | 实验内容 |
|---|---|
| B16 | JDBC 默认时区配置 |
| B17 | connectionTimeZone 配置行为 |
| B18 | forceConnectionTimeZoneToSession 配置行为 |
| B19 | preserveInstants 配置行为 |
| B20 | JDBC 与 MySQL Session 时区不一致 |
| B21 | 不同 Java 时间类型写入 |
| B22 | 不同 Java 时间类型读取 |
| B23 | Java 与 MySQL 时间类型组合验证 |
| B24 | 不同 JVM 默认时区下 JDBC 行为 |

### 9.4 持久化框架行为（已验收）

B25～B31 在 EXP-09 指定范围正式通过，18项 AC 全部满足，详见 [RPT-09](../reports/RPT-09-persistence-framework-time.md)。15环境持久化框架矩阵通过，不等于完整业务15组矩阵通过。

B32～B35 在 EXP-10 指定范围正式通过，13项 AC 全部满足，15环境×3存储契约、1551检查点、19类注入通过，见 [RPT-10](../reports/RPT-10-order-time-persistence.md)。B36～38 已由 EXP-11 验收，B39～40 已由 EXP-12 验收，B41～42 已由 EXP-13 验收，B43～49 已由 [RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md) 验收，整体综合验收已通过，见[综合验收记录](OBJ-01-B-acceptance.md)。

| 实验编号 | 实验内容 |
|---|---|
| B25 | MyBatis 默认时间类型映射 |
| B26 | MyBatis-Plus 时间字段处理 |
| B27 | 自定义 TypeHandler |
| B28 | 应用生成的创建及更新时间 |
| B29 | 数据库生成的创建及更新时间 |
| B30 | 连接池初始化及 Session 时区检查 |
| B31 | 连接重新建立后的时区一致性 |

### 9.5 完整业务链路

B32～B38 已验收，EXP-10 覆盖生命周期，EXP-11 覆盖数据库时间范围、日报、月报及年报，详见 [RPT-11](../reports/RPT-11-order-time-query-statistics.md)。B39～40 已由 [RPT-12](../reports/RPT-12-http-time-api.md) 验收，B41～42 已由 [RPT-13](../reports/RPT-13-cross-environment.md) 验收。

| 实验编号 | 实验内容 |
|---|---|
| B32 | 订单创建时间持久化 |
| B33 | 订单支付时间持久化 |
| B34 | 订单过期时间持久化 |
| B35 | 业务结算日期持久化 |
| B36 | 数据库时间范围查询 |
| B37 | 日报统计查询 |
| B38 | 月报及年报统计查询 |
| B39 | API 请求至数据库完整链路 |
| B40 | 数据库至 API 响应完整链路 |
| B41 | 不同环境写入数据的交叉读取 |
| B42 | 多应用共享 MySQL 实例时的 Session 隔离 |

B41～B42 已在 EXP-13 指定范围通过：15条跨环境路径×3存储、双应用五阶段Session隔离、12/12 AC、6/6注入，详见 [RPT-13](../reports/RPT-13-cross-environment.md)。EXP-14 最终综合矩阵已通过，见 [RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)。

### 9.6 自动化验证（已验收）

| 实验编号 | 实验内容 |
|---|---|
| B43 | 多 JVM 时区自动化测试 |
| B44 | 多 MySQL Global 时区自动化测试 |
| B45 | JVM 与 MySQL 时区组合测试 |
| B46 | 正面实验验证 |
| B47 | 反面实验验证 |
| B48 | 跨环境业务结果比较 |
| B49 | 自动化实验报告生成 |

B43～49 在 EXP-14 指定范围正式通过（[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)），15环境×3存储、20143动作、10/10 AC14、10/10注入；目标综合AC已单独签发，见[综合验收记录](OBJ-01-B-acceptance.md)。

## 10. 正式验收实验矩阵

### 10.1 JVM 默认时区

沿用 OBJ-01-A 中的五种 JVM 默认时区：

- UTC；
- Asia/Shanghai；
- America/New_York；
- Europe/London；
- Asia/Kolkata。

### 10.2 MySQL Global Time Zone

选择以下三种配置：

- +00:00；
- +08:00；
- -05:00。

### 10.3 实验组合

| JVM 默认时区 | MySQL +00:00 | MySQL +08:00 | MySQL -05:00 |
|---|---|---|---|
| UTC | 通过（3/3） | 通过（3/3） | 通过（3/3） |
| Asia/Shanghai | 通过（3/3） | 通过（3/3） | 通过（3/3） |
| America/New_York | 通过（3/3） | 通过（3/3） | 通过（3/3） |
| Europe/London | 通过（3/3） | 通过（3/3） | 通过（3/3） |
| Asia/Kolkata | 通过（3/3） | 通过（3/3） | 通过（3/3） |

正式验收实验共包含 15 种基础环境组合。

MySQL System Time Zone、Docker 容器时区及其他环境变量作为后续扩展实验，不计入当前基础矩阵。

### 10.4 固定条件

正式验收实验应保持以下条件不变：

- Java 版本；
- Spring Boot 版本；
- JDBC 驱动版本；
- MySQL 版本；
- 持久化框架版本；
- 时区规则数据版本；
- 应用代码；
- 数据库表结构；
- JDBC 时间处理配置；
- 应用 Session 时区规则；
- 业务时区；
- 固定测试时间；
- 输入数据及初始数据。

### 10.5 探索性实验

探索性实验允许改变 JDBC 时区、MySQL Session 时区及时间类型映射等应用配置，用于研究配置差异所产生的实际行为。

探索性实验与正式验收实验应分开记录。

## 11. 基准业务数据

沿用 OBJ-01-A 定义的订单业务模型及基准时间数据。

固定真实时间点：

`2026-12-31T17:30:00Z`

固定业务时区：

`Asia/Shanghai`

| 业务属性 | 预期语义 |
|---|---|
| 订单创建时间 | 2026-12-31T17:30:00Z |
| 订单过期时间 | 2026-12-31T18:00:00Z |
| 业务结算日期 | 2027-01-01 |
| 日报统计区间起点 | 2026-12-31T16:00:00Z |
| 日报统计区间终点 | 2027-01-01T16:00:00Z |

不同数据库类型可能具有不同的物理存储方式及查询展示方式。

验收时应同时检查数据库字段的实际值、明确的存储约定以及数据所代表的真实业务含义。

不应仅通过比较数据库客户端展示的字符串判断时间点是否一致。

## 12. 测试设计

### 12.1 MySQL 原生实验

不引入 Java 应用，直接通过 SQL 研究 MySQL 自身的时间处理机制。

明确 MySQL 各类时区配置、时间函数及字段类型的行为。

### 12.2 JDBC 原生实验

使用 JDBC 直接连接 MySQL。

暂不引入 MyBatis 等持久化框架，以隔离 JDBC 驱动自身的时间转换行为。

### 12.3 持久化框架集成实验

在 JDBC 行为已经明确的基础上，引入 MyBatis、MyBatis-Plus 及 TypeHandler。

验证持久化框架是否引入新的时间转换行为。

### 12.4 Spring Boot 完整链路实验

将持久化能力接入 OBJ-01-A 的业务实验模型。

验证从 API 请求到数据库写入，再从数据库读取到 API 响应的完整链路。

### 12.5 跨环境数据读取实验

在某个环境下写入数据，再使用另一个环境读取该数据。

例如：

1. 使用 UTC JVM 和 UTC MySQL Global 时区写入数据。
2. 使用上海时区 JVM 和东八区 MySQL Global 时区读取数据。
3. 使用纽约时区 JVM 再次读取数据。
4. 比较各环境读取的数据语义及业务结果。

该实验用于避免同一环境下错误写入、错误读取相互抵消，从而产生表面正确的结果。

### 12.6 数据库生成时间验证

对于由 NOW()、CURRENT_TIMESTAMP 等数据库函数生成的时间，应验证：

- 时间是否处于预期范围内；
- 时间是否代表正确的真实时间点；
- 时间是否符合数据库字段的存储约定；
- Session 时区变化是否产生预期行为。

不要求不同执行时刻由数据库生成的时间数值完全相同。

### 12.7 反面实验

主动构造可能存在错误的配置或实现，包括：

- JDBC 时区与实际 Session 时区不一致；
- Session 时区隐式继承 MySQL Global 时区；
- 无时区日期时间被错误解释为真实时间点；
- 不同应用对同一个 DATETIME 字段采用不同存储约定；
- 连接重新建立后未满足应用时间契约；
- 同一环境写入及读取正常，但跨环境读取出现时间偏移。

验证实验能够发现上述问题。

## 13. 验收标准

| 编号 | 验收条件 |
|---|---|
| AC-B01 | OBJ-01-A 的正式验收测试仍然全部通过 |
| AC-B02 | 完成 MySQL 原生时间机制研究（EXP-06 的 B01～B08 与 EXP-07 的 B09～B15 均通过指定范围） |
| AC-B03 | 完成 JDBC 时间转换行为研究（EXP-08 指定范围通过） |
| AC-B04 | 完成 Java 与 MySQL 时间类型映射验证（EXP-08 原生JDBC指定范围通过） |
| AC-B05 | 完成持久化框架时间处理验证 |
| AC-B06 | 不需要修改 MySQL Global 时区即可正确运行应用 |
| AC-B07 | 应用能够检查实际连接的 Session 时区 |
| AC-B08 | 连接重新建立后仍满足应用时间契约 |
| AC-B09 | 不同环境下的数据存储语义一致 |
| AC-B10 | 不同环境写入的数据能够相互正确读取（EXP-13 指定范围通过） |
| AC-B11 | 数据库时间范围查询及业务统计结果一致（EXP-11 指定范围通过） |
| AC-B12 | API 业务响应结果一致（EXP-12 指定范围通过） |
| AC-B13 | 15 种基础环境组合下的业务结果均正确且一致 |
| AC-B14 | 反面实验能够识别错误的时间处理方式 |
| AC-B15 | 实验能够自动化重复执行 |
| AC-B16 | 实验结果及原因分析具有可追溯性 |

## 14. 预期交付物

- MySQL 原生时间机制实验；
- JDBC 时间转换实验工程；
- Java 与 MySQL 时间类型映射实验；
- 持久化框架集成测试；
- Spring Boot 完整业务链路测试；
- MySQL 多时区测试环境；
- JVM 与 MySQL 时区组合测试工具；
- 正面及反面实验；
- MySQL 持久化级实验报告；
- 数据库时间处理研究结论。

## 15. 完成条件

在相同的真实时间点、业务配置、输入数据及初始数据下，无论 JVM 默认时区及 MySQL Global Time Zone 如何变化，应用均能够正确存储、读取及处理时间数据。

应用无需修改 MySQL 服务端的全局时区，即可保证核心业务结果正确且一致。

本目标通过后，可以根据研究进度继续扩展 Docker、操作系统及其他中间件的时区无关性验证。
## 15. 综合验收结论（2026-12-15）

B01～B49（49/49）、AC-B01～16（16/16）在指定范围全部通过。详见[OBJ-01-B 综合验收记录](OBJ-01-B-acceptance.md)。AC-B01在历史A正式范围内持续有效，未在Ubuntu重跑A矩阵，OS/Docker专项未纳入本次验收。OBJ-01整体仍需AC-01～08独立签发；不再重复已验收实验。
