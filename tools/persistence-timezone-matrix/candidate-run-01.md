# EXP-09 候选版第一次真实运行证据审查

2026-12-13，用户执行，AI 根据上传 ZIP 和 cleanup JSON 独立核查。此为候选版记录，不是 RPT-09，不提升 B25～B31 状态。

## 1. 归档与基线

- 被测提交：aa924933325764bccb479374750febb77e65dca8
- ZIP：20261213T071337Z-36d65c76.zip
- SHA-256：71982467795a9d7b7fac54f5692095bd2649665ddeaf895e9aa05778eb52ef06（AI 重算与终端一致）
- 执行：2026-12-13 07:13:37.297411Z 至 07:18:32.600492Z（run.json 所记执行时间，不含之后归档故障注入及清理）。
- 82 个受控输入哈希在运行前后相等，HEAD 相同，controlledStatus 均为空；ZIP 内 evidence-hashes.json 所列文件全部重算匹配。validation.json、fault-injection.json、report.md 为派生报告，未纳入原始证据哈希清单，不能替代原始记录。
- 23 Python 自测及 13 Java Surefire 测试通过。实际依赖 JAR 清单：MyBatis 3.5.19、MP 3.5.19、MyBatis-Spring 3.0.6、HikariCP 6.3.3、Boot 3.5.16、Connector/J 26.10.0（SHA-256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e，与 RPT-08 一致）、protobuf 4.36.1。原始 ENV/STATE 记录 Temurin 25.0.2+10-LTS、tzdb 2025b、MySQL 8.4.11。
- cleanup JSON m01 rc=0，容器、网络、数据卷移除成功（上传者真实环境记录，AI 未直接访问其 Docker）。

## 2. 运行器结果与独立复核范围

运行器结果 CANDIDATE_PASS，coverage/correctness/consistency/evidenceValid 全 true，issues 空；formalAcceptance=false。20 种归档故障注入记录全部符合预期；17 类业务反面对照共21键均 true。AI 查阅全部故障注入结果与维度，但本次未在独立环境再次重放20类注入或执行完整原验证器。

AI 用独立 Python 读取原始 transcript（1379 条操作记录、55676 TRACE 事件），重算 ZIP 及归档哈希；逐键复核 4842 核心写读记录、输入/输出语义，独立以 UTC 样本和 Asia/Shanghai 字段计算 936 写行在两个 CLI Session 的1872条观察（含 TIMESTAMP epoch、其他列 NULL）；复核1178专项原始键及预先声明的 RESULT 读值/epoch、预期拒绝；检查75组 lifecycle 的旧/新/替换真实ID、Global 与旧 Session、管理员 KILL 及旧 ID 消失；核对649审计行/拒绝及463逐步CLI键数量与成功退出。未声称对全部 TRACE、所有专项 CLI 字段、输入与远端 Git 内容逐文件独立重算或重新执行 Maven/DB。本次是原始证据定向独立复核，而非最终 AC 全量审计。

| 范围 | 实际 |
|---|---:|
| G09 | 756写、3006读 |
| G04 普通矩阵 | 180写、900读 |
| 核心批次 | 88 |
| 核心CLI（含15池污染/淘汰的60条观察） | 1932 |
| G02/G04 专项 | 1178（880 RESULT 全OK、34 REJECT 全ERROR、264 OBSERVE 中176 OK/88 ERROR） |
| 专项 CLI | 1060 |
| G05/G06 | 649结果/拒绝、463逐步CLI、305最终CLI |
| G07 | 54配置、228 CLI |
| G08 Global/KILL | 75组、450 CLI |
| G03 MP | 60 SQL操作、18 CLI |
| 全部 OBSERVE | 270（179 OK、91 ERROR，含6 MP 观察） |

## 3. 关键已测现象（限定版本、环境、路径）

- 15环境与K1/K2/K3补充矩阵中，默认框架及6种自定义契约的正式普通样本均达到预期。框架并未消除 JDBC/Session 语义。
- MP 特殊 BIGINT 字段：autoResultMap=false 的默认读路径尝试 getTimestamp，实际 22018（LONG→Timestamp 不支持）；显式 Handler 正确。Wrapper 默认 eq 返回0行，显式 mapping 返回1行（NEG10/11）。
- strictUpdateFill 对已存在非NULL时间不覆盖：目标17:31，实际仍17:30（NEG08）。
- NOW 与 UTC_TIMESTAMP 插入 TIMESTAMP 的语义不同：S=+08 的 UTC_TIMESTAMP 结果实际09:30Z，而目标17:30Z（NEG09）。
- 默认 Shanghai JVM、G=-05：真实存储 epoch 1798785000，偏晚13小时，读回仍原17:30Z（NEG01/02）。同物理 Session 污染与错误初始化均可造成+5h（NEG12/13）；错误策略重建仍可+5h（NEG15）。
- P05 实例：旧 ID 877，Global +08→-05 后旧 Session 保持+08；新 ID 880 与 KILL 后替换 ID 883 均为-05。75组均有独立管理员动作与物理身份记录。
- NULL 与0分离；Date 输入123456微秒后仅123000微秒，差456微秒（NEG16/17）。同错一致故障注入 ALL_RESULT、MICRO 的正确性失败而一致性仍通过，符合预期。

## 4. 下一步与正式门槛

候选版已真实通过，不重复历史实验，不因候选通过删减原 AC。参照 coverage-review.md，补齐 Registry 注解/自动映射、MP 独立全局注册、Calendar 错配及边界组合、应用填充与数据库DEFAULT同表、各连接配置池化 MyBatis 对照、双池正确契约、自然回收观察、无代理机制覆盖及独立证据。冻结补充预期与执行键，完成实现后再提供用户执行入口；最终审查须确认全部正式AC，保留本次归档对应的原提交。当前不编写 RPT-09，OBJ-01-B 仍24/49。
