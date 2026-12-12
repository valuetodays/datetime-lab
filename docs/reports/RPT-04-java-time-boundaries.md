# RPT-04：Java 时间边界条件实验报告

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 报告编号 | RPT-04 |
| 关联实验 | [EXP-04](../experiments/EXP-04-java-time-boundaries.md) |
| 关联目标 | [OBJ-01-A](../objectives/OBJ-01-A-java-application.md) |
| 前置报告 | [RPT-01](RPT-01-java-native-time.md)、[RPT-02](RPT-02-java-business-time.md)、[RPT-03](RPT-03-spring-boot-time.md) |
| 覆盖范围 | A23～A29；A01～A16 回归 |
| 实验日期 | 2026-12-12 |
| 被测提交 | [e2276ffc98acb070a2c9bc145076878961941e49](https://github.com/valuetodays/datetime-lab/commit/e2276ffc98acb070a2c9bc145076878961941e49) |
| 验收结果 | 五种指定 JVM 时区矩阵通过 |

## 2. 环境及证据

Windows 11 amd64；Eclipse Adoptium Temurin 25.0.2+10-LTS；Maven 3.9.11（3e54c93a704957b63ee3494413a2b544fd3d825b）；Locale zh_CN；UTF-8；编译目标 Java 21。POM 配置 JUnit 5.11.4、Compiler 3.13.0、Surefire 3.5.2。每组日志均显示编译 6 个主源文件、22 个测试源文件。四个业务地区 Asia/Shanghai、America/New_York、Asia/Kolkata、Asia/Kathmandu 的 tzdb 均为 2025b，五组一致。

证据来源：用户上传的 EXP-04.zip，包含五份控制台日志、95 份 Surefire XML、95 份文本测试摘要、五份 dumpstream，以及执行前后提交号和工作树状态、Maven/JDK 版本共六份文件。原始归档不提交 Git，用户本地留存。ZIP SHA-256：

`2abb2efcadd1bbb1683f18152c41992c419c433b60abb627b71b83d1b3d10bc7`

| 日志 | SHA-256（ZIP 内原始字节） |
|---|---|
| UTC.log | 61242f1a2545fef59985be8d4a719aaa3a38850c1427064c660e2934086e7538 |
| Asia-Shanghai.log | 558e8468d4906ef8defbb402a365cfb3ef2c5b1383ca56fdc57bc7c0ee514b92 |
| America-New_York.log | 64a0b266854f499cf78103d304941aeb144d87e72a7daa518d33b0d24a0af7d3 |
| Europe-London.log | 888abc1d3baa6f356fa7b2202f4931132f5ac1801c36cce1a7e118578876c728 |
| Asia-Kolkata.log | d8c8542c7a9e4ac832c4c06d412a9322f23edfa29795c6f4e4801eea177896d1 |

commit.txt 与 commit-after.txt 均为上述被测提交；git-status.txt 与 git-status-after.txt 均仅显示 `?? ../local-reports/`。这支持前后代码状态一致，不是运行全过程未被改动的独立证明。未将本报告提交当作被测代码。

## 3. 执行矩阵

在 java-lab 中分别运行 mvn clean test "-Duser.timezone=<zone>"，按 EXP-04 第 7 节归档。每组实际 JVM zone、预期 zone 在日志与全部 XML 的 user.timezone、lab.expectedTimeZone 属性中均一致。95 份 XML 的 java.runtime.version 均为 25.0.2+10-LTS。

| JVM 默认时区 | 新增通过 | 回归通过 | 总数 | 失败/错误/跳过 | Maven 耗时 | Finished at |
|---|---:|---:|---:|---|---|---|
| UTC | 15 | 30 | 45 | 0/0/0 | 2.915s | 2026-12-12T15:34:28Z |
| Asia/Shanghai | 15 | 30 | 45 | 0/0/0 | 2.762s | 2026-12-12T23:34:33+08:00 |
| America/New_York | 15 | 30 | 45 | 0/0/0 | 2.766s | 2026-12-12T10:34:37-05:00 |
| Europe/London | 15 | 30 | 45 | 0/0/0 | 2.719s | 2026-12-12T15:34:41Z |
| Asia/Kolkata | 15 | 30 | 45 | 0/0/0 | 2.488s | 2026-12-12T21:04:45+05:30 |
| 合计 | 75 | 150 | 225 | 0/0/0 | — | — |

全部 BUILD SUCCESS。每组 19 个测试类、45 个不同的 (classname, method) 组合，五组组合完全一致，逐个 XML testcase 均无 failure/error/skipped。15 个新增方法的实际名称符合方案 6.1；DateBoundaryTest 5、LeapYearBoundaryTest 2、DaylightSavingBoundaryTest 6、FractionalOffsetBoundaryTest 2。原 15 个测试类及 30 个方法全部回归（A01～A07 含环境校验 14，A08～A16 16）。225 为执行次数，不是独立方法数。构建耗时不作为性能结论。

## 4. 输出与回归比较

程序从五份控制台日志及各组 19 份 XML 的 testcase/system-out 提取 RESULT、CONTROL 行，保留重复项作多重集合比较。各组 XML 与控制台完全一致。每组新增输出键无重复，共 165 个，符合方案清单；以下数量及独立预期均通过。

| 实验 | 每组新增方法 | 五组通过次数 | 每组 RESULT | 每组 CONTROL |
|---|---:|---:|---:|---:|
| A23 | 2 | 10 | 19 | 2 |
| A24 | 2 | 10 | 13 | 5 |
| A25 | 1 | 5 | 12 | 1 |
| A26 | 2 | 10 | 12 | 11 |
| A27 | 3 | 15 | 20 | 14 |
| A28 | 3 | 15 | 21 | 14 |
| A29 | 2 | 10 | 17 | 4 |
| 合计 | 15 | 75 | 114 | 51 |

五组新增 RESULT 排序后完整列表相等（570 行）；旧 A08～A16 每组 39 个 RESULT 亦相等，逐字段核对 RPT-02 第 5 节全部一致（195 行）。合计每组 153 个 RESULT、五组 765 行，无跨环境差异。新增 CONTROL 每组 51 行（255 行），其中 47 项在五组一致，另四项只在上海 JVM 与其他四组不同，符合预期。旧 CONTROL 真实耗时及环境相关对照不要求相等，原有测试断言均通过。

## 5. 实际业务结果及对照

以下为五组共同的实际 RESULT，另标明 CONTROL；时间点后缀 Z 表示 UTC。区间均为左闭右开，全部指定起止前后 1ns 的 membership、相邻区间连续性和 Clock zone 解耦断言通过。

### A23：跨日

上海业务午夜 2027-01-01T16:00:00Z 前 1ns 的业务日期为 2027-01-01，到达该点为 2027-01-02。

| 区间 | 起点（含） | 终点（不含） | duration |
|---|---|---|---|
| 1 月 1 日 | 2026-12-31T16:00:00Z | 2027-01-01T16:00:00Z | PT24H |
| 1 月 2 日 | 2027-01-01T16:00:00Z | 2027-01-02T16:00:00Z | PT24H |

订单 createdAt=2027-01-01T15:45:00Z、expiredAt=2027-01-01T16:15:00Z；createdLocal=2027-01-01T23:45、expiredLocal=2027-01-02T00:15，偏移均 +08:00，validity=PT30M。截止前 1ns/截止/截止后 1ns 的未支付过期结果依次 false/true/true；午夜支付结算日为 2027-01-02。截止前 1ns 可支付、截止时拒绝支付、已支付不判过期断言通过。

### A24：跨月

2027-01-31T16:00:00Z 前 1ns 与该点的业务日期分别为 2027-01-31、2027-02-01；对应 YearMonth 2027-01、2027-02。

| 月份 | 起点（含） | 终点（不含） | duration |
|---|---|---|---|
| 2027-01 | 2026-12-31T16:00:00Z | 2027-01-31T16:00:00Z | PT744H |
| 2027-02 | 2027-01-31T16:00:00Z | 2027-02-28T16:00:00Z | PT672H |
| 2027-04 | 2027-03-31T16:00:00Z | 2027-04-30T16:00:00Z | PT720H |

CONTROL：1 月起点加固定 30 天实际为 2027-01-30T16:00:00Z，比正确结束早一天。2027-01-31 加一个月为 2027-02-28；加 30 天为 2027-03-02；连续两次加一个月为 2027-03-28，一次加两个月为 2027-03-31。后两种不是等价运算。上述是 API 行为，不直接确定续期业务政策。

### A25：跨年

上海 2026-12-31T16:00:00Z 前 1ns 与该点的日期为 2026-12-31、2027-01-01；年份为 2026、2027。基准 2026-12-31T17:30:00Z 的业务日期及年份为 2027-01-01、2027。

| 年份 | 起点（含） | 终点（不含） | duration |
|---|---|---|---|
| 2026 | 2025-12-31T16:00:00Z | 2026-12-31T16:00:00Z | PT8760H |
| 2027 | 2026-12-31T16:00:00Z | 2027-12-31T16:00:00Z | PT8760H |

年初日、月、年共享起点的断言通过。CONTROL：按 UTC 日期判断该午夜边界的年份为 2026，五组都相同但都不符合上海业务规则，说明一致性不能替代正确性。

### A26：闰年与二月

| 区间 | 起点（含） | 终点（不含） | duration |
|---|---|---|---|
| 2023-02 | 2023-01-31T16:00:00Z | 2023-02-28T16:00:00Z | PT672H |
| 2024-02 | 2024-01-31T16:00:00Z | 2024-02-29T16:00:00Z | PT696H |
| 2024-02-29 | 2024-02-28T16:00:00Z | 2024-02-29T16:00:00Z | PT24H |
| 2024 年 | 2023-12-31T16:00:00Z | 2024-12-31T16:00:00Z | PT8784H |

闰日归入二月及相邻三月衔接断言通过。CONTROL：2024-02-28 加一天为 2024-02-29，再加一天为 2024-03-01；2023-02-28 加一天为 2023-03-01；2024-02-29 加一年为 2025-02-28。2000/2024/2023/2100 的 isLeap 依次 true/true/false/false。2023-02-29 和 2100-02-29 均捕获 DateTimeException。固定 365 天的错误年结束为 2024-12-30T16:00:00Z。

### A27、A28：DST 自然日、订单及预约

纽约业务时区实际结果：

| 字段/场景 | A27：2026-03-08（gap） | A28：2026-11-01（overlap） |
|---|---|---|
| dayStart | 2026-03-08T05:00:00Z | 2026-11-01T04:00:00Z |
| dayEndExclusive | 2026-03-09T04:00:00Z | 2026-11-02T05:00:00Z |
| dayDuration | PT23H | PT25H |
| createdAt | 2026-03-08T06:45:00Z | 2026-11-01T05:45:00Z |
| expiredAt | 2026-03-08T07:15:00Z | 2026-11-01T06:15:00Z |
| createdLocal | 2026-03-08T01:45 | 2026-11-01T01:45 |
| expiredLocal | 2026-03-08T03:15 | 2026-11-01T01:15 |
| createdOffset | -05:00 | -04:00 |
| expiredOffset | -04:00 | -05:00 |
| validity | PT30M | PT30M |
| beforeDeadline/atDeadline/afterDeadline | false/true/true | false/true/true |

前后自然日区间连续、支付边界及已支付状态断言通过。A27 在 2026-03-08T06:59:59.999999999Z 的当地时间为 01:59:59.999999999（-05:00），下一纳秒为 03:00（-04:00）。当地 01:30、03:30 合法预约分别返回 2026-03-08T06:30:00Z、2026-03-08T07:30:00Z；02:30 实际捕获 IllegalArgumentException。

A28 两个事件 2026-11-01T05:30:00Z、2026-11-01T06:30:00Z 均映射至 2026-11-01T01:30，偏移分别 -04:00、-05:00；真实间隔 PT1H，均包含于当天区间（true/true）；未消歧的 01:30 预约捕获 IllegalArgumentException。

全部 DST CONTROL 如下（同一日期下省略重复日期时明确为该切换日）：

| 对照 | A27 | A28 |
|---|---|---|
| validOffsets | [] | [-04:00, -05:00] |
| atZone 默认行为 | 调整至 03:30 -04:00，07:30Z | 默认 -04:00，05:30Z |
| ofStrict | -05:00/-04:00 均 DateTimeException | -04:00 得 05:30Z；-05:00 得 06:30Z；-06:00 拒绝 DateTimeException |
| fixed24HourEnd | 2026-03-09T05:00:00Z | 2026-11-02T04:00:00Z |
| localElapsed（订单） | PT1H30M | PT-30M |
| plusPeriodLocal（前一日当地 12:00 起） | 2026-03-08T12:00-04:00[America/New_York] | 2026-11-01T12:00-05:00[America/New_York] |
| plusPeriodInstant | 2026-03-08T16:00:00Z | 2026-11-01T17:00:00Z |
| periodElapsed | PT23H | PT25H |
| plusDurationLocal | 2026-03-08T13:00-04:00[America/New_York] | 2026-11-01T11:00-05:00[America/New_York] |
| plusDurationInstant | 2026-03-08T17:00:00Z | 2026-11-01T16:00:00Z |
| durationElapsed | PT24H | PT24H |

固定 24 小时的结束在 gap 晚一小时、overlap 早一小时；直接相减当地时钟可能得到 90 分钟甚至负 30 分钟，而订单实际有效期均为 30 分钟。原生自动调整与现有严格业务预约策略不同。显式合法偏移的解析能力已验证，但未改变 AppointmentTimeService 的拒绝策略。

### A29：非整小时业务时区

固定 Instant 为 2026-12-31T18:20:00Z。

| 字段 | Asia/Kolkata | Asia/Kathmandu |
|---|---|---|
| offset | +05:30 | +05:45 |
| local | 2026-12-31T23:50 | 2027-01-01T00:05 |
| date | 2026-12-31 | 2027-01-01 |
| dayStart | 2026-12-30T18:30:00Z | 2026-12-31T18:15:00Z |
| dayEndExclusive | 2026-12-31T18:30:00Z | 2027-01-01T18:15:00Z |
| dayDuration | PT24H | PT24H |
| appointment | 2027-01-01T03:30:00Z | 2027-01-01T03:15:00Z |
| roundTrip | 2027-01-01T09:00 | 2027-01-01T09:00 |

appointmentDifference=PT15M。五种 JVM 均执行两种业务时区，Clock zone 切换断言通过。将 Kathmandu 截断为 +05:00 的错误对照实际为 2026-12-31T23:20、2026-12-31，归错日期。

### 环境相关 CONTROL

| JVM 默认时区 | A23 defaultDate | A29 defaultDate | 两项 defaultDateMatchesBusiness |
|---|---|---|---|
| UTC | 2027-01-01 | 2026-12-31 | false |
| Asia/Shanghai | 2027-01-02 | 2027-01-01 | true |
| America/New_York | 2027-01-01 | 2026-12-31 | false |
| Europe/London | 2027-01-01 | 2026-12-31 | false |
| Asia/Kolkata | 2027-01-01 | 2026-12-31 | false |

A29 的上海结果只是日期碰巧相同，不能据此认为上海与 Kathmandu 的当地时间、自然日区间相同。A23/A29 两种错误日期计算均按方案判定。

## 6. 验收结论

| 验收项 | 结果 | 依据 |
|---|---|---|
| AC-EXP04-01 | 通过 | 15 个新方法实际执行，五组 JVM 及业务地区 tzdb 符合预期 |
| AC-EXP04-02 | 通过 | A23 日期、区间、过期、结算 |
| AC-EXP04-03 | 通过 | A24/A25 自然月/年与归属 |
| AC-EXP04-04 | 通过 | A26 闰日及 366 天，非法日期 |
| AC-EXP04-05 | 通过 | A27 gap 拒绝、23 小时自然日及有效期 |
| AC-EXP04-06 | 通过 | A28 overlap 拒绝、两个真实时间点、25 小时日及有效期 |
| AC-EXP04-07 | 通过 | A29 半小时与 45 分钟业务偏移 |
| AC-EXP04-08 | 通过 | 每组 51 个新增 CONTROL 符合预期 |
| AC-EXP04-09 | 通过 | 225/225，逐方法 XML 核对；回归 150/150 |
| AC-EXP04-10 | 通过 | 新 114、旧 39 个 RESULT 每组一致且符合预期 |
| AC-EXP04-11 | 通过（当前证据范围） | 前后 HEAD、状态、环境、完整日志、XML、哈希；未修改生产代码或 POM |

## 7. 阶段性工程发现

- 自然日、自然月、自然年应使用业务地区的日历边界，不用固定 24 小时、30 天或 365 天代替。相邻左闭右开区间可避免边界重复统计。
- 固定有效期使用真实时间点加 Duration；日历周期用当地日历规则计算，两者是不同业务语义。
- LocalDateTime 与地区 ZoneId 的映射可能不唯一；默认 atZone 会调整 gap 或选择 overlap 的较早偏移，业务接受策略应明确。当前实验采用拒绝策略，显式偏移方案为技术对照，非唯一业务规范。
- 地区偏移可能包含分钟；按整小时截断可能影响日期、月、年、结算归属。地区时区不能一概替换为固定偏移。
- 错误结果也可能跨环境一致或仅在某环境碰巧正确；必须保留独立预期和反面对照。

以上为实际样本支持的阶段性研究结论，尚不是全项目最终规范。

## 8. 警告与限制

- 五组均有 Guice 5.1.0 调用 Unsafe 的弃用警告、Surefire user.timezone 重复配置警告（原 POM 未变）。实际时区断言通过，本轮不单独修改配置。
- 五份 dumpstream 均记录 Boot Manifest-JAR contains absolute paths in classpath、'other' has different root，并提示 jdk.net.URLClassPath.disableClassPathURLCheck。95 份 XML、控制台结果及输出完整一致，未观察到测试失败；不据此断定任何平台均无影响，也未采纳该 JVM 选项。后续自动化阶段应记录和评估该警告。
- 只验证 Windows 11、JDK 25.0.2、tzdb 2025b、所选样本；编译目标 21 不代表已验证 Java 21 运行时。未覆盖所有历史/未来时区规则、跳过整日、非一小时 DST 切换、系统时钟回拨、闰秒。
- 未改变 Spring Boot 工程，也未测试 Spring Cron 在 DST 切换处的实际触发行为、调度线程或网络；不宣称这些已验收。EXP-05 综合回归两个工程。
- 没有执行无显式时区的完整矩阵或其他 JVM 时区，也没有引入数据库、容器及其他系统。原始日志/报告继续由用户留存，前后状态仅为快照，未独立验证运行全过程或完整传递依赖。

## 9. 后续

A23～A29 通过，OBJ-01-A 正式验收 29/34 项；A30～A34 尚未验证。下一步 AI 设计 EXP-05（多 JVM 自动执行、正/反面结果验证、跨环境比较、自动化报告及两工程综合回归），经阶段确认实现后由用户执行。OBJ-01-A 整体验收完成前不进入 OBJ-01-B。
