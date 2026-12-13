# EXP-10：订单业务生命周期与时间持久化实验

状态：2026-12-13 正式验收通过，B32～B35；见 [RPT-10](../reports/RPT-10-order-time-persistence.md)。原运行前方案及独立预期保留。设计基于 main `cce7b60753021f3c03c12a9972de4e86a17070f3`。独立预期：[EXP-10 expectations](EXP-10-order-time-persistence-expectations.md)。

## 1. 目标、依赖和边界

依据 [OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md)、[OBJ-01-A](../objectives/OBJ-01-A-java-application.md)、[RPT-05](../reports/RPT-05-java-timezone-automation.md)～[RPT-09](../reports/RPT-09-persistence-framework-time.md)。B01～B31 已验收，EXP-09 最终被测 c8a9f359a96baf54bbff532709222d1c8110fc4b。当前31/49，验收本实验后才可35/49。

| 目标 | 问题 | 证据组 |
|---|---|---|
| B32 | 固定 Clock 创建、持久化、重新加载、后续不变 | G02/G03/G06/G07/G08/G09 |
| B33 | 支付时间、合法窗口、重复及非法操作无写入 | G03/G06/G07/G08/G09 |
| B34 | 30分钟有效期、重新加载后截止边界及已支付状态 | G04/G06/G07/G08/G09 |
| B35 | 支付事件所属业务日期、NULL、跨午夜与日期持久化 | G05/G06/G07/G08/G09 |

D01：EXP-10 B32～35；EXP-11 B36～38 查询统计；EXP-12 B39～40 API；EXP-13 B41～42 跨环境与多应用；EXP-14 B43～49 综合验收。D02 本实验仅验收B32～35，不验收其他B项。D03 独立 order-lab，后续逐步扩展。D04 三候选 TS6、UTC DT6、epoch 微秒 BIGINT。D05 15环境×3契约=45组。D06 继承现有订单规则。

不引入真实支付、库存、用户管理、HTTP、报表、复杂查询、并发支付、跨实例迁移或完整跨环境交叉读取；按订单ID读取不是B36范围查询。单环境独立连接读不是B41；连接检查不等于B42。自动化及反例从本阶段开始但不验收B43～49。最终AC-B01～16综合验收留EXP-14。不重做或修改EXP-01～09，不制定最终生产规范。

## 2. 固定环境与运行契约

VMware Ubuntu 24.04.4 LTS x86_64；Temurin 25.0.2+10-LTS、release21、tzdb2025b；Maven3.9.11、Python3.12.3；Boot3.5.16、MyBatis3.5.19、MP Boot3 starter3.5.19、MyBatis-Spring3.0.6、HikariCP6.3.3、Connector/J26.10.0、protobuf4.36.1；MySQL server/CLI8.4.11，linux/amd64，固定 mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364。镜像、SQL Mode、字符集、InnoDB、init_connect、显式默认值沿用 mysql-lab/environment-baseline.json 和 m01 Compose。不得静默升级或降低版本；解析实际依赖、类来源与JAR SHA-256、Maven effective POM/tree、Java/CLI/server版本及实际tzdb，不合格停止。未实测本工程依赖收敛。

J=UTC/Asia/Shanghai/America/New_York/Europe/London/Asia/Kolkata；G=+00:00/+08:00/-05:00；业务区B=Asia/Shanghai，固定有效期30分钟，固定输入及初始数据。独立 JVM 进程（禁止同JVM改默认时区替代）；可每个J/G进程依次执行三种契约，但每个契约有独立表、Mapper及数据键。15种环境逐组启动，三种契约全部执行。m01 System UTC；管理员仅实验编排修改Global、建表和检查；普通账号仅实验schema SELECT/INSERT/UPDATE/DELETE，无全局管理权限。应用不设置Global，不依赖其值。组开始/结束记录Global及真实JVM；Global切换时关闭旧应用连接池，不能把旧Session冒充新组。沿用已验收的 K3：connectionTimeZone=UTC、forceConnectionTimeZoneToSession=true、preserveInstants=true；客户端PreparedStatement、sendFractionalSeconds=true，固定严格SQL Mode，不含TIME_TRUNCATE_FRACTIONAL，主矩阵所有值微秒对齐。记录实际驱动转换区C、Session S、SQL Mode、连接身份(server_uuid, CONNECTION_ID)、账号、实际协议，正常路径C/S均UTC（S允许等价+00:00）。不得仅用URL或配置文件证明生效。

每个业务事务借出连接后、执行SQL前验证实际Session及契约；错配拒绝写入，回滚；不得在未经确认驱动缓存的情况下用SET SESSION掩盖错误。G09错误配置使用专门隔离的池/表，明确绕过正常保护的对照路径，不把故意错误实现混入正常配置。G01至少一次真实污染后拒绝并以新池或淘汰后的新物理ID恢复，代表环境专项；不重复EXP-09全生命周期矩阵。两个独立CLI Reader使用UTC和+08:00；独立JDBC Reader显式K3，物理连接不同，不使用应用Mapper/Handler；应用Reader另开连接/SqlSession并实际SELECT，不读缓存。

## 3. 工程与复用

新建 order-lab（独立POM，Boot3+MP starter，不同时引入原生MyBatis Boot starter）；tools/order-timezone-matrix（Python标准库）。保留 java-lab、spring-boot-lab、persistence-lab 和旧工具原样。推荐将固定来源的 Order、OrderTimeService、BusinessCalendar、TimeRange（后两者可到EXP-11才引入）和必要的Handlers源码按原语义只读引用或原样复制至新工程，保留原路径/提交/blob与SHA-256、测试规则及来源清单；实现前明确复用方式，禁止静默改写原业务类或使用可变远端代码。领域模型保持不可变Order；新建独立持久化实体及Repository，settlementDate作为持久化属性，不改变旧Order record。Service通过原OrderTimeService创建、markPaid、isExpired、settlementDate。Clock注入且每次创建仅取一次；支付使用明确Instant事件输入，不使用更新时的now。写入、重新加载及支付必须为实际持久化路径，禁止用初始内存Order代替重新加载。

三契约各建独立InnoDB表 exp10_order_ts / exp10_order_dt / exp10_order_us，字段逻辑一致：

| 列 | 类型/规则 |
|---|---|
| order_id | VARCHAR(128) 主键，物理键包含run/环境/场景隔离标识，业务编号作为单独列或明确可逆映射 |
| created_at | NOT NULL，S01 TIMESTAMP(6) / S02 DATETIME(6) / S03 BIGINT |
| expired_at | 同上NOT NULL |
| paid_at | 同上NULL DEFAULT NULL |
| settlement_date | DATE NULL DEFAULT NULL |
| business_time_zone | VARCHAR(64) NOT NULL，明确IANA地区ID |

事件列不设CURRENT_TIMESTAMP、ON UPDATE、自动填充；应用显式写入创建/过期，支付UPDATE只写paid_at和settlement_date（同一事务）；拒绝路径无变更。DDL显式精度、NULL、默认值及实际SHOW CREATE TABLE入档。避免自动时间源掩盖真实业务事件。S01 Instant默认或已验收TimestampInstant Handler，C/S匹配；S02明确UtcDatetime Handler（LocalDateTime UTC字段）；S03 EpochMicros Handler（setLong/getLong及wasNull、checked integer）。MP显式resultMap/autoResultMap、字段级Handler、明确参数映射；记录真实MappedStatement、BoundSql、列、参数/实际绑定、读方法及影响行数。正常查询只按ID，关闭二级缓存，localCacheScope=STATEMENT。拒绝业务错误保留原异常/阶段，不把任意数据库错误当正常拒绝。原Order校验支付区间[created,expired)，未支付到期时isExpired=true；已支付始终false；结算日期按paidAt在order.businessTimeZone的LocalDate计算，未支付为空。重建Order时还须独立校验持久化结算日期与业务计算相符，不以重算覆盖库中错误值。

## 4. 精度契约（提请方案确认）

三候选主矩阵统一微秒，输入、派生时间和独立预期均为精确微秒；不是最终生产精度决策。拟采用严格拒绝不可精确存储的纳秒事件输入（创建Clock、支付事件），在任何写操作前检查nano%1000=0，保留原纳秒值及拒绝原因；不修改原领域模型的纳秒能力。过期判断的比较时钟可为纳秒，因为不写库。G06独立演示截断/舍入如何跨有效期、业务午夜；先以精确模型计算，再在隔离表/连接验证实际TS/DT的fsp6量化、BIGINT显式floor及独立CLI，不将非法状态作为正面业务结果；不把未知双重量化外推。任何方案变更需用户确认，不能为使测试通过而更改边界。

## 5. 分组与覆盖

主矩阵场景、步骤、预期见独立预期§2～4；G02～05逻辑目标共享G08的同一生命周期执行，不重复计数。G01实际环境检查；G02 create；G03 markPaid及拒绝；G04 重新加载后isExpired；G05 settlement；G06 精度与业务地区边界专项；G07 CLI独立种子；G08 45组核心执行；G09业务反例及归档故障注入。

| 组 | 计划及边界 |
|---|---|
| G01 | 15环境、45契约启动检查；代表Shanghai/-05污染拒绝/恢复专项 |
| G02～05/G08 | 45×11独立订单；每单创建后及第二检查点，重复支付另第三检查点：1035快照；495创建、315成功支付、180业务拒绝、45无写检查；每快照双CLI、独立JDBC Reader及应用Reader |
| G06 | 45×3严格纳秒拒绝场景；另外三代表环境(UTC/+08、Shanghai/-05、New_York/+00)×3契约×2纽约DST场景，及隔离量化对照 |
| G07 | 45×2 CLI独立合法种子（未付/已付）；双CLI、JDBC、应用独立读；另三代表环境×3契约错误settlement种子，必须检测不一致 |
| G09 | NEG01～10按独立预期；归档副本故障注入至少15类 |

计数为设计基数，不是已执行结果；495创建、315成功支付、180业务拒绝（含重复尝试）及45无写检查须按独立预期逐项核算。完整manifest须在实现阶段、首次真实运行之前生成、独立审查、冻结及哈希；每个操作、快照、读者、异常、边界断言及专项均有唯一键及明确数量，禁止以实际输出反推清单。

## 6. 事务及独立取证

每场景新键、起始无记录（CLI证明）；创建读一次Clock，真实INSERT影响1，COMMIT后用UTC/+08两个CLI、独立裸JDBC及新应用读取事务检查完整行。关闭Writer物理连接或用保留Writer连接的方式保证Reader实际物理ID不同；证明独立读连接及新的SELECT，不凭逻辑close判定物理独立。支付读取持久化Order、验证库日期与领域规则，使用固定输入、调用markPaid并更新，COMMIT后重复三类检查。业务拒绝或纯过期判断无DML，结束事务后CLI及独立Reader验证原行不变；纳秒创建拒绝验证无行。每快照保存业务编号、全部字段、真实SQL、类型、原始CLI文本及规范语义。每个创建/支付检查点分别独立验证已支付/未支付边界（见预期）。同环境的独立Reader不冒充跨环境业务验收。

CLI直接检查TS列及UNIX_TIMESTAMP(ts)精确微秒、DT实际字段（按UTC字段契约独立解析，不使用非UTC Session的UNIX_TIMESTAMP(dt)当内在epoch）、BIGINT整数及NULL、DATE文本、业务区。禁止使用浮点epoch，NULL、无行、0明确区分。独立JDBC Reader：TS使用UTC匹配连接的Timestamp/Instant；DT typed LocalDateTime显式UTC解释；BIGINT getLong+wasNull及独立整数解码；DATE typed LocalDate。独立模型使用Python整数及datetime/zoneinfo，不调用被测Java/Handler或使用首次实际输出，独立计算结算与有效期。每个稳定业务快照规范化后比较45组，物理显示、ID、连接信息不进入等价业务值；观察及预期错误单列。

## 7. 执行及归档

拟入口 python3 tools/order-timezone-matrix/run.py；selftest、manifest、verify <archive-directory>。流程：前置审查/冻结manifest→Python自测→Maven build/test和版本预检→资源所有权检查→m01启动→15环境及专项→四维独立校验→真实归档副本故障注入→报告/ZIP→清理及独立cleanup JSON。固定源与测试、POM、SQL、配置、manifest、输入哈希、前后HEAD/工作树/环境、真实进程命令与退出码、完整日志及Surefire、DDL/权限、原始SQL及CLI请求响应、原始JDBC/ORM/业务事件、连接和事务顺序、归档原始哈希均留存。失败不覆盖归档，保留本次资源并记录所有权；成功只清理本次资源，恢复Global并检查容器/卷/网络，独立cleanup JSON随用户证据提供。清理失败单独FAIL，不允许正式验收。历史输入哈希与实际被测提交绑定。

四维分别输出coverage/correctness/consistency/evidenceValid；未执行或证据缺失不得标PASS；语义变异重新计算副本哈希，HASH故障不重算；原档不改。verify从原始数据重建，不信任summary，不运行Java/DB、不写原档；使用原被测HEAD及固定输入。机器PASS不等于研究验收，AI复核原始归档、独立预期、失败原因及清理后才能写RPT-10。运行次数、独立用例、快照、读次数分开统计。

## 8. 验收标准

| ID | 必须满足 |
|---|---|
| AC-EXP10-01 | 固定技术基线、实际依赖、镜像、15环境及45契约、真实C/S检查；应用不修改Global |
| AC-EXP10-02 | 来源清单、原领域规则与单次Clock读取、旧工程未改 |
| AC-EXP10-03 | B32全部创建快照、独立读及更新后createdAt不变 |
| AC-EXP10-04 | B33合法支付、原事件时间、重复/非法拒绝及无DML/无行变化 |
| AC-EXP10-05 | B34固定1800秒、重载截止前/等于/之后及已支付判断 |
| AC-EXP10-06 | B35未支付NULL、支付所属日期、跨午夜/年及错误种子检测 |
| AC-EXP10-07 | 三存储契约DDL、实际SQL参数绑定、微秒及NULL语义 |
| AC-EXP10-08 | G06严格纳秒拒绝及量化对照、纽约gap/fold业务区专项 |
| AC-EXP10-09 | CLI种子、双CLI及独立JDBC/应用读取、真实连接及事务证据 |
| AC-EXP10-10 | G09反例均命中预定业务错误；正确拒绝与故障不能混淆 |
| AC-EXP10-11 | 预定键覆盖、结果正确与45组合规范值一致，四维独立 |
| AC-EXP10-12 | 工具自测、归档故障注入及同源离线重放，证据哈希、原始数据、清理全部合格 |
| AC-EXP10-13 | 不修改历史实验、不提前验收B36～49或制定最终规范 |

全部满足才正式验收B32～35。用户已确认方案，候选实现已完成；首次实测前的固定清单及静态覆盖审查见 [coverage-review](../../tools/order-timezone-matrix/coverage-review.md)。
