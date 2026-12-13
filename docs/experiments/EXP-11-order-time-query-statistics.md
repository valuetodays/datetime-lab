# EXP-11：数据库时间查询与业务统计实验

状态：2026-12-14 正式验收通过（B36～B38、16/16 AC），详见 [RPT-11](../reports/RPT-11-order-time-query-statistics.md)。设计基于 main `f92ebf0e6b543297369b1e49faa834b1cd570c71`，EXP-10 正式被测 `796685184ac8948442d35ee8d01b3b57d6ef1e22`。配套[独立预期](EXP-11-order-time-query-statistics-expectations.md)。原计划及预期正文保留。

## 1. 目标与前置成果

依据 [OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md) §9.5、§10、§11、AC-B11，以及 [OBJ-01-A](../objectives/OBJ-01-A-java-application.md) A13/A14/A23～A29。A01～34、B01～35 已验收；本实验只验收 B36～38。RPT-05～10 为前置证据，尤其 [RPT-10](../reports/RPT-10-order-time-persistence.md) 的三种时间存储、固定业务模型、严格微秒、K3、独立取证。既有 BusinessCalendar.day/month/year 和 TimeRange 的左闭右开语义原样复用；按ID读取不算范围查询。

| 目标 | 正式名称 | 研究证据 |
|---|---|---|
| B36 | 数据库时间范围查询 | 三事件列、精度、边界、NULL、真实查询集合 |
| B37 | 日报统计查询 | 事件时间及业务日期日报、DST、混合时区 |
| B38 | 月报及年报统计查询 | 总数、完整日/月桶、日历边界、统计集合关系 |

不验收 B39～49 或整个 OBJ-01-B；不引入 HTTP、跨环境应用交叉写读、多应用隔离、最终综合验收、金额/币种/退款、历史状态/实际过期报表、小时报表、性能基准、最终工程规范。既有实验不重做、不降低标准。

## 2. 已确认决策

- D01：C01 Event Time Report 与 C02 Business Date Report 两个独立统计契约。
- D02：created_at、paid_at、expired_at 均支持真实时间范围查询；expired_at 表示计划截止，不表示实际过期。统计指标为创建数、支付数、结算数。
- D03：左闭右开；相等为空区间，反向拒绝。日报总数；月报总数及按自然日分桶；年报总数及按自然月分桶。所有桶按日历顺序，空桶补零。
- D04：正式边界严格微秒，不可表示参数在SQL前拒绝；截断/舍入反例与纳秒边界向上对齐为独立补充研究，不能改变正式契约。
- D05：5 JVM × 3 Global × 3存储 × 5业务时区=225业务时区覆盖组合。每固定业务场景比较45环境/存储组合；不要求不同业务时区结果相等。关键纽约、伦敦DST分别按自身规则在全部45组验证，不机械扩张地区专属样本。
- D06：方案 A（应用计算真实区间，数据库比较、COUNT）为正式主路径；方案 B（MySQL计算事件当地日期并GROUP BY）为独立比较路径。C02直接DATE筛选/分组，不做二次时区转换。保留原始稀疏结果及应用补零后的完整结果。
- D07：同一 order-lab 工程增量增加独立入口、Mapper、DDL、测试与工具，原EXP-10文件及行为保留。
- D08：确定性独立SQL种子为主，应用写入样本补充；逐行物理存储、完整成员集合、聚合值三层独立验收；原生CLI、裸JDBC、应用Mapper分别对冻结预期。
- D09：同错一致真实错误路径及归档故障注入均必做，COUNT相等但成员错误必须识别；机器候选通过不等于正式验收。

上述为已讨论并确认的研究决策；本文具体用例规则、覆盖与错误码为待审阅设计，任何实质改动应在执行前共同确认。

## 3. 固定条件及比较边界

继承RPT-10实际 VMware Ubuntu24.04.4 x86_64、Temurin25.0.2+10-LTS/release21/tzdb2025b、Maven3.9.11、Python3.12.3、Docker29.5.2、Compose v5.1.4、MySQL8.4.11 server/CLI（原固定linux/amd64镜像digest）、Boot3.5.16、MP3.5.19、MyBatis3.5.19、MyBatis-Spring3.0.6、HikariCP6.3.3、Connector/J26.10.0、protobuf4.36.1；实际依赖、JAR及镜像哈希须匹配原基线。MySQL System UTC，Global +00/+08/-05；JVM与业务ZoneId各取 UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata。每个J/G为独立JVM进程；关闭旧池后才切换Global。业务Zone是固定输入而非默认时区。

K3 connectionTimeZone=UTC, forceConnectionTimeZoneToSession=true, preserveInstants=true；客户端PreparedStatement、sendFractionalSeconds=true、原严格SQL Mode。借出连接后、查询前真实检查驱动转换区C、Session S、Global、连接ID、账号、实际协议及SQL Mode；正常C/S均UTC或等价零偏移。普通应用账号不得修改Global；管理员仅负责实验编排、资源及DDL。查询保护必须在错配时拒绝，隔离NEG才可绕过；不得靠SET SESSION掩盖驱动缓存错配。原生CLI使用明确UTC及+08两会话物理读；TS查询参数按各会话显示转换，DT始终UTC字段，US整数。裸JDBC Reader使用独立K3连接、手工绑定而非应用Handler。证明种子COMMIT后读、真实物理身份及实际SQL；关闭缓存或STATEMENT级，不允许用缓存或预期代替数据库返回。

方案B额外检查MySQL地区时区表可用性、实际冬夏/DST规则与固定预期，记录来源/版本或哈希及查询证据；Python zoneinfo来源/版本或实际TZif哈希亦记录，关键边界另冻结字面量。优先沿用既有m01时区数据与基线；若缺失或不匹配，保留实际证据，停止方案B正式比较并共同确认独立初始化方案，不静默修改主矩阵。方案A不依赖MySQL地区时区表；方案B不支持的路径需有预定义判定及实际证据，不能把缺失执行或未解释错误当作通过。

## 4. 正式业务契约

订单规则不变：createdAt为真实事件，expiredAt=createdAt+1800s；paidAt可NULL，合法支付[created,expired)；settlementDate为paidAt在订单自身businessTimeZone下的日期，未付NULL。事件列微秒，DATE独立语义。禁止用创建日期代替支付结算日期。

C01：给定报表ZoneId及LocalDate/YearMonth/Year，由BusinessCalendar生成[当地周期首日开始,下一周期首日开始)两个Instant；筛选所有属于当前实验数据集的订单，不隐式按订单自身zone过滤；created/paid分别统计，未支付不进入paid统计。若显式按订单zone筛选，作为单独的查询输入/场景。B36另直接接受两个Instant，不要求业务Zone。查询边界、真实时长及offset单独取证；不得固定24h/30d/365d。

C02：给定LocalDate/YearMonth/Year，以 DATE [startDate,endDate) 查询 settlement_date；无需报表ZoneId。默认按所有订单自身结算日期统计，可显式限制订单zone。只在相同订单集合且每行订单zone与C01报表zone相同、数据满足结算契约时要求C01 paid与C02成员相同；混合时区则分别按独立预期，不强求相等。C02不因改变外部时区或C01报表Zone而改变。三种存储的DATE语义相同。

主路径事件SQL采用 column >= ? AND column < ?；使用固定Mapper方法/列白名单，不拼接用户输入；每列、每存储显式参数javaType/jdbcType/Handler。TS6: TimestampInstant/setTimestamp；UTC DT6: UtcDatetime/setObject(LocalDateTime UTC)；BIGINT: EpochMicros/setLong。DATE使用LocalDateTypeHandler。主路径不在事件列上做DATE/CONVERT_TZ等转换。每个范围同时真实SELECT完整成员和独立数据库COUNT，不以应用List.size冒充COUNT。结果ID按确定规则排序并保留重复项，不能用set去重掩盖重复返回；同一时间点不同ID均保留。COUNT用long；空查询为0，不将无行/NULL/0混淆。

方案A月/年桶由独立业务日历边界生成，数据库按各桶真实执行COUNT和成员查询（可批量但必须可核查各桶真实SQL语义）；周期总查询独立执行，不以桶求和冒充总数。方案B在K3真实Session UTC下对TS显示字段、UTC DT字段或BIGINT精确转换出的UTC DATETIME(6)使用CONVERT_TZ(...,'+00:00',业务地区)，按当地日期/月分组。BIGINT转换必须整数秒/微秒分解或等价精确路径，禁止浮点；先以固定样本确认无精度/范围损失。用当地日历标签筛选目标周期，不借用被测方案A计算的错误边界作为唯一前置过滤；取原始分组COUNT及各桶真实成员（ID和数据库实际桶标签），核验NULL转换不得被悄悄过滤。C02直接按DATE字段范围和日期/月分组。保留稀疏数据库结果与完整补零结果；补零不能填补非空桶遗漏。所有周期完整性、总数、成员及桶交并关系均有独立预期。

## 5. 实验分组

| 组 | 覆盖 |
|---|---|
| G01 | 实际环境、权限、连接契约、污染拒绝；方案B时区规则预检 |
| G02 | 独立固定SQL种子、双CLI全行及epoch、独立JDBC/Mapper读、补充应用写入 |
| G03 | B36 三事件列范围查询，重复时间、NULL、空匹配 |
| G04 | 边界±1us、空/反向/NULL边界、纳秒拒绝、ceil补充与量化反例 |
| G05 | C01/C02日报、跨午夜/跨年、混合zone及显式同zone筛选 |
| G06 | 五业务区，纽约/伦敦各自gap/fold、非整小时偏移、DST月 |
| G07 | 月报/年报、28/29/30/31日、365/366日、跨月/年 |
| G08 | 完整桶、空周期、总数与各桶集合关系、方案A/B与DATE对照 |
| G09 | 15环境×3存储、5业务时区正式覆盖与等价组比较；共享G02～08执行不重复计数 |
| G10 | 实际错误查询、同数错成员、45组同错一致、错配保护 |
| G11 | 独立模型自测、冻结清单、离线原始证据复验、归档故障注入及清理 |

主路径所有固定场景（含各地区专属DST、月年边界、混合zone）进入45组；每组五业务区基本日/月/年齐备。C02不按无意义报表zone重复计算，B36纯Instant也不人为扩张为五份；明确区分225业务区覆盖组合与实际查询/桶/成员/SQL/测试数量。方案B在相同45组及五业务区适用场景比较；不得只以少量代表组冒充全覆盖。精度/错误专项按独立预期的明确范围执行。

## 6. 工程与证据

新增 order-lab 独立查询入口、OrderQueryMapper及XML、查询DDL（三表exp11_order_ts/dt/us、原订单列定义）、测试；tools/order-query-timezone-matrix 独立 model/engine/run/manifest/tests。新增Mapper/测试隔离发现和入口；旧EXP-10代码、DDL、工具、manifest和来源记录不改，历史归档在原被测HEAD复验。若共享组件需扩展，优先新增适配类；若必须改变原受控文件先审查兼容性并共同确认。不改原业务类及Handlers。具体路径、测试数量在实施静态审查中固定。

独立种子按[独立预期](EXP-11-order-time-query-statistics-expectations.md)生成，不依赖应用算法或实际返回。每组相同逻辑种子、物理ID带run/J/G/S；隔离其他组和NEG。检查全部实际行、重复/额外/缺失、提交顺序及前后无变更；补充应用写入另命名空间独立校验，不用其替代种子。查询只读，实际返回完整行或ID、bucket、COUNT；记录MappedStatement/BoundSql、真实参数类型/值、JDBC调用、结果读取、异常及连接角色。取证不能从预期直接打印实际值。

实施前生成不可变种子与期望清单：每个J/G/S、业务区/契约、场景、列、reader/方案、周期/桶、原始/补零阶段、拒绝与NEG、连接与SQL步骤唯一键；成员保留重复证据，期望全集独立核验。核对固定数量及完整等价组、SHA-256；用户审阅文档与清单、静态覆盖审查后才允许真实运行。原始证据存local-reports/EXP-11，不上传环境日志；前后HEAD/工作树/输入哈希、环境版本、时区规则、DDL/权限、命令/退出码、原始SQL和响应、Java/Surefire、manifest、哈希、cleanup JSON。失败保留原档和所有权，成功只清理本次资源并确认容器/卷/网络不存在；离线复验仅从原始证据重建，不运行数据库/Java、不修改原档。用户提供终端、ZIP、独立cleanup JSON；AI独立重算并复核，不能仅信validation.json。机器formalAcceptance=false。

四维：Evidence Valid验证来源/哈希；Coverage验证预定键与实际执行、环境/角色；Correctness验证独立期望（含成员、参数、桶）；Consistency比较同业务语义的规范化实际值，不用预期代替实际。语义错可仍一致；缺失或证据坏的维度标未判定而非PASS。真实归档副本故障注入按独立预期冻结具体目标及维度；语义变异重封哈希，HASH不重封，原档不变。

## 7. 验收标准

| 编号 | 必须满足 |
|---|---|
| AC-EXP11-01 | 固定版本、15实际环境、45契约及225业务区覆盖；真实C/S、应用不改Global |
| AC-EXP11-02 | 原领域规则、三存储及历史行为保留；独立工程扩展与来源审查 |
| AC-EXP11-03 | 独立种子及补充应用写入完整、真实提交、物理行及规范语义正确 |
| AC-EXP11-04 | B36三个事件列实际范围查询、完整成员及COUNT正确 |
| AC-EXP11-05 | 左闭右开、微秒、NULL、相同时间不同ID、无匹配 |
| AC-EXP11-06 | 空/反向/NULL/精度非法参数；SQL前拒绝；ceil数学与真实查询专项 |
| AC-EXP11-07 | C01/C02日报、指定zone与混合zone语义分别正确 |
| AC-EXP11-08 | 纽约与伦敦DST各自边界、23/25h、重复及缺失当地时间、非整小时偏移 |
| AC-EXP11-09 | 日历月年边界、闰年、28/29/30/31日及365/366日 |
| AC-EXP11-10 | 完整排序桶、空桶补零、总数/成员并集相等、相邻桶互斥；实际数据库聚合 |
| AC-EXP11-11 | CLI、裸JDBC、应用Mapper分别符合独立预期；方案B时区规则及比较结果独立记录、无未解释缺项 |
| AC-EXP11-12 | 实际SQL、参数、Handler、连接、读事务与无意外写入证据 |
| AC-EXP11-13 | 每个固定业务语义在45组正确且一致；不同业务zone合理差异单列 |
| AC-EXP11-14 | 所有冻结NEG命中指定错误，真实同错一致与同数错成员均检测 |
| AC-EXP11-15 | 自测、冻结清单、原始归档、四维、故障注入、离线重放、清理全部合格 |
| AC-EXP11-16 | AI独立原始证据复核、明确局限、仅验收B36～38，不制定最终规范 |

全部标准经完整候选及独立收尾证据满足，正式签发 [RPT-11](../reports/RPT-11-order-time-query-statistics.md)，更新至38/49。历史设计及冻结预期不因实际结果而变更；复验使用各原被测HEAD。
