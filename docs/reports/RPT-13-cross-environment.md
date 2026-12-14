# RPT-13：跨运行环境数据写读与多应用 MySQL Session 隔离

## 1. 验收结论

2026-12-14，EXP-13 的 AC-EXP13-01～12 全部满足，B41、B42 在约定范围内正式验收；AC-B10 在 EXP-13 指定范围通过。OBJ-01-B 累计 42/49（85.71%），A01～A34 已验收，OBJ-01 整体尚未通过。B43～B49及15环境最终综合验收留 EXP-14。未提前选定唯一生产存储契约或最终工程规范。

依据：[正式方案](../experiments/EXP-13-cross-environment.md)、[独立预期](../experiments/EXP-13-cross-environment-expectations.md)、[Prepare审查与冻结](../../tools/cross-environment-matrix/prepare-review.md)、[Pilot审查](../../tools/cross-environment-matrix/pilot-review.md)。

## 2. 实际运行证据

- 被测 HEAD：07c2342a18ba1000d632af089b914b81da8c6706（正式矩阵；后续纯文档提交不改变被测版本）。
- Run ID：20261214T140830Z-92c2f712。
- ZIP：matrix-20261214T140830Z-92c2f712.zip；SHA-256：52a7e1a3542f1f6cfd8f1cdd87c79c63a400d831769715f39f86d1ea7e3ae545。
- 同名 .verify.json、-cleanup.json 已提供；原档保留用户本地。
- 冻结 manifest SHA-256：682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89。
- 69个唯一归档文件，68项封存哈希独立重算一致；71受控输入前后哈希与清单相等。652有序动作的实际key/op序列与冻结清单完全一致。
- 用户实际 RUNTIME_PASS / VERIFY_PASS，清理前后四维全部PASS、错误为空。6份JUnit XML：26/26（历史22、新Guard4），无失败/错误/跳过；Python15/15。Driver SHA-256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e。
- 实验环境继承已冻结基线：Ubuntu24.04.4/Python3.12.3、Temurin25.0.2+10-LTS、Maven3.9.11、Boot3.5.16、MyBatis/MP3.5.19、MyBatis-Spring3.0.6、Hikari6.3.3、Connector/J26.10.0、MySQL8.4.11、System UTC；实际镜像固定digest 0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364。
- server UUID dfb05b2d-f7c7-11f1-83d7-8ed2022bfcd9。容器所有权/启动时间/PID/重启计数前后不变，restartCount=0。Global恢复SYSTEM，内外cleanup一致OK，实际清理m01容器/卷/网络，其他容器仍保留。启动阶段5次就绪探测exit=1（4次socket未就绪、1次临时认证失败），随后正常，无业务阶段失败。

| 指标 | 实际 |
|---|---:|
| 有序动作 | 652 |
| JVM启动/退出 | 49/49 |
| 正常订单 | 51 |
| HTTP（210正常+3拒绝+2 NEG01） | 215 |
| 控制HTTP（另计） | 23 |
| CLI订单查询 | 264 |
| SQL/EXEC | 263/263 |
| MAP（NEG01直接JDBC无MAP） | 262 |
| BIND / READ事件（含游标与wasNull） | 625 / 1439 |
| STATE（含49启动） | 263 |
| COMMIT / guard拒绝 | 212 / 3 |
| DML记录 / DTO | 102 / 51 |

原始事件首尾monotonic差136.452689854秒（仅652动作）。runId时间14:08:30 UTC至ZIP result.json文件时间约14:11:14，约164秒，包含准备、MySQL启动、动作及清理，不是精确端到端计时，未覆盖全部最终归档/复验。不得追溯修改EXP-13记录机制。

## 3. G01/B41 跨环境交叉读取

15条有向路径（A/B各覆盖15种基础环境，15种不同JVM有向对、6种Global有向切换），每条3存储。45订单、45 JVM启动/退出、180 HTTP、225业务SQL、225 CLI。A创建并提交退出，B在不同JVM与Global实际读取未付订单并支付、提交退出，A′恢复A环境新进程实际读取已付订单。使用同一实例/表/订单ID，三角色真实物理连接不同。未使用缓存或重新种子代替跨环境接力。

所有正常订单的T0=2026-12-31T17:30:00.123456Z，E0=2026-12-31T18:00:00.123456Z，P0=2026-12-31T17:45:00.654321Z；对应1798738200123456/1798740000123456/1798739100654321微秒。未支付时paidAt及settlementDate为NULL；支付后结算日期2027-01-01，业务区Asia/Shanghai。TS6两CLI显示差8小时但epoch相同；UTC DT6字段两CLI不变；BIGINT精确整数相同。HTTP、物理值及真实JDBC绑定/读取均与独立预期一致。

## 4. G02/B42 多应用 Session 隔离

A PID31025（Asia/Shanghai）、B PID31069（America/New_York）在全部五阶段同时存活，同账号lab_exp10@%、同server UUID，独立物理连接。实际Driver缓存转换区UTC。

| 阶段 | Global | A物理连接/Session | B物理连接/Session |
|---|---|---|---|
| 1 初始 | +08:00 | 375/+00:00 | 377/+00:00 |
| 2 污染B | +08:00 | 375/+00:00 | 377/+05:30 |
| 3 改Global | -05:00 | 375/+00:00 | 377/+05:30 |
| 4 重建A | -05:00 | 401/+00:00 | 377/+05:30 |
| 5 重建B | -05:00 | 401/+00:00 | 412/+00:00 |

6正常订单、30正常HTTP、3拒绝HTTP、36业务SQL、36 CLI、23控制HTTP。污染B的三次请求均HTTP409/EXP13_SESSION_CONTRACT，无业务SQL且对应拒绝键前后无行；A继续正常支付/读取。普通新连接400继承-05:00；已有Session不变。PROCESSLIST两次返回0证明375、377旧连接关闭；新ID401、412保持UTC，另一个连接不变；JVM未重启。Global变化不应成为正确K3应用的固定业务拒绝条件；Session/Driver不一致必须拒绝。结论限于本实验独立物理连接及K3契约。

## 5. NEG01 与故障注入

错误Writer PID32226/ID422，Driver UTC而实际Session -05:00，真实Timestamp绑定原T0/E0，数据库物理时间+5小时。正确K3 Reader PID32384/ID428读出22:30:00.123456Z及23:00:00.123456Z，独立CLI epoch微秒1798756200123456/1798758000123456；+08显示次日06:30/07:00。paidAt和结算NULL，有效期仍30分钟。正确读者不能自动恢复错误写入。正常业务无绕过guard；NEG02为G02三拒绝。

| 注入 | 命中 | Coverage | Correctness | Consistency | Evidence Valid |
|---|---:|---|---|---|---|
| FI-01 | 1 | FAIL | PASS | FAIL | FAIL |
| FI-02 | 1 | PASS | FAIL | FAIL | PASS |
| FI-03 | 54 | PASS | FAIL | PASS | PASS |
| FI-04 | 32 | PASS | PASS | PASS | FAIL |
| FI-05 | 19 | PASS | PASS | PASS | FAIL |
| FI-06 | 1 | PASS | PASS | PASS | FAIL |

用户实际副本变异报告6/6符合预期，108处命中（各注入计数合计）；不将不同注入的命中视作独立业务案例。FI03表明全体相同错误仍可一致；FI04/05说明哈希有效也不能代替物理身份语义检查。

## 6. 验收标准逐项判定

| AC | 结论 | 证据 |
|---|---|---|
| 01 | PASS | 实际版本/环境、固定镜像/Driver哈希、K3状态及测试报告 |
| 02 | PASS | 15路径、45订单、652有序动作 |
| 03 | PASS | B真实未付GET/SELECT、全字段及NULL |
| 04 | PASS | 45跨环境支付、原时间保持、正确P0/DATE |
| 05 | PASS | A退出、A′新进程已付GET，同实例连续 |
| 06 | PASS | 264 CLI物理值及三存储精度、625 BIND、1439 READ |
| 07 | PASS | G02两JVM同时存活、同UUID/账号、独立物理ID |
| 08 | PASS | B三拒绝、A正常、拒绝键无行 |
| 09 | PASS | Global变化、旧Session保持、普通新连接400继承 |
| 10 | PASS | 375→401、377→412真实重建及恢复 |
| 11 | PASS | NEG01/02、六变异、四维及26 Java/15 Python |
| 12 | PASS | 归档哈希、71输入、清理/实例连续、范围与历史保护 |

## 7. 独立复核范围与限制

AI在本地直接读取用户ZIP，重算ZIP/68封存文件/manifest哈希、71输入前后映射，读取原始JUnit XML及依赖/commands/cleanup；独立Python模型以整数微秒和固定偏移逐条核对215业务HTTP、264 CLI、263 SQL操作顺序、212事务提交、214请求STATE及49启动状态、23控制请求、51物理角色、49 JVM活跃集合、全部625 BIND及1439 READ记录（读取值与BIGINT wasNull断言），无差异。原始服务端HTTP与客户端记录关联；原始全量Mapper/BoundSql、驱动执行警告等细项依据用户实际同源verify结果。六归档副本注入依用户上传报告核对，AI未独立重跑同源verify或变异程序，也未重新运行Java/MySQL。接受依据为用户真实运行及AI独立原始证据复核结合。

非穷举所有环境对；非并发同单支付、分布式事务、跨实例迁移或吞吐性能测试；不覆盖其他驱动/数据库版本、系统/容器时区变化或未经研究的日期边界。固定UTC System是控制条件，不是生产必须UTC的结论。实验控制通道及单连接池不是生产配置建议。

## 8. 下一步

EXP-14 仅讨论 B43～B49 及最终 OBJ-01-B 综合验收方案，先明确历史证据复用、最终15环境矩阵、报告生成及判定，不重跑历史，不提前认定总体通过。用户新增约定：从 EXP-14 起，Python执行命令附预计耗时；终端及结构化归档记录UTC开始/结束时间、单调总耗时、关键阶段耗时和执行状态（成功失败均记录），不追溯修改EXP-01～13。重要决策逐项确认后再实现。
