# EXP-03：Spring Boot 框架时间处理实验

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 实验编号 | EXP-03 |
| 实验名称 | Spring Boot 框架时间处理实验 |
| 关联目标 | [OBJ-01-A](../objectives/OBJ-01-A-java-application.md) |
| 前置实验 | [EXP-01 / RPT-01](../reports/RPT-01-java-native-time.md)、[EXP-02 / RPT-02](../reports/RPT-02-java-business-time.md) |
| 覆盖实验项 | A17～A22 |
| 实验工程 | spring-boot-lab |
| 状态 | 五种指定 JVM 时区矩阵通过（75/75） |
| 实验报告 | [RPT-03](../reports/RPT-03-spring-boot-time.md) |

## 2. 实验目的

EXP-01 已验证 Java 原生时间 API 的时区行为；EXP-02 已验证纯 Java 业务代码在五种 JVM 时区下能够得到正确且一致的结果。

引入 Spring Boot 后，数据需要经过 JSON 序列化、反序列化、HTTP 参数绑定、响应转换及任务调度。这些环节可能存在独立的时间处理配置，即使业务层正确，也不代表整个应用的时间契约正确。

本实验研究：

- Jackson 如何解释、输出不同语义的 Java 时间类型；
- Spring MVC 的请求参数转换与 JSON 请求体转换是否遵循相同规则；
- HTTP 响应中的时间是否符合明确的接口契约；
- Spring Scheduling 在未指定时区及显式指定时区时，如何计算计划执行时间；
- 在固定业务输入和应用配置的情况下，改变 JVM 默认时区，接口语义及显式业务调度结果是否正确且一致。

区分探索性观察与正式业务验收：默认行为可以按预期变化，明确契约的确定性业务结果不得随 JVM 默认时区变化。不能用五份相同的错误结果证明正确性。

## 3. 工程范围及技术选型

- 创建独立 Maven 工程 `spring-boot-lab`，无根父 POM，不修改 `java-lab` 依赖或代码。
- 固定 Spring Boot 3.5.16、Spring Framework 6.2.x、Jackson 2.x（具体依赖版本由 Boot BOM 管理，执行时记录实际解析版本）。
- Java 编译目标 21，优先沿用 JDK 25.0.2+10-LTS、Windows 11、tzdb 2025b、Locale zh_CN。
- 使用 spring-boot-starter-web、spring-boot-starter-test、JUnit 5、Spring MVC MockMvc；调度使用 Spring Context 已提供的能力，不额外引入 Quartz。
- Spring Boot 3.5.16 是该分支最后一个 OSS 发行版，本次选择它作为可重复的 Jackson 2 实验基线，并非新生产系统的版本推荐。Spring Boot 4 / Jackson 3 的行为需另立实验。
- 不引入数据库、JDBC、MyBatis、Redis、消息队列、Docker 或第三方服务。
- 独立工程以 EXP-02 已定义的时间契约为输入，不通过复制全部业务模型或依赖本地安装的 java-lab JAR 建立隐式构建依赖。

## 4. 控制变量与配置维度

### 4.1 五种 JVM 默认时区

UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata。

使用独立 Surefire 测试 JVM；禁止在同一个测试 JVM 内通过 TimeZone.setDefault 模拟环境切换。验证 user.timezone、ZoneId.systemDefault()、实际 JDK 及 tzdb。

### 4.2 需要分别观察的配置

| 配置维度 | 含义 |
|---|---|
| JVM 默认时区 | 运行环境变量 |
| Clock | 业务当前真实时间点来源；其 zone 不等于业务时区 |
| 业务 ZoneId | 业务日期及当地时间解释规则 |
| Jackson 上下文时区 | JSON 编解码上下文 |
| Spring MVC 格式化及转换器 | query/path/form 等请求参数的转换规则 |
| TaskScheduler Clock 时区 | 未显式指定 Cron zone 时的调度时间解释来源 |
| Cron 显式 zone | 某个计划任务的业务日历时区 |

这些配置可能相同，也可能不同，不得认为设置其中一项就自动设置其余各项。

### 4.3 实验配置分组

| 配置组 | Jackson | 调度 |
|---|---|---|
| DEFAULT（探索性） | Boot 自动配置；不主动设定 mapper 时区及日期特性 | scheduler clock zone 取 JVM 默认时区 |
| CONTRACT（正式验收） | 明确文本格式、UTC 上下文、偏移保留策略及严格输入契约 | 显式业务时区 Asia/Shanghai |
| VARIANT（单变量对照） | 上下文时区改为上海或纽约；分别切换特性 | 固定调度器 Clock zone 为 UTC，另验证显式 zone |

每次只调整一个关注配置，记录默认值与实际生效值。DEFAULT 与 VARIANT 的输出不纳入 CONTRACT 的跨环境相等比较。

通过 Boot 配置属性或 Jackson builder/customizer 设置实际自动配置的 mapper；直接创建的裸 ObjectMapper 只能用于补充对照，不能代替 Spring Boot 行为。配置切换使用独立 application context 或 mapper 副本，并避免污染其他测试。

## 5. 基准数据与接口契约

### 5.1 固定样本

| 输入 | 值 |
|---|---|
| T0 | 2026-12-31T17:30:00Z |
| Tn（纳秒样本） | 2026-12-31T17:30:00.123456789Z |
| 毫秒样本 | 2026-12-31T17:30:00.123Z |
| 业务时区 B | Asia/Shanghai |
| T0 对应当地时间 | 2027-01-01T01:30:00 |
| Tn 的上海偏移表示 | 2027-01-01T01:30:00.123456789+08:00 |
| Tn 的上海地区表示 | 2027-01-01T01:30:00.123456789+08:00[Asia/Shanghai] |
| 业务日期 | 2027-01-01 |
| 预约当地时间 | 2027-01-01T09:00:00 |
| 预约真实时间点 | 2027-01-01T01:00:00Z |
| Cron | 0 0 9 * * *（每天当地 09:00） |

### 5.2 正式接口契约

本实验先选择以下可验证的契约，不将其视为所有项目唯一正确的接口设计。

| 字段 | 语义 | Java 类型 | JSON 格式/示例 |
|---|---|---|---|
| createdAt / expiredAt / eventAt | 真实时间点 | Instant | ISO 8601 UTC 字符串，如 2026-12-31T17:30:00Z |
| businessDate | 业务自然日 | LocalDate | 2027-01-01 |
| scheduledLocal | 当地预约时间，不独立代表时间点 | LocalDateTime | 2027-01-01T09:00:00 |
| businessZone | 业务时区标识 | ZoneId 或字符串 | Asia/Shanghai |
| scheduledInstant | 预约对应时间点 | Instant | 2027-01-01T01:00:00Z |

事件输入允许明确偏移量（例如 +08:00 或 Z），输出统一为 UTC 时间点。纳秒样本要求精度保持；不要求秒字段的无意义尾零保持原字符串。预约当地时间与地区时区作为两个独立字段，不能把 JVM 默认时区当作缺失值。无偏移量事件输入、无时区预约、非法时间格式及非法时区须明确拒绝并返回 HTTP 400。

本次在 HTTP 边界使用字符串 DTO 加显式解析器，以实现严格契约；不能仅假定 Jackson 或 MVC 的默认宽松解析等价于业务输入校验。A18 另外测试框架的原生强类型绑定。

固定业务 Clock 提供 T0，订单有效期 PT30M；业务日期及预约计算沿用 EXP-02 契约。

## 6. 分项实验

### A17：Jackson 时间序列化

研究问题：对象本身、mapper 配置及 JVM 默认时区分别如何影响 JSON 输出？

在 Boot 自动配置的 ObjectMapper 上记录序列化配置与实际值：

| 类型 | 构造样本 | 观察内容 |
|---|---|---|
| Instant | Tn | 字符串/数字、精度 |
| java.util.Date | Date.from(Tn) | 毫秒精度、时区表示 |
| java.sql.Timestamp | Timestamp.from(Tn) | JSON 中的精度、时区表示 |
| LocalDateTime | 显式上海当地值 | 不含时区的当地时间 |
| LocalDate | 2027-01-01 | 日期格式 |
| LocalTime | 01:30:00.123456789 | 精度与格式 |
| OffsetDateTime | Tn 对应 +08:00 | 是否保留偏移量或按上下文转换 |
| ZonedDateTime | Tn 对应 Asia/Shanghai | 是否保留地区时区 ID |

记录实际 mapper 时区，以及 WRITE_DATES_AS_TIMESTAMPS、WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS、WRITE_DATES_WITH_CONTEXT_TIME_ZONE、WRITE_DATES_WITH_ZONE_ID 等特性。

分别测试默认配置、明确 UTC/上海上下文、时间戳输出及显式保留地区时区的配置。逐项切换，不把多个配置变化混为一个原因。

正式契约：使用文本时间，Instant 为 Tn 的 UTC 表示、LocalDate 为 2027-01-01、当地时间值不被静默改义；若明确要求保留输入偏移/地区时区，应配置对应特性并断言其实际输出。Date/Timestamp 的 Jackson 精度不提前假定等同于原生类型能力。

验收：默认及变体行为有实际观测记录；正式契约的语义与精度符合独立预期，五种 JVM 时区一致。

### A18：Jackson 时间反序列化

研究问题：JSON 输入在反序列化过程中是否丢失时间点、偏移、时区 ID 或精度？

| 输入 | 目标类型 | 独立预期或观察目标 |
|---|---|---|
| 2026-12-31T17:30:00.123456789Z | Instant | Tn |
| 2027-01-01T01:30:00.123456789+08:00 | OffsetDateTime | toInstant() 为 Tn；分别记录默认和保留偏移配置 |
| 2027-01-01T01:30:00.123456789+08:00[Asia/Shanghai] | ZonedDateTime | 保留地区配置下时区 ID 为 Asia/Shanghai，toInstant() 为 Tn |
| 2027-01-01T01:30:00.123456789 | LocalDateTime | 原当地值，不将它当作 Instant |
| 2027-01-01 | LocalDate | 原日期 |
| 2026-12-31T17:30:00.123Z | Date / Timestamp | 同一毫秒时间点 |
| 1798738200123 | Instant 等 | 明确毫秒单位时为 2026-12-31T17:30:00.123Z |
| 1798738200.123456789 | Instant | 明确秒及小数纳秒时为 Tn |

对 ADJUST_DATES_TO_CONTEXT_TIME_ZONE、READ_DATE_TIMESTAMPS_AS_NANOSECONDS 及 mapper 上下文时区进行独立控制，观察偏移量、地区 ID、真实时间点分别是否变化。对整数时间戳明确声明秒或毫秒，不用位数猜测单位。

补充测试无偏移量输入、非法日期、非法时区以及精度往返。原生 mapper 对异常输入的默认行为属于探索性观察；严格 API 的拒绝行为由 A19 验收。

验收：独立预期时间点正确，显式保留策略保持 offset/zone，精度按契约保持；明确区分语义相同与字符串完全相同。

### A19：REST API 时间请求参数

研究问题：Spring MVC 的 query/path 参数转换与 @RequestBody JSON 转换是否引入不同的时间依赖？

建议实际 Controller 提供：

| 方法及路径 | 输入 | 验收结果 |
|---|---|---|
| GET /lab/time/event | at=2026-12-31T17:30:00Z 或等价 +08:00 表示 | eventAt=2026-12-31T17:30:00Z |
| GET /lab/time/date | date=2027-01-01 | 原业务日期 |
| POST /lab/time/event | JSON eventAt（含偏移量） | 同一真实时间点，保留纳秒 |
| POST /lab/time/appointment | JSON scheduledLocal 与 businessZone | 上海预约转换为 2027-01-01T01:00:00Z |

MockMvc 应通过真实 Spring WebApplicationContext、Controller、转换器及 HTTP message converter 执行，不在测试方法里直接调用 Controller 代替请求。另设计 path variable 与 @DateTimeFormat 强类型参数探索用例，记录 MVC 原生格式化行为。

对 query 参数中的正号使用正确 URI 编码（%2B）或 MockMvc .param 传值，区分 URL 解码错误与时间解释错误。

正式拒绝用例：无偏移量事件输入、非法日期、缺少预约时区、无效 ZoneId。要求 HTTP 400，记录稳定错误标识，不依赖框架默认错误消息的完整文本。另用合法显式 UTC 预约作为业务配置变化对照，应得到 2027-01-01T09:00:00Z。

验收：相同合法输入在五种环境下具有相同的 HTTP 状态、业务字段与精度；非法输入一致拒绝。原生强类型参数的默认行为单独记录。

### A20：REST API 时间响应

研究问题：业务层正确的时间对象经过 HTTP 序列化后，是否仍满足接口契约？

使用固定 Clock 的实际 Spring Bean 提供订单时间 DTO（无需数据库），通过 GET /lab/time/order 调用实际 Web 链路。

| 响应字段 | 预期值 |
|---|---|
| orderId | ORDER-001 |
| createdAt | 2026-12-31T17:30:00Z |
| expiredAt | 2026-12-31T18:00:00Z |
| businessDate | 2027-01-01 |
| businessZone | Asia/Shanghai |
| reportStart | 2026-12-31T16:00:00Z |
| reportEndExclusive | 2027-01-01T16:00:00Z |

补充纳秒事件回显，检查序列化后的 JSON 字符串仍表示 Tn，并符合合同格式。

反面对照：将事件时间先转成 JVM 默认时区 LocalDateTime，再作为无偏移量事件响应。记录五种环境下的响应差异，证明正确业务层不保证正确传输层。

验收：状态码 200、JSON 内容类型、各明确约定的字段值正确；使用解析后的 JSON 字段进行跨环境比较，不以字段顺序、空白或非业务响应头判断失败。

### A21：Spring Scheduling 默认时区行为

研究问题：未指定 @Scheduled zone 时，真正决定计划执行时刻的是 JVM 默认时区，还是 TaskScheduler 的 Clock 时区？

使用真实 Spring CronTrigger 和 SimpleTriggerContext，以固定 T0 作为尚未执行过任务的参考时间，分别测试 scheduler clock zone 为 JVM 默认时区、显式 UTC。

独立预期：Cron 为每天当地 09:00，下一次执行时间严格晚于 T0。

| JVM 默认时区，同时作为 scheduler clock zone | 下一次执行 Instant |
|---|---|
| UTC | 2027-01-01T09:00:00Z |
| Asia/Shanghai | 2027-01-01T01:00:00Z |
| America/New_York | 2027-01-01T14:00:00Z |
| Europe/London | 2027-01-01T09:00:00Z |
| Asia/Kolkata | 2027-01-01T03:30:00Z |

当 scheduler clock zone 固定为 UTC 时，即使 JVM 默认时区变化，未显式指定 zone 的 Trigger 也预期按 UTC 计算，五组均为 2027-01-01T09:00:00Z。

另使用真实 @EnableScheduling、@Scheduled(cron=...) 与记录型 TaskScheduler，在注册阶段捕获实际 Trigger，并用固定 context 验证其计算结果。记录型 scheduler 不启动任务线程、不等待真实执行；必须验证注解注册确实发生，而非只通过反射读取注解值。

验收：默认调度的五组差异和固定 scheduler clock zone 的五组一致性均符合上述预期。未配置 zone 并不必然意味着使用 JVM 默认时区；应以实际 scheduler clock 为准。

### A22：显式业务时区下的 Cron 计划执行时间

研究问题：明确业务 zone 后，计划执行的真实时间点是否与 JVM 和 scheduler clock zone 解耦？

在 A21 相同 Cron 及 T0 下，使用显式 Asia/Shanghai 的 CronTrigger，并通过 @Scheduled(cron="0 0 9 * * *", zone="Asia/Shanghai") 的实际注册路径验证。

| 计划 | 独立预期 |
|---|---|
| 第一次执行 | 2027-01-01T01:00:00Z |
| 第二次执行（模拟第一次准时完成） | 2027-01-02T01:00:00Z |
| 上海当地第一次 | 2027-01-01T09:00:00+08:00[Asia/Shanghai] |
| 明确改变业务 zone 为 UTC | 2027-01-01T09:00:00Z |

在相同初始 context 下改变 scheduler clock zone，验证显式业务 zone 仍决定计划执行日历。第二次计划通过更新 trigger context 的上次计划、实际执行、完成时间模拟，不依赖睡眠或系统当前时间。

验收：五组 JVM 的显式上海计划执行时间一致；改变业务 zone 的结果按预期变化。A21/A22 验证计划时间与实际注解注册，不验证真实线程执行延迟、漏跑补偿、长任务调度或 DST 切换日，这些不属于本轮验收。

## 7. 建议工程结构

```text
spring-boot-lab/
├── pom.xml
├── README.md
└── src/
    ├── main/
    │   ├── java/.../springlab/
    │   │   ├── SpringTimeLabApplication.java
    │   │   ├── config/TimeConfiguration.java
    │   │   ├── web/TimeController.java
    │   │   ├── web/TimeRequest.java
    │   │   ├── web/TimeResponse.java
    │   │   ├── service/BusinessTimeService.java
    │   │   └── scheduling/BusinessSchedule.java
    │   └── resources/application.yml
    └── test/java/.../springlab/
        ├── LabEnvironmentTest.java
        ├── JacksonSerializationTest.java
        ├── JacksonDeserializationTest.java
        ├── RestTimeRequestTest.java
        ├── RestTimeResponseTest.java
        ├── DefaultCronTest.java
        └── ExplicitCronTest.java
```

类名为建议，允许按职责调整。测试配置的固定 Clock 与记录型 scheduler 不应污染正常应用启动。正常应用可使用真实 Clock；正式实验覆盖真实 Bean 装配与转换链，使用固定输入。

输出规范沿用 EXP-02：

- [A17]～[A22] RESULT：确定性业务契约输出，用于跨环境比较。
- [A17]～[A22] CONTROL：默认行为、反面实验及有意变更配置的对照。
- ENV：实际 JDK、JVM 时区、Spring Boot、Spring Framework、Jackson 版本及关键配置。

不能将探索性差异混入 RESULT，也不能为使 RESULT 一致而把固定预期值直接打印成实际结果。

## 8. 实施与执行方式

1. 创建独立 spring-boot-lab 工程及测试环境校验。
2. 实现 A17/A18 的 Jackson 配置与探索实验。
3. 实现 A19/A20 的实际 HTTP 契约与 MockMvc 测试。
4. 实现 A21/A22 的计划时间及注解注册测试。
5. 执行五种 JVM 时区，收集完整日志及依赖版本。
6. 对 RESULT 排序比较，验证 CONTROL 的预期差异，整理报告。

建议 Surefire 使用单独的 lab.timezone 用户属性控制 argLine 中的 user.timezone，并设置 lab.expectedTimeZone，避免 EXP-01/02 中已知的重复属性警告；不修改旧工程。无参数时不强制测试 JVM 的默认时区。

执行命令：

```bash
cd spring-boot-lab
mkdir -p ../local-reports/EXP-03
set -o pipefail

git rev-parse HEAD | tee ../local-reports/EXP-03/commit.txt
git status --short > ../local-reports/EXP-03/git-status.txt
mvn -version > ../local-reports/EXP-03/maven-version.txt 2>&1

for zone in UTC Asia/Shanghai America/New_York Europe/London Asia/Kolkata
do
    name="${zone//\//-}"
    mvn clean test "-Dlab.timezone=$zone" 2>&1 \
        | tee "../local-reports/EXP-03/${name}.log" || break
    cp -r target/surefire-reports "../local-reports/EXP-03/${name}-surefire"
done
```

首次构建可能下载 Spring Boot 及传递依赖。不得将下载耗时与正式实验性能混为一谈。归档路径不放在 target 内。

旧 java-lab 不修改；有修改或进入综合验收时应另行回归执行，不将旧工程的测试次数混入本轮 spring-boot-lab 测试数。

## 9. 验收标准

| 编号 | 条件 |
|---|---|
| AC-EXP03-01 | 独立 Spring Boot 工程及版本基线可复现 |
| AC-EXP03-02 | 五种实际 JVM 时区与预期一致 |
| AC-EXP03-03 | A17/A18 完成不同 Java 类型、默认配置及关键 Jackson 特性的观测与契约断言 |
| AC-EXP03-04 | A19 实际 MVC/JSON 请求链路对合法及非法输入符合接口契约 |
| AC-EXP03-05 | A20 实际 HTTP 响应的时间点、日期与纳秒精度符合契约 |
| AC-EXP03-06 | A21 默认调度随 scheduler clock zone 的行为符合独立预期 |
| AC-EXP03-07 | A22 显式业务 zone 的计划时间在五组环境中一致且正确 |
| AC-EXP03-08 | 真实 @Scheduled 注册及 Trigger 计算均有证据 |
| AC-EXP03-09 | 正式 RESULT 字段跨环境完全一致，反面对照符合预期 |
| AC-EXP03-10 | 执行记录、依赖版本、提交号、实际结果可追溯，未引入外部中间件 |

只有实际测试通过并完成跨环境比较后，才能标记 EXP-03 验收通过。框架默认行为若偏离实验假设，应记录实际结果、分析原因，必要时修订假设，不通过伪造输出或放宽业务断言取得成功。

## 10. 实验报告及后续

执行后编写 `docs/reports/RPT-03-spring-boot-time.md`，记录运行环境、解析后的依赖版本、测试矩阵、配置对照、各项实际输出、API 契约、调度结果和限制。

后续 A23～A29 验证跨日、跨月、跨年、闰年、DST 缺失/重复时间及非整小时业务时区；A30～A34 完成综合自动化验收。MySQL 仍属于 OBJ-01-B。

## 11. 参考资料

以下资料仅用于确认版本及 API 设计，不代替实际实验：

- [Spring Boot 3.5.16 发行公告](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now/)
- [Spring Boot 3.5 系统要求](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 应用配置属性](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html)
- [Spring Framework CronTrigger](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/support/CronTrigger.html)
- [Spring Framework Scheduled](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/annotation/Scheduled.html)

## 12. 首次运行及修复记录（2026-12-12）

- 被测代码：`1b33c4d`（根据交付顺序关联，首次日志未附 Git 提交号）。
- UTC 首次运行：15 个测试，13 个通过，0 failures、2 errors，BUILD FAILURE。A17～A20、环境校验以及 A21/A22 直接 CronTrigger 计算通过。
- 实际环境：JDK 25.0.2+10-LTS、Spring Boot 3.5.16、Spring Framework 6.2.19、Jackson / JSR310 2.21.4、Windows 11、tzdb 2025b。未再出现 Surefire user.timezone 重复配置警告。
- 两个错误均来自 RecordingScheduler.schedule 中对 ScheduledMethodRunnable 的直接类型假设。Spring Framework 6.2.19 的 Task 将原始 Runnable 包装为 OutcomeTrackingRunnable 以跟踪执行结果；其 toString() 委托给原任务，而 ScheduledMethodRunnable 的 toString() 返回完整声明类名与方法名。
- 修复：按完整方法标识严格匹配两个实验任务，并检查实际注册的 CronTrigger 类型和表达式；保留未知任务、重复任务、缺失任务以及计划执行时间的断言。记录实际 Runnable 类型及 Cron 表达式。未修改业务代码、注解、时区配置或原有时间预期，不执行真实任务。
- 该识别方式依赖已固定版本的 Spring 实现；升级框架需重新验证。源码参考：[Task.java](https://github.com/spring-projects/spring-framework/blob/v6.2.19/spring-context/src/main/java/org/springframework/scheduling/config/Task.java)、[ScheduledMethodRunnable.java](https://github.com/spring-projects/spring-framework/blob/v6.2.19/spring-context/src/main/java/org/springframework/scheduling/support/ScheduledMethodRunnable.java)。
- 用户修复后直接重新执行全部测试，日志 a(2).log 确认 UTC 15/15 通过，0 failures、0 errors、0 skipped，BUILD SUCCESS，耗时 5.020s。实际捕获 OutcomeTrackingRunnable 及两个 Cron 任务，A21/A22 断言通过。45 个 RESULT 已输出。随后正式五时区矩阵全部通过（75/75），每组 45 个 RESULT 完全一致。被测提交及实际环境有独立文件记录，详见 [RPT-03](../reports/RPT-03-spring-boot-time.md)。
