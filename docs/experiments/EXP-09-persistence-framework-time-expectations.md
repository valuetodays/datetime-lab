# EXP-09 独立预期与实验样本

状态：设计级独立预期，用户已确认；候选版机器清单由固定提交展开，完整正式机器清单仍需补齐；不含实测结果。依据 [主方案](EXP-09-persistence-framework-time.md)、[EXP-08 独立预期](EXP-08-jdbc-native-time-expectations.md)、固定源码及 MySQL 手册。实现前必须展开每个正式键的数值/规则、观察键和证据约束，冻结 manifest；本稿不是已经生成的全量机器清单。未确定的诊断细节可先列 OBSERVE，正式语义不可在运行后按输出学习。

## 1. 固定值与模型

| 样本 | UTC | epoch 秒 |
|---|---|---:|
| T1 | 2026-12-31 17:30:00 | 1798738200 |
| T2 | 2026-07-01 17:30:00 | 1782927000 |
| U1 | 2026-12-31 17:31:00 | 1798738260 |
| T3 | 2024-02-29 17:30:00 | 1709227800 |
| T4 | 2026-12-31 17:30:00.123456 | 1798738200.123456 |

T1/T2 毫秒 1798738200000/1782927000000；T4 微秒1798738200123456，毫秒1798738200123。Shanghai T1/T2当地字段 2027-01-01 01:30:00 / 2026-07-02 01:30:00；日期分别取前10字符、时刻01:30:00。纽约冬/夏偏移 -18000/-14400；伦敦0/3600；Kolkata19800；Shanghai28800；UTC0。T1/T2 在普通区域无歧义。使用 Python 独立整数日历/zoneinfo（实际规则版本记录；关键固定值人工交叉核对），严禁浮点 epoch。对 DST 明确 fold/gap，不将普通公式外推。

E=真实时间点，L(E,z)=当地字段，I(v,z)=按 z 解释为 instant，J=JVM，C=驱动缓存转换区，S=真实Session，B=Shanghai。普通 setTimestamp 无 Calendar：W=preserve?C:J；TS 存 I(L(E,W),S)，DT 存 L(E,W)。普通 getTimestamp 解 I(L(stored,S),W)（DT直接 I(字段,W)）；Calendar 显式替代 W，不改变 S。固定偏移 TS 存 E+offset(W)-offset(S)。LocalDateTime 写 DT 保持字段，写 TS 按 S 解释。TIMESTAMP 的 UTC CLI epoch 及两个 Reader 显示按其真实 S 计算；DT 仅为字段，另按指定契约解码；DATE/TIME/整数分别规范化。精度按 EXP-08 已验证整数模型，Date 毫秒丢失独立计算；负数 epoch millis/micros 按 floor（例如 -1ns→-1ms/-1us），超 long 拒绝而非回绕。对于 EXP-08 仍为探索的双重量化、DST 或非典型类型，不凭推断升级为正式值。

## 2. G01/G02 MyBatis

| Java | 默认 Handler | 非NULL写 | 读及转换 | 核心列 |
|---|---|---|---|---|
| Instant | InstantTypeHandler | setTimestamp(Timestamp.from) | getTimestamp→toInstant | TS6 |
| Timestamp | SqlTimestampTypeHandler | setTimestamp | getTimestamp | TS6 |
| util.Date | DateTypeHandler | setTimestamp(new Timestamp(ms)) | getTimestamp→Date(ms) | TS6 |
| OffsetDateTime | OffsetDateTimeTypeHandler | setObject | typed getObject | TS6 |
| ZonedDateTime | ZonedDateTimeTypeHandler | setObject | typed getObject | TS6 |
| LocalDateTime | LocalDateTimeTypeHandler | setObject | typed getObject | DT6 |
| LocalDate | LocalDateTypeHandler | setObject | typed getObject | DATE |
| LocalTime | LocalTimeTypeHandler | setObject | typed getObject | TIME6 |
| Long | LongTypeHandler | setLong | getLong + wasNull | BIGINT |

表为固定版本源码预期，实际类型、方法与结果分别断言。ODT/ZDT 输入取 E 在 B 的表示，读保留 Reader 产生的 offset/zone，独立检查 instant，不要求原始 zone 身份。G02 UTC/UTC K3 的9×5写与独立读全部尝试。每行核心列为正式 R，其他格暂列 O；Instant/DT6 另为正式 R（UTC 约定下 Timestamp 路径与 DT 文本/解码），Date/DT6、Timestamp/DT6 同规则且各自精度；不把 O 格成功视为可移植支持。读种子 TS6=T1，DT6=2027-01-01 01:30:00（Instant/Date/Timestamp 读取独立按 UTC 解释为 1798767000，不能误认 T1），DATE=2027-01-01，TIME6=01:30:00，BIGINT=1798738200000。等价 JDBC 路径按实际预定 Handler 方法构造输入、对独立种子读取，另保留 raw getObject(Instant.class) 5格拒绝对照（RPT-08）；MyBatis Instant 不走该 API。每格记录成败，非核心未知诊断 O；不能把整组错误归为观察。边界核心包括 NULL（9核心写/读）、TS 上下界和拒绝、TIME负数/24h→LocalTime拒绝、T4、fsp0/3/6、ROUND/TRUNCATE、客户端/服务端 PreparedStatement；按 EXP-08 正式可判定路径生成值，双候选等未知列 O。三代表环境普通 TS/DT 差异按公式，重点 Instant vs setObject、Date DATE/TIME。

G01 注册/选择键：
| ID | 配置/操作 | 预期 |
|---|---|---|
| R01 | 九类默认注册 | 上表类 |
| R02 | util.Date + DATE/TIME | DateOnlyTypeHandler/TimeOnlyTypeHandler，真实 setDate/setTime，读对应 getter；仅保留相应当地字段，实际 legacy epoch 另观察 |
| R03 | Instant + DATE 显式 JdbcType | 默认 InstantHandler 回退，非NULL仍 setTimestamp |
| R04 | 注册 Instant+TIMESTAMP 特殊 Handler | 精确组合命中，其他类型回退 |
| R05 | Instant null-key 全局覆盖 | null-key 查找命中，新工厂生效，旧已构建 mapping 不假定变化 |
| R06 | 多 Handler 注册及相同键再次注册 | 同键后注册覆盖；不同键保留；唯一类回退/多类无回退在独立自定义类型上测试 |
| R07 | 显式 XML Handler | 参数/结果显式指定优先 |
| R08 | resultType 自动映射 vs 显式 ResultMap | 前者属性+元数据，后者持有配置 Handler；Date/DATE 制造可辨识差异 |
| R09 | Map/Object 运行时参数 | 记录 UnknownTypeHandler→真实委托，非NULL按真实类型；未知元数据具体 fallback O |
| R10 | NULL & jdbcTypeForNull | setNull 使用显式 JDBC type 或配置默认；Long NULL 与0分离，primitive NULL 不能当 boxed NULL；错误/不支持记录具体阶段 |

R04～07 采用可辨识转换（例如 BIGINT epoch Handler）或 sentinel 调用记录；禁止用仅类名不同但同输出的假对照。MappedTypes/MappedJdbcTypes/includeNullJdbcType 的每种注册组合及注册顺序单独键；配置构建前注册，已构建 mapping 与新 mapping 对照。若源码审查揭示版本差异，运行前修订。

## 3. G03 MyBatis-Plus

固定实体 id、payload、Instant v，普通 TS6 与特殊 BIGINT（epoch 毫秒 Handler）两套；特殊列明确声明 jdbcType=BIGINT、handler，autoResultMap true/false 对照，另全局注册在独立工厂。T1 insert、U1 update，CLI 种子/独立读。BaseMapper 和 XML 的正常字段及特殊字段各自按契约判定。

| ID | 操作 | 独立预期 |
|---|---|---|
| MP01 | insert | SQL 含值列，默认/显式 Handler 按配置，CLI 值正确 |
| MP02 | selectById | 默认与 autoResultMap=true 显式读正确；false 不可假定特殊 Handler 被继承，实际 mapping/API 必须记录；缺省错误路径按冻结的源码规则做 CONTROL |
| MP03 | updateById | 值变为 U1；CLI 旧值不再存在 |
| MP04 | update(entity,wrapper) | 实体映射及实际 set/where 列分别核对 |
| MP05 | update(wrapper) | 无实体，Wrapper set/where 路径独立 |
| MP06 | eq | 正常列匹配独立种子1行，显式特殊 Handler 未传播的对照需识别绑定及匹配/拒绝 |
| MP07 | set | 默认和特殊显式 Handler 更新，CLI 核对 |
| MP08 | Wrapper 显式 mapping（适用 API） | 指定 Handler/JavaType/JdbcType 后实际调用及目标值正确 |
| MP09 | 自定义 XML INSERT/UPDATE | 按 XML mapping，不假定继承实体注解 |
| MP10 | 自定义 XML SELECT | 显式 ResultMap 正确；自动读路径独立验证 |

特殊 Handler 缺省错路径的具体 SQLState/行为在实施前依据源码审查及 EXP-08 原生路径确定，无法确定则该具体诊断为 O，仍须有正式的映射差异和正确路径。不得把未执行 SQL 当 0 行。显式 Wrapper 使用官方支持的 mapping 参数（如 apply/set），不要编造 eq 重载。仅等值单行查询，不研究时间范围。

## 4. G04 显式契约

| ID | Handler | 写/读 | 独立预期 |
|---|---|---|---|
| H01 | InstantTimestampHandler | Timestamp.from / getTimestamp.toInstant | TS epoch E，前提 C/S 契合 |
| H02 | InstantCalendarTimestampHandler | UTC Calendar set/getTimestamp | TS epoch E，前提 S=UTC；S=-05 则偏+5h |
| H03 | InstantUtcDatetimeHandler | L(E,UTC) setObject / typed LocalDateTime→I(UTC) | DT 固定 UTC 字段，解码 E |
| H04 | InstantEpochMillisHandler | setLong / getLong+wasNull | floor(E×1000)，读取精度内 E |
| H05 | InstantEpochMicrosHandler | setLong / getLong+wasNull | floor(E×1000000)，读取精度内 E |
| H06 | BusinessLocalDateTimeHandler | setObject / typed LocalDateTime | DT L(E,B)，不自动赋予 instant |

K3 下15环境、6×2路径每组共180写及900同 Global 五 JVM 读（G04独立于G09）。每写双 CLI；MP 的 H03/H04 在代表环境补充 autoResultMap true/false、显式和全局覆盖。边界：T4、T3、-1ns、-1.123456789s、0、NULL、Long.MIN/MAX（按各单位解码再编码；检查溢出，不能因中间乘法错误拒绝合法值）、超出 long 的 instant、DT 年界和 TS epoch1/2038边界、fsp0/3/6。负 epoch millis/micros 使用整数 floor（-1.123456789s→-1124ms/-1123457us），读取只能保留约定精度；不支持字段/范围须按 SQL 或显式 Handler 拒绝。微秒计算使用 checked 或大整数保证最终 long 可表示的边界值不被中间值溢出误拒。DST fold 两个 UTC instant（EXP-08 样本）应在 H01/H02(UTC)/H03/H04/H05 可区分；H06 业务当地字段不保证保留 fold 身份（另用纽约地区专项）。故意错误 H03 用 J 或重复+8h；H04 单位错；H02 S错；均独立 CLI 识别。自定义 Handler 并非自动消除 Session 错配。

## 5. G05 应用时间与填充

固定 Clock(T1,zone)，更新 Clock(U1,zone)，J五区×G三区。Instant.now(clock)=T1/U1；LocalDateTime.now(clock) 为 L(E,clock.zone)，显式B得到固定当地字段；以J为 zone 产生 L(E,J)，错误按 B/UTC 解释按公式算偏差。真实 now 使用动态区间：独立参考时钟前后采样并在预检/后检测 DB/JVM 偏差，固定容忍上界（建议先冻结1000ms最大偏差、100ms额外采样容忍，实际偏差不合格即停止）；区间含量化上/下界，不允许任意扩大。真实时间不与其他执行时刻比较相等；LocalDateTime 必须记录来源 zone，并以无歧义 instant 或当地字段区间判断。

| 场景 | T1 insert / U1 update 预期 |
|---|---|
| 新实体 strictInsertFill | created=updated=T1 |
| 新更新实体 updated=null | strictUpdateFill→U1；created仍T1（SQL不改列） |
| 已载入实体 updated=T1 | strictUpdateFill 不覆盖，仍T1，作为业务反例 |
| 强制覆盖式 updateFill | updated=U1 |
| 用户显式非NULL insert | strictFill 保留指定值 |
| 字段类型不匹配 | strictFill不填充；SQL是否含NULL由映射证据判定 |
| 无 fill 注解/禁用 fill | 不自动填充 |
| update(wrapper) 无实体 | 不执行实体填充；SQL 显式值独立验证 |
| 自定义 XML 带实体 | 实体识别、注解、SQL 列实际绑定分别检查 |
| 自定义 XML 无实体 | 不假定填充；实际调用及列核对 |

固定三策略：Instant UTC/TS；LocalDateTime B/DT；J 生成后错误按固定UTC解释（CONTROL）。前两类在15组通过；动态 now 与实际 DB 生成各取区间，不能只比较 Java 当前时间。填充前/后、BoundSql 及真实库值必须齐全。

## 6. G06 数据库时间

固定 Session S 下，NOW(6)=CURRENT_TIMESTAMP(6)=L(E,S)，UTC_TIMESTAMP(6)=L(E,UTC)。写 DT 保留字段；写 TS=I(表达式,S)。T1 S+08：NOW→DT 2027-01-01 01:30，TS UTC 2026-12-31 17:30；UTC_TIMESTAMP→DT 2026-12-31 17:30，TS UTC 09:30（1798709400）。S-05：NOW→DT 12:30，TS UTC17:30；UTC_TIMESTAMP→DT17:30，TS UTC22:30（1798756200）。S UTC 均同字段。G06 K3 15组执行固定及动态；S+08/-05 代表环境做六组合。固定 SET TIMESTAMP=T1/U1 秒，读前确认同 ID；真实模式不允许固定 timestamp 泄漏。动态区间参照 G05、独立 DB UTC 时间及 epoch；日期转换使用实际样本偏移。

表 DT6/TS6 均明确 DEFAULT CURRENT_TIMESTAMP(6)，updated 同时 ON UPDATE CURRENT_TIMESTAMP(6)，nullable/non-nullable 两套，explicit_defaults_for_timestamp=ON、STRICT。每场景独立行：
| 场景 | 预期 |
|---|---|
| INSERT省略两列 | 两列=T1（DT按S字段，TS按epoch） |
| 显式时间值 | 保留提供值，按字段语义 |
| 显式NULL nullable | NULL，不触发 DEFAULT |
| 显式NULL NOT NULL 单行 INSERT | 拒绝（预期NOT NULL约束，具体诊断运行前核对） |
| UPDATE payload真实改变 | created=T1，updated=U1 |
| UPDATE payload原值 | created=updated=T1 |
| UPDATE显式updated=T1并改变payload | updated保持T1 |
| UPDATE显式CURRENT_TIMESTAMP | updated=U1，即使其他列不变 |
| MP省略 vs 自动填充 vs 显式NULL | 实际SQL列决定DB默认是否触发；按以上规则独立核对 |

每步读取实体与独立CLI，区分内存对象与数据库自动生成值；不假定 ORM 自动刷新实体。默认值与自动更新的实际 SQL 触发、时间点、字段、NULL 均独立验收。

## 7. G07/G08 连接池

P01～08 的 C/S 预期：P01 J/G；P02 UTC/UTC；P03 UTC/UTC；P04 UTC/G；P05 G/G；P06 J/J；P07 UTC/-05；P08 初始G/UTC（若驱动缓存变化，须以源码先定义正式预期；RPT-08 已观察 SET SESSION 不刷新缓存）；P02 preserve=false 编码 W=J。A/B/C 三环境的 T1/T2 使用公式，非零偏移 CONTROL；P03 证明 init SQL 后契约匹配而非仅查询 S。记录 marker 初次存在，归还再借同 ID 时不得重新初始化（可主动改 marker 与 S，再验证其保持）。业务借出检查在任何写入前记录 C/S；裸 SQL 与 MyBatis TS 写均用同一契约做可独立核验对照。

LC01 新 ID、init marker初值、C/S符合配置。LC02 单池size1、归还后同ID，修改 S=-05/marker=changed，下一借出不重新 init，S保持、marker保持；C UTC 时写T1 CLI=1798756200、同连接读回1798738200；独立UTC Reader 必须读到1798756200。未复用同 ID 则实验不完整，不能把新连接干净视为无污染。
LC03 管理员改变 Global（至少一次 +08→-05），旧连接 ID/S/C 不变；LC04 持有旧连接再借新 ID，P05按新 G（-05），P02/03仍UTC；P01默认旧/新继承各自 G。两个物理连接同时存在，旧/新分别写读并 CLI 检查。LC05 softEvict 后旧ID退出，新ID init 与契约恢复；LC06 KILL 后记录故障、旧连接消失及新ID，P02/03按UTC、P05按新G。LC07/08 O：仅实际发生的退役记录，未触发则明确；LC09 非法 init zone/SQL，不能提供可用连接，保存 init 失败的明确异常原因（不能仅用超时证明）；LC10 双池同时持有连接，UTC与-05分别配置正确 C/S，改变A的S不改变B，两个连接均独立 CLI 检验，池隔离不等于业务B42验收。
G08 修复策略：check-only 必须发现非预期 S 且阻止正常写；evict+新建断言新ID及恢复；显式SET回UTC 仅适用已确认 C=UTC 的旧连接，原ID保留且真实epoch恢复；SERVER缓存不匹配时仅设 S=UTC 不保证正确，按公式反例。Global 变化不影响已建立 Session，不能用当前 Global 推断连接缓存。连接身份由 server_uuid+CONNECTION_ID、创建/借还事件与管理员查询共同证明。

## 8. G09 核心与补充

九路径见 G02 核心列，T1/T2，K3，15环境、原生 MyBatis 与 MP 两框架。540写、2700同框架同Global五JVM读、1080 CLI写观察；核心 W01～05 epoch E（Date精度ms），W06 DT业务当地字段、W07业务日期、W08业务时刻、W09 epoch毫秒。独立读种子由G02等组覆盖；主矩阵每条真实行必须可定位、提交后读。补充：代表 A/B/C 各 K1/K2×两框架×9×2=216写，每写由同Global至少另一个 JVM Reader（指定循环顺序下一J）读取=216读、432 CLI；K3 选 B 的 T1 两框架九行，分别用另一框架 UTC JVM 同Global读=18读；K1/K2↔K3 跨契约补充，B/Shanghai K1、K2 与同Global UTC K3 对照，两框架各9路径 T1，双向=72读（为反方向准备独立 UTC K3 主矩阵行）。K2地区名需有命名区表并检查样本实际偏移；ODT/ZDT 仅要求 instant+Reader对应区语义，不要求Writer zone。补充 G09 共756写、3006读、1512 CLI写观察（不含 G04 及其他组）。以上为可枚举核心设计数量；任何新增边界、种子、连接事件键实施前另列，不挪用计数。

## 9. NEG 与归档故障注入

| NEG | 固定错误/对照 | 预期可检测差异 |
|---|---|---|
| 01 | 默认 J=Shanghai、G=-05，Instant TS | +13h，1798785000 |
| 02 | 同错读写 | 读回 E，CLI epoch 错 |
| 03 | Handler 加8h写、减8h读 | CLI +8h，读回 E |
| 04 | L(E,Shanghai) 当 UTC | +8h |
| 05 | UTC DT 当上海 | -8h |
| 06 | 秒当毫秒/微秒 | 整数单位及解码不符 |
| 07 | Clock zone=J，按固定UTC解码 | 上海+8h、纽约冬-5h、Kolkata+5.5h |
| 08 | strictUpdateFill 非NULL | U1 期望更新而实际 T1 |
| 09 | UTC_TIMESTAMP→TS S+08 | -8h |
| 10 | 特殊字段Handler写、读缺省 | 映射/API差异，正确对照能读 |
| 11 | Wrapper缺省 vs 显式特殊Handler | 参数绑定不同，正确对照匹配种子 |
| 12 | 同物理Session污染 | S=-05，C UTC，+5h |
| 13 | P07 init错配 | +5h |
| 14 | 改Global旧/新 P01/P05 | 按LC03/04分别判断，不假定同S |
| 15 | 错误策略P04重建G=-05 | +5h，虽新ID仍错误 |
| 16 | NULL与0 | SQL NULL/boxed null 不等整数0 |
| 17 | Date T4精度 | 123ms vs123456us，差456us |

10/11 需冻结能辨识的实际配置、预期 Handler/API、异常或匹配规则；不强行要求任一框架存在缺陷。14 是生命周期对照，不把正确的旧 Session 保持定义为产品缺陷。业务 NEG 通过表示验证器发现独立业务契约偏差，CONTROL 本身符合预期。

归档副本沿用13种 MISSING/DUPLICATE/EXTRA/JVM/SESSION/PROTOCOL/CONNECTION/SINGLE_RESULT/ALL_RESULT/CONTROL/UNIT/MICRO/HASH。新增 HANDLER、JDBC_API、PHYSICAL_ID、POOL_ORDER、INIT_EVENT、FILL_EVENT、SQL_COLUMN。前7及生命周期身份、缺失事件等应使执行完整性 FAIL（无法判定的后续维度标 NOT_EVALUATED）；SINGLE_RESULT/UNIT 正确性及一致性 FAIL；ALL_RESULT/MICRO（等价组全改）正确性 FAIL、一致性 PASS；CONTROL 正确性 FAIL；HASH 证据完整性 FAIL；HANDLER/JDBC_API/SQL_COLUMN 若键完整而内容错误则正确性 FAIL，若必需调用证据缺失则执行完整性 FAIL，具体注入构造在 manifest 冻结。除 HASH 外以重新计算副本哈希证明不是仅因校验和失败；原档不改。每种断言精确维度，不接受任意 FAIL 当成功。

## 10. 冻结与审查门槛

实现前核对固定源码及实际 Maven 解析（非数据库实测），完整键、预期表达式/允许拒绝、分类、数据种子、协议与连接生命周期、动态时间界限、超时和证据路径固定并哈希。自测至少覆盖重复/缺失/额外键、NULL/0、精度/负epoch、溢出、C/S错配、同错一致、Handler选择、物理ID复用/重建、动态区间与事件排序。未确定非典型诊断标 OBSERVE，不能将必需正式核心转为 OBSERVE 以逃避验收。真实执行后发现方案错误，保留 FAIL、分析固定源码和独立规则，提交最小修订并重新执行，不拼接结果、不用首组实际输出补预期。正式报告才记录实际数量及结论。
