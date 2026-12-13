# EXP-08：JDBC 驱动原生时间机制及时间类型映射

## 1. 状态及目标

- 关联 OBJ-01-B / B16～B24；前置 RPT-05、RPT-06、RPT-07 已验收。不重跑 EXP-01～07。
- 状态：已验收，详见 [RPT-08](../reports/RPT-08-jdbc-native-time.md)。B16～B24 指定范围通过，目标累计24/49。
- 研究 Java 对象 → API → 驱动绑定/编码 → Session → 字段，以及独立反向读取。区分时间点、日期时间字段、日期、当地时刻、时长、整数和偏移/地区身份。
- 本文件和[独立预期](EXP-08-jdbc-native-time-expectations.md)共同构成方案。实现前冻结机器可读键及预期；不能学习首组输出。任何修改记录原因、版本与影响范围，保留失败归档。
- 不使用 Spring Boot、MyBatis、MyBatis-Plus、连接池、TypeHandler；不做业务最终验收、性能、跨数据库版本或最终工程规范。

## 2. 固定环境与隔离

| 项目 | 计划基线 |
|---|---|
| 宿主 | VMware Ubuntu 24.04.4 LTS / x86_64 |
| MySQL | 8.4.11，linux/amd64，mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364 |
| Java | Temurin 25.0.2+10-LTS，release 21，tzdb 2025b（拟沿用 RPT-05；Ubuntu 实际值待预检） |
| Maven / Python | 3.9.11 / 3.12.3 |
| 依赖 | com.mysql:mysql-connector-j:26.10.0，JUnit 5.11.4 |
| 插件 | compiler 3.13.0，surefire 3.5.2 |

只使用一个驱动版本，记录 Maven 依赖树、实际 jar SHA-256、驱动及 JDBC 元数据版本。若 Ubuntu JDK/tzdb 无法匹配，先记录并经共同审查变更基线，不悄悄替换。预检真实 server/client version、镜像、时区表、SQL mode、权限及资源冲突；命名区冬夏偏移实际验证。复用 mysql-lab 14份 Compose 中 m01、m05、m09、n01/n02 的设计，主矩阵仅启动 m01（System UTC，动态切换 Global）；N01/N02 等按专项使用，不声称所有 Compose 独立启动通过。只在本轮专用实例修改 Global，不操作生产库；普通 JDBC 账号不得修改 Global，管理员仅负责初始化和环境切换。严格模式 SM01 和截断 SM02 沿用 EXP-07，零日期专项单独非严格 CLI 写入。记录实际字符串，不仅记录配置文件。

五个独立 JVM 启动时区 J：UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata。三个 Global G：+00:00、+08:00、-05:00。业务区固定 Asia/Shanghai。C 为驱动连接区，S 为真实 Session；分别记录 J/C/System/G/S/业务区，不用 C 推断 S。每次连接建立即查询 CONNECTION_ID()、@@system_time_zone、@@global.time_zone、@@session.time_zone、@@session.sql_mode，执行后再次确认；C 从有效驱动属性与驱动会话诊断获取（区分驱动缓存与真实 SQL），不能用 URL 代替实际值。记录 JVM 实际默认区、样本日期偏移、tzdb。无 JVM 内改默认区，无复用跨环境 JDBC 连接。

默认客户端 PreparedStatement；专项 useServerPrepStmts=true 且 emulateUnsupportedPstmts=false，核对实际实现类及 Session Com_stmt_prepare/execute 增量，不用配置替代实际协议。禁用批量重写、自动重连、池化；每条写操作独立参数绑定、提交或回滚、记录诊断。连接参数使用 Properties 或 URL 正确百分号编码（尤其 +05:30）；凭证不入证据。

## 3. 数据模型与观察链路

新增独立 jdbc-lab Maven 工程和 tools/jdbc-timezone-matrix；不改旧测试、SQL、工具和历史报告。EXP-08 独立数据库表：DATETIME(0/3/6)、TIMESTAMP(0/3/6)、DATE、TIME(6)、BIGINT signed，每字段独立 nullable 列与唯一 case_id；另用 TIME(0/3) 精度专项。无默认时间、触发器、自动更新时间，显式 INSERT 目标列。单字段独立写入避免某一类型失败掩盖其余结果。拒绝后独立检查无行；NULL 区分有行为空与不存在。

W：JDBC 写入 → 独立 CLI 读，UTC 与 +08:00 两 Reader（各真实连接）；TIMESTAMP 记录 UTC/当地文本及直接 UNIX_TIMESTAMP(ts) 十进制，DATETIME 记录字段值（无内在 epoch），TIME 有符号微秒，BIGINT 整数。R：CLI 独立种子写入 → JDBC Reader；CLI 同时校验种子。X：真实 Writer 进程结束、提交数据保留，独立 Reader 进程读取同一实例行。N：同连接 round-trip 仅为控制，另有 CLI 独立读证明错误。getString() 属 JDBC 观察，不能冒充 CLI。必要时记录脱敏服务端诊断、驱动绑定类型（源码预测与实际诊断分列）；不把重建文本伪称线上的原始报文。原始返回 Java 类、epoch 秒/nano 或毫秒、年月日时分秒、offset、zoneId 按类型分列，不以 toString() 唯一判断；Calendar 记录调用前后属性，输入构造与调用前值另验。

## 4. 实验组及可枚举主键

按以下分层，不做所有维度的笛卡尔积。键至少包括 group/environment/config/protocol/direction/inputType/API/bindType/column/sample/reader；不同方法的同一行分别计数，拒绝/OBSERVE 亦有键。下表计数为设计的主要尝试/读取键，不含连接检查、种子校验、CLI 验证、反面对照等辅助键；实施前生成完整 manifest 并独立核对数量。

| 组 | 选择与规模 | 目标 |
|---|---|---|
| G01/02 | C01～15 × E1～E3 × T1/T2 × DT6/TS6；每种180个独立写和180个独立读（共360）；另配置专项 | B16～20 |
| G03 | 全部11 Java ×5基础字段，UTC/UTC，默认 setObject，55次写 | B21/23 |
| G04 | 同11目标类型 ×5基础字段，CLI 种子，55次 typed getObject；另5个无类型 getObject | B22/23 |
| G05 | API/Calendar/协议专项，见独立预期中的路径表 | B21～23 |
| G06 | 纳秒精度、边界、DST、附加属性，见独立预期 | B21～23 |
| G07 | 5 JVM ×3 Global ×3固定连接契约 ×9核心路径 ×2样本=810写；同 Global/契约下每行由5个 JVM Reader 读取=4050读；各写另有2个CLI读 | B24 |
| G08 | 业务反面对照及证据故障注入 | B16～24 |

G01/02 的 E1=J UTC/G+08:00，E2=J Asia/Shanghai/G-05:00，E3=J America/New_York/G+00:00。C01 默认（参数完全缺省）、C02 LOCAL/false/true、C03 LOCAL/true/true、C04 SERVER/false/true、C05 SERVER/true/true、C06 UTC/false/true、C07 UTC/true/true、C08 Asia/Shanghai/false/true、C09 Asia/Shanghai/true/true、C10 +05:30/true/true、C11 UTC/true/false、C12 UTC/false/false、C13 LOCAL/false/false、C14 SERVER/false/false、C15 LOCAL/true/false。顺序为 C/force/preserve。写统一 setTimestamp，无 Calendar；读独立 CLI 种子 TS6 同 instant、DT6 固定 UTC 文本，用 getTimestamp。默认及显式等价独立比较；SERVER force 无效；force 不修改 Global 或其他连接。G01/02 追加：serverTimezone 别名单独配置、两名称同值/冲突、无效区、命名表缺失时 force 命名区与固定偏移、SERVER/SYSTEM 解析（m05/m09）、连接后手动 SET SESSION 时区与新连接对照。冲突优先级、缓存动态刷新等不明细节列 OBSERVE；不假定始终刷新。不用同一连接切换 G 代替新建连接。

G03/04 的基础字段 DT6、TS6、DATE、TIME6、BIGINT。时间类的真实输入构造、SQL 原生种子及每格分类由独立预期明确。G03 写和 G04 读分别尝试，不以 G03 成功作为 G04 输入。全格成功不代表支持保证；非法或非典型转换可为 OBSERVE，记录成败、SQLState、vendor code、实际类和值、告警及阶段。缺失键不是“不支持”。G05 只选择核心和易混淆 API；G06 针对精度/范围，不乘所有连接组。

G07 三个契约：K1 SERVER/false/true，K2 LOCAL/true/true，K3 UTC/true/true。9路径 W1 Timestamp→TS6、W2 Instant→TS6、W3 util.Date→TS6、W4 OffsetDateTime→TS6、W5 ZonedDateTime→TS6（统一读 Timestamp.toInstant，并针对 W4/W5 加 typed 读取观察）、W6 LocalDateTime→DT6（业务当地字段）、W7 LocalDate→DATE、W8 LocalTime→TIME6、W9 Long→BIGINT（毫秒）。T1/T2 均无歧义，后四路径按固定业务区/单位派生输入。每 Global 内写完所有 JVM/契约后再读，避免重置数据；不要求跨不同 MySQL 实例共享数据。每条核心写均校验 CLI，跨 JVM 的语义值与独立预期一致；不要求不同区的显示字符串一致。该15环境仅 JDBC 范围，不是 OBJ-01-B 完整业务15组验收。跨契约交叉读取作为补充：G=+08:00、Writer Shanghai K2、Reader UTC K3 与反方向，9路径 T1，两方向18次读，均取主矩阵已有行。

## 5. 证据和执行约束

执行工具 Python 标准库，复用 EXP-06/07 transport、容器所有权、输入快照与离线复验设计。Java 输出结构化原始事件（启动/连接/绑定/执行/诊断/读取/结束），CLI 原始请求响应、独立校验、Maven 完整控制台/Surefire XML、命令、开始结束、退出码、连接 ID 与数据行键全保留。禁止把预期当实际输出；验证器从原始事件重建键和值，不信任汇总 PASS。记录 SQLException 原始类、SQLState、vendor code、警告链（及时获取，避免后续 SQL 覆盖）、出错阶段（构造/绑定/执行/读取）。SQL 文本和原始报文不是同一证据；未抓包不得声称抓包。

归档包含 HEAD、干净工作树、前后全部受控输入哈希、依赖及镜像哈希、原始证据清单与哈希、manifest、验收报告、归档 SHA-256、离线复验结果及独立清理记录。成功仅清理本轮拥有容器/卷；失败保留诊断、不得覆盖归档，清理独立记录应随证据交付。自测必须覆盖独立时区/精度/负数/NULL/重复和异常键；不强求某个预定测试方法数，实施时冻结清单。至少10种真实归档故障注入：缺写、缺读、重复、额外键、同错一致、单环境值错、JVM错、Session错、协议回退、证据哈希错；另检查失败退出、skip、连接身份伪造。注入不改变原档，分别检查四维。用户正式运行后提交完整 ZIP 与清理记录；AI 独立复核并明确是否实际执行同源重放。

## 6. 验收标准（每项均须证据）

| ID | 条件 |
|---|---|
| AC-EXP08-01 | 实际固定版本、依赖、镜像、JVM与SQL环境有效 |
| AC-EXP08-02 | B16/17：默认、LOCAL/SERVER/显式区及别名覆盖 |
| AC-EXP08-03 | B18：Force 实际 Session、Global 与隔离 |
| AC-EXP08-04 | B19：Preserve 对绑定与读目标的正式预期 |
| AC-EXP08-05 | B20：错配及独立读揭示错误抵消 |
| AC-EXP08-06 | B21：55写键与核心/API写预期及原生观察 |
| AC-EXP08-07 | B22：55 typed读键及默认类、独立种子/诊断 |
| AC-EXP08-08 | B23：类型分类、显式转换、精度及语义损失 |
| AC-EXP08-09 | Calendar/显式绑定/客户端及真实服务端协议 |
| AC-EXP08-10 | 纳秒、范围、DST、NULL、零日期、TIME时长专项 |
| AC-EXP08-11 | B24：15环境、810写及4050跨JVM读和补充18读 |
| AC-EXP08-12 | 所有正式独立预期正确；同契约规范化结果一致 |
| AC-EXP08-13 | 反面对照、真实故障注入和自测通过 |
| AC-EXP08-14 | 执行键完整、原始证据/哈希/离线复验可追溯 |
| AC-EXP08-15 | 历史实验不修改，限制与探索单列，清理证据完整 |

Correctness、Consistency、Execution Completeness、Evidence Completeness 单独判定。OBSERVE 只要求执行及证据完整，不按未知真值判正确；若核心 B 项缺少独立正式预期覆盖，不得凭 OBSERVE 标记通过。CONTROL 的预期拒绝或偏移应被识别且实验整体成功。只在全部相关标准满足后更新 B16～24；部分通过则明确未通过项。AC-B03/04 可按本次实际范围评价，其余完整业务目标留后续。

## 7. 资料

- [Connector/J 26.10.0 release notes](https://dev.mysql.com/doc/relnotes/connector-j/en/news-26-10-0.html)（2026-10-21）
- [Datetime properties](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-datetime-types-processing.html)、[Preserving Time Instants](https://dev.mysql.com/doc/connector-j/en/connector-j-time-instants.html)、[Java/JDBC/MySQL types](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-type-conversions.html)、[Prepared statements properties](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-prepared-statements.html)
- [JDK 25 PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html)、[ResultSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSet.html)、[JDBC specification](https://jcp.org/en/jsr/detail?id=221)
- [Connector/J 26.10.0 source](https://github.com/mysql/mysql-connector-j/tree/26.10.0)：NativeQueryBindings、NativeProtocol.configureTimeZone、SqlTimestampValueEncoder、Instant/OffsetDateTime/ZonedDateTime/LocalDateTimeValueEncoder、AbstractValueEncoder、SqlTimestampValueFactory、OffsetDateTime/ZonedDateTimeValueFactory、ResultSetImpl。实现阶段进一步核对绑定元数据、TimeUtil、Date/Time encoder 与警告实现，锁定源码 tag 对应提交。
- [EXP-07 独立预期](EXP-07-mysql-field-types-expectations.md)及[RPT-07](../reports/RPT-07-mysql-field-types.md)：数据库端已验证模型。

## 8. 实施记录与运行前冻结（2026-12-13）

实现新增 jdbc-lab（独立 Maven/JDBC），tools/jdbc-timezone-matrix（独立 Python model、engine、run、自测）。主矩阵仅在 m01，连接专项使用 m05/m09/n01/n02；所有资源使用EXP-06所有权检查。普通TCP账号在新建实验实例内单独创建，SELECT/INSERT，既有容器内CLI账号不变。

固定代码清单：7457个JDBC尝试键（2024写、5433读）；13连接专项、12NEG及13归档故障注入。核心ODT/ZDT每行增加一个不同JVM typed读取（180键）；各批记录实际TCP账号、服务器UUID及JVM/驱动冬夏偏移，前后验证运行jar哈希。精度候选结果有分歧的键仍OBSERVE；对所有候选值独立生成读取种子。CLI读和环境检查键不混入JDBC数。参见独立预期第9节。代码使用生成式冻结清单（model.generate 的固定组别/计数/值，manifest 随运行归档），而非提前提交数千条重复JSON。实际运行前需通过selftest和Maven验证。运行参数采用输入-only TSV，实际C及缓存sql_mode和精度属性由驱动观测，SQL Mode 用 sessionVariables 在驱动加载服务器属性前设置。

实施差异：传统 Date/Time Calendar 读取的具体遗留对象投影列OBSERVE（写字段有正式预期）；zeroDateTimeBehavior ROUND 的传统 Timestamp epoch不提前规定，另以现代类型断言公元1年字段。TIME 精度属性细节与双舍入分歧列OBSERVE，LocalTime超范围按源码预期拒绝。命名 Session DST 歧义与缓存更新等未确定策略保留观察。实际服务器诊断精确代码未知时验证异常阶段及因果，不把任意失败当正确。未抓原始协议包，以PreparedStatement实际类及状态计数为协议证据。五个新容器依次使用，不宣称14份独立Compose均被验证。

AI沙箱无Maven、仅JDK21、GitHub DNS不可用，未进行真实构建/自测或DB运行；用户负责真实执行并提交ZIP及独立清理记录。正式验证若发现代码或预期不符，保留失败归档、独立调查、修订并复跑；不提前增加 B 进度。

## 9. 正式验收

第三次正式被测提交 `a51ac6d49e165f91fcf99bc32ee36ff69341e966`、归档 `20261213T062236Z-ec6edea8.zip`，7457/7457键及四维PASS，详见[RPT-08](../reports/RPT-08-jdbc-native-time.md)；前两次失败及修订记录保留。B16～B24通过，不扩大至持久化框架及最终业务矩阵。独立清理JSON未上传，终端Cleanup OK。历史同源复验需原被测提交。
