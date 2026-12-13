# RPT-09：持久化框架时间处理机制及连接池时区一致性

## 1. 正式验收与证据

2026-12-13，EXP-09 在指定范围正式通过，B25～B31 验收，OBJ-01-B 累计 B01～B31（31/49）。18项 AC 全部满足；本结论仅限冻结版本、样本、路径与环境，不是 OBJ-01-B 整体验收。依据 [正式方案](../experiments/EXP-09-persistence-framework-time.md)、[独立预期](../experiments/EXP-09-persistence-framework-time-expectations.md)、[补充预期](../../tools/persistence-timezone-matrix/supplement-expectations.md)、[收尾预期](../../tools/persistence-timezone-matrix/closure-expectations.md)。前两次候选审查 [run-01](../../tools/persistence-timezone-matrix/candidate-run-01.md)、[run-02](../../tools/persistence-timezone-matrix/candidate-run-02.md) 为历史，不混入最终统计。

正式被测提交 [c8a9f359a96baf54bbff532709222d1c8110fc4b](https://github.com/valuetodays/datetime-lab/commit/c8a9f359a96baf54bbff532709222d1c8110fc4b)。三个独立执行、同一 HEAD，各自包含 manifest、原始 transcript、依赖/Surefire、输入快照及证据哈希，分别清理。

| 入口及归档 | SHA-256 | 执行 UTC 起止（run.json，不含后续重放、注入、清理） |
|---|---|---|
| closure_run.py / 20261213T075550Z-ec00ad87-closure.zip | c37bcdd1426e5550b2b4fe20253f5606d20758023557714855e4dc27d9b5d07b | 07:55:50.817537～07:56:21.507443 |
| supplement_run.py / 20261213T075623Z-ece00a32-supp.zip | 0d3442086e839b94222afebcc82623eb5c510d9efd2c9f5d0cb4c265fb20fa9f | 07:56:23.210181～07:58:06.125865 |
| run.py / 20261213T075808Z-469f1a8f.zip | e71770a3b4201c7c3a10cb623495f2e62bd9b284a79751156354dba9412ad35c | 07:58:08.411892～08:02:12.841029 |

用户执行 CLOSURE_PASS/SUPPLEMENT_PASS/CANDIDATE_PASS；各自 coverage/correctness/consistency/evidenceValid 全 true、issues 空。各工具保留 formalAcceptance=false（机器不签发正式研究结论）；正式验收由本报告结合全部证据给出。三个独立 cleanup JSON 均 rc=0，容器、卷、网络均报告移除成功。

AI 独立复核：本地重新计算3个ZIP SHA-256及128项原始文件哈希（10+10+108），核查原始文件集合、ZIP完整性；108项受控输入六份运行前后映射一致、HEAD一致、controlledStatus为空；检查三次 Surefire 的13测试无失败/跳过，Python 33测试通过，31项注入记录及目标维度相符。直接解析 Base64 Java 原始事件与CLI请求响应，不仅依据 validation.json。独立计算4842核心键及936写×2 CLI的1872条字段/epoch/非目标列NULL；对1178专项按冻结清单核查正式读取、拒绝状态、1060条成功写CLI覆盖及正式字段（未声称全部边界预期重新推导）。独立核对补充215行键、430条CLI，按实际W/S与样本复算108独立UTC Reader、六Session Calendar及代表环境DT/TS字段；收尾全部8原生映射及实际方法、4 XML成功/2拒绝、4生命周期的同ID/新ID及8独立UTC读、36条CLI、两协议三状态计数。审计649结果/拒绝及463逐步CLI、75次失效均查原始数量；详细动态判定、全部TRACE及其他专项由用户同源验证器执行，不宣称全部逐值独立重算。此前 run-02 已定向复核75次生命周期及其他原始证据，本次确认核心/补充回归与收尾均通过。AI未重新运行 Maven/MySQL 或原验证器及31次注入，未逐文件与108个远端源码blob比对；用户真实环境执行、同源重放及注入记录为证据。保留原归档绑定被测提交，不修改实验输入或以第一组输出替代独立预期。

## 2. 技术基线

Temurin25.0.2+10-LTS / tzdb2025b / release21；VMware Ubuntu24.04.4 LTS x86_64、Maven3.9.11、Python3.12.3；MySQL8.4.11，linux/amd64 固定镜像 `mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364`。MyBatis3.5.19、MyBatis-Plus3.5.19、MyBatis-Spring3.0.6、Boot3.5.16、HikariCP6.3.3、Connector/J26.10.0（revision fac9201148ebe3f84a5754cb86ebbacaf1cdce7f）、protobuf4.36.1。驱动JAR SHA-256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e，与RPT-08相同。独立 MyBatis 非池化、MP 池化及 Hikari 模块；实际运行类及依赖清单入档。System UTC；J五区 UTC/Shanghai/New_York/London/Kolkata；G三区 +00/+08/-05；K3完整15组，K1/K2代表环境及跨契约补充。应用账号仅实验库权限；改变Global为实验变量而非应用运行前提。

## 3. 实际覆盖

| 组 | 最终归档计数 |
|---|---:|
| G09 核心及补充 | 756写、3006读 |
| G04 普通契约 | 180写、900读 |
| G04/G09 共计 | 4842键、88批 |
| G04/G09及15单池污染/淘汰 | 1932 CLI |
| G02/G04 专项 | 1178键、10批、1060 CLI |
| G05/G06 | 649结果/拒绝（360 APP_ROW、272 DB_ROW、17 DB_REJECT）、463逐步CLI、305最终CLI |
| G03 MP 专项 | 60操作、18 CLI |
| G07 | 54配置、228 CLI |
| G08 Global/失效重建 | 75场景、450 CLI |
| S01～S09 | 18 JVM批、215行、430 CLI、108独立UTC读、2自然回收观察 |
| 收尾 | 5 JVM批、18行、36 CLI、8独立UTC读、4生命周期 |
| 单元测试 | 每次33 Python、13 Java |
| G10 | 17类NEG（21键）、20+5+6归档注入 |

核心1178专项：880 RESULT全部OK、34 REJECT全部ERROR、264 OBSERVE（176 OK、88 ERROR）；另有6 MP OBSERVE（总270）。探索成功不作为可移植映射正确性的证明。三个归档原始 transcript 操作记录220/446/1380，TRACE事件192/1674/55676，共57542。不同层级计数不可简单相加为统一用例数量。

## 4. B25：默认Handler及真实JDBC调用

| Java类型 | 默认Handler | 非NULL写/读 |
|---|---|---|
| Instant | InstantTypeHandler | setTimestamp / getTimestamp→toInstant |
| Timestamp | SqlTimestampTypeHandler | setTimestamp / getTimestamp |
| util.Date | DateTypeHandler | setTimestamp / getTimestamp→Date(ms) |
| OffsetDateTime | OffsetDateTimeTypeHandler | setObject / typed getObject |
| ZonedDateTime | ZonedDateTimeTypeHandler | setObject / typed getObject |
| LocalDateTime | LocalDateTimeTypeHandler | setObject / typed getObject |
| LocalDate | LocalDateTypeHandler | setObject / typed getObject |
| LocalTime | LocalTimeTypeHandler | setObject / typed getObject |
| Long | LongTypeHandler | setLong / getLong（NULL分离） |

Registry按精确 JavaType/JdbcType、null key、单一类回退，显式映射优先；已有 mapping 不因后来注册自动重建。UnknownTypeHandler按实际对象分派。S01 的 includeNullJdbcType false/true 及注册顺序实测：OnlyBigint 不替换默认 null/TIMESTAMP；Both 替换 null key，后续同键覆盖而其他键保持。独立DATE seed 的自动映射 getDate 与显式 ResultMap getTimestamp 最终 util.Date 相同，API不同。

收尾两个协议真实 SQL：util.Date+DATE → DateOnlyTypeHandler，setDate/getDate，存2026-12-31，返回00:00Z；TIME→TimeOnlyTypeHandler，setTime/getTime，存17:30:00，返回1970-01-01T17:30Z（限本UTC契约）。Instant 显式 jdbcType=DATE 仍 InstantTypeHandler、实际 TIMESTAMP binding；精确注册 Instant+TIMESTAMP 命中 CalendarInstant，实际 UTC Calendar overload，均存 epoch1798738200。

| Session status 增量 | 客户端 | 服务端 |
|---|---:|---:|
| Com_stmt_prepare | 0 | 8 |
| Com_stmt_execute | 0 | 8 |
| Com_stmt_close | 0 | 8 |

实际 ClientPreparedStatement/ServerPreparedStatement 类和会话计数同时支持协议结论。每组4写4读。不是网络抓包证明，也不将这一计数推广到任意SQL或连接配置。G02的独立seed读取和三代表环境原生 JDBC 对照说明框架委托的 API 与驱动转换有关，框架不保证任意类型自动满足时间契约。

## 5. B26：MyBatis-Plus

BaseMapper、entity/wrapper update、eq/apply/set、真实XML及全局注册均完成。字段声明 H04 EpochMillis/ H03 UtcDatetime，autoResultMap=true 正确路径；autoResultMap=false 的默认 BIGINT→getTimestamp 22018。普通 Wrapper eq 未传播字段级Handler，匹配0行；显式 mapping 匹配1行。全局注册独立工厂真实 setLong/getLong，读独立 BIGINT seed 正确。

收尾 XML 两环境：普通 resultType SELECT ts 正确；自动 resultType SELECT epoch_ms 实际 getTimestamp 报 SQLState 22018（Unsupported conversion from LONG to java.sql.Timestamp）；显式 resultMap 用 getLong 和 typed getObject(LocalDateTime.class) 还原T1。不是未执行查询，也不是把BaseMapper替代XML。字段注解与全局注册均须遵循明确列契约，不外推所有 Wrapper API。

## 6. B27：六个显式契约及边界

H01 TimestampInstant、H02 CalendarInstant、H03 UtcDatetime、H04 EpochMillis、H05 EpochMicros、H06 BusinessLocal。H01依赖 C/S 匹配；H02 显式 Calendar 仅改变客户端转换，不改变真实Session；H03 DT字段=UTC当地字段；H04/H05整数 floor 保留各自单位，NULL与0分离，Long边界正确，越界拒绝；H06只保留业务当地字段，不自动恢复instant/fold身份。Date 123456us→123000us损失456us；TS/DT fsp0/3/6 round/truncate、负epoch、Long上下界、TS上下界、NULL、DST fold 与范围拒绝均在冻结样本内核查。不得把普通样本公式外推任意 DST gap 或所有非典型组合。

普通模型 E=instant、J=JVM、C=驱动转换区、S=真实Session、W=preserve?C:J（Calendar时由显式区替代）：TS存 I(L(E,W),S)，DT存 L(E,W)。固定偏移情况下TS为 E+offset(W)-offset(S)。六Session Calendar均读回E但库值按S解释；T1在Shanghai实际09:30Z、New_York冬22:30Z，T2纽约夏21:30Z。错误写/读抵消不能视为正确。

## 7. B28/B29：应用时间与数据库时间

固定 T1=2026-12-31T17:30:00Z、U1=T1+60s；业务区Shanghai。strictInsertFill/strictUpdateFill 默认保留非NULL，已载入实体 updated=T1 时更新后仍T1；显式覆盖策略、wrapper-only、自定义XML、错误类型与无注解分别核查。固定及真实now按独立动态区间判定，不要求各执行时刻相等。DB NOW/CURRENT_TIMESTAMP=L(E,S)，UTC_TIMESTAMP=L(E,UTC)；DT保留字段，TS按S解释。S=+08时 UTC_TIMESTAMP 写TS为09:30Z（偏-8h）。DEFAULT与ON UPDATE 分离，省略/显式/NULL/真实改变/no-op及NOT NULL拒绝有独立证据；实体内存值不等于DB自动刷新值。

同表补充：DB时钟U1、App时钟T1。

| 操作 | TS UTC | DT |
|---|---|---|
| 省略列 | 12-31 17:31 | 12-31 17:31 |
| 应用fill | 12-31 17:30 | 01-01 01:30 |
| 显式NULL | NULL | NULL |

时间生成来源由实际SQL列及契约决定，而非单独由注解或DDL决定。

## 8. B30/B31：连接初始化、污染及重建

P01～08及P02 preserve=false实测，真实S/C与marker、无marker对照、事务提交/逻辑关闭/再借，独立Reader与CLI。默认Shanghai/-05的T1存epoch1798785000（+13h），同池读回T1；P07 UTC/-05 存1798756200（+5h）。Global变化不修改旧Session，新物理连接按实际策略初始化；同ID归还再借保持被改变的Session与marker，Hikari不自动重设任意会话SQL。显式恢复S=UTC只在已知C匹配时保证该普通契约；SERVER缓存错配需另校验。check-only拒绝污染；P02/03/05重建契约与P04错误重建对照均取证。两正确契约池隔离；非法init拒绝连接（1298）。

收尾配对：同一污染写行，原池读17:30Z，独立UTC JDBC读22:30Z，CLI epoch1798756200；新连接恢复UTC及marker initial，写读/独立CLI均17:30Z。

| 机制 | 代理 | 旧ID | 新ID | 独立Reader ID |
|---|---|---:|---:|---:|
| softEvict | trace | 31 | 33 | 32 |
| softEvict | plain | 34 | 36 | 35 |
| KILL | trace | 37 | 39 | 38 |
| KILL | plain | 40 | 42 | 41 |

四组均记录旧ID先存在后不可见，新ID不同；KILL两组实际操作失败SQLState08S01。配对trace/plain语义一致，未要求不同池ID相同。KILL仅操作实验池自身账号的连接，原75次管理员KILL专项仍有记录。自然回收最终补充归档：maxLifetime30000ms，254→255，27188ms观察；idleTimeout10000ms，258→259，31032ms观察，旧ID均不可见，分类OBSERVE；不是精确回收时刻或时限保证。

## 9. AC逐项结论

| AC-EXP09 | 结论 | 证据 |
|---|---|---|
| 01 | PASS | 固定基线、依赖、实际环境及JAR |
| 02 | PASS | G01/S01及收尾R02/R03/R04实际映射、NULL |
| 03 | PASS | G02 9×5、独立seed、原生对照与边界 |
| 04 | PASS | G03 CRUD/Wrapper/XML、S03全局及收尾XML自动映射 |
| 05 | PASS | H01～06普通、边界、Calendar与错配 |
| 06 | PASS | G05固定/动态、fill生命周期、逐步CLI |
| 07 | PASS | G06 DB函数、DEFAULT/ON UPDATE、S05同表 |
| 08 | PASS | G07配置、marker、S06池化 |
| 09 | PASS | 同ID污染保持、收尾同一行独立UTC读 |
| 10 | PASS | NEG01/02/03/12/13等独立CLI识别 |
| 11 | PASS | 75组Global及真实失效，主动淘汰，配对生命周期 |
| 12 | PASS | P02/03/05重建语义恢复及P04对照 |
| 13 | PASS | 双池正确契约隔离及非法init |
| 14 | PASS | 15环境、4842核心键、补充矩阵 |
| 15 | PASS | seed、双CLI、实际调用/绑定、跨框架/环境、服务端计数及无代理配对 |
| 16 | PASS | 17类NEG/21证据键 |
| 17 | PASS | 三归档四维、原始哈希、33/13测试及31注入；独立复核限制见第1节 |
| 18 | PASS | 历史实验代码未改、归档保留、三个cleanup及范围限制 |

B25～B31均通过。正式进度31/49（63.27%）。B32～B42完整业务链路及B43～B49综合自动化尚未验收，最终15组业务矩阵尚未通过。本报告不选择唯一生产时间存储方案、不制定最终规范、不外推其他驱动/数据库或未测非典型组合。

## 10. 重放

原被测 HEAD、干净工作树下，各归档解压至独立目录后，分别使用 closure_run.py verify、supplement_run.py verify、run.py verify 加对应目录；不连接DB。保留原ZIP及三个cleanup JSON。报告提交与被测提交分开。后续 EXP-10 先确定方案与独立预期并征得用户确认，不重跑已验收历史实验。
