# EXP-13：跨运行环境数据写读与多应用 MySQL Session 隔离

状态：2026-12-14 用户已确认 D01～D07；正式方案与设计级独立预期待审阅，尚未实施、运行或验收。设计基线 main 912512847f29cad0e2f42a725b9b5caab5dcb2d8；EXP-12 被测 4eaae01e3888a2ff466f7e9b8f924764ffb90ae4。
配套：[独立预期](EXP-13-cross-environment-expectations.md)；[OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md)。

## 1. 目标与边界

仅验收 B41 不同环境写入数据的交叉读取、B42 多应用共享 MySQL 实例时的 Session 隔离。若均通过，OBJ-01-B 从40/49达到42/49；AC-B10等关联条件仅记录本轮指定范围证据，最终 AC-B01～16 综合验收与 B43～49 留 EXP-14。OBJ-01 尚未整体通过。

前置证据：[RPT-06](../reports/RPT-06-mysql-native-time.md) 已验证原生 Session 隔离与 Global 继承；[RPT-08](../reports/RPT-08-jdbc-native-time.md) 已验证810核心写/4248读；[RPT-09](../reports/RPT-09-persistence-framework-time.md) 已验证连接池污染、重借、75组Global及真实失效重建；[RPT-10](../reports/RPT-10-order-time-persistence.md) 验证订单生命周期；[RPT-11](../reports/RPT-11-order-time-query-statistics.md) 验证查询统计；[RPT-12](../reports/RPT-12-http-time-api.md) 验证HTTP完整链路。RPT-12 的15 JVM依次完成各自订单，不能代替跨进程同订单接力；RPT-10 同环境独立读及池污染专项不能代替多应用并存证据。不重复历史大矩阵。

不研究跨MySQL实例迁移、并发支付/锁竞争、分布式事务、微服务治理、账户系统、UI、消息队列、统计查询、性能或新的时间类型；不选择唯一生产存储，不提前制定最终规范。

## 2. 已确认决策

| ID | 决策 |
|---|---|
| D01 | G01/B41 与 G02/B42 独立分组，分别判定 |
| D02 | G01 15条定向路径×3存储=45订单，不做15×15全组合 |
| D03 | A→B→A′ 三独立JVM顺序接力；A′为A环境的新进程 |
| D04 | G02 一组双应用、五阶段、三存储；两JVM并存，指定物理连接重建不重启JVM |
| D05 | order-lab 原样复用业务、HTTP、Mapper、DDL、Handler；新增 ordercross 实验控制与 tools/cross-environment-matrix，不改历史实现 |
| D06 | 应用连接契约保护与实验环境检查分离；Global不是K3业务可用性的固定条件 |
| D07 | 固定EXP-12样本；NEG-01真实错误写/正确读，NEG-02纳入G02；6归档故障注入 |

## 3. 固定基线

沿用RPT-10～12：VMware Ubuntu24.04.4 LTS x86_64，宿主 Linux UTC，Docker29.5.2/Compose5.1.4，MySQL Docker TZ/System UTC；MySQL server/CLI8.4.11，linux/amd64，mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364。Temurin25.0.2+10-LTS、release21、tzdb2025b、Maven3.9.11、Python3.12.3、Boot3.5.16、MyBatis/MP3.5.19、MyBatis-Spring3.0.6、HikariCP6.3.3、Connector/J26.10.0、protobuf4.36.1；Jackson等沿用RPT-12实际依赖。驱动JAR SHA256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e。记录实际版本、镜像、依赖及JAR哈希，不静默升级。应用JVM在宿主运行，未验证应用容器化或其他Linux/Docker/System时区。

JVM五区 UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata；Global三值 +00:00、+08:00、-05:00。正常应用 K3：connectionTimeZone=UTC、forceConnectionTimeZoneToSession=true、preserveInstants=true、sendFractionalSeconds=true、useServerPrepStmts=false、autoReconnect=false；真实Session及驱动转换区UTC/等价零偏移，严格SQL Mode且与既有基线一致。控制业务区Asia/Shanghai、Clock固定、有效期1800秒、严格微秒精度。Instant领域/UTC响应、OffsetDateTime请求、LocalDate结算、ZoneId独立；不存paid_at_original。TS6、UTC DT6、BIGINT epoch微秒、DATE、业务ZoneId文本。账号仅本实验库DML，管理员独立负责Global及DDL。应用同账号不意味着共享物理连接。固定UTC的环境是控制条件，不是生产必须UTC的结论。

## 4. 工程边界与保护

复用 Order、OrderTimeService、Handlers、Exp12OrderService/Row/Mapper、OrderApiController及相关DTO/异常处理、exp12-schema.sql；在本次独占m01资源中复用 exp12_order_ts/dt/us 表及原Mapper，不复制历史数据。新入口 ordercross（具体类名实施时冻结）显式装配复用组件，避免扫描/启动原OrderApiMain及其固定expectedGlobal DataSource；保持原源码、POM、历史DDL/工具/报告/冻结manifest不变。若发现无法原样复用的实质契约问题，停止并共同确认，不静默改历史。HTTP接口继续使用 /api/exp12/{storage}/orders 及其支付/GET路径；端口、进程与请求唯一标识在实验编排中隔离。无MyBatis二级缓存，本地STATEMENT，读必须实际SELECT。

Exp12Evidence.inspect 中 expectedGlobal.equals(state[2]) 是原实验固定环境检查，不应继承为新应用保护条件。EXP-13独立 DataSource guard 在业务事务使用的真实连接上检查C/S、实际JDBC属性、SQL Mode、驱动和服务器版本，记录Global但不以启动Global固定值拒绝。编排器/离线验证器另按阶段检查实际Global、JVM、UUID、连接ID等。污染拒绝必须在任何业务SQL前发生；记录明确guard原因、尝试请求及连接身份；若事务尚未建立，不强求伪造ROLLBACK事件，核实无业务DML及无行。不得通过任意SET SESSION掩盖驱动缓存错配。

G02专用控制通道仅限本地实验、显式启用、固定操作白名单，无任意SQL HTTP入口；污染及淘汰针对实际Hikari物理连接，控制连接与业务连接身份相关联。每个应用专用池maximumPoolSize=1，避免借到另一连接；控制空闲超时/maxLifetime/keepalive及运行窗口以排除自动换连，记录实际配置。不得同时持有唯一连接再发需要借连接的业务请求；释放逻辑句柄再验证实际ID保持。淘汰后须观察旧ID消失/明确关闭、新ID出现且其他连接未换。若发生非计划重建，按实验失败处理，不重标成功。

## 5. G01：跨环境业务接力

路径表见独立预期§2；15基础环境均恰好一次A、一次B、一次A′，A/B不同JVM且不同Global，覆盖15/20不同JVM有向配对和6/6不同Global有向切换。A′环境同A，不同物理进程。没有穷举所有环境配对或不同存储互读；同一订单始终采用同一存储契约。

每路径三个全新独立JVM，依次运行三契约订单；A创建提交后CLI观察并退出，管理员切换Global，B启动，实际GET未付订单、POST支付（实际先SELECT后UPDATE）、提交后CLI观察并退出；Global恢复A值，A′全新启动实际GET已付订单后退出。三个应用阶段同一物理orderId、表、server UUID、数据库连续存活；每单初始CLI无行，创建/支付后双CLI（UTC/+08）观察全字段。各阶段以真实进程启动/就绪/退出、连接与提交顺序为证据；不允许以旧内存/缓存、重新插入或测试种子代替共享订单。跨路径物理键包含run/路径/存储。

主矩阵设计计数：15路径，45 JVM启动，45订单，180正向HTTP（45创建、45未付GET、45支付、45已付GET），225业务SQL（45 INSERT、135 SELECT、45 UPDATE），225独立CLI订单查询（45初始无行、90创建后、90支付后），不含预检、状态控制查询、G02、NEG。每个请求须有角色/阶段/订单/存储、客户端与服务端原始证据、实际绑定及读取、连接/事务结果关联。

## 6. G02：多应用五阶段

同一实例、schema、账号，两个独立JVM同时存活：A Shanghai、B New_York。先Global+08，均K3/UTC，A1/B1真实独立物理连接。所有阶段顺序屏障执行，不要求并发业务SQL；同时存活及连接重叠必须取证。每阶段均实际检查A/B连接ID、UUID、C/S/G；原生非强制Session连接独立观察Global继承，不能冒充应用。

| 阶段 | 操作 |
|---|---|
| 1 | A创建第一批三订单，B GET；同Global跨JVM正常交叉读取 |
| 2 | B1实际SET SESSION=+05:30、驱动仍UTC，A1保持UTC；A支付第一批，B尝试创建三个独立NEG-02键，guard拒绝且CLI前后无行 |
| 3 | 管理员SET GLOBAL=-05:00，两进程及A1/B1保持；A GET第一批已付订单；另新建普通不强制Session连接验证继承-05:00 |
| 4 | 仅淘汰A1并由原A JVM建立A2，K3恢复/保持UTC，B1仍+05:30；A创建并GET第二批三订单 |
| 5 | 仅淘汰B1并由原B JVM建立B2，K3 UTC，A2不变；B GET第二批、支付、GET；A GET第二批最终状态 |

建议按独立预期的具体计数冻结实现；两个批次共6正式订单，3个拒绝键（不产生订单）。每次写入提交后双CLI核查全行；拒绝前后独立CLI无行；阶段转换不得重新初始化表/实例。不以另开连接探测代替同物理连接状态。

## 7. 反例

NEG-01：独立命名空间仅TS6，专用错误Writer进程正常K3初始化后在同一物理连接设置Session=-05，证明C仍UTC；仅专门对照允许绕过guard，使用真实TimestampInstant绑定写入固定T0/E0（未付），提交、双CLI核查错误物理值，Writer退出，独立正常K3 Reader GET同一行，得到T0/E0均+5h、NULL支付/结算不变。正常业务绝不绕过保护；不得将错误行计入正常一致性组。验证正确读者不会自动修复错误历史数据。NEG-02已在G02阶段2执行，不另重复。

## 8. 四维与证据

Coverage：冻结路径/角色/阶段/操作/观察/错误/状态键及数量，拒绝缺失、额外、重复和未执行。Correctness：逐键独立时间模型、物理值、NULL、实际业务结果、guard和预期状态。Consistency：同一业务阶段和同语义结果比较（排除物理ID、合法TS显示、运行ID等），不能用一致性替代正确性。Evidence Valid：真实进程启动/退出和并存、独立连接及UUID、同ID延续/新ID重建、实际配置、请求/SQL/参数/结果/事务关联、归档/输入哈希、资源归属。各维独立报告，不以总PASS掩盖问题。

沿用原始日志（分进程）、原始HTTP及CLI转录、MappedStatement/BoundSql、JDBC真实绑定/读取/警告/事务、ENV、STATE（CONNECTION_ID, server_uuid, Global, Session, System, SQL Mode, CURRENT_USER, 驱动缓存区及属性）、有序控制日志、生命周期、测试XML、版本/JAR、HEAD及工作树、输入前后哈希、文件哈希清单、ZIP及独立cleanup JSON。归档变异在副本中执行，语义变异重新封存，hash篡改不重封；6项见独立预期。验证器需从原始证据重建，不依赖派生PASS。历史复验使用相应被测HEAD；本次不重跑历史完整矩阵，只做必要回归测试。

仅使用本地独占m01，启动前确认端口/容器/卷/网络空闲及资源归属，失败保留原始证据与必要资源，退出本次JVM，禁止删除无归属资源；成功恢复Global=SYSTEM，验证只清理本次容器/卷/网络及进程，保留清理记录。禁止使用生产数据库。密码不得归档。冻结manifest必须在首次真实运行前生成、共同审查、哈希并与被测HEAD绑定，不从实际输出反推预期。

## 9. 验收标准（全部待验证）

| AC | 条件 |
|---|---|
| AC-EXP13-01 | 实际固定版本/环境/契约符合基线 |
| AC-EXP13-02 | 15环境角色覆盖、定向路径及三存储完整 |
| AC-EXP13-03 | B跨JVM实际SELECT同一未付订单，符合独立预期 |
| AC-EXP13-04 | B支付后T0/E0/业务区不变，P0/DATE正确 |
| AC-EXP13-05 | A退出及A′全新进程GET正确，数据库连续存在 |
| AC-EXP13-06 | 三存储全字段物理值、微秒、NULL及跨环境语义一致 |
| AC-EXP13-07 | 双JVM同时活跃、同UUID、独立物理ID及同账号证据 |
| AC-EXP13-08 | B污染仅影响B，A业务正确，B明确拒绝且无DML |
| AC-EXP13-09 | Global变化旧连接状态不变、普通新连接正确继承，A业务继续 |
| AC-EXP13-10 | A/B各真实重建、另一个连接不变，K3新Session UTC、恢复业务 |
| AC-EXP13-11 | 两真实反例、六故障注入、四维通过、独立预期及回归测试满足 |
| AC-EXP13-12 | 原始证据、哈希、清理、历史不变、仅B41～42范围 |

## 10. 实施顺序与分工

当前只提交方案文档及导航，用户审阅方案/预期后才实施。后续AI新增实验入口、工具、冻结清单与验证器、自测、单路径/五阶段预演入口并提交；用户在VMware Ubuntu执行、回传完整终端/归档/verify/cleanup；AI独立核对后共同决定正式候选，分析失败并保留证据，最终签发RPT-13及更新目标和PROGRESS。未执行不宣称通过；自动化PASS不是正式验收。明确范围限制，不提前制定规范。
