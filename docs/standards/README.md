# Java 后端日期与时间管理工程规范 V1.0

发布日期：2026-12-15。依据 [OBJ-01 最终综合验收](../objectives/OBJ-01-acceptance.md)、[研究发现 FND-01/02](../findings/README.md) 及 RPT-01～14；用户已确认总体推荐结论并授权编写规范。本版为项目工程规范，具体应用须按自身实际版本、范围和契约验收。

## 1. 默认基线（SHOULD）

| 项目 | 默认推荐 |
|---|---|
| Java真实事件 | Instant |
| 当前时间 | 注入Clock.systemUTC()，同一事件一致采样 |
| 业务时区/日期 | 显式ZoneId / LocalDate、DATE |
| 存储 | 明确UTC DATETIME(6)，显式Handler；允许符合契约的TS6或BIGINT微秒 |
| 精度 | 微秒，外部超精度默认拒绝，自产时间显式规范化 |
| JDBC | K3，实际Session +00:00，保留微秒，连接污染拒绝 |
| HTTP | 明确offset的ISO 8601请求、UTC响应 |
| 查询 | 左闭右开，显式业务日历 |
| 调度 | 显式业务Cron zone |
| 耗时 | System.nanoTime()差值 |
| 外部时区 | 不作为业务正确性的隐式前提 |
| 验收 | 15基础环境（按适用范围）、覆盖/正确/一致/证据四维 |

默认方案不等于唯一正确方案。三存储契约均在实验指定范围内通过；UTC DATETIME(6) 是工程默认推荐，不是性能结论。其他实现需有明确契约和实测证据。

## 2. 规范目录

| 编号 | 文档 | 规则 |
|---|---|---:|
| STD-00 | [总则与适用范围](STD-00-general.md) | 6 |
| STD-01 | [时间语义与 Java 时间类型](STD-01-time-semantics.md) | 5 |
| STD-02 | [Clock 与业务时区](STD-02-clock-and-zone.md) | 8 |
| STD-03 | [HTTP API 时间传输](STD-03-http-api.md) | 9 |
| STD-04 | [JDBC 与 MySQL Session](STD-04-jdbc-session.md) | 6 |
| STD-05 | [数据库时间字段选型](STD-05-database-storage.md) | 8 |
| STD-06 | [时间精度及转换规则](STD-06-time-precision.md) | 6 |
| STD-07 | [MyBatis / MyBatis-Plus 与 TypeHandler](STD-07-persistence-mapping.md) | 5 |
| STD-08 | [时间范围查询及业务统计](STD-08-query-and-statistics.md) | 7 |
| STD-09 | [定时任务与业务日历](STD-09-scheduling-calendar.md) | 5 |
| STD-10 | [自动化测试及工程验收](STD-10-verification.md) | 8 |

合计 73 条规则。MUST为适用范围内强制要求，SHOULD为可记录例外的默认推荐，MAY为可选契约。规则编号为稳定引用；不因章节重排改变。

## 3. 使用方法

先读[STD-00](STD-00-general.md)，明确应用范围与契约；再按STD-01～09实施相关技术层；最后使用[STD-10 发布与代码审查清单](STD-10-verification.md)实际验收。技术负责人、开发人员和AI辅助研发共同采用同一规则编号。存量项目先审计再迁移。

实验已验证范围与未验证范围均以STD-00及各报告为准。文档代码为参考实现/片段，本次纯文档提交未重新编译或执行；项目引用前须测试实际接口、版本与配置。规范制定不修改正式实验及其原始验收结论。

## 4. 版本记录

| 版本 | 日期 | 说明 |
|---|---|---|
| V1.0 | 2026-12-15 | 基于已确认工程推荐结论建立STD-00～10；规则、示例、证据及验收清单。 |

