# datetime-lab 研究进度与交接

最后更新：2026-12-12

本文件是新对话恢复上下文的入口。长期协作规则见 [AGENTS.md](../AGENTS.md)，正式证据及研究结论见各实验报告。

## 1. 当前目标

- [OBJ-01：运行环境时区无关性](objectives/OBJ-01-timezone-independence.md)：验证中，整体未通过。
- [OBJ-01-A：Java 应用级时区无关性](objectives/OBJ-01-A-java-application.md)：部分通过，A01～A29 已完成指定时区矩阵验收。
- [OBJ-01-B：MySQL 持久化级时区无关性](objectives/OBJ-01-B-mysql-persistence.md)：待开始，完成 OBJ-01-A 后进入。
- Docker、其他操作系统及语言：后续按目标逐步立项。

核心目标不是强制 JVM 使用 UTC，而是在相同输入、真实时间点及业务规则下，不因环境默认时区改变而得到错误业务结果。

## 2. 实验路线

| 实验 | 覆盖范围 | 工程 | 状态 | 证据 |
|---|---|---|---|---|
| [EXP-01](experiments/EXP-01-java-native-time.md) | A01～A07 | java-lab | 已验收 | [RPT-01](reports/RPT-01-java-native-time.md)：70/70 |
| [EXP-02](experiments/EXP-02-java-business-time.md) | A08～A16 | java-lab | 已验收 | [RPT-02](reports/RPT-02-java-business-time.md)：150/150（含回归），39 个 RESULT 一致 |
| [EXP-03](experiments/EXP-03-spring-boot-time.md) | A17～A22 | spring-boot-lab | 已验收 | [RPT-03](reports/RPT-03-spring-boot-time.md)：75/75，45 个 RESULT 一致 |
| [EXP-04](experiments/EXP-04-java-time-boundaries.md) | A23～A29 | java-lab | 已验收 | [RPT-04](reports/RPT-04-java-time-boundaries.md)：225/225（含回归），114 个新增 RESULT 一致 |
| [EXP-05](experiments/EXP-05-java-timezone-automation.md) | A30～A34 | 两工程及独立工具 | 首次执行后修复，待完整复验 | 首次 240/240 Java 测试通过，工具误拒绝 Spring UTC |

OBJ-01-A 已正式验收 29/34 项；A30～A34 尚待验证。EXP-01 的 70 次测试包含环境校验；EXP-02 的 150 次包含 70 次旧测试回归与 80 次新增测试，不应作为独立测试数相加。EXP-04 的 225 次包含 150 次旧测试回归和 75 次新增测试。

## 3. 最近完成：EXP-04

[实验方案](experiments/EXP-04-java-time-boundaries.md) / [正式报告 RPT-04](reports/RPT-04-java-time-boundaries.md)。

- 被测提交 e2276ffc98acb070a2c9bc145076878961941e49；执行前后 HEAD 一致，工作树状态仅有未跟踪 local-reports。
- 五组 225/225（每组 45，新增 15、回归 30），0 failure/error/skip；95 份 Surefire XML 与控制台记录及输出完全一致。
- 每组新增 114 个 RESULT 跨环境一致，原 39 个 RESULT 与 RPT-02 一致；51 个新增 CONTROL 符合独立预期。
- 实际环境 Windows 11、Temurin 25.0.2+10-LTS、Maven 3.9.11、四个业务地区 tzdb 2025b。
- 纽约 DST 23/25 小时自然日、固定订单有效期、gap/overlap 拒绝、显式偏移对照、印度/尼泊尔非整小时业务日期均验证通过。
- 原始 ZIP、日志、XML 由用户本地留存，RPT-04 记录 SHA-256 和结果。Guice Unsafe、Surefire 重复时区及 Windows Manifest-JAR dumpstream 警告保留，未导致本次失败。
- EXP-03 框架实验亦已验收，详见 [RPT-03](reports/RPT-03-spring-boot-time.md)；本轮未回归 Spring Boot，未验证 Spring Cron DST 切换行为。

## 4. 当前阶段：EXP-05（首次执行后修复，待完整复验）

覆盖 OBJ-01-A 剩余的 A30～A34：

| 编号 | 实验内容 |
|---|---|
| A30 | 多 JVM 时区测试执行 |
| A31 | 正面实验验证 |
| A32 | 反面实验验证 |
| A33 | 不同时区下业务结果比较 |
| A34 | 自动化实验报告生成 |

[EXP-05 实验方案](experiments/EXP-05-java-timezone-automation.md) 已编写。建议独立 Python 3.11+ 标准库工具，保持两工程代码、断言、POM 与参数差异不变。十组 Maven 调用预计 300 次 Java 测试执行（60 个独立方法）、130 份 XML、990 行正式 RESULT。固定独立预期清单、完整证据归档、正/反面验证、差异比较、故障注入、离线复验及 JSON/Markdown 报告均已定义；用户已确认方案，AI 已提交固定清单、执行器、验收器、报告和 34 个 Python 自测。首次交付每组预期 CONTROL 191，遗漏 24 行 Spring A21 注册诊断。修复后每组正式 RESULT 198、CONTROL 215、旧观察 77；Python 自测增至 38。

首次执行归档 20261212T160438Z-b512bafc（被测提交 dead3bb10215f5670472cdfb151db0c881027f71）：34/34 Python 自测，240/240 Java 测试、102 份 XML、810 行 RESULT；java-lab 五组及 Spring UTC Maven 构建成功。验收器遗漏 A21 四个 registration CONTROL 键（各六次），将合法输出判为 FIELD_COUNT。检查 RecordingScheduler.schedule、CronRegistration.capture、DefaultCronTest（2 次 capture）、ExplicitCronTest（4 次 capture）、RPT-03 第 6 节；确认每次 capture 注册两个任务，各输出类型及表达式两行，因此每 JVM 固定 24 行。原始控制台及 XML 的这 24 行多重集合一致。归档 ZIP SHA-256 88ef22593dd48135c927ffb8f751219f16acbe7bb92d85b5c0ceaf07fe5ca1b5，444 项归档文件哈希均与清单匹配，前后 Git 状态一致。剩余四组未执行，整体验收 FAIL，未执行真实归档故障注入。修复：manifest 增加四条 count=6 固定值规则，其他字段仍默认一次；校验全部出现次数及每次值，新增四个正/负自测；失败终端输出详细检查原因。未修改 Java 代码、POM、旧测试或原有预期值。待用户使用修复提交重新运行完整十组矩阵及 38 个 Python 自测。

## 5. 协作交接

EXP-04 已正式验收。EXP-05 已定位并修复首次验收工具误拒绝；下一步由用户更新代码，从仓库根目录重新执行 python tools/timezone-matrix/run.py，工具自动运行 Python 自测、Java 矩阵及真实归档副本故障注入；保留首次归档，提供新完整归档并执行离线 verify。AI 验收后才可判定 OBJ-01-A 整体是否通过，之后进入 OBJ-01-B。

原始实验证据继续本地保留。新对话先读本文件、AGENTS.md、OBJ-01-A 及四份报告，不重做已验收实验。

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

最新仓库 HEAD 以 Git 为准；后续纯文档提交不等于实验代码发生变化。

## 7. 新对话启动方式

在新对话发送：

> 继续 https://github.com/valuetodays/datetime-lab 的研究。请先读取 README.md、AGENTS.md、docs/PROGRESS.md、当前实验方案及相关报告，按记录的协作方式接续。请先确认 EXP-05 执行证据是否提供；未提供则按工具 README 交付运行，提供后验收。

如旧对话原始日志不可访问，重新上传所需文件即可。不依赖聊天记忆恢复实验结果。
