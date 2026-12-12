# java-lab

Java 原生日期与时间机制实验工程，属于 datetime-lab monorepo。

- 关联目标：[OBJ-01-A](../docs/objectives/OBJ-01-A-java-application.md)
- 首批实验：[EXP-01](../docs/experiments/EXP-01-java-native-time.md)（A01～A07）

## 技术选型

- JDK 21（正式实验应固定 JDK 版本及 tzdb 版本）
- Maven 3.9.x（建议）
- JUnit 5
- 无第三方运行时依赖；暂不引入 Spring Boot、MySQL、Docker。

本目录是独立 Maven 工程，不需要根目录父 POM。

## 运行测试

在本目录执行：

```bash
mvn test
```

不传入时区时，工程不会主动设置 JVM 默认时区。

显式指定测试 JVM 时区：

```bash
mvn test "-Duser.timezone=UTC"
mvn test "-Duser.timezone=Asia/Shanghai"
mvn test "-Duser.timezone=America/New_York"
mvn test "-Duser.timezone=Europe/London"
mvn test "-Duser.timezone=Asia/Kolkata"
```

POM 中的 explicit-test-timezone profile 负责将指定的时区作为启动参数传给 Surefire fork 的测试 JVM，同时传递预期时区供测试校验。每条命令单独运行。

默认测试报告位于 target/surefire-reports；连续执行时需要在下一轮开始前归档报告，避免覆盖。

## 当前状态

基础工程及 EXP-01 的 A01～A07 测试代码已实现，五种指定 JVM 时区测试矩阵全部通过（70/70）。实际环境为 JDK 25.0.2，编译目标 Java 21，详见 [RPT-01](../docs/reports/RPT-01-java-native-time.md)。LabEnvironmentTest 保留为环境校验。

## EXP-01 测试类

| 实验 | 测试类 |
|---|---|
| A01 | JvmDefaultTimeZoneTest |
| A02 | CurrentTimeTest |
| A03 | TimeTypeCreationTest |
| A04 | TimeTypeConversionTest |
| A05 | TimeFormattingTest |
| A06 | UnixTimestampTest |
| A07 | ExplicitTimeZoneTest |

TimeFixtures 提供共享固定输入及五种时区的预期值。测试输出以 A01～A07 为前缀。A02 区分固定时钟与真实时钟；A07 包含负面对照，预期差异是正常通过条件。

先执行 `mvn clean test "-Duser.timezone=UTC"`，再分别运行其余四种时区。可以使用 `-Dtest=ExplicitTimeZoneTest` 单独观察 A07。保存每轮控制台输出，供实验报告复核。

未指定时区或使用矩阵外时区时，可以进行观察性测试；固定矩阵的独立预期值仅覆盖方案定义的五种时区。

## EXP-02 业务时间计算（A08～A16）

[实验方案](../docs/experiments/EXP-02-java-business-time.md)。业务实现位于 src/main/java 的 business 包，单元测试位于对应 test 包。保留 EXP-01 回归测试。

- Order / OrderTimeService：创建、过期、支付时间与结算日。
- BusinessCalendar / TimeRange：业务日期及左闭右开统计区间。
- ElapsedTimeService：事件时间差和单调时钟耗时。
- AppointmentTimeService：明确时区的预约时间转换。

测试输出使用 [A08]～[A16] RESULT 标记确定性业务字段，CONTROL 标记负面对照及真实耗时（不参与相等比较）。五个时区应分别保存完整日志和 RESULT 摘要，按行排序后比较。五种指定 JVM 时区全部通过：新增业务测试 80/80、原有测试回归 70/70；每组 39 个 RESULT 输出一致。详见 [RPT-02](../docs/reports/RPT-02-java-business-time.md)。

实验模型额外约束：订单支付时间须落在 [createdAt, expiredAt) 内；重复支付拒绝；逆序事件时间拒绝；预约时间若没有唯一有效偏移量则拒绝。夏令时缺失与歧义拒绝策略已由 EXP-04 的 A27～A28 验证。

## EXP-04 时间边界条件（A23～A29）

[实验方案](../docs/experiments/EXP-04-java-time-boundaries.md)，状态：五种指定 JVM 时区矩阵通过（225/225，含回归），详见 [RPT-04](../docs/reports/RPT-04-java-time-boundaries.md)。沿用原业务类及预约拒绝契约，不改 POM、生产代码和既有测试。

| 新增测试类 | 覆盖 |
|---|---|
| DateBoundaryTest | A23～A25 |
| LeapYearBoundaryTest | A26 |
| DaylightSavingBoundaryTest | A27～A28 |
| FractionalOffsetBoundaryTest | A29（含业务地区 tzdb 诊断） |

BoundaryFixtures 仅为共享测试辅助类。每组实际 45 个测试方法（15 新增、30 回归），新增 114 个 RESULT、51 个 CONTROL。仍使用 `-Duser.timezone`，完整五时区 Git Bash 归档脚本见实验方案第 7 节。用户五组正式运行均通过，114 个新增 RESULT 与旧 39 个 RESULT 跨组一致，51 个新增 CONTROL 符合预期。下一步 EXP-05 两工程综合自动化验收。
