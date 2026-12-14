# EXP-13 独立预期：跨环境业务接力与多应用 Session 隔离

状态：设计级独立预期，待用户审阅；不是实际运行结果。对应[方案](EXP-13-cross-environment.md)。实施前将下述逻辑键、数值、时序及反例生成机器manifest并审查冻结；不得从被测Java/SQL/首次实际输出反推预期。

## 1. 固定业务模型

T0=2026-12-31T17:30:00.123456Z，整数微秒1798738200123456。
E0=2026-12-31T18:00:00.123456Z，1798740000123456。
P0=2026-12-31T17:45:00.654321Z，1798739100654321。
支付HTTP输入=2027-01-01T01:45:00.654321+08:00。
业务区Asia/Shanghai，结算DATE=2027-01-01；E0-T0=1800000000微秒，T0≤P0<E0；P0-T0=900530865微秒（900.530865秒）。独立Python datetime/zoneinfo及整数微秒计算，禁止float epoch；另核对固定锚点。

创建后U：orderId，T0，E0，paidAt=null，settlementDate=null，businessTimeZone=Asia/Shanghai。
支付后P：同orderId，T0，E0，P0，settlementDate=2027-01-01，businessTimeZone=Asia/Shanghai。
正常HTTP创建201/CREATED、支付200/PAID，GET200且完整JSON为U/P；原有字段契约不变，不新增paidAtInstant/paid_at_original。GET必须实际SELECT；支付前SELECT读取U，UPDATE仅paid_at/settlement_date，影响一行并提交。INSERT影响一行并提交。无行、NULL、0严格区别。严格微秒既有保护及回归测试保留，不重新执行历史DST或精度大矩阵。

## 2. G01 路径及覆盖

J0 UTC、J1 Asia/Shanghai、J2 America/New_York、J3 Europe/London、J4 Asia/Kolkata。
G0 +00:00、G1 +08:00、G2 -05:00。S=ts/dt/us。每条路径A、B、A′按下表；每阶段3个存储订单（相同物理ID在三个阶段延续，不同存储独立ID）。

| 路径 | A 创建 | B 读/支付 | A′ 重启/读 |
|---|---|---|---|
| X01 | J0G0 | J1G2 | J0G0 |
| X02 | J0G1 | J2G2 | J0G1 |
| X03 | J0G2 | J3G1 | J0G2 |
| X04 | J1G0 | J2G1 | J1G0 |
| X05 | J1G1 | J3G0 | J1G1 |
| X06 | J1G2 | J4G0 | J1G2 |
| X07 | J2G0 | J3G2 | J2G0 |
| X08 | J2G1 | J4G2 | J2G1 |
| X09 | J2G2 | J0G0 | J2G2 |
| X10 | J3G0 | J4G1 | J3G0 |
| X11 | J3G1 | J0G2 | J3G1 |
| X12 | J3G2 | J1G1 | J3G2 |
| X13 | J4G0 | J0G1 | J4G0 |
| X14 | J4G1 | J1G0 | J4G1 |
| X15 | J4G2 | J2G0 | J4G2 |

A、B、A′分别覆盖15/15环境；15个不同有向JVM配对（20可能中的15）；A→B Global有向切换 G0→G1 3、G0→G2 2、G1→G0 2、G1→G2 3、G2→G0 3、G2→G1 2，合计15，六种均覆盖。每条路径A′恢复原A Global。不是225环境对的穷举。

每个X/S按顺序：CLI无行→A INSERT+COMMIT→CLI UTC/+08 U→A退出→Global切换→B GET U(SELECT)→B支付(SELECT U+UPDATE+COMMIT)→CLI UTC/+08 P→B退出→Global切换→A′ GET P(SELECT)→A′退出。三JVM角色互异，以启动实例及实际PID、生命周期证明，PID若被OS复用也须区分启动实例；不得把逻辑重连视为新进程。不同阶段应用物理连接ID不同，UUID一致；没有实例重启或替换数据。每个路径/存储唯一键。45订单、45 JVM启动、180 HTTP、225业务SQL、225 CLI订单查询（状态查询另计）。每个X/S的4个HTTP响应、5个业务SQL、5个CLI检查均须对应真实原始记录，角色/事务/状态不能串线。

## 3. 物理字段预期

| 字段 | TS6 CLI UTC | TS6 CLI +08:00 | UTC DT6（两CLI） | BIGINT微秒（两CLI） |
|---|---|---|---|---|
| created | 2026-12-31 17:30:00.123456 | 2027-01-01 01:30:00.123456 | 2026-12-31 17:30:00.123456 | 1798738200123456 |
| expired | 2026-12-31 18:00:00.123456 | 2027-01-01 02:00:00.123456 | 2026-12-31 18:00:00.123456 | 1798740000123456 |
| paid(P) | 2026-12-31 17:45:00.654321 | 2027-01-01 01:45:00.654321 | 2026-12-31 17:45:00.654321 | 1798739100654321 |

TS直接字段UNIX_TIMESTAMP按精确DECIMAL换算整数微秒，在两CLI一致；DT按UTC当地字段独立解释，不能用非UTC Session的UNIX_TIMESTAMP(dt)当内在epoch。U支付与结算为SQL NULL，P结算DATE在两CLI均2027-01-01；业务区文本及ID原样，所有字段都须实际观察，不仅比较时间字符串。Handler绑定/读取按原Mapper分别为TimestampInstant/setTimestamp/getTimestamp，UtcDatetime/setObject(LocalDateTime UTC)/getObject(LocalDateTime)，EpochMicros/setLong/getLong+wasNull；DATE显式LocalDateTypeHandler。原始SQL/参数顺序、结果、提交及警告检查按RPT-12原契约，独立预期不可调用被测Handler生成。

## 4. G02 五阶段独立状态与业务

A始终Shanghai JVM，B始终New_York JVM，两个启动实例全程并存。A1/B1/A2/B2为逻辑连接角色，绑定真实MySQL连接ID；四角色ID彼此不同（同server UUID）；同一角色各观察ID保持不变，另一个应用不得在指定淘汰期间被重建。C表示驱动实际缓存转换区，A/B C始终UTC；S表示真实Session。

| 阶段 | Global | A物理角色/S | B物理角色/S | 独立普通新连接 |
|---|---|---|---|---|
| 1 | +08:00 | A1/+00:00 | B1/+00:00 | — |
| 2 | +08:00 | A1/+00:00 | B1/+05:30 | — |
| 3 | -05:00 | A1/+00:00 | B1/+05:30 | -05:00 |
| 4 | -05:00 | A2/+00:00 | B1/+05:30 | — |
| 5 | -05:00 | A2/+00:00 | B2/+00:00 | — |

每阶段按实际状态检查→业务→状态检查（具体有序子键实施前冻结）；阶段2先修改B1并验证缓存错配，阶段3管理员切换Global而两连接保持，普通连接未启用强制时区且未SET SESSION，实际读取继承值；阶段4、5验证旧连接关闭及新物理ID、另一连接持续保留。A/B同账号、UUID、库；独立CLI与普通连接ID不冒充应用，管理员与应用角色分开。必须采集同一真实业务连接状态，控制通道状态须能与请求的物理ID关联。

每存储的批次Q1、Q2和拒绝键R独立：
- 阶段1：A创建Q1，B GET U。
- 阶段2：A支付Q1，B尝试创建R，guard明确拒绝，R前后无行，无业务SQL/DML；禁止用任意异常冒充guard拒绝。B实际C/S错配，A实际UTC。
- 阶段3：A GET Q1=P，证明Global变化不会使正确应用被拒绝。
- 阶段4：A2创建Q2，A2 GET U；B1不变。
- 阶段5：B2 GET Q2=U、支付Q2、GET P；A2 GET Q2=P。

每存储2创建+2支付+6 GET=10正向HTTP，1拒绝HTTP；三存储30正向HTTP、3拒绝HTTP；正常SQL每存储2 INSERT+2 UPDATE+8 SELECT=12，合计36。6实际订单与3拒绝键；初始无行每订单1，写提交后双CLI每次2，共24双会话观察记录（12写×2），另3拒绝键前后各1=6，故订单CLI共36（不含连接/Global状态检查）。此为设计计数而非观测；初始无行及拒绝检查用UTC CLI。正常HTTP按§1，拒绝响应应为明确非成功及稳定实验guard标识，HTTP错误映射在实现前冻结，不用HTTP状态码独立判定。拒绝发生在事务获取连接前时不要求ROLLBACK，若实际进入事务则必须核查回滚。保留NEG-02证据，不重复另造案例。

## 5. NEG-01 真实错误写、正确读

隔离TS订单N1、独立错误Writer与正常K3 Reader启动实例。Writer实际C=UTC，S=-05:00，真实绑定T0/E0的UTC当地字段，经Session解释偏移+18000秒；不使用硬编码错误值代替错误配置真实写入。独立预期：
- created=2026-12-31T22:30:00.123456Z，1798756200123456微秒。
- expired=2026-12-31T23:00:00.123456Z，1798758000123456微秒。
- UTC CLI字段为上述UTC日期时间；+08 CLI为2027-01-01 06:30:00.123456、07:00:00.123456；两会话TS epoch一致且比原T0/E0多18000000000微秒。
- paid/settlement=NULL，业务区不变；有效期仍1800秒（所以仅检查有效期无法识别错误）。
- Writer提交退出，正确K3 Reader GET实际错误时间（不是原T0/E0），不修复、不UPDATE；独立CLI确认同一行。错误值只在NEG控制组判定为预期差异，正常组绝不接受。NEG-02见§4。

## 6. 四维判定与归档故障

Coverage验证实际唯一键、数量、路径/角色、进程阶段、正常与NEG、连接和原始证据记录覆盖；不允许额外/重复/缺失。Correctness比较独立预期、值/精度/类型/物理字段、业务和状态契约；Consistency比较同一语义场景的规范业务值（G01全部X/S的U/P及适用G02 U/P，按阶段分组，不将合法NULL或表示变化误判）；Evidence Valid验证实际环境、生命周期、SQL/事务/连接的可追溯关联及文件完整性。缺记录不制造值，Correctness可对现存记录独立判断，Coverage/Consistency必须识别必要比较成员缺失。连接身份的语义证据验证独立于哈希。

六类归档变异以完整成功归档副本执行，原档不动。FI-01删除一个G01 B未付GET业务结果记录（其他原始记录保留）；FI-02修改一个G01已付GET时间为预定错误值（如P0+1us）；FI-03修改所有参与同一已付GET比较组的实际规范结果为相同P0+1us；FI-04将B1物理ID及其关联记录一致替换成A1，造成同时活跃ID冲突；FI-05将A2及关联记录一致替换成A1，造成重建ID不变；FI-06仅篡改封存的非语义输入或原始文件的字节，不重封。前五类重新封存，避免仅靠hash识别。具体目标键和原始记录变异范围在实现前/首次运行前冻结，FI-03需覆盖完整等价组（含参与比较的G02已付GET），不改变独立预期或CLI值。

| FI | Coverage | Correctness | Consistency | Evidence Valid |
|---|---|---|---|---|
| 01 | FAIL | PASS（现存值） | FAIL | FAIL（HTTP/SQL证据链缺口） |
| 02 | PASS | FAIL | FAIL | PASS（结构、身份及封存有效） |
| 03 | PASS | FAIL | PASS | PASS（结构、身份及封存有效） |
| 04 | PASS | PASS（业务值） | PASS | FAIL |
| 05 | PASS | PASS（业务值） | PASS | FAIL |
| 06 | PASS | PASS | PASS | FAIL |

本表为拟冻结维度职责：FI-02/03修改实际响应值的对应客户端/服务端业务结果记录，交叉业务语义不符由Correctness承担，结构/角色/事务身份与哈希由Evidence Valid承担；FI-04/05身份冲突归Evidence Valid，不能仅检查ID字符串非空。FI-06选择不改变可解析语义的字节变异（例如原始JSONL合法尾随空白），以证明仅完整性失败。如最终实现发现变异设计/维度职责冲突，运行前共同审查修订，不按实际结果倒改预期。正常归档四维均PASS且错误为空才进入人工验收。

## 7. 冻结与审查

独立清单应枚举 G01 X/S/角色/操作/检查、G02阶段/应用/连接角色/订单/操作、NEG与FI目标、资源与证据规则；明确计数分类（业务SQL不含STATE/控制/CLI，HTTP不含ready，逻辑连接角色不是实际ID），按固定数学模型生成。正式验收前审核HEAD、版本、输入前后SHA256、文件集合及哈希、原始转录、离线验证、故障报告、独立cleanup及历史Git blob差异；工具PASS不等于正式报告。仅B41/B42，B43～49不提前验收。
