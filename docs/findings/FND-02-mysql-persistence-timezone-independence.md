# FND-02：MySQL 持久化级时区无关性研究发现

日期：2026-12-15。关联 [OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md)、[综合验收](../objectives/OBJ-01-B-acceptance.md)；与 [FND-01](FND-01-java-timezone-independence.md) 共同构成 OBJ-01 工程规范的研究依据。本文件是已验收实验的跨实验归纳，不是新实验，也不是已经确认的强制规范。

## 1. 证据与适用范围

[RPT-06](../reports/RPT-06-mysql-native-time.md)、[RPT-07](../reports/RPT-07-mysql-field-types.md)、[RPT-08](../reports/RPT-08-jdbc-native-time.md)、[RPT-09](../reports/RPT-09-persistence-framework-time.md)、[RPT-10](../reports/RPT-10-order-time-persistence.md)、[RPT-11](../reports/RPT-11-order-time-query-statistics.md)、[RPT-12](../reports/RPT-12-http-time-api.md)、[RPT-13](../reports/RPT-13-cross-environment.md)、[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)。各报告保留正式值、探索值、预期拒绝、反例及限制，不将它们合并为一套无条件保证。

最终业务矩阵：MySQL 8.4.11、Connector/J 26.10.0、Temurin 25.0.2+10-LTS（编译目标21）、tzdb2025b、Boot3.5.16、MyBatis3.5.19、MP3.5.19、MyBatis-Spring3.0.6、Hikari6.3.3；Ubuntu24.04.4 amd64，MySQL System UTC；五JVM默认区×三Global×三存储契约。早期原生及专项另有其独立范围，以原报告为准。

## 2. 已验证发现

| 编号 | 发现 | 主要证据 |
|---|---|---|
| F-B01 | System、Global、Session 是不同层级；新普通连接继承当前Global，已存在的Session不会随Global自动变化。应用账号可控制自身Session，不必获得SET GLOBAL权限。 | RPT-06 B01～06；RPT-13 G02 |
| F-B02 | NOW()/CURRENT_TIMESTAMP与UTC_TIMESTAMP语义不同；默认值和ON UPDATE行为必须结合实际Session及列类型验证。数据库生成值是否符合真实时间点契约不能只看函数名称。 | RPT-06 B07/08；RPT-09 B28/29 |
| F-B03 | DATETIME本身保存无偏移当地字段；TIMESTAMP普通写读依Session解释/展示，epoch语义须独立确认。DATE表达业务日期；TIME可表达有符号超24小时时长。BIGINT不自带时间单位。 | RPT-07 B09～15 |
| F-B04 | JDBC实际转换区C、JVM J、Session S及preserveInstants共同影响Timestamp路径；显式Calendar不改变S。驱动缓存与真实Session可错配，同连接错误往返可掩盖物理值偏移。 | RPT-08 B16～24；RPT-09 普通模型；RPT-13 NEG01 |
| F-B05 | MyBatis/MP的Handler注册、JavaType/JdbcType、映射优先级与实际列语义是不同层次。自动映射成功不证明契约正确；显式Handler和ResultMap可区分UTC字段、epoch及DATE。 | RPT-09 B25～27 |
| F-B06 | 归还再借同一物理连接不必然恢复任意会话SQL；Hikari重建、污染检查、拒绝、恢复及独立连接身份需实证。应用检查实际S和C比只检查URL或连接池健康状态更有针对性。 | RPT-09 B30/31；RPT-13 G02 |
| F-B07 | K3（connectionTimeZone=UTC、forceConnectionTimeZoneToSession=true、preserveInstants=true，实际Session +00:00）在已测版本与契约下保持15环境业务正确；Global不是应用运行前提，System UTC只是最终矩阵控制条件。 | RPT-09/10/13/14 |
| F-B08 | TS6、明确UTC字段的DT6、BIGINT epoch微秒均能保存指定事件语义，分别需要匹配的连接/Handler、UTC约定、整数单位及溢出处理。显示不同不等于instant不同。三者不共享所有范围，也不证明性能优劣。 | RPT-07/09/10/13/14 |
| F-B09 | 精度转换可能跨支付截止或业务日期；严格微秒入口在DML前拒绝非对齐输入是已验证的一种方案。毫秒、微秒、纳秒、舍入、截断、NULL及0须分开；不能假定驱动和DB自动量化相同。 | RPT-08/09；RPT-10量化及NEG；RPT-12 |
| F-B10 | 真实时间点、固定有效期、业务日期独立建模；支付结算日由支付事件及业务ZoneId计算而非创建日/JVM日/UTC日。已付订单与未付订单的到期判定须结合生命周期；计划截止不是实际过期。 | RPT-10/11/14 |
| F-B11 | 时间范围采用真实半开边界，按显式业务地区日历计算自然日/月/年；DATE可独立查询。相邻BETWEEN闭区间可重复计数；单独COUNT无法发现错误成员，完整成员、总量、零桶、分区互斥及并集均有意义。 | RPT-11 B36～38；RPT-14 G01/NEG03/04 |
| F-B12 | 应用侧计算边界与SQL侧显式地区转换分组两条路径在RPT-11指定样本均正确；SQL路径的地区时区表、版本、Session及整数分解是前提。不将正确性实验解释为性能选型。 | RPT-06 命名区专项；RPT-11 |
| F-B13 | HTTP真实时间点使用带明确偏移的输入与UTC Instant响应是一种已验证契约；业务日期、业务ZoneId与显示偏好分开。缺offset或超微秒输入在实验精简契约下拒绝且不产生业务DML。 | RPT-12；RPT-14 |
| F-B14 | A写入→B跨环境读取并支付→A′再读的实际独立进程，可识别同环境往返掩盖的错误；不同应用共享MySQL不要求Session相同，但各自必须满足自身契约。正确读取无法自动修复已错误写入的instant。 | RPT-13 15路径及G02；RPT-14 NEG02 |
| F-B15 | 最终综合15×3组合的270正常订单、20143动作、1035 HTTP、1803 CLI、17304 Reader及完整统计证明已定义范围内业务正确且一致。真实反例和故障注入表明覆盖、正确性、一致性、证据有效性必须独立判断；相同错误可一致。 | RPT-14 G01～03；RPT-05 N08 |
| F-B16 | 自动化需区分预期、实际、探索、拒绝、原始证据和派生报告；固定输入、实际版本/连接身份、独立物理观察、归档哈希、失败保留及清理形成可追溯链。测量耗时用单调时钟，事件时间用UTC；不同运行阶段/测试次数不混加。 | RPT-06～14；RPT-14 Pilot-01及端到端计时 |

## 3. 三种候选事件存储契约的决策依据

| 候选 | 已验证语义 | 需要在规范阶段明确的约束 |
|---|---|---|
| TIMESTAMP(6) | 在正确转换与Session契约下保持微秒时间点；不同Session显示可以不同 | 字段范围（RPT-07 TS秒级边界）、真实连接状态、驱动绑定、NULL、迁移及既有数据 |
| DATETIME(6)，明确UTC | 字段保持UTC当地表示，按显式UTC转换恢复instant | 不允许无约定的当地值混写，明确Handler、精度、范围、旧数据解释 |
| BIGINT epoch微秒 | 明确整数单位保存时间点，独立于数据库时间字段展示转换 | 单位、整数溢出、负epoch、NULL、查询分组及可读性 |

三候选均在指定业务样本通过；未比较索引、真实负载、迁移成本、团队可维护性，不据此给出统一选型或性能排序。业务DATE与上述事件字段是独立语义。

## 4. 可转化为规范的决策领域（待共同确认）

| 领域 | 研究依据 | 仍需决定 |
|---|---|---|
| 时间语义与Java类型 | FND-01 F-A02～07；F-B03/09/10 | 事件、当地日期时间、业务日、时长、耗时、预约的类型约束 |
| 环境与连接 | F-B01/04～07/14 | 支持版本、K3或其他已验证契约的适用性、检查与污染恢复策略 |
| 数据库及精度 | F-B02/03/05/08/09 | 选型范围、字段命名、精度策略、数据库生成时间、迁移与兼容 |
| 查询报表 | FND-01 F-A04；F-B10～12 | 业务区来源、半开区间、空桶、查询实现与性能验证 |
| API与任务 | FND-01 F-A08/09；F-B13 | 请求与响应格式、拒绝策略、业务Cron zone；真实调度专项待验证 |
| 测试与验收 | FND-01 F-A10/11；F-B14～16 | 回归矩阵、原始证据、发布检查、版本变更触发条件 |

此表说明现有发现足以支撑具体工程规范讨论，而不是已经批准这些决策。

## 5. 限制

以正式报告各自范围为准：尚未开展完整OS/Docker/System时区变化下的业务矩阵；未验证全部数据库/驱动/语言/框架版本、所有时间范围及历史时区规则、所有跨环境路径、跨实例迁移、生产并发与吞吐、实时调度触发、NTP和时钟漂移。早期证据限制及未重新核对的原始历史归档照实保留；本次仅复用既有验收，不重新运行实验。工程规范后续经共同确认制定。
