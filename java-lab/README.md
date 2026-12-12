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

基础工程已初始化。LabEnvironmentTest 仅用于验证测试环境及显式时区是否生效，不代表 A01～A07 已完成。正式实验用例及实验结果报告后续按 EXP-01 实施。
