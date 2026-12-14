# EXP-14：订单综合业务运行环境时区无关性最终验收

状态：正式方案设计稿，2026-12-14 用户逐项确认 D01～D09；用户已整体确认本文及独立预期并授权实现；Java 第一阶段候选已新增，尚未执行、尚未验收。
研究基线：4ead3fa485f21421d8b2206c8902b66b51206b8d。
关联：[OBJ-01](../objectives/OBJ-01-timezone-independence.md)、[OBJ-01-A](../objectives/OBJ-01-A-java-application.md)、[OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md)、[独立预期](EXP-14-integrated-timezone-acceptance-expectations.md)。

## 1. 研究问题和边界

在相同业务配置、真实时间、请求输入及初始数据下，变化 JVM 默认时区和 MySQL Global 时区，完整订单生命周期、真实持久化、HTTP、过期判断、范围查询、业务日/月/年统计是否同时正确且一致？跨三种存储契约的业务语义是否等价？

A01～A34、B01～B42 已正式验收；当前 76/83，B42/49，OBJ-01-B、OBJ-01 未整体通过。EXP-14 只新增 B43～B49 并综合审查各级 AC；历史实验不重跑、不改变已验收实现、冻结清单、归档和正式结论。不提前选定唯一存储方案或制定最终工程规范。操作系统及容器时区完整变化矩阵、其他 DB/语言/版本不纳入本次正式范围；固定 Linux/MySQL System UTC 是控制条件，不是生产要求。

## 2. 已确认研究决策

| 决策 | 内容 |
|---|---|
| D01 | 历史正式证据复用 + 新的轻量综合业务真实实验；机器通过不是正式验收 |
| D02 | 同批真实订单贯穿创建、支付、拒绝、读取、过期、结算、范围查询、日月年报；不增加 HTTP 报表接口 |
| D03 | 五 JVM × 三 Global × 三存储 = 45 组，Shanghai 业务区、K3、严格微秒 |
| D04 | order-lab 新独立集成层；原样复用 EXP-12/13 HTTP、EXP-12 表；新增查询适配及独立读取入口；历史实现受保护 |
| D05 | 固定 EXP-13 Clock；每组六订单、四成功支付、两未付；三时刻过期判断、11 范围查询、完整报表桶 |
| D06 | G01 正面矩阵、G02 四类真实反例（12 覆盖组合）、G03 十类归档变异 |
| D07 | 六类统一业务结果，三层比较，Coverage/Correctness/Consistency/Evidence Valid；原始证据离线复验 |
| D08 | prepare/pilot/matrix/verify/report；阶段计时、心跳、历史索引、封存与外部端到端记录、独占资源与失败恢复 |
| D09 | 逐项验收 B43～49、AC-B01～16、OBJ-01 AC-01～08；历史连续性审查；规范后续共同制定 |

## 3. 证据复用与新增范围

| 既有正式报告 | 可复用范围 | 本轮新增 |
|---|---|---|
| RPT-05 | A01～34、AC-A01～11，300 Java 执行、990 RESULT | 代码及构建/环境条件连续性审查 |
| RPT-06/07 | B01～15，MySQL 原生机制、精度、字段行为 | 真实环境、物理值观察 |
| RPT-08 | B16～24，原生 JDBC 转换及映射 | 实际 BIND/READ |
| RPT-09 | B25～31，框架、池、连接重建、实际时区 | 两角色真实连接检查 |
| RPT-10 | B32～35，订单生命周期及三存储 | 同批订单业务 |
| RPT-11 | B36～38，查询、成员、两统计语义、DST/日历边界 | 直接查询 HTTP 创建/支付的数据 |
| RPT-12 | B39～40，HTTP 契约 | 综合流程真实 HTTP |
| RPT-13 | B41～42，跨环境写读、并存应用及 Session 隔离 | 同环境独立读取者；不重跑 A→B→A′ 或五阶段隔离 |

历史索引须逐项核对正式报告、实际被测提交、归档名称/SHA、manifest（如有）、报告 blob、范围、限制和目标映射；不存在的字段标明缺失及原因，不编造哈希。FORMALLY_ACCEPTED、REFERENCE_VERIFIED、RAW_EVIDENCE_REVERIFIED 独立标记；默认前两项，未取得历史原始 ZIP 不宣称本轮复验。遇到冲突或实质变化再共同决定定向补充。

## 4. 环境、契约、资源

J0 UTC、J1 Asia/Shanghai、J2 America/New_York、J3 Europe/London、J4 Asia/Kolkata；G0 +00:00、G1 +08:00、G2 -05:00；S ts=TIMESTAMP(6)、dt=UTC DATETIME(6)、us=BIGINT epoch 微秒。15 基础环境、每环境三存储独立订单集。JVM 必须启动时真实生效，不用 setDefault 模拟；Global 由管理员在启动前设置并独立读取；应用不具修改 Global 权限，Global 不作为应用正确运行的 guard 谓词。

沿用已验收技术基线 Ubuntu 24.04.4、Python 3.12.3、Temurin 25.0.2+10-LTS、Maven 3.9.11、Spring Boot 3.5.16、MyBatis-Plus/MyBatis 3.5.19、MyBatis-Spring 3.0.6、HikariCP 6.3.3、Connector/J 26.10.0、MySQL 8.4.11；实际版本须验证，具体 Maven 坐标与环境定义以历史冻结配置为准。Linux/MySQL System UTC，固定 m01 配置、严格 SQL mode；K3：connectionTimeZone=UTC、forceConnectionTimeZoneToSession=true、preserveInstants=true、sendFractionalSeconds=true、useServerPrepStmts=false、autoReconnect=false。实际 Driver 转换区及业务物理连接 Session 必须 UTC/等价零偏移，不能仅靠 URL 或控制连接证明。

HTTP OffsetDateTime 输入、Instant UTC 输出；领域 Instant、LocalDate、ZoneId；DATE 结算日期，VARCHAR 业务区；NULL 不等于 0/空串；事件严格微秒，不引入原始支付文本存储。三种存储保留，无唯一生产选型。

一个本次独占 m01 Docker MySQL 实例，记录容器/卷/网络所有权、UUID、启动时间、PID、重启计数、Global 前后值。切换 Global 前退出不再使用的应用；同一基础环境的 HTTP 与 Reader 使用独立 JVM/连接，实际同一实例和相同 Global，不复制数据。资源数及实际 JVM 启动次数在 manifest 审查时冻结；优先每环境一个 HTTP 实例与一个 Reader 批处理三存储，NEG 需要时另启独立进程；不得声称尚未实测的次数。正面数据集之间使用唯一 run/environment/storage/order ID 及查询范围隔离，防止旧组合或 NEG 污染；验证实际成员全集。所有权明确后才清理，恢复 Global；失败保留证据及必要资源，独立恢复入口经审查后使用，禁止删除外部资源。

## 5. 工程与保护

继续 order-lab：原样复用 Order、OrderTimeService、BusinessCalendar、TimeRange、Handlers、Exp12OrderService/Controller/Mapper、Exp13Main 正常模式、Exp13SessionGuard/Trace；实际可复用性以构建和代码审查为准。新增 orderintegration 包、独立 Reader 启动入口、Exp14 查询 Mapper/资源及测试；新工具暂定 tools/integration-timezone-matrix/。EXP-11 OrderQueryMapper.xml 使用 exp11_order_*，EXP-12/13 使用 exp12_order_*；新增适配仅针对后者的真实表，继承范围及报告 SQL 语义、显式参数及 Handler，不复制数据、不另造报表种子。静态测试新旧关键语义及隔离条件；必要差异需说明。C01 事件时间报告区间、C02 结算 DATE 语义均保留；本次不重跑 EXP-11 两算法全量专项矩阵。

Reader 通过自身 K3 连接真正 SELECT 已提交订单、重建领域对象并执行过期判断，真实 SQL 查询/聚合，输出完整成员、COUNT、边界和桶。不得直接使用 Python 生成业务结果作为实际结果，不得通过 HTTP 应用内存替代独立读。查询 COUNT 与成员需来自实际 SQL（可以分别查询），Java 补空桶需保留原始聚合证据。两角色 guard、实际参数/读取、事务及连接身份均需记录。

保护范围：EXP-01～09 工程及工具、EXP-10～13 Java/XML/DDL/Python/manifest、历史归档及原结论；order-lab POM 原则不改。基线与正式被测 HEAD 的完整 Git tree/blob 差异分类（新增、删除、修改）；相关根构建配置和共享依赖也检查。允许新增 EXP-14 文件和明确文档更新；若需变更历史实现/依赖，停止并共同审查，不擅自重构。

## 6. 业务场景与执行组

G01：每组合六订单，先实际确认无行，HTTP 创建、GET 未付、实际支付/拒绝、GET 最终状态；独立 CLI UTC/+08 观察写入前后、Reader 真实读取；过期判断使用最终持久化快照和 E0±1us/E0，不表示时间旅行中的历史订单状态。O05 不发送支付，O06 恰好 E0 支付应明确业务拒绝、无更新、原状态不变。依独立预期执行 11 范围查询和完整日/月/年报。270 订单、180 成功支付、90 最终未付、45 预期拒绝、810 最终过期检查、495 基础范围查询。预期拒绝是 G01 正确行为，不计 G02。原始 HTTP、SQL、CLI、Reader、连接、事务各自关联，实际次数分类统计，不把逻辑键等同 SQL 次数。

G02：NEG-01 五 JVM 默认时区错误日期（代表 G0/ts，Shanghai 偶然正确亦是预期）；NEG-02 一个代表 G0/UTC/ts 隔离 Driver UTC/Session -05 错配真实写，正常 guard 拒绝同类错配；NEG-03 G0/UTC 三存储错误 UTC 日边界；NEG-04 G0/UTC 三存储错误 BETWEEN。合计 12 覆盖组合，不等于动作数。只读反例在对应正面组合已验收的数据上执行；错写隔离，禁止污染正面。具体执行顺序和连接身份冻结；NEG 结果不进入正面一致性组。

G03：真实成功归档副本十类故障，目标及错误分类运行前冻结，语义变异重封而完整性变异不重封，原档不变。必须命中预定错误，不能任意 FAIL 算通过。详见独立预期。

## 7. 统一结果与四维判定

R01 生命周期、R02 持久化、R03 过期判断、R04 HTTP、R05 范围、R06 报表；以场景/逻辑订单/检查点/字段/区间/统计周期/业务区/角色作为语义键。Instant 整数微秒、LocalDate ISO、ZoneId 文本、Boolean、JSON null；成员按 ID 排序保留重复，桶有序；禁止 float epoch、自动去重、NULL→0。HTTP 原始 UTC 表示、SQL 物理表示及合法差异独立核查，不能仅规范化。PID/连接/物理 ID/耗时独立验证，排除业务相等比较。

三层：每组合对独立预期；同存储 15 组实际值比较；跨存储同语义实际值比较。每组完整成员先核查；禁止用首组实际值生成预期或相等即正确。正面与反例分组。
Coverage：冻结唯一键、动作、角色、环境/组合、查询和桶、证据及反例/注入完整性，检测缺/重/多。
Correctness：独立值/业务规则/物理字段/HTTP/成员/桶/拒绝及反例的具体结果。
Consistency：所有同语义实际等价组一致，合法表示变化不算错误；缺成员不可整体 PASS。
Evidence Valid：HEAD、版本、输入前后 hash、实际环境、连接、进程、SQL/事务/请求关联、历史索引、封存、资源及清理。
各维度 PASS/FAIL/NOT_EVALUATED；无法可靠解析的依赖维度不提升 PASS，现存数据可另做诊断。结构和身份证据与业务值正确性区分。四维全部 PASS、全部真实反例及 FI 通过、清理完整才 CANDIDATE_PASS；工具不得写 formalAcceptance=true 或改变正式目标状态。实际原始证据重新解析，派生 JSON 和报告不作为唯一复验输入。

## 8. 实施、计时与交付

1. 用户确认本文和独立预期后才实施；先新增 Java Reader/适配测试，再独立模型/编排/验证/报告，静态审查。
2. prepare：无 DB，环境/Git/保护/模型自测/Maven 编译及测试/候选 manifest。用户执行，AI 审查后冻结精确动作键、输入、FI、计数、哈希（候选生成不是正式冻结）。
3. pilot：代表环境（建议 UTC/G0 三存储）完整六订单闭环、代表反例和注入路径；独立审查真实证据。Pilot 不验收 B 项，不代替正式矩阵。
4. matrix：同一正式被测 HEAD 及已审 manifest SHA；完整 G01/G02、在线核查、清理、封存、离线 verify、G03、报告。代码变化须审查影响、更新被测 SHA 并按需回归，清单不能按实际输出倒改。
5. verify/report：无 DB；从原始 ZIP 及可信冻结输入离线重算；报告不信任已有 PASS。失败保留原档，不覆盖，定向补充须独立方案与证据。
6. AI 独立审查 ZIP、哈希、版本、原始记录及所有关键结果、覆盖、历史连续性、FI、资源；签发 RPT-14 后才更新目标。

每个 Python 执行模式记录 UTC start/end、time.monotonic_ns() 总及阶段持续时间（ns 主值、秒派生），阶段/组合进度、默认 5 秒长任务心跳、阶段超时与错误原因。终端、日志、结构化 JSON 同步记录成功/失败/超时/可捕获中断；强杀/断电只标记不完整，不伪造结束。心跳不是业务进展。建议阶段 preflight,selftest,build,mysql-startup,positive-matrix,negative-controls,runtime-verification,cleanup,archive,offline-verification,fault-injection,report-generation；未执行标 NOT_RUN，不伪造时间。每次向用户提供 Python 命令时说明预计耗时区间及依据、进度、长静默/异常排查、Docker/MySQL/JVM 数量及清理、回传文件；正式估时以 Pilot 实测为主，不提前声称准确耗时。

归档 local-reports/EXP-14/ 独立 run-id 目录、原始 ZIP 及伴随文件：run/manifest/historical-evidence/environment、console、timing、HTTP/CLI/processes、JVM 原始 SQL/BIND/READ/事务日志、测试报告、受控输入及前后摘要、cleanup、规范化结果、result/report/objective-evidence、hashes。原始证据与派生层标明；ZIP 外部 SHA-256，不自引用。核心 timing 截至封存前；外部 execution.json 关联 ZIP SHA、覆盖压缩、离线复验、FI 和报告完整端到端耗时。外部 verify/fault-suite/report/cleanup 文件与 ZIP 关联并独立哈希记录；最终综合候选状态以外部完整执行记录为准，不能用封存前初步 PASS 代替。失败归档及必要资源保留，不自动重跑全部；清理失败阻塞正式验收。

历史索引按 §3 建立可信预审清单；独立核验引用，而非报告生成器自证。结果报告需逐组合状态、实际数量、错误、四维、耗时和限制、证据映射；不隐去失败或未执行组。

## 9. 正式验收标准

| EXP-14 标准 | 要求 |
|---|---|
| AC14-01 | 受保护历史代码、可信冻结输入、实际技术版本与环境证据完整 |
| AC14-02 | 5 JVM、3 Global、15 环境、45 组合真实覆盖 |
| AC14-03 | 270 订单同批真实 HTTP/SQL/事务/CLI/Reader 关联，生命周期及拒绝正确 |
| AC14-04 | 三存储物理值、微秒、NULL、DATE、业务区和实际 K3 连接正确 |
| AC14-05 | 810 过期判断、495 范围查询、完整成员/COUNT/桶及 C01/C02 正确 |
| AC14-06 | 四类真实反例、12 覆盖组合，预定错误及正常保护被识别 |
| AC14-07 | 六类结果及三个比较层次，四维独立通过，10 类故障命中 |
| AC14-08 | prepare/pilot/matrix/verify/report 可重复、证据可追溯、资源清理和耗时完整 |
| AC14-09 | B43～49 及 AC-B01～16 逐项证据映射，历史连续性与限制明确 |
| AC14-10 | 原始证据 AI 独立审查，签发 RPT-14；不以机器 PASS 代替 |

B43=5 JVM、B44=3 Global、B45=15×3、B46=完整 G01、B47=G02/G03+历史反例、B48=三层语义比较、B49=自动化报告/复验/耗时/追溯。七项各有证据，不需要七套实验。

| 正式 AC-B | 主要证据 |
|---|---|
| 01 | RPT-05 + 最终代码/依赖/执行条件连续性 |
| 02 | RPT-06/07 |
| 03、04 | RPT-08 |
| 05 | RPT-09 |
| 06、07 | RPT-09/13/14 |
| 08 | RPT-09/13 |
| 09 | RPT-10/13/14 |
| 10 | RPT-13 |
| 11 | RPT-11/14 |
| 12 | RPT-12/14 |
| 13 | RPT-14 完整矩阵 |
| 14 | RPT-06～14 适用反例 |
| 15 | 历史工具及 EXP-14 |
| 16 | RPT-06～14、原始证据与索引 |

AC-B01：RPT-05 正式被测 bf72c8d8de7a9af2e9ae799de201e98fb5e7e951 到研究基线，java-lab/、spring-boot-lab/、tools/timezone-matrix/ 各版本共 57 文件，56 blob 相同，仅工具 README 不同。该观察不是当前实测。最终再审查相关根配置、依赖、输入和执行条件；若实质变化或证据不足则保留 AC-B01 未验收、讨论定向补充，不重跑历史矩阵或降低原标准。

OBJ-01-B 49/49 且 AC-B01～16 全部满足才指定范围通过。OBJ-01-A 34/34、AC-A01～11 既有正式证据仍适用；OBJ-01 AC-01 子目标全部通过，02 一致、03 正确、04 不依赖运维统一已研究外部时区、05 反例识别、06 自动重复、07 可追溯、08 有充分明确的可形成工程实践的研究发现及限制。83/83 和 8/8 AC 均满足才整体指定范围通过。RPT-14 签发和各级目标状态按证据逐级更新。工程规范随后另行共同确认，不把三候选存储可行性提前变为唯一选型。

## 10. 当前交接

D01～09、本文及独立预期用户已确认；新增 Java 第一阶段候选，详见 [Java 集成候选](../../order-lab/exp14-java-integration.md)。未编译或运行；Python 工具及机器 manifest 待实现，不签发 RPT-14。用户当前无需执行命令。
