# EXP-09：持久化框架时间处理机制及连接池时区一致性

状态：正式设计稿，D01～D06 已由用户确认；本稿及[独立预期](EXP-09-persistence-framework-time-expectations.md)已由用户确认，首次真实执行候选版已交付（正式验收缺项保留）。首次候选版已真实通过；补充版尚未执行，见工具目录 candidate-run-01.md、supplement-expectations.md。设计基于 main 2e963e8ed622ae095c117b15765f059aafbf03f2。

## 1. 目标与继承关系

覆盖 [OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md) B25～B31。EXP-01～08 已验收，不重跑、不修改。依据 [RPT-05](../reports/RPT-05-java-timezone-automation.md)、[RPT-06](../reports/RPT-06-mysql-native-time.md)、[RPT-07](../reports/RPT-07-mysql-field-types.md)、[RPT-08](../reports/RPT-08-jdbc-native-time.md) 及 [EXP-08 独立预期](EXP-08-jdbc-native-time-expectations.md)。EXP-08 被测 a51ac6d49e165f91fcf99bc32ee36ff69341e966，7457 键、15 环境、12 NEG、13 注入；B01～24 已通过（24/49）。其已测普通日期的 JDBC 数学模型和独立 CLI 方法作为基线，不将裸 JDBC 成功视为框架成功。

| 目标 | 必须回答的问题 | 组 |
|---|---|---|
| B25 | 默认 Handler 选择、真实 JDBC 调用、读写差异 | G01/02/09/10 |
| B26 | MP CRUD、注解、Wrapper、自定义 SQL 的映射 | G03/09/10 |
| B27 | 自定义 Handler 的选择、语义、边界与错误 | G04/09/10 |
| B28 | 应用时间生成、填充时机与更新语义 | G05/09/10 |
| B29 | SQL 函数、默认值、自动更新时间与 ORM SQL | G06/09/10 |
| B30 | 连接初始化、复用、检查及污染 | G07/08/09/10 |
| B31 | 真实失效/淘汰、Global 变化及重建 | G08/09/10 |

不开展 B32～49（订单、时间范围/统计、API、最终业务矩阵等）。两个连接池仅验证机制，不验收 B42；本次自动化不验收 B43～49。不制定最终规范，不预定 UTC 为唯一正确方案。

## 2. 已确认决策与技术基线

D01 独立 persistence-lab；D02 三模块；D03 下列固定版本；D04 G01～G10；D05 K3 全覆盖、K1/K2 针对性补充；D06 初始化、复用、污染、失效、重建。旧工程不变。

| 组件 | 固定版本/要求 |
|---|---|
| JVM | Temurin 25.0.2+10-LTS，tzdb 2025b，release 21 |
| 构建/工具 | Maven 3.9.11、Python 3.12.3，VMware Ubuntu 24.04.4 LTS x86_64 |
| MySQL server/CLI | 8.4.11，linux/amd64，沿用 environment-baseline.json digest |
| Connector/J | 26.10.0，显式依赖，不能被 Boot BOM 降级；复核 RPT-08 驱动及 protobuf 依赖 |
| Boot | 3.5.16 |
| MyBatis | 3.5.19 |
| MyBatis-Plus Boot3 starter | 3.5.19 |
| MyBatis-Spring | 3.0.6 |
| 原生 MyBatis Boot starter | 3.0.5 仅候选，不引入；原生模块直接依赖 MyBatis |
| HikariCP | 6.3.3（Boot 3.5.16 BOM） |

模块：persistence-lab/mybatis-lab（原生 MyBatis，非池化 DataSource）；mybatis-plus-lab（Boot3 + MP starter、Hikari，另可显式非池化对照）；connection-pool-lab（直接 Hikari + JDBC，另接 MyBatis 真实事务/逻辑借出测试）。独立模块可采用聚合 POM，不改已有工程父 POM。共享固定样本/证据协议，不共享可变 Registry、SessionFactory、DataSource。tools/persistence-timezone-matrix 为新 Python 标准库工具，复用历史工具须只读且记录输入哈希。禁止重复引入两个 starter。实施预检必须记录 Maven effective POM/tree、实际类来源/JAR 哈希、冲突版本及启动成功；固定版本不兼容则停止，讨论变更，不静默升级。上述是设计依赖，不是已通过真实解析/运行的结论。

## 3. 环境、数据和隔离

JVM J=UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata，五个独立进程；Global G=+00:00/+08:00/-05:00。主实例 m01 System UTC，沿用固定镜像与最小权限原则；需要命名区表的场景预检。SQL Mode 使用 EXP-08 STRICT 基线，ROUND/TRUNCATE 专项分别设置、读取并校验驱动缓存；explicit_defaults_for_timestamp=ON；InnoDB。用独立管理员连接调整 Global、建表、KILL，应用账号仅实验库 SELECT/INSERT/UPDATE/DELETE（按需授权）；不接触生产。固定 Session 时钟、SQL Mode、池污染实验使用隔离连接/池；失败资源保留，成功验证后清理本次所有权资源，恢复 Global，归档独立 cleanup JSON。清理失败单独报告，不伪造 PASS。

每组记录 J、G、System、C（实际驱动区及缓存）、S（真实 Session）、业务区 Asia/Shanghai、SQL Mode、协议、server_uuid、CONNECTION_ID、账号及连接生命周期。Global 变更后旧连接不重新定义为新环境；先按计划完成写入，再在同实例同 Global 下启动独立读进程，不能重建表或复用 Writer 缓存。MyBatis localCacheScope=STATEMENT、关闭二级缓存，记录实际 SELECT 与 ResultSet 调用；独立 SqlSession 与事务提交后由 CLI 观察。使用两个 CLI Reader（UTC、+08）验证字段和 epoch，独立 CLI 种子用于读实验（不依赖写成功）。NULL 与缺失键分开。禁止用 Java 对象字符串推断真实时间点。

表：隔离 schema 或 run-id/组/键分区；普通映射表主键 case_id，v 对应 DT6/TS6/DATE/TIME6/BIGINT（分表或分列均可，但每键明确列）；精度 DT/TS(0/3/6)、NULL 列；审计表 id、payload、created_at、updated_at 分为 DT6/TS6 两张、nullable/non-nullable 两套；默认值定义、SHOW CREATE TABLE 入档。固定业务样本、派生值与公式见独立预期。协议主组使用客户端 PreparedStatement，关键时间路径、边界专项双协议对照，实际实现类和服务端计数验证，禁止从 URL 推断协议。

## 4. 分组及矩阵

键格式 Gxx/sub/scenario/J/G/K/engine/path/sample/protocol/direction；非适用轴使用固定 NA，读键包含源行及 Reader 身份；禁止用输出推断计划键。下列为设计级基数与必做路径；实现前生成完整 manifest（每个专项步骤、输入、分类、值/规则、CLI 观察、批次/连接约束），独立审查后冻结，未冻结禁止真实执行。G09 的固定核心数量不含补充组。

| 组 | 环境与操作 | 核心规模及边界 |
|---|---|---|
| G01 | 无数据库 Registry/ParameterMapping/ResultMap 单测 + 真实 SQL 映射证据；9 类型，缺省/显式 JDBC type、显式 Handler、自动/显式 ResultMap、Map/Object、NULL | 按独立预期 R01～R10；注册配置隔离 |
| G02 | UTC/UTC K3 九类型×五字段，独立写/读；原生 JDBC 使用实际等价 API 对照；三代表环境差异及双协议 | 45写+45读框架尝试，等价 JDBC 45+45；非典型格仅观察；核心和 Date/Instant API 差异、精度边界专项 |
| G03 | MP01～10 CRUD/Wrapper/XML，正常、注解、autoResultMap true/false、全局/局部 Handler，UTC/UTC 与上海/-05 | 正常路径、字段级特殊 Handler、Wrapper 显式与缺省对照；读写独立 |
| G04 | H01～06 自定义/显式契约；正常与错配、NULL、精度、负 epoch、范围、DST | 15环境核心 H01～06×T1/T2=180 写，5 JVM同契约读=900；独立 CLI；边界专项 |
| G05 | 应用生成及 MP MetaObjectHandler；固定 Clock、真实 now、插入/更新、已有值、错误类型、wrapper-only、自定义 SQL | 15环境每种固定时间策略与生命周期，动态区间另判，不比较动态值完全相同 |
| G06 | NOW/CURRENT_TIMESTAMP/UTC_TIMESTAMP→DT6/TS6，DEFAULT/ON UPDATE，省略/NULL/显式值/无变化 | 15环境 K3 固定与动态核心；实际 S +08/-05 专项（不与全部 J 相乘） |
| G07 | P01～08 初始化配置、真实借出检查、force/preserve 反例 | 3 代表环境×8 + preserve=false 专项；物理创建与逻辑借出区分 |
| G08 | LC01～10、Session 污染、借出检查/拒绝/修复、双池及重建 | poolSize=1 为确定性复用；poolSize=2 为隔离专项；K3 生命周期在15环境验证，其他策略定向；自然维护周期观察 |
| G09 | 15环境×2框架×9默认路径×2样本×K3；同 Global 同框架5独立JVM读 | 540写、2700读、1080 CLI 写观察；K1/K2 及跨框架补充见独立预期 |
| G10 | NEG01～17、旧13类归档注入 + 7 新注入 | 每种错误必须可辨别；故障注入使用归档副本 |

三个代表环境 A=UTC/+08，B=Shanghai/-05，C=New_York/+00。K1=SERVER/false/true，K2=LOCAL/true/true，K3=UTC/true/true，顺序 connectionTimeZone/forceConnectionTimeZoneToSession/preserveInstants。K1/K2/K3 均保留各自语义，不要求显示字符串相等；K2 命名区在夏冬实际偏移须确认。G09 两框架分别使用原生非池化与 MP 池化正常路径；G02/G03 以非池化和等价 JDBC 隔离框架效应，不能将 G09 差异直接归因某框架。G04 全矩阵用 MyBatis，MP 选 H03/H04 等显式注解路径补充。

## 5. 机制与执行要求

### 5.1 MyBatis / MP
Registry 按 JavaType/JdbcType 精确匹配、null key、唯一 Handler 回退；显式 Handler 优先于映射构建自动选择；UnknownTypeHandler 运行期路径独立验证。写 ParameterMapping，显式读 ResultMapping，自动读使用 ResultSet 元数据；javaType/jdbcType 配置不等于真实 JDBC API 或绑定类型。Instant 默认调用 Timestamp.from/setTimestamp、getTimestamp/toInstant；Date 毫秒；现代当地/带区类型 typed getObject。每次记录 Handler 实际类与对象真实类型；不能以预期类名填充日志。
MP 参数处理继承 DefaultParameterHandler 并在实体识别后填充；TableFieldInfo 生成映射；autoResultMap 影响读；Wrapper 并不保证继承字段 Handler。G03 使用同一个非默认（显式 UTC DT 或 epoch）Handler 可辨识对照，不能用与默认等价的 Handler 验证选择。记录最终 BoundSql、ParameterMappings、实际列、填充前后字段及读结果。禁用无关插件（分页、租户等）。

### 5.2 应用和 DB 时间
T1 插入、T2 使用晚于 T1 的独立 U1=T1+60s 更新，勿用早于 T1 的夏样本作同一行更新。固定 Clock 两种 zone：显式业务区、故意使用 J；真实 Instant.now/LocalDateTime.now 不要求跨运行同值。strictFill 非 NULL 保留，对 updateById 已加载对象需独立验证；显式覆盖策略另做。DB SET TIMESTAMP 固定时钟与 SQL 同连接，执行前后查询实际时间、重置并销毁专用池/连接。真实动态验证用独立 UTC 时钟区间及预检时钟差；若不可确定偏差上界则该项不通过，不扩大区间适配结果。DEFAULT/ON UPDATE 省略、NULL、显式列、实际变更和 no-op 分开；应用填充与数据库默认值不混称。

### 5.3 Hikari
P01 默认无 init；P02 UTC force=true；P03 UTC force=false + SET UTC；P04 UTC force=false 无 init；P05 SERVER force=false；P06 LOCAL force=true；P07 UTC force=true + SET -05；P08 SERVER force=false + SET UTC。均 preserve=true，另 P02 preserve=false。init SQL 在底层驱动连接建立之后执行；使用可观察的 SQL（例如 SET SESSION time_zone 与独立 init marker 在单条 SET 中）证明执行次数，并以无 marker 对照确认不改变语义。每次借出先记录真实 S 与 C，再执行固定 TS 写/独立读；验证逻辑归还后 marker 未重置，结合物理创建记录，不以日志文案代替执行证据。
LC01 首建；LC02 同物理归还再借；LC03 改 G 后旧连接；LC04 同池扩容得到新连接；LC05 softEvict；LC06 管理员 KILL CONNECTION（先证明旧连接存在及 KILL 成功，允许首次借出/操作报告失效，限定次数/截止时间等待替代连接，不吞掉未知异常）；LC07 maxLifetime、LC08 idleTimeout 为 OBSERVE（记录实际参数、退役与补充；未发生不得伪造重建）；LC09 init SQL 失败不得交出错误连接；LC10 双池同实例隔离。核心 LC01～06/09/10 为正式。LC04 通过持有旧连接并获取第二连接，断言不同 ID；同池参数固定，避免把换 DataSource 当作运行中重建。LC05/06 前后 ID 不同、server_uuid 相同，管理员侧确认旧 Session 已消失；若未重建则执行不完整。每个新物理连接均验证 S、C 和 CLI epoch。默认禁用 driver autoReconnect/request boundaries 等会改变机制的选项，记录实际值。检测借出污染后分别研究拒绝/淘汰、显式恢复 S；修复后必须同时验证 C/S/数据语义，不假定任意缓存可刷新。超时预算与轮询上限在 manifest 固定。

## 6. 证据及验收自动化

透明记录代理覆盖 DataSource/Connection/PreparedStatement/ResultSet 方法与参数（保留 overload、Calendar、setNull、wasNull、typed read），保留 unwrap/isWrapperFor、异常与返回值行为；Handler 选择从实际 mapping/调用记录确认；实际 JDBC API 与驱动绑定类型独立取证，不能从 SQL 列类型推定。代理无副作用、不额外发 SQL；配对无代理路径验证语义、协议及生命周期。若驱动内部绑定类型无法采集，明确证据缺口并停止对应验收，不能以静态推断冒充实测。原始 Java 事件、Maven/Surefire、CLI 请求响应、DDL、连接创建/借还/失效顺序、独立输入值、动态时钟边界、异常 cause/SQLState/vendor code/告警及失败阶段完整留存；警告须在其他 SQL 前采集。NULL/0、拒绝/未执行、逻辑/物理身份区分。

独立 Python 模型不调用被测 Handler/JDBC，不从第一组输出学习。RESULT 为稳定正确的归一语义；CONTROL 为预先定义的配置差异、预期拒绝或反例；动态正式规则另标 DYNAMIC（按区间独立判断，不做值一致性）；OBSERVE 不要求具体未知值，但必须执行及取证。完整性检查所有预定键（含观察），不允许重复、缺失、额外、环境错配及未触发生命周期。正确性验证每个正式/控制/动态规则；一致性仅比较明确等价组的规范值，不能把同错一致作为正确。证据完整性重算 ZIP/原始文件、输入、固定 manifest 哈希，前后 HEAD/工作树/环境快照；从原始记录重建结果，不信任 summary。禁止归档内自报 PASS 替代验证。

预检 -> Python 自测 -> Maven build/test -> 容器及版本预检 -> 运行全部组 -> 独立验收 -> 归档变异测试 -> 生成报告/ZIP -> 清理并单独记录。verify <archive-directory> 在原被测提交上离线重放、重复注入，不运行 DB/Java、不改原档；selftest 不启动 DB。归档 local-reports/EXP-09/<run-id>.zip 与独立 cleanup JSON；失败保留原始证据与资源、记录修订及提交，不能拼接新旧提交。用户真实执行，AI 独立复核，不虚报沙箱执行。

## 7. 验收标准（全部满足后才可 B25～31 通过）

| ID | 证据要求 |
|---|---|
| AC-EXP09-01 | 固定版本、依赖收敛、JAR/镜像/运行环境 |
| AC-EXP09-02 | G01 Handler 选择/覆盖、映射构建及 NULL |
| AC-EXP09-03 | G02 默认映射、原生等价 API、独立读写及边界 |
| AC-EXP09-04 | G03 CRUD、注解、Wrapper、自定义 SQL |
| AC-EXP09-05 | G04 显式契约、注册、异常和精度 |
| AC-EXP09-06 | G05 固定/动态应用时间及填充生命周期 |
| AC-EXP09-07 | G06 DB 函数/默认/更新及实际列 |
| AC-EXP09-08 | G07 初建/借出检查及 init 执行证据 |
| AC-EXP09-09 | G08 同 ID 复用污染可检测 |
| AC-EXP09-10 | C/S 错配、错误抵消的独立 CLI 识别 |
| AC-EXP09-11 | G08 真正新 ID、旧连接失效及事件顺序 |
| AC-EXP09-12 | 正确策略在重建后恢复 C/S 契约及 epoch |
| AC-EXP09-13 | 两池隔离，init 失败拒绝入池 |
| AC-EXP09-14 | G09 15组、核心及补充矩阵四维通过 |
| AC-EXP09-15 | CLI 种子、双观察、跨环境/框架读取及调用证据 |
| AC-EXP09-16 | NEG01～17 满足独立预期 |
| AC-EXP09-17 | 原始哈希、完整性、离线复验、自测及故障注入 |
| AC-EXP09-18 | 历史不修改、失败归档保留、清理证据、范围限制 |

状态仅在正式实测及复核后更新；探索成功不提升为正式支持。若部分标准失败，明确阻塞，不提前验收整个 B25～31。

## 8. 官方资料与固定源码

- [MyBatis 3.5.19 源码](https://github.com/mybatis/mybatis-3/tree/mybatis-3.5.19/src/main/java/org/apache/ibatis/type)，[配置](https://mybatis.org/mybatis-3/configuration.html#typeHandlers)，[参数处理](https://github.com/mybatis/mybatis-3/blob/mybatis-3.5.19/src/main/java/org/apache/ibatis/scripting/defaults/DefaultParameterHandler.java)，[结果映射](https://github.com/mybatis/mybatis-3/blob/mybatis-3.5.19/src/main/java/org/apache/ibatis/executor/resultset/DefaultResultSetHandler.java)。
- [MP v3.5.19 构建](https://github.com/baomidou/mybatis-plus/blob/v3.5.19/build.gradle)，[官方安装](https://baomidou.com/getting-started/install/)，[自动填充](https://baomidou.com/guides/auto-fill-field/)，[源码](https://github.com/baomidou/mybatis-plus/tree/v3.5.19/mybatis-plus-core/src/main/java/com/baomidou/mybatisplus/core)。
- [HikariCP 6.3.3](https://github.com/brettwooldridge/HikariCP/tree/HikariCP-6.3.3/src/main/java/com/zaxxer/hikari/pool)：PoolBase、ProxyConnection、HikariPool。
- [Boot 3.5.16 BOM](https://central.sonatype.com/artifact/org.springframework.boot/spring-boot-dependencies/3.5.16)，[系统要求](https://docs.spring.io/spring-boot/3.5/system-requirements.html)。
- [MySQL 8.4 自动初始化/更新](https://dev.mysql.com/doc/refman/8.4/en/timestamp-initialization.html)，[时间类型](https://dev.mysql.com/doc/refman/8.4/en/date-and-time-types.html)。

## 9. 下一步

用户已确认本稿及独立预期。AI 已交付首次真实执行候选版，见 [工具README](../../tools/persistence-timezone-matrix/README.md) 与 [覆盖审查](../../tools/persistence-timezone-matrix/coverage-review.md)。首次候选版已真实通过。补充实现及独立预期已交付，用户在原环境执行补充版及同一HEAD的候选核心回归并上传原始ZIP，AI复核全部正式AC；不提前创建RPT-09。
