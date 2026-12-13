# EXP-08 独立预期与样本清单

状态：已冻结并用于正式验收的独立预期，非实测结果；实测见[RPT-08](../reports/RPT-08-jdbc-native-time.md)。依据固定版本源码、JDBC API、MySQL 手册、EXP-07 及独立日历计算。实现阶段将本文件机械展开为固定键清单并补齐专项细分键；任何未确定预期必须明确 OBSERVE，不得执行后按首组输出学习。见[实验方案](EXP-08-jdbc-native-time.md)。

## 1. 固定值及规范表示

| ID | UTC | epoch 秒 |
|---|---|---:|
| T1 | 2026-12-31 17:30:00 | 1798738200 |
| T2 | 2026-07-01 17:30:00 | 1782927000 |
| T3 | 2024-02-29 17:30:00 | 1709227800 |
| T4 | 2026-12-31 17:30:00.123456 | 1798738200.123456 |

| zone | T1 local | T2 local |
|---|---|---|
| UTC | 2026-12-31 17:30:00 | 2026-07-01 17:30:00 |
| Shanghai / +08:00 | 2027-01-01 01:30:00 | 2026-07-02 01:30:00 |
| New York | 2026-12-31 12:30:00 | 2026-07-01 13:30:00 |
| London | 2026-12-31 17:30:00 | 2026-07-01 18:30:00 |
| Kolkata / +05:30 | 2026-12-31 23:00:00 | 2026-07-01 23:00:00 |
| -05:00 fixed | 2026-12-31 12:30:00 | 2026-07-01 12:30:00 |

E 为 epoch（整数秒+nano；DB 用整数微秒），L(E,z) 为独立日历得到当地字段，I(text,z) 为当地字段按指定区解释为 instant。普通样本没有 DST 歧义；使用实际日期的偏移，而非运行日的偏移。固定区秒偏移 0/+28800/-18000/+19800；纽约冬-18000夏-14400，伦敦冬0夏3600。业务 B=Asia/Shanghai。T1/2 的业务日期分别 2027-01-01/2026-07-02，业务时刻均 01:30:00；毫秒 1798738200000/1782927000000。T4 微秒 1798738200123456；util.Date 只能保留毫秒 1798738200123，Timestamp 保留 nano 123456000。整数和十进制不使用浮点。

## 2. 配置与 Timestamp 普通路径的独立公式

C01 默认等价 C02（LOCAL,false,true）。LOCAL 选择 J，SERVER 识别初始真实 S（正常数字区等于 G），显式选择给定区。force=true 且非 SERVER 时 S=C（区域身份可用等价实际 SQL 文本或固定 offset，核对冬夏）；force=false 或 SERVER 时 S=G；不能更改其他已有连接/Global。非法显式 ZoneId 预期连接失败；命名时区表缺失时强制地区名预期失败、固定偏移可连接。具体诊断码在实现前审查或列 OBSERVE。SERVER force 无效。serverTimezone 单独指定与 connectionTimeZone 同值等价；两者冲突、连接后 SET SESSION 缓存刷新、SYSTEM 缩写解析具体结果 OBSERVE，不作为正式保证。SQL 改 Session 后实际 S 必须改变，其他连接不变；新连接正常继承 Global/配置。

针对普通 setTimestamp（TIMESTAMP 绑定），无 Calendar，编码区 W=preserve?C:J。发送字段 L(E,W)，DT6 保存该字段，TS6 保存 I(L(E,W),S)，独立 CLI 在 R 区显示 L(存储E,R)。读 CLI 种子 TS6（E）先由 S 表达 L(E,S)，getTimestamp 以 Rz=preserve?C:J 解释得到 I(L(E,S),Rz)；读 DT6（固定 UTC 字段 L(E,UTC)）结果 I(L(E,UTC),Rz)。有 Calendar 的 Timestamp 写与读用 Calendar 区替代 W/Rz，参见 G05；不改变 S。适用普通日期、无偏移编码、无 DST gap/overlap、无纳秒边界。C 与 S 不一致不是自动出错：若样本偏移相等可能巧合正确，需有冬夏样本及明确差异控制。

固定 E2（J Shanghai、G -05:00），T1 举例：
| C配置 | S | 写字段 | TS6实际 UTC | 独立 CLI epoch |
|---|---|---|---|---:|
| C01/02 LOCAL false true | -05:00 | 2027-01-01 01:30 | 2027-01-01 06:30 | 1798785000 |
| C04 SERVER false true | -05:00 | 2026-12-31 12:30 | 2026-12-31 17:30 | 1798738200 |
| C06 UTC false true | -05:00 | 2026-12-31 17:30 | 2026-12-31 22:30 | 1798756200 |
| C07 UTC true true | UTC | 2026-12-31 17:30 | 2026-12-31 17:30 | 1798738200 |
| C11 UTC true false | UTC | 2027-01-01 01:30 | 2027-01-01 01:30 | 1798767000 |

C01 同配置读回错误 TS6 得原 E，独立 CLI 不等 E；C07 读取 C01 写入则得错误实际 epoch（先固定其 Session UTC）。这不是 RESULT 正确，而是 CONTROL 检出。G01/02 共180写180独立读按公式预先枚举，每个差异为 CONTROL、正常语义为 RESULT；DT6 的正确性是字段值而非无条件的时间点。

## 3. 11×5能力普查（G03/G04）

固定 J=C=S=UTC、默认 preserve=true、客户端协议，SQL strict。列 DT6/TS6/DATE/TIME6/BIGINT。Java 输入如下；不得用 Timestamp.valueOf(local) 构造固定 instant；传统 sql.Date/Time 在本组以 valueOf 固定 UTC JVM 的当地字段构造。OffsetDateTime 使用 +08:00、ZonedDateTime 使用 Asia/Shanghai（同T1），不是把 UTC 时间直接附加偏移。

| ID | 类型 | G03输入 | 默认绑定（源码） |
|---|---|---|---|
| J01 | java.util.Date | T1 epoch ms | TIMESTAMP |
| J02 | java.sql.Date | 2027-01-01 | DATE |
| J03 | java.sql.Time | 09:30:00 | TIME |
| J04 | Timestamp | T1 | TIMESTAMP |
| J05 | Instant | T1 | TIMESTAMP |
| J06 | LocalDateTime | 2027-01-01 01:30:00 | DATETIME |
| J07 | OffsetDateTime | 2027-01-01T01:30+08:00 | TIMESTAMP |
| J08 | ZonedDateTime | 2027-01-01T01:30+08:00[Asia/Shanghai] | TIMESTAMP |
| J09 | LocalDate | 2027-01-01 | DATE |
| J10 | LocalTime | 09:30:00 | TIME |
| J11 | Long | 1798738200000 | BIGINT |

G04 使用 CLI 独立种子：DT6=2027-01-01 01:30:00.000000，TS6=T1（UTC），DATE=2027-01-01，TIME6=09:30:00.000000，BIGINT=1798738200000。每目标类型独立调用 typed getObject。R 表示正式预期、E 表示预期不支持（CONTROL）、O 表示探索性能力；以下每行五列固定顺序 DT/TS/DATE/TIME/BIGINT。所有 O 也必须执行。成功非典型转换不能标为规范支持。

| 类型 | 写分类 | 读分类 |
|---|---|---|
| J01 | R R O O O | R R O O O |
| J02 | O O R O O | O O R O O |
| J03 | O O O R O | O O O R O |
| J04 | R R O O O | R R O O O |
| J05 | R R O O O | E E E E E |
| J06 | R R O O O | R R O O O |
| J07 | R R O O O | R R O O O |
| J08 | R R O O O | R R O O O |
| J09 | O O R O O | O O R O O |
| J10 | O O O R O | O O O R O |
| J11 | O O O O R | O O O O R |

写 R：J01/04/05/07/08 的 DT6=2026-12-31 17:30:00.000000，TS6=E T1；J06 两字段均为当地 2027-01-01 01:30:00（TS6 实际 epoch=1798767000，字段语义为 UTC 解释，不是上海业务 instant）；J02/09 DATE=2027-01-01，J03/10 TIME=09:30:00，J11整数精确。J06→TS6 应记录语义转换 CONTROL（即使值断言成立，也不是保持上海时间点）。
读 R：J01/04/07/08 对 DT6 解释为 UTC epoch=1798767000，对 TS6 为 T1；J07 offset=Z，J08 zone 从有效 UTC 连接区产生（固定区等价规范化另列实际 zone ID），原始上海 offset/zone 不恢复；J06 对 DT6 为 2027-01-01 01:30、对 TS6 为 2026-12-31 17:30；J02/09 日期，J03/10 时刻，J11整数按种子。java.sql.Date/Time 检查逻辑字段与实际类，内部 epoch 作为诊断。J05 typed Instant 全列预期 SQLException（源码无分支，准确 SQLState/异常子类实现前核对或观察），显式 getTimestamp().toInstant() 对 TS6 为 T1。无类型 getObject 默认 DT→LocalDateTime、TS→Timestamp、DATE→java.sql.Date、TIME→java.sql.Time、BIGINT→Long；检查类和值。JDBC 默认标准映射、驱动默认绑定和列类型必须分开；Instant/ZonedDateTime/util.Date 为驱动扩展（无直接标准默认映射），LocalDateTime 标准 TIMESTAMP 但驱动默认 DATETIME；OffsetDateTime 标准 TIMESTAMP_WITH_TIMEZONE 但驱动默认 TIMESTAMP。Long 标准 BIGINT。所有支持性分类须按实际 API 及方向记录。

## 4. API、Calendar 与双协议（G05）

固定 E2；主 Calendar 专项 J Shanghai、C UTC、S -05:00（C06或C12）。T1，DT6/TS6，客户端和服务端两协议，preserve=true/false。Timestamp 写路径：无 Calendar、Calendar UTC、Shanghai、Kolkata、固定 -05:00（5×2×2×2=40写），读同5路径独立 CLI 种子（40读）。Calendar 显式覆盖 preserve 与 C；T1/Kolkata 写字段=2026-12-31 23:00:00，TS UTC=2027-01-01 04:00:00（误差+10.5h）；CLI TS种子 E=T1，S展示12:30，用 Kolkata Calendar 解为07:00Z（误差-10.5h）。Calendar -05:00 对 TS保持E。DT读公式同第2节，不假定原时区。Calendar 与原对象不变性记录，若精确 mutation 行为未核对则 OBSERVE。

其他 API 定向路径（两协议，除特别注明使用 E2/K3 即 C=S=UTC）：
- Timestamp、LocalDateTime 各对 DT6/TS6，用 setObject 默认、Types.TIMESTAMP、JDBCType.TIMESTAMP、MysqlType.DATETIME 共16×2=32写。Timestamp 绑定 TIMESTAMP 用 C，DATETIME 用 J；LocalDateTime 两绑定都保持字段（源码编码），保留实际绑定类型诊断。
- setDate/Time 使用无 Calendar、UTC、Shanghai（各3×2协议=12写及12独立读），日期/时刻以固定 UTC epoch 构造与以 JVM 当地 valueOf 构造区分（第二构造补充同组12写）；主样本 T1 对应日期与时刻，以 Calendar/JVM 字段为独立语义；具体 Date/Time encoder 和 getter 的锚定日期、毫秒策略尚未完全审查，内部 epoch 及跨类型细节 OBSERVE，实施前冻结普通日期/时刻断言。
- setString 对 DT6/TS6 使用 T1 UTC 裸文本、Shanghai 裸文本、带 +08:00 偏移文本（3×2×2协议=12写），沿用 EXP-07 P01/P02/P04，在 S UTC 下按裸字段/显式偏移独立预期；另外 setString DATE/TIME/BIGINT 各1×2协议=6写。
- setLong→BIGINT 两协议，精确 T1 ms；setNull 使用对应 SQLType 写入五基础字段、每协议各5，CLI 有行 NULL；getObject/getString/getTimestamp或对应 getter 返回 null，getLong 返回0且 wasNull=true，非空0且 wasNull=false。NULL各读取API独立键，实施前冻结。
- G03 11类核心默认绑定路径（R格）在服务端协议补充复验；G04 R格及 Instant E 格补充真实二进制 ResultSet。服务端读以 PreparedStatement SELECT 执行并验证协议；不得因服务端 INSERT 成功就推定 SELECT 是二进制。

## 5. 精度与驱动额外属性（G06）

固定 UTC 全区。Timestamp 和 LocalDateTime 分别写 TS/DT fsp0/3/6（四种类型/列族路径含交叉），两协议、SM01舍入/SM02截断，以下10个纳秒样本：000000001、123000000、123456000、123456499、123456500、123456999、123499500、999999499、999999500、999999999；日期字段基准2026-12-31 23:59:59。共4×3×2×2×10=480写（sendFractionalSeconds=true）。另闰日跨月以2024-02-29 23:59:59.999999500，在两核心路径、三fsp、两协议、两mode共24写。所有写 CLI 独立读；对成功值用独立 CLI 种子 typed 读 Timestamp/LocalDateTime（核对 nanos 为 DB 微秒×1000），不得从本次 JDBC 写的结果生成读取种子。

独立数学模型：q=10^(9-fsp)，正小数纳秒 N，round=floor((2N+q)/(2q))×q，truncate=floor(N/q)×q；若达10^9进位一秒。AbstractValueEncoder.adjustTimestamp 使用已提供 DT/TS 字段 decimals 或缺省6，并读取服务器截断模式；二进制写以微秒编码。对 f6 正式预期 .123456499→.123456，.123456500→.123457（舍入）、.123456（截断）；.999999500 舍入跨年、截断仍23:59:59.999999。对 f0/3 截断，直接或两阶段结果相同。对 f0/3 舍入中双量化与直接量化可能不同的键列 OBSERVE，分别预列候选值（如 .123499500→直接 .123/先微秒 .123500再毫秒 .124），记录实际参数元数据来源、协议、SQL mode；不从实际结果回推为唯一正式预期。普通可精确表达样本与两模型等价键为 RESULT。驱动若未按预期截断/舍入是待调查失败，不改数学真值。sendFractionalSeconds=false 用 T4 及 .999999500 对两核心路径/f6/两协议/两mode共16写，预期小数秒截断为零而非进位。Date 仅毫秒，不能要求恢复纳秒。
- TIME(0/3/6)：LocalTime 与 java.sql.Time 的 09:30:00.123（前者另 .123456500）以及 sendFractionalSecondsForTime true/false、sendFractionalSeconds true/false 单独组合两协议；sql.Time 用明确 epoch ms 构造，内部毫秒及参数属性作用范围需核对 SqlTime/LocalTimeValueEncoder。未知细节 OBSERVE，明确不能声称两属性对全部类型同效。
- treatMysqlDatetimeAsTimestamp=false/true：CLI DT6 种子，默认 getObject 预期 LocalDateTime/Timestamp；typed LocalDateTime 仍为原字段。
- treatUtilDateAsTimestamp=true/false：util.Date setObject→DT/TS，对 true 按第3节；false 具体序列化/诊断先列 OBSERVE。
- noDatetimeStringSync=false/true：DT6/TS6/TIME6（含微秒）getString 与 CLI 比较，记录展示差异，未确认策略 OBSERVE。
- zeroDateTimeBehavior EXCEPTION/CONVERT_TO_NULL/ROUND：非严格 CLI 写入 DATE/DT6/TS6 零值，独立确认存储后 typed Date/Timestamp 读，预期异常/NULL/舍入到0001-01-01（具体跨类型例外及诊断核查）；禁止把 NULL 与无行混淆。默认严格写入拒绝与非严格种子生成分开。

## 6. DST、范围和时长

纽约 gap 2026-03-08 02:30；fold 2026-11-01 01:30(-04:00/-05:00)，E=1793511000/1793514600（05:30/06:30Z）。伦敦 gap 2026-03-29 01:30；fold 2026-10-25 01:30(+01:00/+00:00)，UTC=00:30/01:30，相差3600秒。每区分别测试 J=UTC/C=S=该命名区 与 J=该命名区/C=S=UTC 两环境；两协议；LocalDateTime gap/fold、Timestamp/Instant/OffsetDateTime/ZonedDateTime 两 fold instant 写 DT6/TS6，独立 CLI 读 UTC/当地；再由 CLI 带显式 offset 种子独立写入两 fold TS 与同一 DT，JDBC 分别 typed 读取。LocalDateTime→DT 保留字段；Timestamp 在 UTC 编码/Session 且无 Calendar 时 fold 两点必须分开；其他 instant 类型源码存在经 JVM 当地字段重建 Timestamp 的步骤，在 JVM fold 时可能有信息损失，列 OBSERVE；命名 Session 无偏移编码后 gap/fold 处理、读取消歧策略列 OBSERVE，不强行断言保持 instant。显式 offset CLI 控制应保留两个 epoch（EXP-07）；验证两个同显示值不必同 instant。另以普通夏冬 T1/T2 正式验证命名区偏移与固定区差别。

UTC 边界使用 Timestamp/Instant 写 TS0/TS6，LocalDateTime 写 DT0/DT6；两协议。TS 样本 epoch -1、0、1、2147483647、2147483648、2100-01-01T00:00Z；秒级 1和2147483647合法，-1/0/2147483648及2100拒绝；TS6 另 .499999/.999999 与上界下一秒，文档内合法/拒绝按 EXP-07，边界外的分数上界实际接受性 OBSERVE。DT 样本1000-01-01、9999-12-31、2100-01-01、0999-12-31、10000-01-01，按 EXP-07 文档区间及非法输入预期，驱动超宽年份处理细节观察。记录拒绝阶段，核心越界不得出现静默合法错值；若特殊驱动诊断不明确先观察。CLI 原生合法种子独立读；不使用失败的 JDBC 写作为读种子。

TIME6 独立 CLI 种子 00:00、09:30、23:59:59、24:00、36:30、-01:30、12:30:00.123456。以 getString、getTime、typed LocalTime/Duration 读取，两协议；前3个 LocalTime 正式还原时刻，微秒样本 LocalTime 保留精度（实施前核对 factory），负和超24小时不能无损表示为 LocalTime/Time，具体拒绝/归一 OBSERVE；Duration 扩展路径另用 Duration.ofHours(36).plusMinutes(30)、Duration.ofMinutes(-90) 及 12:30:00.123456 写 TIME6、独立 CLI 读并用原生种子读 Duration，按有符号微秒比较，未审查的诊断细节观察。BIGINT 秒/毫秒/微秒 T1、T4、0、-1、2147483648、Long.MIN/MAX 用 setLong/getLong/typed Long，精确整数及单位独立约定；不按位数猜测单位。

## 7. 跨环境（G07）及反面对照

K1/K2/K3 的普通 T1/T2 非歧义时，W1～W5 CLI TS epoch E；Reader Timestamp.toInstant=E，显示值允许变；W4/W5 typed offset/zone 表示由 Reader 解释环境产生，不要求原偏移/地区恢复。W6 DATETIME 固定业务字段 L(E,B)，W7 业务日期、W8 业务时刻、W9 精确毫秒；五 JVM 三 Global 三契约全部独立预期一致。每写两 CLI 读，5 JVM Reader 读同一真实行；补充18次跨契约读同样期望。

| NEG | 预期被识别的错误 |
|---|---|
| 01 | E2 C01 默认 TS偏晚13h |
| 02 | E2 C06 显式UTC但Session-05 偏晚5h |
| 03 | 01同配置 round-trip 正确但CLI epoch错 |
| 04 | 上海 LDT 当 UTC TS解释偏晚8h |
| 05 | 上海 DT 裸字段当UTC解释偏晚8h |
| 06 | E2 C11 preserve=false 偏晚8h |
| 07 | E2 C06 Calendar Kolkata 写偏晚10.5h |
| 08 | sendFractionalSeconds=false 的 T4 损失123456微秒 |
| 09 | 两fold instant同当地字符串不能作为相同时间点判据（CLI显式offset种子相差3600秒） |
| 10 | T1 秒/毫秒混用（1798738200 vs1798738200000） |
| 11 | 36:30 与 -01:30 不属于 LocalTime 值域 |
| 12 | NULL getLong 0 但 wasNull=true，与非空0不同 |

NEG09/11 不要求某个具体驱动必然合并/截断，要求验证器能区分语义并对实测策略分类；不能人为编造驱动故障。独立预期必须和错误输出分开。归档故障注入至少十种及四维判定见主方案。

## 8. 实施前冻结检查

本文的公式、固定样本和主组计数先于真实运行。G05/G06 的专项子键、NULL每个getter、额外属性/诊断、DST及范围明细、CLI校验键、连接事件及自测统计由实施阶段生成明确 manifest；不能称现在已经冻结全部可执行键。需在运行前独立核对 SQLType 重载、字段元数据与 TimeUtil、Date/Time/Duration encoder/factory、零值诊断及 tag commit；无法确定行为的格保持 OBSERVE 并保证每 B 项有正式覆盖。若源码分析推翻正式假设，先经审查记录修订再运行，而非用运行结果补预期。机器验收器使用独立整数日历/zoneinfo、Decimal、固定断言与原始证据解析，不引用被测 Java 转换函数。各组合计数、规范化规则、允许差异和预期错误由 manifest 静态展开；无条件等同所有配置输出是错误验收。

## 9. 实施冻结计数（2026-12-13，非运行结果）

| 组 | 写入尝试 | 读取尝试 |
|---|---:|---:|
| G01/02 | 180 | 180 |
| G03 / G04 | 55 | 60 |
| G05 Calendar | 40 | 40 |
| G05显式绑定/文本/Long/NULL/传统Date-Time/二进制映射 | 103 | 69 |
| G06纳秒精度（含闰日跨月） | 504 | 512 |
| G06关闭小数秒 | 16 | 0 |
| G06 TIME、Duration、BIGINT | 24 | 92 |
| G06 范围、DST | 236 | 188 |
| G06 附加属性、TIME精度、零日期 | 56 | 44 |
| G07核心及跨契约 | 810 | 4068 |
| G07 ODT/ZDT typed跨JVM补充 | 0 | 180 |
| 合计 | 2024 | 5433 |

另有13配置专项键（含别名冲突、手工变更Session与重连、无时区表及SYSTEM识别）、12真实语义NEG、13归档变异（缺/重复/额外、JVM、Session、协议、连接身份、单错、全同错、控制、单位、微秒、哈希）。这些与上述JDBC主键单列。具体键及独立预期由 `tools/jdbc-timezone-matrix/model.py` 确定，生成过程不接触被测系统，精确分组数量为执行前自检条件。正式执行以原始事件离线重建，不接受缺失键。候选分歧的精度写键列OBSERVE，并为候选值分别生成独立CLI种子；读键不是基于实际写值生成。传统日期对象内部epoch、零日期ROUND legacy epoch与部分附加属性仍OBSERVE，不扩大契约。精确异常码与未确认诊断不要求人为匹配，但必须记录原始SQLState、vendor code及阶段；明确拒绝有针对性检查。详见方案实施记录。

## 10. 首次失败后的证据表示修订（2026-12-13）

Connector/J 26.10.0 的 PropertyDefinitions 将 connectionTimeZone 原始默认属性定义为 null；NativeProtocol.configureTimeZone 按 LOCAL 处理 null/空白/LOCAL。故 C01（完全不指定）的原始属性证据用 `<UNSET>` 表示 null；C02（显式LOCAL）须为 `LOCAL`。两者的有效连接区、Force/Preserve默认布尔值、Session及语义结果仍需独立验证等价。不得通过显式设置LOCAL替代C01。此为ENV证据编码修订，不改变任何正式实验键或时间值预期。

## 11. 第二次失败后的执行参数与诊断修订（2026-12-13）

第二次原始归档执行完整但FAIL。G06_PREC原计划对MODE/TRUNCATE分别执行，实际生成器遗漏mode参数；修订传入原计划值，不根据实测结果改写精度公式。每种Mode的独立数量固定：精度写252/252、读260/252（含舍入双候选额外8读），关闭小数秒写8/8。G07_X仍按Instant输出比较epoch/nano；G07_TYPED的offset/zone独立保存，不覆盖前者。非法时区拒绝必须保留Java cause及SQL nextException证据且能指向Lab/Invalid_Zone；不接受通用08001作为充分依据。7457主键及既有正式覆盖不变，新增回归自测，失败原档保留。
