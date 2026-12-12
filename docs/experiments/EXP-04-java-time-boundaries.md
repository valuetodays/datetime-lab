# EXP-04：Java 时间边界条件实验

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 实验编号 | EXP-04 |
| 关联目标 | [OBJ-01-A：Java 应用级时区无关性](../objectives/OBJ-01-A-java-application.md) |
| 前置实验 | [RPT-01](../reports/RPT-01-java-native-time.md)、[RPT-02](../reports/RPT-02-java-business-time.md)、[RPT-03](../reports/RPT-03-spring-boot-time.md) |
| 覆盖实验项 | A23～A29 |
| 实验工程 | java-lab |
| 设计基线 | ed4b406e3817a1adbb1b8bc70ad4056cc7d8c7d0 |
| 状态 | 五种指定 JVM 时区矩阵通过（225/225，含回归） |
| 实验报告 | [RPT-04](../reports/RPT-04-java-time-boundaries.md) |

以下数值均为独立定义的实验预期，不是已观测结果。

## 2. 研究目的

在 EXP-01 的原生 API 行为、EXP-02 的真实业务计算及 EXP-03 的框架契约研究基础上，验证时间计算在日历边界及地区时区规则发生变化时仍正确，并且不因 JVM 默认时区变化而产生隐式业务差异。

本实验区分三个问题：

1. 真实时间轴上的固定时长与业务日历上的自然日期、月份和年份，不能相互替代。
2. 当地日期时间到真实时间点的映射可能有零个、一个或两个有效偏移量；不能把 API 自动调整当作业务接受策略。
3. 地区时区既可能存在季节性变化，也可能具有非整小时偏移；固定偏移不是地区规则的通用替代品。

正确性与一致性必须同时通过；即使五组 JVM 都得到相同的错误值，实验仍不通过。

## 3. 范围与业务契约

- 复用 java-lab 中的 BusinessCalendar、TimeRange、OrderTimeService、AppointmentTimeService；优先增加测试而非新增生产类。
- 自然日/月/年以显式业务 ZoneId 的当地日历边界为准，采用左闭右开区间 [startInclusive, endExclusive)；相邻区间必须无间隙、无重叠。
- 固定订单有效期为 30 分钟（Duration），创建时间及截止时间使用 Instant。未支付订单在截止时间之前未过期，达到截止时间即过期；支付时间沿用原有 [createdAt, expiredAt) 约束。
- 业务日期及结算日由显式业务时区计算。Clock 负责提供真实时间点，Clock 的 zone 不应替代业务 ZoneId。
- 保留现有预约契约：仅当当地时间在指定地区具有唯一有效偏移量时，AppointmentTimeService.toInstant 才接受；缺失与歧义一律拒绝。通过 ZonedDateTime.ofStrict 研究指定合法偏移是否能消除歧义，仅作为原生 API 对照，不新增预约业务接口或放宽现有契约。
- 月末及闰年运算中的 plusMonths/plusYears 调整规则只研究 API 行为，不预先确立订阅续费、账单到期等业务政策。
- 不新增 Spring Boot/Jackson/数据库/JDBC/Redis/Docker 依赖，不修改 spring-boot-lab。本轮不验证 Spring Cron 在 DST 切换处的触发行为；该问题应作为独立后续专项记录，不作为 A23～A29 核心验收条件。EXP-05 再执行两个工程的综合回归。
- 不覆盖所有历史时区、跳过整日、非一小时 DST 切换、闰秒及系统时钟回拨。

## 4. 控制变量及运行环境

正式矩阵仍为 UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata，每组独立启动 Surefire JVM，禁止在同一 JVM 内修改默认时区。

固定同一提交、操作系统、JDK、Maven、Locale、tzdb、业务输入及 Clock 时间点；优先沿用 Windows 11、JDK 25.0.2+10-LTS、Maven 3.9.11、tzdb 2025b、编译目标 Java 21、JUnit 5.11.4。实际版本以运行证据为准；不宣称已验证 Java 21 运行时。

业务样本分别指定 Asia/Shanghai、America/New_York、Asia/Kolkata、Asia/Kathmandu。每个 JVM 执行完全相同的全部业务样本；业务时区并非第五组或第六组 JVM 参数。每组记录这些地区的实际 tzdb 版本。改变 Clock zone 而保持 Instant 与业务时区不变的对照应得到相同正式业务结果。

## 5. 分项设计与独立预期

### A23：跨日计算

业务时区 Asia/Shanghai。以当地 2027-01-02 午夜为边界，固定事件与订单如下：

| 样本 | 预期 |
|---|---|
| 2027-01-01T15:59:59.999999999Z 的业务日期 | 2027-01-01 |
| 2027-01-01T16:00:00Z 的业务日期 | 2027-01-02 |
| 2027-01-01 自然日区间 | [2026-12-31T16:00:00Z, 2027-01-01T16:00:00Z) |
| 2027-01-02 自然日区间 | [2027-01-01T16:00:00Z, 2027-01-02T16:00:00Z) |
| 2027-01-01T15:45:00Z 创建订单 | 当地 23:45，截止 2027-01-01T16:15:00Z（次日 00:15） |
| 截止前 1ns / 截止时刻 / 截止后 1ns 未支付 | false / true / true |
| 在 2027-01-01T16:00:00Z 支付 | 结算日 2027-01-02 |

调用真实业务方法计算日期、报表区间、过期和结算日期。验证前后自然日的边界归属唯一、持续时间均为 24 小时。使用 UTC 和 JVM 默认 zone 的固定 Clock 重复核心业务日期计算，预期相同。

CONTROL：同一午夜事件用 JVM 默认 zone 计算日期，上海为 2027-01-02，其余四组均为 2027-01-01。明确断言这不是正确的通用业务实现。

### A24：跨月计算

业务时区 Asia/Shanghai。

| 样本 | 预期 |
|---|---|
| 2027-01-31T15:59:59.999999999Z 的业务日期 | 2027-01-31 |
| 2027-01-31T16:00:00Z 的业务日期 | 2027-02-01 |
| 2027 年 1 月统计区间 | [2026-12-31T16:00:00Z, 2027-01-31T16:00:00Z)，31 天 |
| 2027 年 2 月统计区间 | [2027-01-31T16:00:00Z, 2027-02-28T16:00:00Z)，28 天 |
| 2027 年 4 月统计区间 | [2027-03-31T16:00:00Z, 2027-04-30T16:00:00Z)，30 天 |
| 2027-01-31 plusMonths(1) | 2027-02-28 |
| 2027-01-31 plusDays(30) | 2027-03-02 |
| 2027-01-31 plusMonths(1) 再 plusMonths(1) | 2027-03-28 |
| 2027-01-31 plusMonths(2) | 2027-03-31 |

前三个月的真实区间通过 BusinessCalendar.month 验证，January/February 相邻区间必须衔接。调用 currentMonth 验证切换点前后正确归属。月末 API 对照输出归入 CONTROL，固定断言但不视为业务续期规则。错误对照：从 1 月区间起点固定增加 30 天得到 2027-01-30T16:00:00Z，与正确月末边界不同。

### A25：跨年计算

业务时区 Asia/Shanghai，复用目标文档的基准，并补充精确切换点。

| 样本 | 预期 |
|---|---|
| 2026-12-31T15:59:59.999999999Z 的业务日期 | 2026-12-31 |
| 2026-12-31T16:00:00Z 的业务日期 | 2027-01-01 |
| 基准 2026-12-31T17:30:00Z 的业务日期 | 2027-01-01 |
| 2026 年统计区间 | [2025-12-31T16:00:00Z, 2026-12-31T16:00:00Z)，365 天 |
| 2027 年统计区间 | [2026-12-31T16:00:00Z, 2027-12-31T16:00:00Z)，365 天 |

验证 currentYear 在切换点前后的正确归属及相邻年度连续性。月、年、日统计在年初共享正确起点。CONTROL：使用 UTC 日期判断业务年份，在切换点仍为 2026；与上海 2027 不同，即使这种错误在所有 JVM 中都一致也必须识别。

### A26：闰年及二月日期计算

业务时区 Asia/Shanghai。

| 样本 | 预期 |
|---|---|
| 2024-02-28 plusDays(1) | 2024-02-29 |
| 2024-02-29 plusDays(1) | 2024-03-01 |
| 2023-02-28 plusDays(1) | 2023-03-01 |
| 2024-02-29 plusYears(1) | 2025-02-28 |
| Year.isLeap：2000 / 2024 / 2023 / 2100 | true / true / false / false |
| 2024 年 2 月统计区间 | [2024-01-31T16:00:00Z, 2024-02-29T16:00:00Z)，29 天 |
| 2023 年 2 月统计区间 | [2023-01-31T16:00:00Z, 2023-02-28T16:00:00Z)，28 天 |
| 2024-02-29 自然日 | [2024-02-28T16:00:00Z, 2024-02-29T16:00:00Z)，24 小时 |
| 2024 年统计区间 | [2023-12-31T16:00:00Z, 2024-12-31T16:00:00Z)，366 天 |

验证真实业务区间与边界归属；2 月末与 3 月初区间相接。原生闰年规则与日期加法、非法日期 LocalDate.of(2023,2,29) 和 LocalDate.of(2100,2,29) 拒绝属于独立固定断言的 CONTROL。错误对照：固定 365 天作为 2024 年的结束会提前至 2024-12-30T16:00:00Z。

### A27：夏令时开始——当地时间缺失（gap）

业务时区 America/New_York，固定 2026-03-08；按该日期的时区规则，02:00 跳至 03:00。

| 样本 | 预期 |
|---|---|
| 2026-03-08 自然日 | [2026-03-08T05:00:00Z, 2026-03-09T04:00:00Z)，23 小时 |
| 2026-03-08T06:59:59.999999999Z 的当地时间 | 01:59:59.999999999，偏移 -05:00 |
| 2026-03-08T07:00:00Z 的当地时间 | 03:00，偏移 -04:00 |
| 当地 2026-03-08T02:30 的有效偏移 | 空列表 |
| AppointmentTimeService 对 02:30 | IllegalArgumentException |
| 当地 01:30 / 03:30 预约 | 06:30Z / 07:30Z（同日） |
| 2026-03-08T06:45:00Z 创建订单 | 截止 2026-03-08T07:15:00Z |
| 订单当地创建 / 截止 | 01:45 -05:00 / 03:15 -04:00 |
| 固定有效期 | 30 分钟 |

验证实际 BusinessCalendar、TimeRange 与 AppointmentTimeService。区间必须和前后日相接；自然日内任一时间点不会因缺失小时而遗漏。检查订单截止前 1ns、截止时及之后；当地显示跨越 90 分钟，实际仅 30 分钟。

CONTROL（固定预期，非预约业务策略）：

| 原生/错误对照 | 预期 |
|---|---|
| 02:30.atZone(New_York) | 调整为 03:30 -04:00，对应 07:30Z |
| ofStrict 对缺失的 02:30 指定 -05:00 或 -04:00 | DateTimeException |
| 自然日起点加 Duration.ofHours(24) | 2026-03-09T05:00:00Z，晚于正确结束 1 小时 |
| 2026-03-07 当地 12:00 -05:00 加 Period.ofDays(1) | 2026-03-08 当地 12:00 -04:00（16:00Z），真实间隔 23 小时 |
| 同一起点加 Duration.ofHours(24) | 2026-03-08 当地 13:00 -04:00（17:00Z） |

### A28：夏令时结束——当地时间重复（overlap）

业务时区 America/New_York，固定 2026-11-01；02:00 夏令时回到 01:00 标准时。

| 样本 | 预期 |
|---|---|
| 2026-11-01 自然日 | [2026-11-01T04:00:00Z, 2026-11-02T05:00:00Z)，25 小时 |
| 当地 2026-11-01T01:30 的有效偏移 | -04:00、-05:00（按集合判断，不依赖列表顺序） |
| AppointmentTimeService 对未消歧 01:30 | IllegalArgumentException |
| 2026-11-01T05:30:00Z 转当地时间 | 01:30，偏移 -04:00 |
| 2026-11-01T06:30:00Z 转当地时间 | 01:30，偏移 -05:00 |
| 两个事件真实时间差 | 1 小时 |
| 两个事件是否均属于当日统计区间 | true / true |
| 2026-11-01T05:45:00Z 创建订单 | 截止 2026-11-01T06:15:00Z |
| 订单当地创建 / 截止 | 01:45 -04:00 / 01:15 -05:00 |

验证实际业务区间、相邻日连续性、两个真实时间点均被计入、预约拒绝及订单过期边界。不得以 LocalDateTime 作为这两个事件的唯一身份或以当地时钟相减判断有效期。

CONTROL：

| 原生/错误对照 | 预期 |
|---|---|
| 01:30.atZone(New_York) | 默认 -04:00，05:30Z |
| ofStrict 指定 -04:00 / -05:00 | 05:30Z / 06:30Z（均合法） |
| ofStrict 指定 -06:00 | DateTimeException |
| 自然日起点加固定 24 小时 | 2026-11-02T04:00:00Z，提前 1 小时 |
| 2026-10-31 当地 12:00 -04:00 加 Period.ofDays(1) | 2026-11-01 当地 12:00 -05:00（17:00Z），真实间隔 25 小时 |
| 同一起点加 Duration.ofHours(24) | 2026-11-01 当地 11:00 -05:00（16:00Z） |

显式偏移可解析重复时刻的技术能力不代表现有业务需要自动选择或接受；两种预约政策必须明确区分。

### A29：非整小时时区

业务时区 Asia/Kolkata（+05:30）、Asia/Kathmandu（+05:45）。固定真实时间点 2026-12-31T18:20:00Z。即使 JVM 默认时区为 UTC、上海或印度，两组业务样本都必须执行。

| 样本 | Kolkata 预期 | Kathmandu 预期 |
|---|---|---|
| 当地日期时间 | 2026-12-31T23:50 | 2027-01-01T00:05 |
| 当前业务日期 | 2026-12-31 | 2027-01-01 |
| 当前自然日起点 | 2026-12-30T18:30:00Z | 2026-12-31T18:15:00Z |
| 当前自然日终点（不含） | 2026-12-31T18:30:00Z | 2027-01-01T18:15:00Z |
| 自然日持续时间 | 24 小时 | 24 小时 |
| 当地 2027-01-01T09:00 预约 | 2027-01-01T03:30:00Z | 2027-01-01T03:15:00Z |

验证两个业务日区间与边界、预约真实时间点及往返；真实预约时间差 15 分钟。固定 Clock 改变 zone 时正式结果不变。业务时区主动变化导致结果不同是正确行为，而不是环境污染。

CONTROL：把 Kathmandu 的 +05:45 错误截断为 +05:00，同一真实时间点得到 2026-12-31T23:20、错误业务日期 2026-12-31。使用 JVM 默认 zone 替代 Kathmandu 时，上海为 2027-01-01，其余四组为 2026-12-31，上海碰巧日期正确不能证明实现正确。

## 6. 测试实现及输出设计

建议新增 DateBoundaryTest（A23～A25）、LeapYearBoundaryTest（A26）、DaylightSavingBoundaryTest（A27～A28）、FractionalOffsetBoundaryTest（A29）于原 business 测试包；允许实现阶段合理拆分，不修改旧断言。固定预期通过显式 Instant.parse、LocalDate.parse、固定数字和明确异常类型给出，不调用同一被测算法产生预期。

每个实际业务区间须断言起点、终点、持续时长，以及 start-1ns、start、end-1ns、end 的 membership 分别为 false、true、true、false；每个要求相邻连续的区间均直接检查相邻端点相等。年度、月度实际区间时长按固定天数给出；纽约 DST 使用固定小时数。需要验证的预约拒绝必须实际调用业务方法并捕获对应异常；输出成功捕获的实际异常类型，不直接打印预期标签。

约定沿用 [AGENTS.md](../../AGENTS.md)：

- [A23]～[A29] RESULT key=value：来自真实业务方法的确定性结果，输出可稳定比较的 ISO 日期、Instant、Duration、boolean、异常类型等。
- CONTROL：原生 API 行为、错误实现、显式配置变化等。与预先定义的独立预期逐项断言；仅 A23 和 A29 的默认 zone 日期对照预期随 JVM 变化，其余固定对照应一致。
- ENV：实际 JVM zone、预期 zone、JDK、Locale、tzdb（涉及的各业务地区）。沿用旧实验输出格式，不改变 A01～A16 结果语义。

最低 RESULT 字段覆盖（实施时建立精确字段名、数量及测试方法清单，写入本方案后再交付运行）：

| 实验 | 必须输出的实际业务结果 |
|---|---|
| A23 | 两个业务日期、两个日区间端点与时长、订单截止/过期边界、结算日 |
| A24 | 月界前后业务日期/月归属、1/2/4 月区间端点和时长 |
| A25 | 年界前后及基准业务日期/年归属、两年区间端点和时长 |
| A26 | 两个二月、闰日、闰年区间端点及持续时长 |
| A27 | 日区间、缺失预约拒绝、两个合法预约、订单截止/过期边界 |
| A28 | 日区间、重复预约拒绝、两个当地时间及实际间隔、两事件 membership、订单截止/过期边界 |
| A29 | 两组业务日期时间、日区间、预约时间点及往返、预约差值 |

边界、连续性及原生 API 对照均必须断言，即使不单独输出全部断言字段。结果必须来源于被测实现，不能直接输出固定期望值。实现阶段记录每组预期新增测试数、原有 30 个方法、各实验 RESULT/CONTROL 数量和确切输出键，避免测试未执行或输出缺失仍被误判通过。

## 6.1 实施清单（代码交付）

本轮只新增测试辅助类 BoundaryFixtures 和以下四个 JUnit 测试类，不修改现有生产代码、POM 或旧测试。以下清单由实际新增代码的输出调用及共享辅助方法展开得到，是**待执行的预期数量**，不是运行结果。

| 实验 | 新增测试方法数 | RESULT 行 | CONTROL 行 |
|---|---:|---:|---:|
| A23 | 2 | 19 | 2 |
| A24 | 2 | 13 | 5 |
| A25 | 1 | 12 | 1 |
| A26 | 2 | 12 | 11 |
| A27 | 3 | 20 | 14 |
| A28 | 3 | 21 | 14 |
| A29 | 2 | 17 | 4 |
| 合计 | 15 | 114 | 51 |

每组预期 45 个测试方法（新增 15、原有 30）；五组预期 225 次执行（新增 75、回归 150）。每组新增 114 个 RESULT，连同旧 A08～A16 的 39 个 RESULT 共 153 行；新增 51 个 CONTROL。每组新增 5 行 [EXP-04] ENV（JVM/JDK/Locale/预期时区及四个业务地区 tzdb）。

精确方法及输出键（各键每组恰好出现一次；顺序不要求相同）：

### A23 实施清单

- 方法：`a23_midnightAndAdjacentDays`、`a23_orderDeadlineAndSettlementAcrossMidnight`
- RESULT：`afterDeadline`、`atDate`、`atDeadline`、`beforeDate`、`beforeDeadline`、`createdAt`、`createdLocal`、`createdOffset`、`expiredAt`、`expiredLocal`、`expiredOffset`、`firstDayDuration`、`firstDayEndExclusive`、`firstDayStart`、`secondDayDuration`、`secondDayEndExclusive`、`secondDayStart`、`settlementDate`、`validity`
- CONTROL：`defaultDate`、`defaultDateMatchesBusiness`

### A24 实施清单

- 方法：`a24_monthBoundaryAndCalendarRanges`、`a24_monthEndArithmeticControls`
- RESULT：`aprDuration`、`aprEndExclusive`、`aprStart`、`atDate`、`atMonth`、`beforeDate`、`beforeMonth`、`febDuration`、`febEndExclusive`、`febStart`、`janDuration`、`janEndExclusive`、`janStart`
- CONTROL：`fixed30DayEnd`、`plus30Days`、`plusOneMonth`、`plusTwoMonths`、`twoSequentialMonths`

### A25 实施清单

- 方法：`a25_yearBoundaryAndCalendarRanges`
- RESULT：`atDate`、`atYear`、`baselineDate`、`baselineYear`、`beforeDate`、`beforeYear`、`year2026Duration`、`year2026EndExclusive`、`year2026Start`、`year2027Duration`、`year2027EndExclusive`、`year2027Start`
- CONTROL：`utcYear`

### A26 实施清单

- 方法：`a26_februaryLeapDayAndYearRanges`、`a26_nativeLeapRulesAndInvalidDates`
- RESULT：`commonFebDuration`、`commonFebEndExclusive`、`commonFebStart`、`leapDayDuration`、`leapDayEndExclusive`、`leapDayStart`、`leapFebDuration`、`leapFebEndExclusive`、`leapFebStart`、`leapYearDuration`、`leapYearEndExclusive`、`leapYearStart`
- CONTROL：`commonFeb28PlusDay`、`fixed365DayEnd`、`invalid2023`、`invalid2100`、`leap2000`、`leap2023`、`leap2024`、`leap2100`、`leapDayPlusYear`、`leapFeb28PlusDay`、`leapFeb29PlusDay`

### A27 实施清单

- 方法：`a27_gapNaturalDayAndTransition`、`a27_gapAppointmentAndNativePolicies`、`a27_fixedOrderValidityAcrossGap`
- RESULT：`afterAppointment`、`afterDeadline`、`afterLocal`、`afterOffset`、`atDeadline`、`beforeAppointment`、`beforeDeadline`、`beforeLocal`、`beforeOffset`、`createdAt`、`createdLocal`、`createdOffset`、`dayDuration`、`dayEndExclusive`、`dayStart`、`expiredAt`、`expiredLocal`、`expiredOffset`、`gapRejected`、`validity`
- CONTROL：`autoAdjustedInstant`、`autoAdjustedLocal`、`autoAdjustedOffset`、`durationElapsed`、`fixed24HourEnd`、`localElapsed`、`periodElapsed`、`plusDurationInstant`、`plusDurationLocal`、`plusPeriodInstant`、`plusPeriodLocal`、`strictNewOffsetRejected`、`strictOldOffsetRejected`、`validOffsets`

### A28 实施清单

- 方法：`a28_overlapNaturalDayAndDistinctEvents`、`a28_ambiguousAppointmentAndExplicitOffsets`、`a28_fixedOrderValidityAcrossOverlap`
- RESULT：`afterDeadline`、`atDeadline`、`beforeDeadline`、`createdAt`、`createdLocal`、`createdOffset`、`dayDuration`、`dayEndExclusive`、`dayStart`、`eventInterval`、`expiredAt`、`expiredLocal`、`expiredOffset`、`firstIncluded`、`firstLocal`、`firstOffset`、`overlapRejected`、`secondIncluded`、`secondLocal`、`secondOffset`、`validity`
- CONTROL：`automaticInstant`、`automaticOffset`、`durationElapsed`、`fixed24HourEnd`、`invalidOffsetRejected`、`localElapsed`、`periodElapsed`、`plusDurationInstant`、`plusDurationLocal`、`plusPeriodInstant`、`plusPeriodLocal`、`strictEarlyInstant`、`strictLateInstant`、`validOffsets`

### A29 实施清单

- 方法：`a29_businessDatesAndDayRanges`、`a29_appointmentRoundTripsAndDifference`
- RESULT：`appointmentDifference`、`kathmanduAppointment`、`kathmanduDate`、`kathmanduDayDuration`、`kathmanduDayEndExclusive`、`kathmanduDayStart`、`kathmanduLocal`、`kathmanduOffset`、`kathmanduRoundTrip`、`kolkataAppointment`、`kolkataDate`、`kolkataDayDuration`、`kolkataDayEndExclusive`、`kolkataDayStart`、`kolkataLocal`、`kolkataOffset`、`kolkataRoundTrip`
- CONTROL：`defaultDate`、`defaultDateMatchesBusiness`、`truncatedOffsetDate`、`truncatedOffsetLocal`

A23/A29 的 defaultDate、defaultDateMatchesBusiness 是随 JVM 变化的反面对照：仅上海匹配正确业务日期，其余四组不匹配。其他新增 CONTROL 按第 5 节的预期验证。额外对照：A27 localElapsed=PT1H30M，A28 localElapsed=PT-30M；两组 periodElapsed 分别为 PT23H、PT25H，durationElapsed 均为 PT24H。拒绝异常打印实际捕获类型。订单辅助断言同时验证截止前 1ns 可支付、截止时拒绝支付、已支付订单不被判定过期；不改变既有业务规则。

AI 环境无 Maven 且不能直接访问 GitHub 拉取工程，因此本次未执行编译、JUnit 或 Maven 测试；代码及清单经过静态核对，实际运行结果由用户提供。若出现失败，依照第 7 节保留并修复。

## 7. 执行与证据

继续使用 java-lab 已验证的 Maven 参数 -Duser.timezone（不改 POM，不用 spring-boot-lab 的 lab.timezone 参数）。已知旧 Surefire 重复属性警告记录但不在本轮单独修复。先单组 UTC 完整测试，成功后再执行其余四组；若发生代码修复，五组正式矩阵必须基于同一最终提交重新执行。

以下是 Git Bash 执行模板（代码交付后才运行），从仓库根目录开始。正式执行前保证已跟踪代码干净，使用一个新的本地归档目录；保留所有日志和 Surefire XML。运行脚本仅用于本轮人工执行，不代表已完成 EXP-05 的自动化报告工具。

```bash
cd java-lab
out=../local-reports/EXP-04
if [ -e "$out" ]; then
    echo "Archive already exists; choose a fresh directory"
    exit 1
fi
mkdir -p "$out" || exit 1
set -o pipefail

git rev-parse HEAD > "$out/commit.txt" || exit 1
git status --short > "$out/git-status.txt" || exit 1
git diff --quiet && git diff --cached --quiet || exit 1
mvn -version > "$out/maven-version.txt" 2>&1 || exit 1
java -version > "$out/java-version.txt" 2>&1 || exit 1

for zone in UTC Asia/Shanghai America/New_York Europe/London Asia/Kolkata
do
    name="${zone//\//-}"
    mvn clean test "-Duser.timezone=$zone" 2>&1 | tee "$out/$name.log"
    rc=$?
    if [ -d target/surefire-reports ]; then
        cp -r target/surefire-reports "$out/$name-surefire" || exit 1
    fi
    if [ "$rc" -ne 0 ]; then
        echo "Failed: $zone; retain evidence"
        exit "$rc"
    fi
done
git status --short > "$out/git-status-after.txt" || exit 1
git rev-parse HEAD > "$out/commit-after.txt" || exit 1
```

运行者提供五份完整日志、Surefire XML（优先）、提交及工作树状态、Maven/JDK 版本。原始证据本地留存，按需上传给 AI；不自动提交日志。核对未跟踪的源文件是否影响实验，不能只凭 git diff 认定工作树等价。若失败，保留本次归档、定位最小修复后使用新目录复验。

## 8. 验收标准

| 编号 | 条件 |
|---|---|
| AC-EXP04-01 | A23～A29 均有实际代码调用和独立预期断言；五组 JVM 实际时区匹配，环境与业务变量分离 |
| AC-EXP04-02 | A23 的日期、相邻日区间、有效期及结算边界符合预期 |
| AC-EXP04-03 | A24/A25 的月份、年度切换及自然区间边界正确 |
| AC-EXP04-04 | A26 的闰日、2 月长度、366 天自然年及非法日期对照正确 |
| AC-EXP04-05 | A27 的缺失时间拒绝、合法预约、23 小时自然日及固定有效期正确 |
| AC-EXP04-06 | A28 的歧义拒绝、两合法偏移对照、双事件归属、25 小时自然日及固定有效期正确 |
| AC-EXP04-07 | A29 两个非整小时业务区间、预约转换及日期差异符合预期 |
| AC-EXP04-08 | 固定时长/日历周期、固定 24 小时错误区间及隐式默认 zone 等 CONTROL 均符合独立预期 |
| AC-EXP04-09 | 五组所有新增测试与原有 30 个方法回归全部通过，0 failure/error/skip；按类和方法核对 |
| AC-EXP04-10 | 五组 A23～A29 的 RESULT 按完整列表排序（保留重复）后完全一致，字段数量、名称、值均正确；既有 A08～A16 的 39 个 RESULT 每组保持与 RPT-02 一致 |
| AC-EXP04-11 | ENV、执行命令、提交及工作树、原始证据和实际结果可追溯；未引入外部依赖或降低原有标准 |

若控制观察与固定假设不符，先检查 tzdb、实际环境、输入及代码并记录；不得直接改预期迎合输出。五组 BUILD SUCCESS 仅为必要证据。将新增与回归执行次数分别统计，不重复计算独立方法数。

## 9. 后续交付

方案已确认，AI 已实现测试、更新 java-lab README、补齐精确清单及 PROGRESS；下一步由用户执行真实矩阵；由 AI 验收并创建 RPT-04，记录实际结果、日志哈希、限制及未解决问题。

A23～A29 通过后，OBJ-01-A 可达到 29/34 项验收，但尚未整体通过。下一步 EXP-05 完成 A30～A34（多 JVM 自动执行、正/反面验证、结果比较、自动报告及两工程回归），之后才进入 OBJ-01-B。研究结论不提前推广到其他平台、版本及全部时区。

## 10. 正式运行及验收记录（2026-12-12）

用户已提供完整 EXP-04.zip，正式被测提交 e2276ffc98acb070a2c9bc145076878961941e49；225/225（75 新增、150 回归），95 份 XML 与控制台一致。每组新增 114 个 RESULT 一致、51 个 CONTROL 符合预期、原 39 个 RESULT 与 RPT-02 一致。全部验收标准通过（当前证据范围），详情及限制见 [RPT-04](../reports/RPT-04-java-time-boundaries.md)。第 6.1、7 节保留交付时预期及执行模板，不是当前待办。下一步 EXP-05 方案设计。
