# RPT-01：Java 原生时间机制实验报告

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 报告编号 | RPT-01 |
| 关联实验 | [EXP-01](../experiments/EXP-01-java-native-time.md) |
| 关联目标 | [OBJ-01-A](../objectives/OBJ-01-A-java-application.md) |
| 覆盖范围 | A01～A07 |
| 实验日期 | 2026-12-12 |
| 被测代码 | [179d51f](https://github.com/valuetodays/datetime-lab/commit/179d51f0c7a03a32f1c4f5ef784a905147fcc3f9) |
| 结果 | 五种指定 JVM 时区全部通过 |

## 2. 实验环境与证据

- Windows 11；JDK 25.0.2+10-LTS；javac release 21。
- Locale：zh_CN；tzdb（Asia/Shanghai）：2025b；TZ 环境变量：null。
- JUnit 5.11.4、Maven Compiler 3.13.0、Surefire 3.5.2（工程配置）。
- 未引入 Spring Boot、JDBC 驱动、MySQL、Docker。
- 数据来源：操作者提供的 UTC、Asia/Shanghai 两份完整控制台输出及 new-york.log、london.log、kolkata.log 三个日志附件。原始日志未随本报告入库；本报告保留关键观测值、命令及被测提交，供复核。
- Maven 精确版本未记录。实际执行 JDK 为 25，并非计划中的 JDK 21；因此不宣称已经验证 JDK 21 运行时。

## 3. 实验矩阵与执行结果

在 java-lab 目录分别执行以下命令：

```bash
mvn clean test "-Duser.timezone=UTC"
mvn clean test "-Duser.timezone=Asia/Shanghai"
mvn clean test "-Duser.timezone=America/New_York"
mvn clean test "-Duser.timezone=Europe/London"
mvn clean test "-Duser.timezone=Asia/Kolkata"
```

| JVM 默认时区（实际与预期一致） | 执行 | 失败 | 错误 | 跳过 | Maven 总耗时 | Finished at |
|---|---:|---:|---:|---:|---:|---|
| UTC | 14 | 0 | 0 | 0 | 2.090s | 2026-12-12T14:20:08Z |
| Asia/Shanghai | 14 | 0 | 0 | 0 | 2.143s | 2026-12-12T22:27:05+08:00 |
| America/New_York | 14 | 0 | 0 | 0 | 2.032s | 2026-12-12T09:31:21-05:00 |
| Europe/London | 14 | 0 | 0 | 0 | 2.105s | 2026-12-12T14:31:29Z |
| Asia/Kolkata | 14 | 0 | 0 | 0 | 2.022s | 2026-12-12T20:01:39+05:30 |
| 合计 | 70 | 0 | 0 | 0 | — | — |

五次均 BUILD SUCCESS。70 是测试执行次数，不是 70 个独立测试方法：13 个实验测试与 1 个环境校验，各运行五次。构建耗时仅记录，不作为性能结论。

在工程初始化时另执行过不显式指定时区的 LabEnvironmentTest，实际默认时区为 Asia/Shanghai，1/1 通过。该运行早于完整实验代码，不计入 70 次。

## 4. 固定输入

- I：2026-12-31T17:30:00.123456789Z。
- L：2027-01-01T01:30:00.123456789（无时区的当地日期时间）。
- B：Asia/Shanghai（明确约定 L 为上海业务当地时间）。
- 夏季样本：2026-07-01T12:00:00Z。
- 负时间戳样本：1969-12-31T23:59:59.999999999Z。

固定 Clock 的时区按实验需要设为 JVM 默认时区或 B。真实时钟调用与固定时钟调用分开验证；实际执行时刻不同，实时值不要求相等。

## 5. 分项结果

### A01：JVM 默认时区

五次运行中 user.timezone、TimeZone.getDefault、ZoneId.systemDefault 和 expected 一致。

| 时区 | 冬季偏移 | 夏季偏移 |
|---|---|---|
| UTC | Z | Z |
| Asia/Shanghai | +08:00 | +08:00 |
| America/New_York | -05:00 | -04:00 |
| Europe/London | Z | +01:00 |
| Asia/Kolkata | +05:30 | +05:30 |

地区时区并非固定偏移量。伦敦在冬季与 UTC 偏移相同，但夏季不同。本项尚未验证夏令时转换点的歧义或缺失时间。

### A02：获取时间点与当地时间

五种环境下 Instant.now(clock) 均为 I，clock.millis() 均为 1798738200123。Clock 时区采用 JVM 默认时区时，当地时间的实际输出如下（为便于比较省略共同的纳秒部分）。

| JVM | LocalDateTime.now(clock) | LocalDate.now(clock) | LocalTime.now(clock) |
|---|---|---|---|
| UTC | 2026-12-31 17:30:00 | 2026-12-31 | 17:30:00 |
| Asia/Shanghai | 2027-01-01 01:30:00 | 2027-01-01 | 01:30:00 |
| America/New_York | 2026-12-31 12:30:00 | 2026-12-31 | 12:30:00 |
| Europe/London | 2026-12-31 17:30:00 | 2026-12-31 | 17:30:00 |
| Asia/Kolkata | 2026-12-31 23:00:00 | 2026-12-31 | 23:00:00 |

ZonedDateTime 与 OffsetDateTime 的当地表示及偏移随 Clock 时区变化，toInstant() 断言保持 I。真实 System.currentTimeMillis、Instant.now、Date.getTime、ZonedDateTime.now、OffsetDateTime.now 的时间点通过采样范围检查；原生 LocalDateTime/LocalDate/LocalTime.now 的输出与当地环境一致，但现有实时当地值测试主要验证相邻采样顺序，不能当作独立的时区映射证明。确定性断言是主要证据。

### A03：时间对象的语义

| 类型 | 实际观察或通过的断言 |
|---|---|
| Instant | I |
| Date | epoch 毫秒 1798738200123；默认字符串随 JVM 时区变化 |
| Timestamp | toInstant() 为 I；默认字符串随 JVM 时区变化 |
| LocalDateTime | 显式构造的 L 在五种环境一致，不包含时区 |
| LocalDate / LocalTime | 2027-01-01 / 01:30:00.123456789 |
| OffsetDateTime | 2027-01-01T01:30:00.123456789+08:00 |
| ZonedDateTime | 2027-01-01T01:30:00.123456789+08:00[Asia/Shanghai] |
| Calendar | 默认时区小时依次为 17、1、12、17、23；显式上海时区均为 1；毫秒值相同 |
| Duration / Period | PT30M / P1D |
| Clock | FixedClock[I,Asia/Shanghai] |

Date、Timestamp、Instant 可以表示时间点；LocalDateTime 等当地值不能独立确定时间点。OffsetDateTime 保存偏移量，ZonedDateTime 还保存时区标识。Duration、Period、Clock 具有不同用途，不应当混用为事件时间点。

### A04：类型转换

五组 Date.from(I).toInstant() 均为 2026-12-31T17:30:00.123Z（毫秒）；Timestamp.from(I).toInstant() 与显式上海当地时间往返均为 I。

Timestamp.from(I).toLocalDateTime() 的实际值与 A02 当地时间列一致。Timestamp.valueOf(L).toInstant() 则依赖 JVM 默认时区，实际值见 A07 表中隐式解释列。两者不能作为默认时区无关的转换直接使用。

### A05：格式化与解析

| API / 操作 | 观测结果 |
|---|---|
| Date.toString() | 随默认时区变化；后缀依次为 UTC、CST、EST、GMT、IST |
| Timestamp.toString() | 随默认时区变化，不带偏移量 |
| Instant.toString() / ISO_INSTANT | 五种环境均输出 I |
| SimpleDateFormat 默认时区 | 随默认时区变化 |
| SimpleDateFormat 显式 UTC | 均为 2026-12-31T17:30:00.123Z |
| DateTimeFormatter.withZone(JVM 默认时区) | 随明确传入的时区变化 |
| OffsetDateTime.parse(带 +08:00 的输入).toInstant() | 均为 I |
| LocalDateTime.parse(无偏移量输入) | 均为 L，本身不是时间点 |
| SimpleDateFormat 默认时区解析 L 的毫秒表示 | 产生与 A07 隐式解释一致的时间点（毫秒精度） |
| SimpleDateFormat 显式上海时区解析 | 均为 2026-12-31T17:30:00.123Z |

格式化字符串变化不一定意味着时间点变化；但缺少时区的字符串在错误的时区中解析，可能真正改变事件时间点。CST、IST 等缩写不适合作为无歧义的跨系统时区契约。

### A06：Unix 时间戳及精度

| 项目 | 五组实际值 |
|---|---|
| epoch seconds | 1798738200 |
| epoch milliseconds | 1798738200123 |
| nanosecond fraction | 123456789 |
| Date 往返 | 2026-12-31T17:30:00.123Z |
| Timestamp.getTime() | 1798738200123 |
| Timestamp.getNanos() | 123456789 |
| Timestamp 往返 | I |
| 负时间点 epoch milliseconds | -1 |
| 负时间点 Date 往返 | 1969-12-31T23:59:59.999Z |
| 负时间点 Timestamp 往返 | 1969-12-31T23:59:59.999999999Z |

时间戳不受时区影响，但需要声明单位。Date 仅保留毫秒精度；Timestamp.getTime() 仅返回毫秒，不能单独代表完整纳秒精度。类型表达精度不等于系统时钟测量精度。

### A07：默认时区与显式业务时区

以下为实际观测值。隐式和显式解释均以 L 为输入；差值定义为隐式结果减显式结果。

| JVM | 隐式解释得到的 Instant | 偏差秒数 | 隐式业务日期 | 显式业务日期 |
|---|---|---:|---|---|
| UTC | 2027-01-01T01:30:00.123456789Z | 28800 | 2026-12-31 | 2027-01-01 |
| Asia/Shanghai | 2026-12-31T17:30:00.123456789Z | 0 | 2027-01-01 | 2027-01-01 |
| America/New_York | 2027-01-01T06:30:00.123456789Z | 46800 | 2026-12-31 | 2027-01-01 |
| Europe/London | 2027-01-01T01:30:00.123456789Z | 28800 | 2026-12-31 | 2027-01-01 |
| Asia/Kolkata | 2026-12-31T20:00:00.123456789Z | 9000 | 2026-12-31 | 2027-01-01 |

显式指定上海业务时区后，五组解释所得 Instant 均为 I，业务日期均为 2027-01-01。

负面对照：当 JVM 时区恰好为上海，隐式方案看起来正确；换到另外四种时区即产生错误。反面实验通过断言预期差异而成功，不是测试失败。

## 6. API 依赖关系归纳

| API / 行为 | 默认时区依赖 | 影响 |
|---|---|---|
| Instant.now()、System.currentTimeMillis()、new Date().getTime() | 无 | 获取时间点；实时数值受采样时刻影响 |
| Instant.now(clock)、clock.millis() | 固定 Clock 时间点时无 | 时间点 |
| LocalDateTime.now()、LocalDate.now()、LocalTime.now() | 有 | 当地日期时间 |
| LocalDateTime.now(clock) 等 | 由 Clock 的时区决定 | 当地日期时间 |
| ZonedDateTime.now()、OffsetDateTime.now() | 默认时区参与当地表示 | 时间点不因时区改变 |
| Date.toString()、Timestamp.toString() | 有 | 展示 |
| Date.from(instant)、Timestamp.from(instant) | 无 | 保留时间点（受类型精度限制） |
| Timestamp.toLocalDateTime() | 有 | 当地表示 |
| Timestamp.valueOf(localDateTime) | 有 | 解释当地时间，可能改变目标时间点 |
| SimpleDateFormat 未显式设置时区 | 有 | 格式化或解析 |
| Instant.toString()、ISO_INSTANT | 无 | UTC 表示 |
| 显式时区的 LocalDateTime 与 Instant 转换 | 不依赖 JVM 默认时区 | 由指定时区及其规则决定 |

该表综合本次固定输入断言和实时观察；不将所有参数组合、所有 API 重载或所有 JDK 实现均视为已穷举验证。

## 7. 初步工程结论

1. 运行环境默认时区与业务时区应分离。
2. 事件时间应明确表达时间点；业务日期应根据明确的业务时区计算。
3. 不带时区的日期时间必须有解释规则，不能隐式以 JVM 默认时区替代业务时区。
4. 区分三类变化：时间点和表示均不变、时间点不变但表示变化、时间点或业务计算结果错误变化。
5. 时间精度和时区是独立问题。
6. 固定偏移量不等同于地区时区。涉及当地日历规则时应明确使用相应地区时区。
7. 时区相同的开发和生产环境可能掩盖错误，应以多时区测试主动暴露依赖。

这些是当前证据支持的初步结论，不是最终工程规范；尚需业务、框架、持久化及容器实验。

## 8. 已知警告与限制

- Maven 使用的 Guice 5.1.0 调用 sun.misc.Unsafe 已弃用方法：五组均有警告，未导致本次失败。
- Surefire 提示 user.timezone 被重复配置：命令行用户属性与 argLine 同时设置；值一致且实际默认时区校验通过。本轮保留原配置，后续优化后应复跑矩阵。
- 完整不指定时区的 A01～A07 未提供执行日志，仅有初始化时的环境校验证据。
- 本轮未执行 JDK 21 运行时、其他 JDK、其他操作系统、Docker、Spring Boot、MySQL。
- 夏令时缺失/重复时间、实际业务耗时及完整业务计算尚未开展。
- 测试结果仅证明已选环境和样本下的行为，不是所有可能时区及时间点的普遍证明。

## 9. 验收与后续

EXP-01 五种指定 JVM 时区的自动化实验矩阵通过，A01～A07 的主要确定性预期、精度断言及负面对照均符合预期。补充的未指定时区完整实验及更严格的实时当地值观察仍可后续完善。

下一阶段：A08～A16，Java 业务时间计算实验。建议沿用 java-lab，在独立方案 EXP-02-java-business-time.md 中定义创建、过期判断、结算日、报表区间、耗时及预约时间的业务验收条件，并在五种 JVM 时区中验证独立预期结果一致。暂不引入 Spring Boot 或 MySQL。

OBJ-01-A 整体尚未完成，不能标记 OBJ-01 或 OBJ-01-A 已通过。
