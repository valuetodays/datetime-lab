# RPT-03：Spring Boot 框架时间处理实验报告

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 报告编号 | RPT-03 |
| 关联实验 | [EXP-03](../experiments/EXP-03-spring-boot-time.md) |
| 关联目标 | [OBJ-01-A](../objectives/OBJ-01-A-java-application.md) |
| 前置报告 | [RPT-01](RPT-01-java-native-time.md)、[RPT-02](RPT-02-java-business-time.md) |
| 覆盖范围 | A17～A22 |
| 实验日期 | 2026-12-12 |
| 被测提交 | [e75e79b8410ac7b0bbd91b245c8d80ddd2e4798d](https://github.com/valuetodays/datetime-lab/commit/e75e79b8410ac7b0bbd91b245c8d80ddd2e4798d) |
| 验收 | 指定五种 JVM 时区矩阵通过 |

## 2. 实验环境与证据

| 项目 | 实际值 |
|---|---|
| 操作系统 | Windows 11 amd64 |
| JDK | Eclipse Adoptium 25.0.2+10-LTS |
| 编译目标 | Java 21 |
| Maven | 3.9.11（3e54c93a704957b63ee3494413a2b544fd3d825b） |
| Compiler / Surefire | 3.14.1 / 3.5.2 |
| Spring Boot | 3.5.16 |
| Spring Framework | 6.2.19 |
| Jackson / JSR310 | 2.21.4 / 2.21.4 |
| Locale / tzdb | zh_CN / 2025b |
| TZ 环境变量 | null |
| 契约 mapper 时区 | UTC |

证据为用户提交的五份正式运行控制台日志及 commit.txt、git-status.txt、maven-version.txt。commit.txt 明确记录上述提交；git-status.txt 只有 `?? ../local-reports/`，未显示已跟踪文件修改。这是运行前状态快照，不是对运行全过程工作树的独立证明。之后的 b9c1e44 为纯文档交接提交，不属于本次被测版本。五组均编译 7 个主源文件、11 个测试源文件。未引入外部中间件。

原始日志保留在用户本地，不入库。以下 SHA-256 为本次上传日志原始字节计算值（上传文件名含 (1) 后缀）：

| 文件 | SHA-256 |
|---|---|
| UTC(1).log | 20435ce311c2fec169d41396519cd7ec94250e9ab06d4b3e9023b4373c023ff1 |
| Asia-Shanghai(1).log | f202589953e759e7e1928c1400416eb01212c9ec23447bd42d6b675f3a322e10 |
| America-New_York(1).log | b738bb9cd8e615f60078b9fff8bee8518cb2f5d3d5411577b299815c771cb13f |
| Europe-London(1).log | d2325b80887c33d17b60b67f051d28a67acc21f1e4d466fe0d40f2b2b538c2e7 |
| Asia-Kolkata(1).log | dced528684beb1ed7fdf7578ecf938014e91fbbc9693a2702f8d0fc001a9434b |

Surefire XML 与完整依赖树未提交给 AI，本报告依据控制台及三份环境证据。执行方式见 EXP-03，第 8 节。

## 3. 首次失败及修复

2026-12-12 UTC 首次执行（对应 1b33c4d，按交付顺序关联）15 个测试，13 通过、0 failures、2 errors，BUILD FAILURE。DefaultCronTest 和 ExplicitCronTest 中的实际注册测试均在 RecordingScheduler.schedule 抛出 Expected a scheduled method registration。其余测试（包括直接 CronTrigger 计算）通过。

Spring Framework 6.2.19 的 Task 将原始任务包装为 OutcomeTrackingRunnable；原测试错误地要求 Runnable 直接为 ScheduledMethodRunnable。修复提交 e75e79b 根据框架保留的完整方法标识匹配两个任务，校验实际 CronTrigger 类型及表达式，不依赖注册顺序、不反射解包、不执行任务，也未改变业务代码或时间断言。

修复后用户执行完整 UTC 回归（a(2).log）：15/15，BUILD SUCCESS，5.020s，结束于 2026-12-12T23:02:33+08:00。实际捕获 Task$OutcomeTrackingRunnable 与两个 Cron 表达式；所有断言通过。该轮及首次失败不计入正式矩阵。识别方式依赖固定 Spring 版本，升级须重新验证。详细源码引用见 EXP-03 第 12 节。

## 4. 正式执行矩阵

在 spring-boot-lab 分别执行 mvn clean test "-Dlab.timezone=<zone>"。每组独立 Surefire JVM，实际时区与预期相同。

| JVM 时区 | 测试数 | 失败/错误/跳过 | 耗时 | Finished at（Maven 进程） |
|---|---:|---|---:|---|
| UTC | 15 | 0/0/0 | 5.817s | 2026-12-12T23:04:14+08:00 |
| Asia/Shanghai | 15 | 0/0/0 | 5.354s | 2026-12-12T23:04:21+08:00 |
| America/New_York | 15 | 0/0/0 | 6.267s | 2026-12-12T23:04:29+08:00 |
| Europe/London | 15 | 0/0/0 | 6.287s | 2026-12-12T23:04:36+08:00 |
| Asia/Kolkata | 15 | 0/0/0 | 6.232s | 2026-12-12T23:04:44+08:00 |
| 合计 | 75 | 0/0/0 | — | — |

全部 BUILD SUCCESS。15 个独立测试方法各执行五次；其中 1 个环境测试，14 个实验测试。旧 java-lab 未修改且本轮未执行，不计入本轮数量。构建耗时不用于性能结论。Maven Finished at 始终为 +08:00，而 Spring 应用日志随测试 JVM 时区变化；两者属于不同进程，不是时区失效。

## 5. 跨环境输出比较

程序从五份完整日志提取 A17～A22 的 RESULT 行，排序后比较完整列表，保留重复项。每组 45 行，五组完全一致，共 225 行、0 差异。全部独立预期断言通过。CONTROL 亦按多重集合比较：除 A21 schedulerDefaultZone、defaultNext、registeredDefaultNext 和 A20 defaultLocalEvent 的预期变化外，其余 CONTROL 行均一致。日志时间、进程号、耗时等不作为业务字段比较。

| 实验 | 每组测试数 | 五组通过 | 每组 RESULT |
|---|---:|---:|---:|
| A17 | 2 | 10 | 6 |
| A18 | 3 | 15 | 11 |
| A19 | 3 | 15 | 13 |
| A20 | 2 | 10 | 8 |
| A21 | 2 | 10 | 2 |
| A22 | 2 | 10 | 5 |
| 环境校验 | 1 | 5 | 0 |
| 合计 | 15 | 75 | 45 |

## 6. 分项实际结果

固定基准：T0=2026-12-31T17:30:00Z，Tn=2026-12-31T17:30:00.123456789Z；业务时区 Asia/Shanghai。

### A17：Jackson 序列化

五组默认 mapper 的上下文时区均为 UTC；WRITE_DATES_AS_TIMESTAMPS=false，WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS=true，WRITE_DATES_WITH_CONTEXT_TIME_ZONE=true，WRITE_DATES_WITH_ZONE_ID=false。

| 类型 | 默认 mapper 实际文本值 | 正式契约实际文本值 |
|---|---|---|
| Instant | 2026-12-31T17:30:00.123456789Z | 同左 |
| Date | 2026-12-31T17:30:00.123+00:00 | 同左（CONTROL） |
| Timestamp | 2026-12-31T17:30:00.123+00:00 | 同左（CONTROL） |
| LocalDateTime | 2027-01-01T01:30:00.123456789 | 同左 |
| LocalDate | 2027-01-01 | 同左 |
| LocalTime | 01:30:00.123456789 | 同左 |
| OffsetDateTime | 2027-01-01T01:30:00.123456789+08:00 | 同左 |
| ZonedDateTime | 2027-01-01T01:30:00.123456789+08:00 | 2027-01-01T01:30:00.123456789+08:00[Asia/Shanghai] |

所有为 JSON 字符串的内容（省略引号）。Date 与 Timestamp 作为 legacy CONTROL 而非正式事件类型；纳秒 Timestamp 经本次默认 Jackson 序列化仅保留毫秒。

同一 OffsetDateTime 和 ZonedDateTime 样本在不同上下文的实际序列化（ZONE_ID=false、CONTEXT_TIME_ZONE=true）：

| 上下文 | 两种类型共同输出 |
|---|---|
| 未显式设置（默认 ID 为 UTC） | 2027-01-01T01:30:00.123456789+08:00 |
| 显式 UTC | 2026-12-31T17:30:00.123456789Z |
| 显式 Asia/Shanghai | 2027-01-01T01:30:00.123456789+08:00 |
| 显式 America/New_York | 2026-12-31T12:30:00.123456789-05:00 |

默认上下文 ID 与显式 UTC 一样，但序列化表现不同。不能仅凭 mapper.getTimeZone().getID() 判断配置等价。上述变化仍代表同一真实时间点，但地区时区 ID 或原始偏移表达可能丢失。Instant 与显式构造的当地类型在这些对照下保持不变。Date/Timestamp 随显式上下文转换表示。

启用 WRITE_DATES_WITH_ZONE_ID 后，ZonedDateTime 输出带 [Asia/Shanghai]。在默认 mapper 副本禁用 WRITE_DATES_WITH_CONTEXT_TIME_ZONE 后仍保持原 +08:00 偏移；正式 mapper 显式 UTC 且禁用此特性、启用地区 ID，实际保留原偏移和地区 ID。

数字模式（WRITE_DATES_AS_TIMESTAMPS=true）：

| 类型 | 实际 JSON |
|---|---|
| Instant / OffsetDateTime / ZonedDateTime | 1798738200.123456789 |
| Date / Timestamp | 1798738200123 |
| LocalDateTime | [2027,1,1,1,30,0,123456789] |
| LocalDate | [2027,1,1] |
| LocalTime | [1,30,0,123456789] |

Instant 在关闭 WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS 后输出 1798738200123。不能将统一的数字输出特性理解为所有类型使用同一种时间戳单位。

### A18：Jackson 反序列化

默认 ADJUST_DATES_TO_CONTEXT_TIME_ZONE=true，READ_DATE_TIMESTAMPS_AS_NANOSECONDS=true。以带 +08:00 的 OffsetDateTime 和带 [Asia/Shanghai] 的 ZonedDateTime 文本为输入：

| 配置 | OffsetDateTime 实际结果 | ZonedDateTime 实际结果 |
|---|---|---|
| 默认 | 2026-12-31T17:30:00.123456789Z | 同左 |
| 上海上下文 | 2027-01-01T01:30:00.123456789+08:00 | 同左加 [Asia/Shanghai] |
| 纽约上下文 | 2026-12-31T12:30:00.123456789-05:00 | 同左加 [America/New_York] |
| 默认副本禁用 ADJUST | 2027-01-01T01:30:00.123456789+08:00 | 同左加 [Asia/Shanghai] |

这些对象均表示 Tn，但默认配置不保证保留输入的地区 ID 和偏移。正式 mapper 禁用 ADJUST 后，原偏移与地区 ID 的反序列化及往返断言均通过。

正式 11 个 RESULT：

| 字段 | 五组共同实际值 |
|---|---|
| instant | 2026-12-31T17:30:00.123456789Z |
| offset | 2027-01-01T01:30:00.123456789+08:00 |
| zoned | 2027-01-01T01:30:00.123456789+08:00[Asia/Shanghai] |
| localDateTime | 2027-01-01T01:30:00.123456789 |
| localDate | 2027-01-01 |
| localTime | 01:30:00.123456789 |
| legacyDateInstant | 2026-12-31T17:30:00.123Z |
| legacyTimestampInstant | 2026-12-31T17:30:00.123Z |
| seconds | 2026-12-31T17:30:00Z |
| decimalSeconds | 2026-12-31T17:30:00.123456789Z |
| milliseconds | 2026-12-31T17:30:00.123Z |

数字输入分别为 1798738200（秒模式）、1798738200.123456789（小数秒）、1798738200123（明确毫秒模式），单位由契约与配置确定，不猜测位数。

默认原生 Instant 解析拒绝无偏移输入 2027-01-01T01:30:00、非法日期 2027-02-30T00:00:00Z、not-a-time；ZonedDateTime 拒绝 Invalid/Zone。均为 InvalidFormatException。这只证明已测试输入，不代表所有非法输入均会自动被拒绝。

### A19：REST API 请求参数

使用真实 WebApplicationContext、MockMvc、Controller、MVC 转换器和 JSON message converter。严格事件接口使用字符串边界 DTO 加明确偏移解析；日期使用 MVC 强类型绑定。

| 正式 RESULT | 五组共同实际值 |
|---|---|
| queryUtc | 2026-12-31T17:30:00Z |
| queryOffset | 2026-12-31T17:30:00Z |
| jsonOffset | 2026-12-31T17:30:00.123456789Z |
| dateQuery | 2027-01-01 |
| appointmentInstant | 2027-01-01T01:00:00Z |
| appointmentLocal | 2027-01-01T09:00:00 |
| appointmentZone | Asia/Shanghai |
| missingOffsetQuery | 400:INVALID_TIME_INPUT |
| invalidDateQuery | 400:INVALID_TIME_INPUT |
| missingOffsetJson | 400:INVALID_TIME_INPUT |
| invalidEventJson | 400:INVALID_TIME_INPUT |
| missingAppointmentZone | 400:INVALID_TIME_INPUT |
| invalidAppointmentZone | 400:INVALID_TIME_INPUT |

合法请求的状态 200 及 JSON 类型断言通过。三个原生 MVC/JSON 对照：path 日期为 2027-01-01，OffsetDateTime query 与 JSON 均为 Tn；明确改业务预约时区为 UTC 则得到 2027-01-01T09:00:00Z。这是业务输入变化而不是环境污染。

### A20：REST API 响应

| 正式 RESULT | 五组共同实际值 |
|---|---|
| orderId | ORDER-001 |
| createdAt | 2026-12-31T17:30:00Z |
| expiredAt | 2026-12-31T18:00:00Z |
| businessDate | 2027-01-01 |
| businessZone | Asia/Shanghai |
| reportStart | 2026-12-31T16:00:00Z |
| reportEndExclusive | 2027-01-01T16:00:00Z |
| nanoEvent | 2026-12-31T17:30:00.123456789Z |

反面对照 Controller 将 T0 转为 JVM 当地 LocalDateTime 再输出无偏移事件字符串。实际结果：

| JVM 时区 | defaultLocalEvent |
|---|---|
| UTC | 2026-12-31T17:30:00 |
| Asia/Shanghai | 2027-01-01T01:30:00 |
| America/New_York | 2026-12-31T12:30:00 |
| Europe/London | 2026-12-31T17:30:00 |
| Asia/Kolkata | 2026-12-31T23:00:00 |

五组均不能被 Instant.parse 直接解释为约定的事件时间点；即使 UTC 与伦敦的文本看似正确，仍然缺少偏移语义。对照只在测试配置中注册。

### A21：默认 Cron 调度

Cron：0 0 9 * * *，固定参考时间 T0。直接 CronTrigger 和真实 @Scheduled 注册捕获的默认 Trigger 实际结果相同。

| JVM 时区（同时为 scheduler Clock zone） | defaultNext / registeredDefaultNext | 固定 scheduler Clock 为 UTC |
|---|---|---|
| UTC | 2027-01-01T09:00:00Z | 2027-01-01T09:00:00Z |
| Asia/Shanghai | 2027-01-01T01:00:00Z | 2027-01-01T09:00:00Z |
| America/New_York | 2027-01-01T14:00:00Z | 2027-01-01T09:00:00Z |
| Europe/London | 2027-01-01T09:00:00Z | 2027-01-01T09:00:00Z |
| Asia/Kolkata | 2027-01-01T03:30:00Z | 2027-01-01T09:00:00Z |

两项 RESULT schedulerUtcNext、registeredSchedulerUtcNext 均为 2027-01-01T09:00:00Z。未显式设置 Cron zone 时，本次 Spring Trigger 按上下文的调度 Clock zone 计算；若 Clock zone 恰好跟随 JVM，则随环境变化。不能笼统说所有未配置 zone 的任务必然直接读取 JVM 默认时区。

### A22：显式业务时区 Cron

| 正式 RESULT | 五组共同实际值 |
|---|---|
| first | 2027-01-01T01:00:00Z |
| second | 2027-01-02T01:00:00Z |
| firstLocal | 2027-01-01T09:00+08:00[Asia/Shanghai] |
| registeredFirst | 2027-01-01T01:00:00Z |
| registeredSecond | 2027-01-02T01:00:00Z |

明确改为 UTC 业务 zone 时，对照值为 2027-01-01T09:00:00Z。五组日志均确认真实注解注册的两个任务、Task$OutcomeTrackingRunnable 类型、Cron 表达式 0 0 9 * * *。切换 scheduler Clock zone 时显式上海计划仍一致，第二次执行以第一次准时完成的模拟 context 计算。这里验证计划时间及真实注册链，不执行真实任务线程。

## 7. 验收清单

| 编号 | 结果 | 依据 |
|---|---|---|
| AC-EXP03-01 | 通过 | 独立 Maven 工程、固定 Boot 版本及实际版本记录 |
| AC-EXP03-02 | 通过 | 五组 JVM 环境校验通过 |
| AC-EXP03-03 | 通过 | A17/A18 观察、独立预期及精度/单位断言 |
| AC-EXP03-04 | 通过 | A19 实际 MVC/JSON 请求及六种非法输入 |
| AC-EXP03-05 | 通过 | A20 实际 MockMvc 响应字段与纳秒断言 |
| AC-EXP03-06 | 通过 | A21 默认随调度 Clock zone 变化，UTC Clock 对照一致 |
| AC-EXP03-07 | 通过 | A22 显式上海计划时间一致且正确 |
| AC-EXP03-08 | 通过 | 两个实际 @Scheduled 注册及 Trigger 类型、表达式、计划断言 |
| AC-EXP03-09 | 通过 | 五组各 45 个 RESULT 一致，CONTROL 预期差异 |
| AC-EXP03-10 | 通过（当前证据范围） | 提交、状态、Maven/运行版本、命令、日志及哈希；无外部中间件 |

## 8. 初步工程结论

1. JVM 默认时区、业务 ZoneId、Jackson 上下文时区及 scheduler Clock zone 是不同配置维度；必须明确各自职责。
2. 时间点正确不等于传输语义完整。OffsetDateTime/ZonedDateTime 可能在保持同一 Instant 时丢失原偏移表达或地区 ID；Timestamp 可能在序列化后损失精度。
3. mapper 的时区 ID 相同不保证配置行为相同。显式 UTC 与默认 UTC 在本样本存在差异，应验证实际序列化配置。
4. API 事件时间采用明确的时间点契约，业务自然日与预约当地时间分别建模。拒绝缺少必要时区信息的输入。
5. 自然日统计应保留明确的业务时区与左闭右开区间；框架传输后仍须验证边界。
6. 定时任务若表达业务当地时间，应明确指定相应业务时区；调度 Clock 决定默认 Trigger 的时间解释。
7. 不仅验证 Java 业务层，也验证真实框架入口及出口。以上为当前版本、配置及样本的研究结论，尚非最终规范。

## 9. 限制和后续

- 五组仍存在 Guice Unsafe 弃用、Mockito 自附加/Byte Buddy 动态 agent 和 JVM class sharing 等警告，未造成失败。新 POM 的 lab.timezone 与 user.timezone 分离，本轮未观察到旧 Surefire 重复配置警告。
- 仅验证 JDK 25.0.2 与指定 Boot 3.5.16/Jackson 2.21.4、Windows、tzdb；Java 21 运行时、Boot 4/Jackson 3、其他平台未验证。
- DEFAULT 使用独立 Boot Jackson 自动配置 context，变体使用 mapper 副本；本轮并未穷举 spring.jackson.* 外部属性绑定与自定义器优先级。正式契约通过实际 Boot mapper 与 MVC 链验证。
- MockMvc 不涉及真实网络、外部客户端、代理与 URL 编码端到端传输；不宣称已覆盖所有 JSON 非法输入或所有请求格式。
- 仅验证固定参考时间下的调度注册与计划时间，不验证实际执行时延、并发、补偿或 DST 切换日。
- 原日志及 XML 未入库；原始字节哈希与用户提交的环境证据支持复核，未独立核验全部传递依赖或运行期间代码状态。
- 未执行不传时区参数的完整测试、其他 JVM 时区及业务时区的完整交叉矩阵。EXP-01/02 本轮未回归；在综合验收阶段另行执行。

EXP-03 在指定矩阵和样本下通过。OBJ-01-A 已完成 A01～A22，尚待 A23～A29 时间边界条件和 A30～A34 自动化综合验收。

下一步：设计 EXP-04 时间边界条件实验，重点跨日、跨月、跨年、闰年、DST 缺失及重复当地时间、非整小时时区。先设计再实现，不提前引入 MySQL。
