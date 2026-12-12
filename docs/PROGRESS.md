# datetime-lab 研究进度与交接

最后更新：2026-12-12

本文件是新对话恢复上下文的入口。长期协作规则见 [AGENTS.md](../AGENTS.md)，正式证据及研究结论见各实验报告。

## 1. 当前目标

- [OBJ-01：运行环境时区无关性](objectives/OBJ-01-timezone-independence.md)：验证中，整体未通过。
- [OBJ-01-A：Java 应用级时区无关性](objectives/OBJ-01-A-java-application.md)：已通过，A01～A34 全部完成指定时区矩阵验收；详见 [RPT-05](reports/RPT-05-java-timezone-automation.md)。
- [OBJ-01-B：MySQL 持久化级时区无关性](objectives/OBJ-01-B-mysql-persistence.md)：待开始，前置 OBJ-01-A 已完成，待用户确认 B01～B08 实验方案设计。
- Docker、其他操作系统及语言：后续按目标逐步立项。

核心目标不是强制 JVM 使用 UTC，而是在相同输入、真实时间点及业务规则下，不因环境默认时区改变而得到错误业务结果。

## 2. 实验路线

| 实验 | 覆盖范围 | 工程 | 状态 | 证据 |
|---|---|---|---|---|
| [EXP-01](experiments/EXP-01-java-native-time.md) | A01～A07 | java-lab | 已验收 | [RPT-01](reports/RPT-01-java-native-time.md)：70/70 |
| [EXP-02](experiments/EXP-02-java-business-time.md) | A08～A16 | java-lab | 已验收 | [RPT-02](reports/RPT-02-java-business-time.md)：150/150（含回归），39 个 RESULT 一致 |
| [EXP-03](experiments/EXP-03-spring-boot-time.md) | A17～A22 | spring-boot-lab | 已验收 | [RPT-03](reports/RPT-03-spring-boot-time.md)：75/75，45 个 RESULT 一致 |
| [EXP-04](experiments/EXP-04-java-time-boundaries.md) | A23～A29 | java-lab | 已验收 | [RPT-04](reports/RPT-04-java-time-boundaries.md)：225/225（含回归），114 个新增 RESULT 一致 |
| [EXP-05](experiments/EXP-05-java-timezone-automation.md) | A30～A34 | 两工程及独立工具 | 已验收 | [RPT-05](reports/RPT-05-java-timezone-automation.md)：300/300 Java、38/38 Python、990 RESULT 一致 |

OBJ-01-A 已正式验收 34/34 项，AC-A01～AC-A11 全部通过（指定范围）。EXP-05 的 300 次执行是 60 个独立 Java 方法各运行五次，不与前序执行次数相加。EXP-01 的 70 次测试包含环境校验；EXP-02 的 150 次包含 70 次旧测试回归与 80 次新增测试，不应作为独立测试数相加。EXP-04 的 225 次包含 150 次旧测试回归和 75 次新增测试。

## 3. 最近完成：EXP-05 / OBJ-01-A

[实验方案](experiments/EXP-05-java-timezone-automation.md) / [正式报告 RPT-05](reports/RPT-05-java-timezone-automation.md) / [阶段性研究发现 FND-01](findings/FND-01-java-timezone-independence.md)。

- 首次归档 20261212T160438Z-b512bafc：240/240 Java、34/34 Python，Spring UTC 因清单遗漏 A21 的 24 行注册诊断被拒绝；修复四条 count=6 规则并增加四项自测，未修改 Java 或 POM。详见 EXP-05 第 12 节及 RPT-05。
- 正式被测提交 bf72c8d8de7a9af2e9ae799de201e98fb5e7e951；正式归档 20261212T160901Z-bf0d8092，ZIP SHA-256 9bad1bf209757bd1123fb1c3b8e8dbeed03a4fac286eb8723e358292fe8d4a59。
- 两工程十组全部完成：300/300 Java（60 个独立方法）、130 XML、990 RESULT、1075 CONTROL、385 OBSERVE；0 failure/error/skip；38/38 Python 自测及 N07/N08/N09/N11/N13 真实归档故障注入通过。N08 同错但一致时正确性失败。
- 573 项原始证据哈希匹配，前后 HEAD 与 57 项输入哈希一致。AI 独立复核原始日志/XML，并以同源 core.py 与 verify() 入口离线复验 PASS（0），归档前后哈希不变。
- 所有 EXP-05 验收项与 OBJ-01-A 的 A01～A34、AC-A01～AC-A11 均通过（指定范围）。初步研究发现已汇总，最终工程规范尚待后续研究和共同确认。
- 正式环境为 Windows 11、Temurin 25.0.2+10-LTS（编译目标 21）、Maven 3.9.11、Python 3.12.7、tzdb 2025b；Spring Boot 3.5.16、Spring 6.2.19、Jackson 2.21.4。警告和限制见报告。未验证 MySQL/JDBC、Docker、Java 21 运行时、Spring Cron DST 实际触发或全部时间规则。

## 4. 下一阶段：OBJ-01-B（待开始）

前置依赖 OBJ-01-A 已完成。下一步待用户确认后，由 AI 根据 [OBJ-01-B](objectives/OBJ-01-B-mysql-persistence.md) 设计 B01～B08 的 MySQL 原生时间机制实验，建议编号 EXP-06。先独立研究 System/Global/Session、会话继承/隔离、普通账号权限、NOW/UTC_TIMESTAMP/CURRENT_TIMESTAMP，再研究字段类型、JDBC 与持久化框架。正式目标包含五 JVM × 三 MySQL Global 时区的 15 种基础组合；不是当前已通过的范围。不提前确定 MySQL 版本、部署方案或存储契约，不创建无实际需要的工程。

## 5. 协作交接

当前用户无需再执行 Java 矩阵。保留首次及正式 ZIP、原始日志和 XML，待 OBJ-01-B 需要回归时继续使用已验收工具。下一步由 AI 设计新实验方案，用户确认阶段后才实现及实际运行。研究总体 OBJ-01 仍未完成。新对话先读本文件、AGENTS.md、OBJ-01-A、RPT-05、FND-01 及 OBJ-01-B，不重复已验收实验。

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
| [e2276ff](https://github.com/valuetodays/datetime-lab/commit/e2276ffc98acb070a2c9bc145076878961941e49) | EXP-04 正式矩阵被测代码 |
| [8b5ab0e](https://github.com/valuetodays/datetime-lab/commit/8b5ab0ef86e61763302c5a3ab3ddd36b2121a6e3) | RPT-04 正式验收及交接 |
| [fae275d](https://github.com/valuetodays/datetime-lab/commit/fae275d1721d993c7d603082f2390fbae22c62a8) | EXP-05 方案 |
| [a87982e](https://github.com/valuetodays/datetime-lab/commit/a87982e49a50177e4265c95fc1f6a5f6ac77b331) | EXP-05 固定预期清单 |
| [524aed1](https://github.com/valuetodays/datetime-lab/commit/524aed10359dcb51c94285766da33f8f136409be) | EXP-05 执行与验收核心 |
| [dead3bb](https://github.com/valuetodays/datetime-lab/commit/dead3bb10215f5670472cdfb151db0c881027f71) | EXP-05 首次交付及失败归档对应代码 |
| [bf72c8d](https://github.com/valuetodays/datetime-lab/commit/bf72c8d8de7a9af2e9ae799de201e98fb5e7e951) | EXP-05 修复及正式被测代码 |

最新仓库 HEAD 以 Git 为准；后续纯文档提交不等于实验代码发生变化。

## 7. 新对话启动方式

在新对话发送：

> 继续 https://github.com/valuetodays/datetime-lab 的研究。请先读取 README.md、AGENTS.md、docs/PROGRESS.md、当前实验方案及相关报告，按记录的协作方式接续。OBJ-01-A 已完成，请先读取 RPT-05、FND-01 和 OBJ-01-B，接续 MySQL 原生时间机制实验 B01～B08 的方案设计，不重做已验收 Java 实验。

如旧对话原始日志不可访问，重新上传所需文件即可。不依赖聊天记忆恢复实验结果。
