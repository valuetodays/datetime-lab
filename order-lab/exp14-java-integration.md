# EXP-14 Java 集成层（第一阶段候选实现）

状态：D01～D09、正式方案及独立预期经用户确认，新增 Java 层候选；未在固定 VM 编译或运行，非验收。Python 独立模型及候选清单生成器已新增，详见 [工具README](../tools/integration-timezone-matrix/README.md)；编排、冻结、独立验证和报告仍待实现。历史 Java、XML、DDL、POM 不变。

- HTTP：复用 Exp13Main 正常模式及原 EXP-12 业务，启动参数/请求头按历史工具。
- Reader：独立 MyBatis-Plus Configuration + SqlSessionFactory、Hikari K3、原 Exp13 guard/trace 和 Exp12 MAP；无 Spring Web 启动、无新 HTTP 接口。只读事务逐动作 rollback。实际结果通过 EXP12 base64 事件线（带 case），新增 EXP14_* 事件。全部范围/周期从实际 SQL 独立 SELECT 成员和 COUNT；没有 Python 预计算结果作为实际数据。Reader 完整 cohort SELECT 不按预期 ID 列表或业务区过滤，避免隐藏错行；C02 DATE 独立。
- XML：从历史 24 SELECT 原样派生，仅表名和 namespace 改变；新增 3 cohort SELECT（引用原 EXP-12 resultMap）和 6 错误 BETWEEN SELECT。无历史表/种子。
- NEG02：单独 Exp14NegativeWriter 进程（新文件位于 ordercross 以访问既有包级 trace，旧实现不改）；实际 Driver UTC/Session -05，先调用真实 guard 确认拒绝，再仅此路径绕过 guard，实际绑定三原始时间点，提交 N1 后关闭连接；需由独立正常 Reader 和 CLI 验证错写。不得用于正式正面数据。
- 五项 Java 契约测试：24 旧新 SQL 及绑定对照、全组映射、错误 BETWEEN、周期/严格精度、wire/scope。测试尚未运行。

## Reader wire（候选，机器清单审查前冻结）

主类 io.github.valuetodays.datetime.orderintegration.Exp14ReaderMain，参数 expectedJvmZone expectedGlobal actions.tsv，使用已有 EXP10_PASSWORD 与固定 DB URL/账号。TSV UTF-8 每行 caseId / operation / storage / scope / 参数（TAB 分隔、无表头）；scope 仅 EXP14-字母数字连字符-，以 -ts-/-dt-/-us- 结尾，ID 为 scope+O01 等。scope 不含 SQL LIKE 通配符，程序追加 %。动作键唯一。

| operation | 参数 |
|---|---|
| snapshot | 三个显式 as-of Instant |
| range | created/paid/expired/settlement、start、end（Instant 或 LocalDate） |
| period | 字段、day/month/year、ISO label（Shanghai；settlement 为 DATE） |
| wrong-default-day | 本组 O02 实际物理 ID |
| wrong-utc-day | 事件字段、日期 |
| wrong-between | start、end（Instant） |

period 由 Java QueryBounds/BusinessCalendar 计算真实边界。Python 后续列出全部总量和子桶动作，并从原始记录校验桶顺序、互斥、总集合；不在 Java 中虚构空桶。snapshot 输出实际 ROW、计算结算日期、三个 EXPIRY 和 ROW_DONE；query 输出 RANGE/COUNT/MEMBER/QUERY_DONE；ACTION、STATE、MAP、SQL、BIND、EXEC、READ、TX、ACTION_DONE 关联实际 case。BOOT/END 及 ENV 不带 case。非法动作或 JDBC 错误非零退出，保留日志。

NEG 主类 io.github.valuetodays.datetime.ordercross.Exp14NegativeWriter，参数 EXP14-...-NEG-ts-N1 caseId，限定 UTC/G0。Python 管理独占实例、初始无行和后续正确 Reader/CLI 检查，不能仅依赖 writer 成功输出。该入口不属于正面矩阵。

当前未执行 Maven 或 MySQL：AI 环境仅 JDK21，无 Maven/Docker/固定依赖环境。后续实现完整 Python prepare 后在用户 VM 统一构建、自测及审查。不得据本文件宣称 Java 测试通过。
