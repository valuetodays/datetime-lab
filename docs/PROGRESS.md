# datetime-lab 研究进度与交接

最后更新：2026-12-14（北京时间）

本文件是新对话恢复上下文的入口。长期协作规则见 [AGENTS.md](../AGENTS.md)，正式证据及研究结论见各实验报告。

## 1. 当前目标

- [OBJ-01：运行环境时区无关性](objectives/OBJ-01-timezone-independence.md)：已通过（83/83子项，8/8总体AC，当前正式范围），见[最终综合验收](objectives/OBJ-01-acceptance.md)；[工程规范 V1.0](standards/README.md) 已编制。
- [OBJ-01-A：Java 应用级时区无关性](objectives/OBJ-01-A-java-application.md)：已通过，A01～A34 全部完成指定时区矩阵验收；详见 [RPT-05](reports/RPT-05-java-timezone-automation.md)。
- [OBJ-01-B：MySQL 持久化级时区无关性](objectives/OBJ-01-B-mysql-persistence.md)：已通过（49/49子项、16/16 AC，指定范围），见[综合验收记录](objectives/OBJ-01-B-acceptance.md)。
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
| [EXP-06](experiments/EXP-06-mysql-native-time.md) | B01～B08 | mysql-lab | 已验收 | [RPT-06](reports/RPT-06-mysql-native-time.md)：12/12 基础组、384/384 正式记录、25/25 自测 |
| [EXP-07](experiments/EXP-07-mysql-field-types.md) | B09～B15 | mysql-lab | 已验收 | [RPT-07](reports/RPT-07-mysql-field-types.md)：12/12组、2090写、11984读、25/25自测、10/10故障注入 |
| [EXP-08](experiments/EXP-08-jdbc-native-time.md) | B16～B24 | jdbc-lab | 已验收 | [RPT-08](reports/RPT-08-jdbc-native-time.md)：7457键、15环境、12 NEG、13注入 |
| [EXP-09](experiments/EXP-09-persistence-framework-time.md) | B25～B31 | persistence-lab | 已验收 | [RPT-09](reports/RPT-09-persistence-framework-time.md) |
| [EXP-10](experiments/EXP-10-order-time-persistence.md) | B32～B35 | order-lab | 已验收 | [RPT-10](reports/RPT-10-order-time-persistence.md) |
| [EXP-11](experiments/EXP-11-order-time-query-statistics.md) | B36～B38 | order-lab | 已验收 | [RPT-11](reports/RPT-11-order-time-query-statistics.md)：16/16 AC、45组合、29/29注入 |
| [EXP-12](experiments/EXP-12-http-time-api.md) | B39～B40 | order-lab | 已验收 | [RPT-12](reports/RPT-12-http-time-api.md)：11/11 AC、45组合、5/5注入 |
| [EXP-13](experiments/EXP-13-cross-environment.md) | B41～B42 | order-lab | 已验收 | [RPT-13](reports/RPT-13-cross-environment.md)：12/12 AC、652动作、6/6注入 |
| [EXP-14](experiments/EXP-14-integrated-timezone-acceptance.md) | B43～B49 | order-lab | 已验收 | [RPT-14](reports/RPT-14-integrated-timezone-acceptance.md)：10/10 AC、45组合、20143动作、10/10注入 |

OBJ-01-A 已正式验收 34/34 项，AC-A01～AC-A11 全部通过（指定范围）。EXP-05 的 300 次执行是 60 个独立 Java 方法各运行五次，不与前序执行次数相加。EXP-01 的 70 次测试包含环境校验；EXP-02 的 150 次包含 70 次旧测试回归与 80 次新增测试，不应作为独立测试数相加。EXP-04 的 225 次包含 150 次旧测试回归和 75 次新增测试。

## 3. 最近完成：EXP-05 / OBJ-01-A

[实验方案](experiments/EXP-05-java-timezone-automation.md) / [正式报告 RPT-05](reports/RPT-05-java-timezone-automation.md) / [阶段性研究发现 FND-01](findings/FND-01-java-timezone-independence.md)。

- 首次归档 20261212T160438Z-b512bafc：240/240 Java、34/34 Python，Spring UTC 因清单遗漏 A21 的 24 行注册诊断被拒绝；修复四条 count=6 规则并增加四项自测，未修改 Java 或 POM。详见 EXP-05 第 12 节及 RPT-05。
- 正式被测提交 bf72c8d8de7a9af2e9ae799de201e98fb5e7e951；正式归档 20261212T160901Z-bf0d8092，ZIP SHA-256 9bad1bf209757bd1123fb1c3b8e8dbeed03a4fac286eb8723e358292fe8d4a59。
- 两工程十组全部完成：300/300 Java（60 个独立方法）、130 XML、990 RESULT、1075 CONTROL、385 OBSERVE；0 failure/error/skip；38/38 Python 自测及 N07/N08/N09/N11/N13 真实归档故障注入通过。N08 同错但一致时正确性失败。
- 573 项原始证据哈希匹配，前后 HEAD 与 57 项输入哈希一致。AI 独立复核原始日志/XML，并以同源 core.py 与 verify() 入口离线复验 PASS（0），归档前后哈希不变。
- 所有 EXP-05 验收项与 OBJ-01-A 的 A01～A34、AC-A01～AC-A11 均通过（指定范围）。初步研究发现已汇总，最终工程规范尚待后续研究和共同确认。
- 正式环境为 Windows 11、Temurin 25.0.2+10-LTS（编译目标 21）、Maven 3.9.11、Python 3.12.7、tzdb 2025b；Spring Boot 3.5.16、Spring 6.2.19、Jackson 2.21.4。警告和限制见报告。未验证 MySQL/JDBC、Docker、Java 21 运行时、Spring Cron DST 实际触发或全部时间规则。

## 4. 最近完成：EXP-06 / B01～B08

[实验方案](experiments/EXP-06-mysql-native-time.md) / [正式报告 RPT-06](reports/RPT-06-mysql-native-time.md)。正式被测提交 a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd；归档 20261213T042926Z-242cebfe，ZIP SHA-256 0ce3a51a3640545c37234e8a353452d4bc4243f6be3d3b7bc697e54401ff0b8f。

- VMware Ubuntu 24.04.4 LTS/x86_64，MySQL server/CLI 8.4.11，Docker 29.5.2、Compose v5.1.4、Python 3.12.3、Git 2.43.0；固定镜像及平台见 [环境基线](../mysql-lab/environment-baseline.json)。
- 12/12 基础动态组，N01/N02 命名时区专项通过；384/384 正式记录，25/25 Python 自测，四项真实归档故障注入及用户本地同源离线复验通过。run.json 执行区间约 94 秒；终端 Cleanup: OK。
- AI 独立核对 ZIP、5 项原始证据哈希、31 项输入哈希（与 GitHub 被测提交一致），从 6,033 个转录事件重建全部 384 条记录、504 次读取及 654 个连接、1,666 次时区状态查询。AI 沙箱未执行同源重放入口；详细限制见 RPT-06。
- EXP-06 12 项标准通过，OBJ-01-B 的 B01～B08 完成（8/49）；整体仍未通过，B09～B49 和最终 15 组业务矩阵待验证。
- 初步发现：Global 变化不影响旧 Session；普通账号可设置自身 Session；纽约地区时区与固定 -05:00 夏季不同；默认 DATETIME/TIMESTAMP 跨 Session 读回语义不同。暂不据此定最终工程规范。

- 验收后已同步 mysql-lab README、environment-baseline.json、自动化工具 README 及 EXP-06 方案中的遗留状态。此为文档/元数据更新，不修改实验逻辑；受控输入哈希已随文档变化，历史归档复验仍使用原始被测提交 `a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd`。

## 5. 最近完成：EXP-07 / B09～B15

[正式报告 RPT-07](reports/RPT-07-mysql-field-types.md) / [实验方案](experiments/EXP-07-mysql-field-types.md) / [独立预期](experiments/EXP-07-mysql-field-types-expectations.md)。首次提交 `60af0f5e88f9bf8f121898784dbc4d7e49cf66a9`、归档 `20261213T050252Z-ba3dc550` 完整执行但四项非严格模式警告码不符，保留 FAIL；修订为1264并增加六项自测，其他预期不变。

正式被测提交 `d2797d272581f7426909682b3e6dad79bc6ccdbf`、归档 `20261213T050851Z-74f12efe`、ZIP SHA-256 `369d6fb760a765bf1ee391ce764a0b662dda9c58c89072b44b28915d8afa43c3`。12/12组、2090写、11984读（不含边界）、73/73边界、25/25自测、10/10 NEG、10/10故障注入，四维PASS；终端Cleanup: OK，独立cleanup JSON未上传。AI 重算ZIP及5原始哈希、41输入与GitHub被测提交一致，从5765事件独立核对11984正式读键、73边界、389连接及实际Session向量；AI未运行同源入口，用户本地同源重放通过。限制与方案实施差异见报告。

EXP-07 指定范围15项标准通过，B09～B15验收；OBJ-01-B 累计15/49，B16～B49及最终15组业务矩阵待验证。其后 EXP-08（B16～B24）已验收，见下节。不重新执行 EXP-06/07，不提前形成最终工程规范。

## 5.1 最近完成：EXP-08 / B16～B24

[正式方案](experiments/EXP-08-jdbc-native-time.md) / [独立预期](experiments/EXP-08-jdbc-native-time-expectations.md)。已完成方案讨论及初稿，拟固定 Connector/J 26.10.0，Java基线沿用RPT-05（Ubuntu预检待做）；独立 CLI 写读、55×双方向能力普查、15环境核心矩阵、双协议、Calendar、精度及DST专项。用户已确认实施。已新增 jdbc-lab、Probe/ConfigProbe、独立模型/执行/验收工具。冻结7457个JDBC主键（2024写、5433读，含RESULT/CONTROL/OBSERVE/拒绝及NULL），另13连接专项、12业务NEG、13真实归档注入路径，核心ODT/ZDT补充180个跨JVM typed读取，15基础环境及核心810写/4050读保留。复用5个已有Compose实例按需启动；CLI独立种子和双会话观测、原始Java/Maven/SQL记录、前后哈希、同源重放。第三次真实执行及独立复核通过，见下文与[RPT-08](reports/RPT-08-jdbc-native-time.md)。历史失败记录保留，B16～B24已验收。

### EXP-08 首次执行失败及修订（2026-12-13）

首次被测提交 `a8f5d161338876816a978f300c8cdbea290a3f36`，归档 `20261213T060720Z-ec3772e4.zip`，SHA-256 `799bdc1566ea226fb7c9ffc731fcfb1c24debd32b3fa75354a3b69e82a34f634`。AI独立重算ZIP及11个原始证据文件哈希均匹配，715条事件。Ubuntu实测版本符合基线；23/23 Python自测、5/5 Java测试、Maven构建及m01初始化成功。首批C01默认配置采集ENV时 Probe.emit 抛NPE，尚无正式JDBC CASE事件；本轮保留FAIL，B进度不变。源码显示 connectionTimeZone 原始属性默认null（PropertyDefinitions），NativeProtocol将null按LOCAL行为处理；此次NPE最有依据的原因是原始属性未设置，不能冒充显式LOCAL。修订 Probe/ConfigProbe 对此字段以<UNSET>保留原始null，验收分别断言C01与C02，实际驱动区/Session及所有语义预期不变；其他null仍报带字段索引的异常。新增1项Java及1项Python自测，待真实复验。失败容器m01保留，复验前核对所有权后只清理该实例，保留原始ZIP。

### EXP-08 第二次执行完整但正确性失败（2026-12-13）

被测提交 `0665d1c93929548c4bbe6fd28974797a5598c99a`，归档 `20261213T061353Z-c8cd77fc.zip`，SHA-256 `29197b2feadd7c1e6e058098e33e6e226ca8e64b5e3b996c9531e3c883d2715b`。执行COMPLETE，24/24 Python、6/6 Java自测，7457/7457 JDBC键（2024写、5433读）、3916 CLI写观察、214批、355探索、13配置专项、12/12 NEG；coverage/consistency/evidenceValid=true，correctness=false；未启动归档故障注入。AI独立校验ZIP及449证据文件哈希，解析1385条事件和全部7457个唯一CASE键。保留FAIL及5个实例。 

329条失败定位：324条精度观察不符（108个独立写键），清单及原始ENV证明G06_PREC全部1016写读键及G06_NOFRAC全部16写键均误用MODE，驱动缓存和实际Session均未启用TRUNCATE；生成器循环mode未传入add。4条G07_X错误源于typed ODT/ZDT分支覆写Instant的val；1条INVALID_ZONE只有外层08001，未采集Java cause。修订传入原计划mode，冻结各模式数量（PREC写252/252，读260/252；NOFRAC写8/8），typed_value独立局部变量，采集SQL nextException及Throwable cause图；非法时区要求具体ID及原因，不以任意连接失败代替。增加3项Python及1项Java回归自测，保持7457键及原数学公式/原计划环境、读类型和所有语义要求。该轮不验收；后续第三次运行通过，见下文。AI未执行同源Python/Maven或MySQL复验。

### EXP-08 第三次正式验收（2026-12-13）

正式被测提交 `a51ac6d49e165f91fcf99bc32ee36ff69341e966`，归档 `20261213T062236Z-ec6edea8.zip`，SHA-256 `f5eeb10f673c00739ee2911bdbd769323aa1bc9cd3a34cbd1c8efcd3f1a6ddd1`。7457/7457键（2024写、5433读）、3916独立CLI写观察及1152种子观察、220批、355探索、13连接专项、15环境核心810写/4248读、27/27 Python、7/7 Java、12/12 NEG、13/13故障注入，四维PASS。执行约125秒。AI重算ZIP及461项原始哈希、核对48输入前后映射及6核心文件与GitHub被测提交一致，独立解析1394事件和全部键/CLI记录，复算核心及520精度写；用户同源重放通过，AI未重跑同源入口/故障注入。终端Cleanup OK，独立cleanup JSON未提供，限制详见报告。B16～B24通过，累计24/49，OBJ-01-B及OBJ-01整体仍未通过。

正式报告：[RPT-08](reports/RPT-08-jdbc-native-time.md)。EXP-09 已正式验收，见下一节。不重跑EXP-01～08，不提前定最终规范。B32～B49及最终业务15组矩阵待验证。

## 5.2 最近完成：EXP-09 / B25～B31

[正式设计稿](experiments/EXP-09-persistence-framework-time.md) / [独立预期](experiments/EXP-09-persistence-framework-time-expectations.md)。2026-12-13 用户确认 D01～D06：独立 persistence-lab 三模块、MyBatis 3.5.19/MP 3.5.19/MyBatis-Spring 3.0.6/HikariCP 6.3.3，保留原 Boot/Connector/J/环境；G01～G10，K3 15环境全覆盖，K1/K2 定向补充，连接初始化/复用/污染/失效/重建。设计级 G09 540写2700读核心，补充后756写3006读；G04独立180写900读；专项完整 manifest 待实现前冻结。用户已确认正式方案并授权实现。第一批新增 persistence-lab 三模块、独立 Python 模型与工具：G09 756写3006读、G04普通样本180写900读（共4842框架键），15组单池复用/污染/softEvict探针、双CLI观察1932行，18类阶段性故障注入。版本待实际依赖解析；AI环境缺 Maven/依赖网络，尚未完成真实编译/运行。见 [工具README](../tools/persistence-timezone-matrix/README.md) 的缺项。无参数正式入口明确拒绝，core-slice 仅 SLICE_PASS，不能通过 B 项。第二批补充 G05/G06 应用与DB时间（32批、649行/拒绝键、305 CLI行），G07 九配置含preserve=false及无marker对照（54配置、228 CLI行），G08 15环境×4策略 Global切换/KILL重建（60场景、360 CLI行），另双池污染/检查/恢复与init失败，19归档注入（增加FILL_EVENT）。均待构建、实测和独立复核。第三批补充 G01 Registry、G02/G04 1178专项键及CLI种子/手写JDBC/双协议/部分无代理，G03 CRUD/Wrapper/XML/H03/H04，G05/G06 逐步CLI及动态边界，G08增加P04错误重建（75场景），G09 ODT/ZDT Reader检查，17类NEG及20归档注入。已开放首次真实环境候选版执行，入口 python3 tools/persistence-timezone-matrix/run.py；CANDIDATE_PASS 不等于正式通过。见[覆盖审查](../tools/persistence-timezone-matrix/coverage-review.md)保留AC缺项；2026-12-13 用户真实执行 aa924933325764bccb479374750febb77e65dca8，ZIP 20261213T071337Z-36d65c76.zip，CANDIDATE_PASS，23 Python/13 Java测试、21 NEG证据及20注入通过，cleanup OK。AI 重算归档哈希、复核核心4842键和1872 CLI及定向专项/生命周期原始证据，详见[运行证据审查](../tools/persistence-timezone-matrix/candidate-run-01.md)。用户已确认继续实现。新增[补充预期](../tools/persistence-timezone-matrix/supplement-expectations.md)和独立 supplement_run.py：18批、215行、430 CLI、108独立UTC JDBC Reader、5归档注入，覆盖 Registry/DATE 自动映射、MP 全局注册、三代表环境原生JDBC对照、Calendar命名Session错配、同表fill与DEFAULT、池化MyBatis trace/plain、双池正确契约、自然回收观察。未实际构建或运行。2026-12-13 用户同HEAD f2c2038f78dd8824aff1b0a9af72b38b3053ca12 执行补充及核心回归，分别 SUPPLEMENT_PASS/CANDIDATE_PASS，两次清理OK。AI 重算两ZIP与118原始哈希，独立核对215补充键/430 CLI/108独立UTC读、4842核心键/1872 CLI、1178专项及75生命周期；详见[第二次证据审查](../tools/persistence-timezone-matrix/candidate-run-02.md)。14 AC满足、AC02/04/09/15尚有原方案明文证据缺项，用户已确认继续，新增[收尾独立预期](../tools/persistence-timezone-matrix/closure-expectations.md)及 closure_run.py，5批/18行/36双CLI/8独立UTC JDBC读/6新增归档注入，原核心及补充代码不改。2026-12-13 最终被测 c8a9f359a96baf54bbff532709222d1c8110fc4b，三次同HEAD真实执行 CLOSURE_PASS/SUPPLEMENT_PASS/CANDIDATE_PASS，三个cleanup OK。AI独立重算3 ZIP/128原始哈希、108输入六快照，复核4842核心键/1872 CLI、1178专项及1060 CLI、215补充键/430 CLI/108独立UTC读、全部收尾8映射/6XML查询/4生命周期/8独立UTC读/36 CLI；客户端状态增量0/0/0、服务端8/8/8。33 Python/13 Java每次通过，17类NEG/21键，31项归档注入通过。18 AC全部满足，B25～31 正式验收，累计31/49。详见[RPT-09](reports/RPT-09-persistence-framework-time.md)，复核限制以报告为准。下一阶段 B32～B49，先讨论EXP-10方案，未经确认不实现。

## 5.3 EXP-10 已正式验收

2026-12-13 用户确认D01～D06：EXP-10 B32～35、EXP-11 B36～38、EXP-12 B39～40、EXP-13 B41～42、EXP-14 B43～49；独立order-lab、三存储契约TS6/UTC DT6/BIGINT微秒、15环境×3契约=45组、继承原订单业务规则。已编写[正式方案设计稿](experiments/EXP-10-order-time-persistence.md)及[独立预期](experiments/EXP-10-order-time-persistence-expectations.md)，用户已确认正式方案及独立预期（严格微秒契约、11核心场景、专项及验收标准），现已新增 order-lab、tools/order-timezone-matrix，固定1551检查点（1035核心、225精度、36 DST、99 seed、119 NEG、36量化、1 pool），17类归档变异及独立重放。候选入口 python3 tools/order-timezone-matrix/run.py candidate。见[覆盖审查](../tools/order-timezone-matrix/coverage-review.md)。AI环境缺Maven、GitHub网络不可达，未运行同源Python/Java/MySQL；首次真实执行 69a3e8db0d48e6f5c6743e737b6776d5bb78c342，ZIP 20261213T112302Z-5cca0136.zip，CANDIDATE_PASS，19 Python/5 Java、17注入、cleanup OK。AI独立核对ZIP及74原始哈希、161输入前后映射、1551检查点、3102双CLI观察和全部核心值，详见[首轮证据审查](../tools/order-timezone-matrix/candidate-run-01.md)。原方案尚缺实际MappedStatement/BoundSql、纽约offset、runId物理键三项直接证据；已补齐候选实现（3230 MAP、36 DST、run前缀、2新增归档注入），原清单和业务预期不变。第二次真实执行 bc9e33363df4eee416bc6d10e84ae613ad827b0d，归档20261213T113838Z-9758fbd2.zip，22 Python/5 Java通过，1551键、3230 MAP、36 DST齐全，但1055条DATE参数Handler断言失败（UnknownTypeHandler），未执行19注入，资源保留。AI已核对ZIP/74原始哈希及MAP、DST、run前缀；修正9处XML显式LocalDate/Handler，新增无DB映射测试，Java方法数6，详见[失败证据审查](../tools/order-timezone-matrix/candidate-run-02.md)。用户真实恢复清理OK（终端记录），第三轮被测 796685184ac8948442d35ee8d01b3b57d6ef1e22，ZIP 20261213T114734Z-76107b20.zip，CANDIDATE_PASS、cleanup OK。AI独立重算ZIP及75封存文件哈希、核对166输入前后映射、独立复算1551键/1515组APP与JDBC/3102双CLI观察/36量化、3230 MAP（1055 DATE参数全部显式Handler）、36 DST，19类归档变异记录符合预期，22 Python/6 Java通过。13 AC全部满足，B32～35正式通过，累计35/49（71.43%），详见[RPT-10](reports/RPT-10-order-time-persistence.md)。未在AI环境同源重放；限制见报告。

## 5.4 最近完成：EXP-11 / B36～B38

2026-12-13 用户确认研究决策：C01指定报表时区事件统计、C02订单自身业务结算日期统计；创建/支付/结算三指标，created/paid/expired三字段范围查询；左闭右开、月按日/年按月、完整桶补零；应用计算边界为正式主路径，MySQL当地时间GROUP BY为独立比较；严格微秒查询边界、纳秒ceil补充；5 JVM×3 Global×3存储×5业务区=225覆盖组合（15独立基础环境），NY/London各自DST；独立SQL种子及补充应用样本、物理值/成员/COUNT三层正确性、CLI/JDBC/Mapper独立核对、同数错成员与45组同错一致反例。详见[正式方案](experiments/EXP-11-order-time-query-statistics.md)与[独立预期](experiments/EXP-11-order-time-query-statistics-expectations.md)，16项拟验收标准。

用户已确认方案及独立预期。第一阶段1dc1200查询层/独立模型，第二阶段41c2e15完整正向矩阵及方案B，第三阶段fbc370f APP/精度/连接保护/真实反例及Java报表，第四阶段5dcfdeb清单/故障注入/恢复/prepare；4cbeefe、ec9a9e0修复语法和测试层级。无数据库prepare在ec9a9e0通过32 Python/12 Java，独立审查[preparation-review](../tools/order-query-timezone-matrix/preparation-review.md)。预演被测f79f9bd，ZIP 20261213T133708Z-5221bd2e.zip SHA-256 7071799b10b260a922fd3f363bc892926266cad77c74e97046ba5588f1925e25，PILOT_PASS/cleanup OK；独立复核14封存哈希、196受控输入、67,788全行、45,894 A/J及45,894 CLI查询、1,728 B报表、22,959 Java桶、18拒绝及28专项查询。单环境转录520,552,610字节、执行256.39秒、重放25.12秒。详见[pilot-review及冻结](../tools/order-query-timezone-matrix/pilot-review.md)。冻结manifest SHA-256 2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a，5,169,846语义键。正式候选被测d82986e，ZIP 20261213T135508Z-937df9b0.zip，SHA-256 cf065301a84598c29bb2c7101dec88c72143337bb5fcf2e773405e413f86ce56；POSITIVE_PASS、cleanup OK。独立审查41封存哈希、197受控输入、全部15环境实际成员/物理行/COUNT及报表，并补7,042,500条主查询MAP/SQL/EXEC/BIND/RAW_SQL/RAW_BIND全量审查无差异。28项冻结故障全部PASS，72命中，JSON SHA-256 92418d451c8c01ef8b182468015a190b54f94ee27899e235d76f8476f9c45da6，四维全符合预期。最终审查确认原独立预期仍有差集种子、fold保留ID、相邻桶及SINGLE_BUCKET明确证据缺口，新增独立收尾，不改历史代码和清单、不重跑全矩阵。详见[candidate-review](../tools/order-query-timezone-matrix/candidate-review.md)。收尾被测8249a6a，ZIP 20261213T170501Z-cb9903d7.zip SHA-256 35e7360c81ce3dce7460b1f0f05754db5a88b8c3fdfd896a35e514302585909d，CLOSURE_PASS/cleanup OK；11封存哈希、202受控输入、42范围、18fold、9相邻桶、3 TS保护及54绑定核查通过。SINGLE_BUCKET历史离线变异报告SHA-256 c83d24fa70cbfe4b095762f5961bbf1ec62c67f17786371f7cdbe12e48ded034，命中1、四维符合预期、原档不变。合计29/29注入、73处命中。16/16 AC满足，正式签发[RPT-11](reports/RPT-11-order-time-query-statistics.md)，B36～38已验收，OBJ-01-B累计38/49（77.55%），AC-B11指定范围通过。

## 5.5 EXP-12 已正式验收 / B39～B40

用户最后确认：当前账户时区决定客户端显示，订单业务时区独立保存；不开发账户系统或浏览器页面、不保存 paid_at_original；仅研究时间数据类型和 Docker/Linux/JVM/Driver 配置。原确认方案提交 3b4e4b14c2a81e3217fc6ecb6c835f81a5241573。

此前 AI 实现误恢复原始字符串回显，扩展为 180 案例。该探索版在 47ccec1bc11f03c6abbc0ffb1ff70fcbd2c376cc 真实单环境预演通过：12 案例、36 正向 HTTP、2 反例、24 双 CLI、48 SQL、21 Java/11 Python 测试，cleanup OK；详见 [pilot-review](../tools/http-time-api-matrix/pilot-review.md)。证据保留，但不替代最终精简契约验收。失败编译记录亦保留。

本次恢复确认的 [EXP-12 方案](experiments/EXP-12-http-time-api.md) 及 [独立预期](experiments/EXP-12-http-time-api-expectations.md)：OffsetDateTime 请求 DTO，Instant 领域/响应，LocalDate，ZoneId；三种存储不增加原始字符串列；五种 JVM×三种 Global×三存储=45 案例，135 正向请求，另2反例。原时间样本不变。四种等价格式保留在单元测试。

精简版在 81a082f765c4bc64e99680cf5c1bea84a06403aa 真实回归预演 PILOT_PASS：3订单、9正向HTTP、2反例、6支付后CLI、12 SQL、33 BIND、54 READ、9 COMMIT/1 ROLLBACK、22 Java/11 Python；归档与14文件哈希重算一致，cleanup OK。详见 [精简预演审查](../tools/http-time-api-matrix/pilot-review-02.md)。已提交 matrix_run.py 与 verify.py，复用原 m01，15独立JVM、45订单、135正向HTTP+2反例、90支付后CLI；离线四维复核及5项归档变异。Java及冻结manifest不变。正式被测4eaae01e3888a2ff466f7e9b8f924764ffb90ae4，归档matrix-20261214T125728Z-9b7f6c03.zip，SHA-256 1641b931b3a331f8ff39f96917bd5dfc96940c7d4cfc9427a81d5d44f184fd98。MATRIX_PASS/VERIFY_PASS、cleanup OK。AI独立重算32封存哈希、核对67输入前后映射，复核15 JVM、45案例、137 HTTP、138 CLI、180 SQL/MAP、495 BIND、810 READ、136 STATE、135 COMMIT/1 ROLLBACK、22 Java/11 Python、5/5注入报告；71历史Git blob不变。11/11 AC通过，B39/B40正式验收，B累计40/49（81.63%），AC-B12指定范围通过。详见[RPT-12](reports/RPT-12-http-time-api.md)。

## 5.6 EXP-13 已正式验收 / B41～B42

2026-12-14 用户逐项确认D01～D07：G01 15路径×3存储=45订单、A→B→A′三独立JVM；G02双应用五阶段Session隔离；复用order-lab及EXP-12业务，新增独立实验控制层；分离应用K3 guard与Global实验检查；固定样本、2真实反例及6归档注入。已编写[正式方案设计稿](experiments/EXP-13-cross-environment.md)及[独立预期](experiments/EXP-13-cross-environment-expectations.md)，用户已确认方案及独立预期。第一阶段新增ordercross独立启动入口、K3 guard/trace、本地Session控制与隔离NEG-01写入口、4个guard单元测试；历史Java/DDL/POM不改。AI环境无Maven/Docker，尚未编译执行，不能认为代码已通过。第二阶段新增独立Python数学模型、候选有序manifest（15路径+五阶段+NEG01）及8项模型自测；尚未冻结审阅，第三阶段新增按候选manifest执行的本地编排器（prepare/pilot/matrix、进程及双应用控制、CLI及资源归属、归档）；第四阶段新增verify.py原始证据离线四维复验、6类归档变异、7项验证器自测和运行说明；候选实现已齐，静态审查增加端口复用检查、容器启动时间/PID/重启计数连续性、复验实际计数及故障失败报告；已在固定Ubuntu真实编译及无数据库自测通过（Prepare HEAD 9b2f76a873c7b30a5dd307eb55bcf03f2c0b2fc1；Python15/15、Java26/26），已通过真实MySQL Pilot，完整矩阵仍待验证。B41/B42待验证、OBJ-01-B仍40/49。[Prepare审查及manifest冻结](../tools/cross-environment-matrix/prepare-review.md)已完成，SHA-256 682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89。[Pilot原始证据审查](../tools/cross-environment-matrix/pilot-review.md)通过（HEAD 776df26b160cd1f1cb74d8d4ca2a42921a595d20，148/148动作、7 JVM、47 HTTP、54 CLI、53 SQL、23控制，四维PASS、FI6/6、70输入未变、cleanup OK）。正式矩阵被测 07c2342a18ba1000d632af089b914b81da8c6706，ZIP matrix-20261214T140830Z-92c2f712.zip，SHA-256 52a7e1a3542f1f6cfd8f1cdd87c79c63a400d831769715f39f86d1ea7e3ae545，RUNTIME_PASS/VERIFY_PASS，cleanup OK；AI独立核对68封存哈希、71输入、652动作、49 JVM、215 HTTP、264 CLI、263 SQL、625 BIND/1439 READ、212 COMMIT、23控制及G02真实连接状态；6/6注入报告符合预期。12/12 AC通过，B41/B42正式验收，累计42/49（85.71%），AC-B10指定范围通过。详见[RPT-13](reports/RPT-13-cross-environment.md)。实际动作耗时136.45秒；总运行粗估约164秒（不含完整最终复验）。

## 5.7 EXP-14 / B43～B49（已验收）

2026-12-14 用户逐项确认 D01～D09。已编写[正式方案设计稿](experiments/EXP-14-integrated-timezone-acceptance.md)及[独立预期](experiments/EXP-14-integrated-timezone-acceptance-expectations.md)，用户已整体确认方案与独立预期并授权实现。历史证据复用+轻量真实综合实验；15环境×3存储=45组，同批订单贯穿 HTTP、持久化、独立读取、过期及统计；每组6订单，共270；4类真实反例/12覆盖组合、10类归档注入；三层语义比较、四维独立验收；自动化进度、UTC/monotonic_ns 耗时、历史索引及原始归档；逐项综合 B43～49、AC-B01～16、OBJ-01 AC-01～08。保护历史代码和清单，不重跑历史、不提前确定工程规范。第一阶段新增独立 Java Reader、EXP-12 同表查询适配（24 原 SQL 语义+3 cohort SELECT+6 BETWEEN SELECT）、专用 NEG02 错写入口、5项契约测试；原 HTTP 复用、历史 Java/XML/DDL/POM 不改。详见[Java 集成候选](../order-lab/exp14-java-integration.md)。AI 环境无 Maven/Docker，仅静态审查，未编译/测试。第二阶段新增独立 Python 业务模型、候选清单生成器、紧凑计数契约及11项模型自测，设计20,143业务/观察动作（1,035 HTTP、1,803 CLI、17,304 Reader、1 writer）；详见[工具README](../tools/integration-timezone-matrix/README.md)。未运行Python自测，未生成或冻结展开manifest；第三阶段新增真实编排候选 run.py、阶段计时 timing.py、6项编排契约自测：固定 m01 独占、Global切换、HTTP/CLI/Reader/NEG Writer、实际Reader完成键、资源保护及失败封存。真实 pilot/matrix 明确锁定，尚未接通独立验证、故障注入、历史索引、审查授权及最终报告；所有新测试未运行，无真实执行结果。第四阶段新增 verify.py、fault_suite.py、9项局部验证自测：四维原始证据复验、真实SQL成员/COUNT、桶分区、跨环境/跨存储比较、十类原档副本注入；尚未实际运行，历史可信索引及运行入口尚未接通，待固定VM验证真实协议。第五阶段核对RPT-05～13九报告、十二正式ZIP引用、十正式被测HEAD，新增历史证据索引、AC映射、57文件连续性基线及4项自测；56相同仅工具README差异，根.gitignore只增加归档忽略。原始ZIP未重验，AC-B01仍待执行条件适用性审查。详见[历史证据审查](../tools/integration-timezone-matrix/history-review.md)。第六阶段接通prepare/pilot/matrix/verify/report、外部阶段审查授权、原始复验与FI/报告、外部端到端计时和3项集成自测；详见[集成说明](../tools/integration-timezone-matrix/integration-review.md)。2026-12-15 在固定VM Prepare实际通过（33 Python、31 Java、12.941s）；Pilot-01 已授权并完成1365业务/观察动作，34.395s后RUNTIME_FAIL（runtime-verification: Counter(mapping) 错误）。原始ZIP及40个文件哈希匹配，独立业务证据抽取未发现与冻结预期不符；本次修复计数并新增回归测试及只读失败诊断入口，尚未运行修正版完整验证器。当时保留MySQL资源待审查。之后修正版只读诊断四维PASS，资源恢复清理PASS（1.785s）；Prepare-02 34 Python/31 Java、10.513s；Pilot-02四维、10FI、cleanup通过（38.987s）；同HEAD 363712770fbd4d165d4af7870b10d84f47fd0d7e 完整Matrix，原始ZIP SHA caec5f94a90ecf3e78522d40647aacd2fd1341e422a2d3273d3f86ffef778dd1，execution SHA a52490c63bf2fa645a5c376d4998f083d3633f67e30d067dcf6825a9374a2ff1，276.880s，AI独立核对83封存/5伴随哈希、371输入前后映射、20143键、1035HTTP/1803CLI/17304Reader、17258实际成员/COUNT/边界绑定、31JVM、十FI报告与清理。10/10 AC14，B43～49正式通过，详见[RPT-14](reports/RPT-14-integrated-timezone-acceptance.md)。B49/49，整体子项83/83；AC-B01执行条件适用性及目标整体签发仍待完成。

## 5.8 OBJ-01-B 综合验收（2026-12-15）

在 RPT-14 签发后，重新读取 OBJ-01/A/B、RPT-05～14、EXP-14 D01/D09 及实际Git树。AC-B01：原A正式范围历史证据持续有效，三版本57项输入56相同仅工具README不同，两工程tree、POM、测试、冻结预期不变；Windows/Python3.12.7与B Ubuntu/Python3.12.3是各自阶段固定条件，不宣称A在Ubuntu重新通过，不改变原标准。AC-B02～16逐项通过，B49/49、16/16 AC正式验收。见[综合验收记录](objectives/OBJ-01-B-acceptance.md)。A34/34及11/11保持原结论；OBJ-01整体83/83，下一步审查AC-01～08、签发OBJ-01及研究发现整理。无须重跑实验，规范后续共同确认。

## 5.9 OBJ-01 最终综合验收（2026-12-15）

重新核对总体目标、A/B验收、RPT-01～14、EXP-14 D01/D09及研究发现。AC-01～08逐项通过；A34/34、B49/49、14/14实验、83/83子项、总体8/8 AC，见[最终综合验收](objectives/OBJ-01-acceptance.md)。AC-04限定已研究JVM/Global范围，MySQL System原生补充不等于完整业务矩阵；OS/Docker专项未立项。AC-08为可形成规范的证据充分性，不是规范已发布。新增[FND-02](findings/FND-02-mysql-persistence-timezone-independence.md)，16项持久化发现与FND-01共同作为规范决策依据。保留原报告、冻结输入和限制，不重跑历史。下一阶段共同确定工程规范的目标、范围、结构及逐项决策；不提前指定唯一生产存储方案，不新增实验目标。

## 5.10 工程规范 V1.0（2026-12-15）

用户确认规范定位、时间语义及Clock等决策后，要求直接给出总体结论并编写文档。已建立[STD-00～STD-10](standards/README.md)（73条规则），包含MUST/SHOULD/MAY、默认UTC DATETIME(6)+微秒+Instant+K3、允许TS6/BIGINT微秒替代、正确/错误示例、证据及项目验收清单。默认存储属于工程推荐，不是实验唯一优选；保留各版本和未验证范围，代码片段未在本次文档提交重新编译。后续可将规范用于实际项目设计与代码审查，或经用户确认开展新研究；无须重跑既有实验。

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
| [a4b44a6](https://github.com/valuetodays/datetime-lab/commit/a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd) | EXP-06 正式被测代码 |
| [60af0f5](https://github.com/valuetodays/datetime-lab/commit/60af0f5e88f9bf8f121898784dbc4d7e49cf66a9) | EXP-07 首次失败被测提交 |
| [d2797d2](https://github.com/valuetodays/datetime-lab/commit/d2797d272581f7426909682b3e6dad79bc6ccdbf) | EXP-07 正式被测提交 |
| [a8f5d16](https://github.com/valuetodays/datetime-lab/commit/a8f5d161338876816a978f300c8cdbea290a3f36) | EXP-08 首次失败被测提交 |
| [0665d1c](https://github.com/valuetodays/datetime-lab/commit/0665d1c93929548c4bbe6fd28974797a5598c99a) | EXP-08 第二次失败被测提交 |
| [a51ac6d](https://github.com/valuetodays/datetime-lab/commit/a51ac6d49e165f91fcf99bc32ee36ff69341e966) | EXP-08 正式被测提交 |

| [7966851](https://github.com/valuetodays/datetime-lab/commit/796685184ac8948442d35ee8d01b3b57d6ef1e22) | EXP-10 正式被测代码 |

| [d82986e](https://github.com/valuetodays/datetime-lab/commit/d82986edaad87822c1a068686f0af3143457f918) | EXP-11 完整候选被测代码 |
| [8249a6a](https://github.com/valuetodays/datetime-lab/commit/8249a6a92011f9bd2c965218c5835d98233b0e8c) | EXP-11 独立收尾被测代码 |
| [884ab4a](https://github.com/valuetodays/datetime-lab/commit/884ab4ab289d977d6c325a3d24d7c7f0d0921696) | EXP-12 首版 HTTP API 入口及无数据库准备工具 |

最新仓库 HEAD 以 Git 为准；后续纯文档提交不等于实验代码发生变化。

## 7. 新对话启动方式

在新对话发送：

> 继续 datetime-lab。先读取实际 HEAD、README、AGENTS、PROGRESS、[OBJ-01最终验收](objectives/OBJ-01-acceptance.md)、FND-01/02和[工程规范V1.0](standards/README.md)。当前正式研究83/83子项、14/14实验、8/8总体AC已通过，STD-00～10已编制。默认UTC DATETIME(6)+Instant+微秒+K3，允许经验证替代；具体应用须按STD-10实际验收。后续按用户需求应用规范或共同立项新研究，不重跑历史、不扩大未验证范围。

如旧对话原始日志不可访问，重新上传所需文件即可。不依赖聊天记忆恢复实验结果。

