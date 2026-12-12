# EXP-01：Java 原生时间机制实验

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 实验编号 | EXP-01 |
| 实验名称 | Java 原生时间机制实验 |
| 关联目标 | [OBJ-01-A：Java 应用级时区无关性](../objectives/OBJ-01-A-java-application.md) |
| 覆盖实验项 | A01～A07 |
| 实验工程 | java-lab |
| 状态 | 五种指定 JVM 时区矩阵通过（70/70） |
| 实验报告 | [RPT-01](../reports/RPT-01-java-native-time.md) |

## 2. 实验目的

研究 Java 原生时间 API 的行为，确定 JVM 默认时区会影响哪些操作，以及影响发生在对象创建、时间点转换、日期计算还是字符串展示环节。

本实验是探索性实验，不要求所有 API 的输出在不同时区下相同。应当验证与时区相关的行为按预期变化，与时区无关的行为保持正确、一致，为后续业务时区无关性验证提供依据。

## 3. 实验范围及技术选型

- Java 21、Maven、JUnit 5。
- 在 monorepo 根目录下创建独立 Maven 工程 `java-lab`，不要求根目录存在父 POM。
- 除测试及构建依赖外，不引入第三方运行时依赖。
- 暂不引入 Spring Boot、Jackson、JDBC、MySQL、Docker 或其他中间件。
- 不在同一 JVM 中动态调用 TimeZone.setDefault 改变实验环境。

## 4. 控制变量

### 4.1 可变条件

每次运行使用独立测试 JVM，通过启动参数设置默认时区。

| JVM 默认时区 | 实验意义 |
|---|---|
| UTC | 基准 |
| Asia/Shanghai | 正偏移 |
| America/New_York | 负偏移及夏令时规则 |
| Europe/London | 夏令时规则 |
| Asia/Kolkata | 非整小时时区 |

### 4.2 固定条件

保持 JDK 版本、时区规则数据版本、宿主环境、测试代码、输入、Locale（涉及文本格式化时）及显式业务时区一致。

- 固定时间点：`2026-12-31T17:30:00.123456789Z`
- 固定业务时区：`Asia/Shanghai`
- 日历格式示例：ISO 日期时间格式；传统格式化 API 使用明确的 Locale。
- 补充时间点：`2026-07-01T12:00:00Z`，用于观察夏季时区偏移；夏令时歧义及不存在时间的专项业务测试留待 A27～A28。

### 4.3 时间来源

确定性测试使用固定 Instant，或由 Clock.fixed 提供同一时间点。

观察默认时区行为时，Clock.fixed 的 zone 使用当前 JVM 默认时区；观察显式业务时区行为时，使用指定业务时区。Clock 自身的时区与 JVM 默认时区不得混淆。

对于不接受 Clock 的原生 now()、new Date()、System.currentTimeMillis() 等方法，单独进行真实时钟观察，以调用前后采样的时间范围和相应时区规则验证行为，不要求不同进程的实时数值完全相同。

## 5. 基准预期

以下是待验证的预期值，不是已获得的实验结果。日期时间列保留至秒，完整精度另行验证。

| JVM 默认时区 | 固定时间点对应的当地日期时间 | 偏移量 |
|---|---|---|
| UTC | 2026-12-31 17:30:00 | +00:00 |
| Asia/Shanghai | 2027-01-01 01:30:00 | +08:00 |
| America/New_York | 2026-12-31 12:30:00 | -05:00 |
| Europe/London | 2026-12-31 17:30:00 | +00:00 |
| Asia/Kolkata | 2026-12-31 23:00:00 | +05:30 |

所有环境中，固定 Instant 应保持为 `2026-12-31T17:30:00.123456789Z`；显式指定上海时区后，当地日期应为 `2027-01-01`，当地时间应为 `01:30:00.123456789`。

## 6. 实验设计

### A01：JVM 默认时区及启动参数验证

**问题**：user.timezone 如何影响 JVM 的默认时区？

**步骤**：

1. 在独立 JVM 中分别使用五种指定时区运行测试。
2. 记录 user.timezone、TimeZone.getDefault()、ZoneId.systemDefault()、TZ 环境变量（如存在）、JDK 版本及 tzdb 版本。
3. 增加一次不显式传入 user.timezone 的观察性实验，记录宿主环境和 JVM 实际选取的时区。

**预期及验收**：指定时区的测试进程实际使用预期时区；未指定参数的结果作为环境观察记录，不假定所有系统采用相同默认值。必须独立校验测试进程实际生效的时区，防止 Maven 启动参数未传递给测试 JVM。

### A02：当前真实时间点获取

**问题**：获取当前时间点和获取当地时间有什么区别？

**观察对象**：

- System.currentTimeMillis()
- Instant.now()
- new Date() 及 Date.getTime()
- LocalDateTime.now()、LocalDate.now()、LocalTime.now()
- ZonedDateTime.now()、OffsetDateTime.now()
- 基于固定 Clock 的对应操作。

**预期及验收**：时间点 API 不因默认时区而产生时区偏移；当地时间 API 使用其适用的默认时区或 Clock 时区。实时采样按合理范围验证，确定性部分按固定预期值验证。不得把连续调用之间的正常时间差当成时区问题。

### A03：不同 Java 时间类型创建

**问题**：时间对象本身具备什么时间语义？

**观察对象**：Date、Timestamp、Instant、LocalDateTime、LocalDate、LocalTime、OffsetDateTime、ZonedDateTime、Calendar、ZoneId、ZoneOffset、Duration、Period、Clock。

分别使用固定时间点、固定当地日期时间、显式偏移量和显式时区构造适用类型，记录对象值、是否携带时区或偏移量、能否独立确定时间点。

**预期及验收**：

- Instant、Date、Timestamp 可以表示时间点，但精度及展示行为不同。
- LocalDateTime、LocalDate、LocalTime 本身不确定唯一时间点。
- OffsetDateTime、ZonedDateTime 包含确定时间点所需的信息。
- Duration 表示基于时间的间隔，Period 表示日历周期，Clock 提供时间来源与时区，不将它们误当作事件时间点。
- Calendar 包含时区状态；观察默认构造与显式构造之间的区别。

### A04：Java 时间类型之间的转换

**问题**：哪些转换会引入默认时区依赖或造成信息丢失？

**步骤**：对固定时间点执行 Instant 与 Date、Timestamp、OffsetDateTime、ZonedDateTime、LocalDateTime 的适用双向转换；比较显式指定时区和使用默认时区的转换；分别观察 Timestamp.from(Instant)、Timestamp.valueOf(LocalDateTime)、Timestamp.toLocalDateTime 的行为。

**预期及验收**：

- 保留时间点的转换在目标类型支持的精度内保持一致。
- 从 Instant 转为 LocalDateTime 需要时区；逆向转换必须提供时区或偏移量。
- 同一无时区日期时间使用不同时区解释，可能得到不同时间点。
- 记录时区信息丢失和精度损失，不能假定所有往返转换都无损。

### A05：时间格式化及解析

**问题**：对象值、字符串表示和解析语义之间有什么关系？

**观察对象**：Date.toString()、Timestamp.toString()、Instant.toString()、SimpleDateFormat、DateTimeFormatter（默认与显式时区）、带偏移量与不带偏移量的输入。

**预期及验收**：

- 同一个时间点可以具有不同当地字符串表示。
- 使用固定时区、格式和 Locale 的时间点格式化结果应一致。
- 含明确偏移量的输入可确定时间点；无偏移量的日期时间需要另行约定解释规则。
- 记录直接解析不支持的格式、异常以及精度变化。
- 不将字符串变化等同于真实时间点变化。

### A06：Unix 时间戳及精度

**问题**：时间戳是否受时区影响？不同类型能保留多少精度？

**步骤**：使用固定 Instant 比较 epochSecond、nano、epochMilli、Date.getTime()、Timestamp.getTime()、Timestamp.getNanos()，验证各类往返转换；增加 epoch 之前的时间点作为边界样本。

**预期及验收**：

- 同一时间点的 Unix 时间戳不随 JVM 默认时区变化。
- 明确区分秒、毫秒和纳秒，不允许混淆单位。
- Date 仅保留毫秒精度，Instant 和 Timestamp 可表示纳秒精度；Timestamp.getTime() 返回毫秒，不能独立反映其完整精度。
- 实际系统时钟的分辨率与类型可表示的精度并非同一概念。
- 验证负时间戳转换符合预期，而非仅验证 epoch 之后的时间。

### A07：默认时区与显式时区的区别

**问题**：能否在不同默认时区下得到一致的业务日期？

**步骤**：

1. 使用固定时间点，按 JVM 默认时区获取当地日期。
2. 使用相同时间点，显式按 Asia/Shanghai 获取业务日期。
3. 将同一个无时区日期时间分别按默认时区及固定业务时区解释为时间点。
4. 比较上述结果，构造正面及反面实验。

**预期及验收**：

- 默认时区方案在选定的跨年样本中产生预期差异，例如 UTC 为 2026-12-31，上海为 2027-01-01。
- 显式上海时区方案在五种 JVM 环境下均得到 2027-01-01。
- 反面实验通过断言预期差异来证明隐式依赖可被识别，不故意使正常构建长期失败。

## 7. 工程及测试组织

建议结构（实际文件名可随实现调整）：

```text
java-lab/
├── README.md
├── pom.xml
└── src/
    └── test/java/
        └── .../
            ├── JvmDefaultTimeZoneTest.java
            ├── CurrentTimeTest.java
            ├── TimeTypeCreationTest.java
            ├── TimeTypeConversionTest.java
            ├── TimeFormattingTest.java
            ├── UnixTimestampTest.java
            └── ExplicitTimeZoneTest.java
```

本阶段以测试代码为主，仅在需要复用或表达独立业务逻辑时增加 src/main/java。测试名称或注释须关联 A01～A07。

## 8. 执行方式

在 java-lab 目录下分别执行：

```bash
mvn clean test -Duser.timezone=UTC
mvn clean test -Duser.timezone=Asia/Shanghai
mvn clean test -Duser.timezone=America/New_York
mvn clean test -Duser.timezone=Europe/London
mvn clean test -Duser.timezone=Asia/Kolkata
```

以上为计划命令。实现时应通过 Maven Surefire 显式向独立 fork 的测试 JVM 传递启动时区参数，并通过独立的预期时区属性校验实际默认时区；不要在测试初始化阶段自行设置默认时区来掩盖配置错误。

可将五种时区依次执行封装为自动化脚本。每次 clean 前应归档上一轮结果，或使用独立的报告输出目录，避免测试报告被覆盖。

## 9. 实验结果记录

每个实验至少记录：

| 字段 | 内容 |
|---|---|
| 实验编号 | A01～A07 |
| 环境 | JDK、tzdb、JVM 默认时区、Locale 等 |
| 输入 | 固定时间点、当地时间、显式时区等 |
| API | 具体方法及调用方式 |
| 预期值 | 独立定义的正确结果或预期差异 |
| 实际值 | 实际运行结果 |
| 影响环节 | 获取、创建、转换、计算、展示或解析 |
| 判定 | 通过、失败或仅观察 |
| 原因 | 对实际行为的解释 |

完成后创建 `docs/reports/RPT-01-java-native-time.md`，记录实际结果和可复现命令。未经运行的预期值不得标为已验证事实。

## 10. 验收标准

- A01～A07 均有对应可运行实验。
- 五种指定 JVM 默认时区均实际生效并完成测试。
- 固定输入的时区无关结果符合预期，时区相关结果呈现预期差异。
- 能区分时间点、当地日期时间、偏移量、时区、精度及展示形式。
- 真实时钟采样与固定时钟测试分开记录。
- 反面实验能够揭示默认时区依赖。
- 测试可重复执行，各环境报告可追溯。
- 未引入 Spring Boot、MySQL 等外部组件。

## 11. 后续工作

本实验通过后，进入 OBJ-01-A 的 A08～A16 业务时间计算实验，再逐步研究 Spring Boot 框架行为及时间边界条件。

本实验不代表 OBJ-01-A 已完成，也不提前制定最终时间管理规范。
