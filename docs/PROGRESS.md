# datetime-lab 研究进度与交接

最后更新：2026-12-12

本文件是新对话恢复上下文的入口。长期协作规则见 [AGENTS.md](../AGENTS.md)，正式证据及研究结论见各实验报告。

## 1. 当前目标

- [OBJ-01：运行环境时区无关性](objectives/OBJ-01-timezone-independence.md)：验证中，整体未通过。
- [OBJ-01-A：Java 应用级时区无关性](objectives/OBJ-01-A-java-application.md)：部分通过，A01～A22 已完成指定时区矩阵验收。
- [OBJ-01-B：MySQL 持久化级时区无关性](objectives/OBJ-01-B-mysql-persistence.md)：待开始，完成 OBJ-01-A 后进入。
- Docker、其他操作系统及语言：后续按目标逐步立项。

核心目标不是强制 JVM 使用 UTC，而是在相同输入、真实时间点及业务规则下，不因环境默认时区改变而得到错误业务结果。

## 2. 实验路线

| 实验 | 覆盖范围 | 工程 | 状态 | 证据 |
|---|---|---|---|---|
| [EXP-01](experiments/EXP-01-java-native-time.md) | A01～A07 | java-lab | 已验收 | [RPT-01](reports/RPT-01-java-native-time.md)：70/70 |
| [EXP-02](experiments/EXP-02-java-business-time.md) | A08～A16 | java-lab | 已验收 | [RPT-02](reports/RPT-02-java-business-time.md)：150/150（含回归），39 个 RESULT 一致 |
| [EXP-03](experiments/EXP-03-spring-boot-time.md) | A17～A22 | spring-boot-lab | 已验收 | [RPT-03](reports/RPT-03-spring-boot-time.md)：75/75，45 个 RESULT 一致 |
| [EXP-04](experiments/EXP-04-java-time-boundaries.md) | A23～A29 | java-lab | 代码已实现，待用户执行 | 尚无实际运行证据 |
| EXP-05（拟） | A30～A34 | 待设计 | 待开始 | 多 JVM 自动化及综合验收 |

OBJ-01-A 已正式验收 22/34 项；A23～A34 尚待验证。EXP-01 的 70 次测试包含环境校验；EXP-02 的 150 次包含 70 次旧测试回归与 80 次新增测试，不应作为独立测试数相加。

## 3. 最近完成：EXP-03

[实验方案](experiments/EXP-03-spring-boot-time.md) / [正式报告 RPT-03](reports/RPT-03-spring-boot-time.md)。

- 被测代码 e75e79b8410ac7b0bbd91b245c8d80ddd2e4798d，commit.txt 已提供；git-status.txt 仅有未跟踪 local-reports 目录，未显示已跟踪文件修改。
- 首次 UTC 13/15，2 errors；修复 RecordingScheduler 对 Spring 包装任务的类型假设后，完整 UTC 复验 15/15。
- 正式五时区矩阵 75/75（每组 15），0 失败、错误、跳过；每组 45 个 RESULT 完全一致，CONTROL 仅出现预期环境差异。
- 实际环境：Windows 11、JDK 25.0.2+10-LTS、Maven 3.9.11、Boot 3.5.16、Spring 6.2.19、Jackson/JSR310 2.21.4、tzdb 2025b。
- 重要发现：默认 mapper 时区为 UTC，但显式 UTC 和默认 UTC 对偏移类型序列化行为不完全相同；默认反序列化可能调整偏移/地区 ID；Timestamp 经本次 Jackson 序列化仅保留毫秒；显式 Cron zone 与 scheduler Clock zone 的职责独立。
- 原始日志及 XML 由用户本地保留；报告记录五份日志哈希、全部确定性输出及验证限制。警告及版本边界见报告。
- 只验证 MockMvc 框架链及真实调度注册和计划时间，不代表真实网络或任务线程行为已验证。

## 4. 当前阶段：EXP-04（代码已实现，待用户执行）

覆盖 OBJ-01-A 的 A23～A29：

| 编号 | 实验内容 |
|---|---|
| A23 | 跨日计算 |
| A24 | 跨月计算 |
| A25 | 跨年计算 |
| A26 | 闰年及二月日期计算 |
| A27 | 夏令时开始时不存在的当地时间 |
| A28 | 夏令时结束时重复出现的当地时间 |
| A29 | 非整小时时区处理 |

[EXP-04 实验方案](experiments/EXP-04-java-time-boundaries.md) 已编写。复用 java-lab，保留原预约拒绝契约；纽约 DST 缺失/重复时间、23/25 小时自然日、固定时长与日历周期及印度/尼泊尔非整小时业务时区均已定义固定预期。Spring Cron DST 专项暂不纳入本轮。用户已确认方案，AI 已新增四个 JUnit 测试类及 BoundaryFixtures（15 个新方法），未修改原生产代码、POM 和历史断言。每组预期 45 个测试（30 个回归），114 个新增 RESULT、51 个新增 CONTROL。精确清单及运行脚本见方案第 6.1、7 节。AI 环境无 Maven，尚未编译或执行；下一步由用户运行正式矩阵。

## 5. 协作交接

当前 EXP-03 已验收，EXP-04 代码及测试已提交，下一步由用户拉取 main，在 java-lab 执行方案第 7 节五时区矩阵，提供日志、环境证据与 Surefire XML；由 AI 验收并编写 RPT-04。完成 A23～A29 后，进入 A30～A34 综合自动化验收（包含既有工程回归），最后才进入 OBJ-01-B。

原始实验日志继续本地保留。新对话先读本文件、AGENTS.md、OBJ-01-A 及前三份报告，不需要重新开展已经验收的实验。

## 6. 重要历史代码及报告提交

| 提交 | 用途 |
|---|---|
| [179d51f](https://github.com/valuetodays/datetime-lab/commit/179d51f0c7a03a32f1c4f5ef784a905147fcc3f9) | EXP-01 被测代码 |
| [927f8a8](https://github.com/valuetodays/datetime-lab/commit/927f8a876b027831f53484053fdff4fcf333930a) | RPT-01 |
| [35e6abd](https://github.com/valuetodays/datetime-lab/commit/35e6abd1b57ca78b1491ab99a2c59bf89bfc362d) | EXP-02 被测代码 |
| [4aa7aa6](https://github.com/valuetodays/datetime-lab/commit/4aa7aa68d466e4ffaef9c61ac79997cd30c4a062) | RPT-02 |
| [7f894d7](https://github.com/valuetodays/datetime-lab/commit/7f894d7662f7e192cdc96ef2052a5158eccfdd07) | EXP-03 方案 |
| [1b33c4d](https://github.com/valuetodays/datetime-lab/commit/1b33c4d612ed6c48880892bcc3348d6a7cfce2a2) | EXP-03 首次运行对应代码 |
| [e75e79b](https://github.com/valuetodays/datetime-lab/commit/e75e79b8410ac7b0bbd91b245c8d80ddd2e4798d) | EXP-03 正式矩阵被测代码 |
| [ed4b406](https://github.com/valuetodays/datetime-lab/commit/ed4b406e3817a1adbb1b8bc70ad4056cc7d8c7d0) | RPT-03 正式验收及交接 |

| [387346a](https://github.com/valuetodays/datetime-lab/commit/387346aafc3e48acc054bce42483e726bdddb2eb) | EXP-04 方案 |

最新仓库 HEAD 以 Git 为准；后续纯文档提交不等于实验代码发生变化。

## 7. 新对话启动方式

在新对话发送：

> 继续 https://github.com/valuetodays/datetime-lab 的研究。请先读取 README.md、AGENTS.md、docs/PROGRESS.md、当前实验方案及相关报告，按记录的协作方式接续。请先确认 EXP-04 执行证据是否已提供；未提供则按方案交付运行，提供后进行验收。

如旧对话原始日志不可访问，重新上传所需文件即可。不依赖聊天记忆恢复实验结果。
