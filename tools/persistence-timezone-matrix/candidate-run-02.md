# EXP-09 补充及同提交回归：真实运行与正式门槛审查

2026-12-13，用户在原 VMware Ubuntu 环境执行。两份归档同一被测提交 `f2c2038f78dd8824aff1b0a9af72b38b3053ca12`。**SUPPLEMENT_PASS 与 CANDIDATE_PASS 均真实通过；尚非全部正式 AC 验收。** 本次审查不是 RPT-09。此前候选归档 aa92493 保留，不混入本次统计。

## 1. 证据

| 项 | 补充 | 核心回归 |
|---|---|---|
| ZIP | 20261213T073238Z-7703f176-supp.zip | 20261213T073426Z-9949e542.zip |
| SHA-256 | 170e18caa42f802b9dbf594eb8bcc01c3ac2a75e91f4b5c89dcb6bff089e6965 | cabd2132f77ac5a3021592242c88eccf356d40993c8a7bf7b58e3000514ccf86 |
| UTC 执行起止（run.json） | 07:32:38.799118～07:34:24.552459 | 07:34:26.058374～07:38:41.004391 |
| 原始证据文件哈希 | 10/10 | 108/108 |
| transcript 操作记录 | 446 | 1379 |
| TRACE 原始事件 | 1674 | 55676 |
| Python 测试 | 29/29 | 29/29 |
| Surefire Java 测试 | 13/13，无跳过 | 13/13，无跳过 |
| 归档注入记录 | 5/5 | 20/20 |
| 用户提供 cleanup JSON | m01 rc=0，容器、网络、卷移除 | 同左 |

AI 实际重算两 ZIP SHA-256、118项原始文件哈希；ZIP 无损坏、无额外原始文件。两个 run.json 的 before/after 四组97输入映射相同，HEAD相同，controlledStatus均空（fullStatus不要求相等）。实际 JAR 清单为 MyBatis3.5.19、MP3.5.19、MyBatis-Spring3.0.6、Boot3.5.16、Hikari6.3.3、Connector/J26.10.0、protobuf4.36.1，ENV 为 Temurin25.0.2+10-LTS/tzdb2025b、STATE 为 MySQL8.4.11。两次使用独立 server_uuid，不混淆连接ID。AI 没有独立重新运行真实 Maven/MySQL 或原始 replay/注入工具，也未逐个97文件与远端 Git blob 比对；用户真实执行中的同源 replay 和注入均记录通过。

## 2. 独立复核

AI 在本地 Python 直接解析归档 transcript Base64事件、SQL响应和固定样本，未调用被测 Java/框架：

- 独立从样本、时区和契约重新计算补充215行键的值及430条双 Session CLI 观察（含72 TS/DT对照、12 Calendar、108池化、6全局注册含种子、9同表、6双池、2自然回收），全部匹配。108独立 UTC JDBC Reader 逐值核对，108池化读写键的物理ID与对应状态一致。
- 4842核心框架键无重复/缺失、输入/输出语义正确；936写行×2 CLI=1872项，逐列独立复算字段、TIMESTAMP epoch及非目标列 NULL。668条 ODT/ZDT 读的 instant/实际 offset 与 Reader C 一致。
- 1178专项键：880 RESULT 全OK、34预期拒绝全ERROR、264 OBSERVE中176 OK/88 ERROR。核对全部专项 RESULT 读值、epoch、拒绝状态及1060 CLI存储行键、正式预期值和非目标列NULL；探索性写入值不擅自升级为正确性结论。矩阵值预期按已归档冻结清单比较，不称为全部独立重新推导。
- 核对649审计行/拒绝键及463逐步CLI记录的唯一性与成功退出；候选工具自动核对每步值。核对75组旧/新/替换连接ID、旧Session与缓存保持、KILL成功、旧ID消失。21个NEG证据键均通过；独立由15条wrong-zone记录计算 NEG07 的五JVM偏差（0/+8/-5/0/+5.5h，每项3 Global）。25类故障注入报告的目标维度均匹配设计，其中 ALL_RESULT/MICRO 同错一致但正确性FAIL；HASH证据完整性FAIL。
- 未声称已独立重算全部 TRACE、所有 G05/G06 动态数值或全部故障注入；其结果以用户同源自动验收与原始归档为依据。

## 3. 补充关键现象

- Registry only 的 null/TIMESTAMP 仍 InstantTypeHandler，BIGINT 选 OnlyBigint；Both includeNullJdbcType=true 后 null/TIMESTAMP/BIGINT均 Both；Both 后注册 OnlyBigint 仅覆盖 BIGINT。四组合匹配预期。
- 独立 DATE 种子 2027-01-01：自动 ResultType 路径实际 getDate（java.sql.Date），显式 ResultMap 默认 DateTypeHandler 路径实际 getTimestamp（java.sql.Timestamp），两者最终 util.Date 同为 2027-01-01T00:00:00Z。不能以最终值相同推断 Getter 相同。
- MP全局配置 Instant→EpochMillis 在三代表环境实际生效，独立BIGINT种子读取及新写行正确；非默认 Handler 必须与存储契约匹配。
- 六 Session × T1/T2 的 UTC Calendar 写/读相同并不消除 Session 偏差。纽约冬样本实际写入 UTC22:30，夏样本21:30，两个样本 Java 均读回17:30。上海写入 UTC09:30。真实绑定与读取包含 UTC Calendar。
- 同表 DB Clock=U1 / App Clock=T1：省略列 TS17:31Z、DT17:31；应用fill TS17:30Z、DT次日01:30；显式NULL两列均NULL。三环境均一致，SQL列决定生成来源。
- P01、Shanghai/-05，池化 readback 为17:30Z，独立UTC JDBC Reader 实际读次日06:30Z；trace/plain 同语义，说明代理不是该偏差的原因。两正确契约池（UTC及-05）隔离验证成功。
- 自然回收实际观察到：maxLifetime=30000ms，ID254→255，轮询29164ms，旧ID不可见；idleTimeout=10000ms，ID258→259，轮询31027ms，旧ID不可见。轮询耗时不是精确退役时刻，不能据此承诺回收毫秒级时限。

## 4. AC 逐项审查

| AC | 判定 | 原因 |
|---|---|---|
| 01 | PASS | 固定版本、依赖、JAR与实际环境 |
| 02 | 待补证 | 已验证注册、自动DATE、覆盖及NULL；R04规定 Instant+TIMESTAMP 精确覆盖，现 RegistryTest 实际只注册 BIGINT；R02 的 TIME 特殊读 Getter 未真实验证，写仅 recorder；R03 只有选择类断言，显式 DATE 映射实际绑定仍待补。 |
| 03 | PASS | 9×5、独立种子、原生 JDBC、双协议实际类及代表环境；协议额外服务端证据归 AC15 |
| 04 | 待补证 | CRUD、Wrapper、XML显式、全局注册均通过；MP10要求 XML SELECT 自动读路径独立验证，现仅有 XML 显式 ResultMap 与 BaseMapper 自动读路径。 |
| 05 | PASS | 六契约普通/边界，UTC Calendar六Session，负epoch、Long上下界、精度、DST fold；未外推任意 gap/非典型组合 |
| 06 | PASS | 固定/动态应用时钟、fill生命周期及逐步CLI |
| 07 | PASS | DB函数、默认/更新及同表来源对照 |
| 08 | PASS | 八配置+preserve=false、init marker/无marker、真实池化读写 |
| 09 | 待补证 | 15组同ID Session污染及marker保持、CLI偏差已通过；冻结预期LC02还要求独立UTC JDBC Reader 对该同一污染写行取证。S06独立Reader验证的是初始化错配行，不是LC02借出后污染行。 |
| 10 | PASS | 同错抵消独立CLI检出 |
| 11 | PASS | 75组真实失效、新旧ID及主动淘汰；两自然回收均实际观察 |
| 12 | PASS | 重建恢复与P04错配反例 |
| 13 | PASS | 双池正确C/S隔离及非法init拒绝 |
| 14 | PASS | 15环境核心和补充矩阵四维 |
| 15 | 待补证 | 独立种子、CLI、实际调用、668 ODT/ZDT Reader offset、trace/plain池化语义对照通过；主方案第3节另要求服务端 PreparedStatement 计数，原始 transcript 无 Com_stmt_prepare/execute 等计数，只有实际实现类；第6节要求配对无代理验证生命周期，当前未在同一失效/淘汰机制做真正配对。 |
| 16 | PASS | 17类/21键业务NEG，NEG07独立差值核查 |
| 17 | PASS | 原始哈希、用户同源复验/25注入、29测试；AI复核原始证据及注入维度未重跑注入 |
| 18 | PASS | 两次清理证据、旧实验保持，范围未扩 |

**14项满足，4项仍有原方案明文证据缺口。** 无运行失败，不要求用户重复已通过矩阵来解决代码缺项。剩余工作限定于上述四项：R02/R03/R04最小真实SQL探针、MP10 XML自动读、LC02独立UTC读、实际服务端计数及配对生命周期；冻结新增输入及证据，提交后提供针对性执行，并按最终被测代码完整回归要求确认是否需要全量回归。非典型DST/超出目标的组合不另立新验收项。未完成前不签发 RPT-09，不提升 B25～31；OBJ-01-B 保持24/49。