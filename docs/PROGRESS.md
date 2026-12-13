# datetime-lab 研究进度与交接

最后更新：2026-12-13（北京时间）

本文件是新对话恢复上下文的入口。长期协作规则见 [AGENTS.md](../AGENTS.md)，正式证据及研究结论见各实验报告。

## 1. 当前目标

- [OBJ-01：运行环境时区无关性](objectives/OBJ-01-timezone-independence.md)：验证中，整体未通过。
- [OBJ-01-A：Java 应用级时区无关性](objectives/OBJ-01-A-java-application.md)：已通过，A01～A34 全部完成指定时区矩阵验收；详见 [RPT-05](reports/RPT-05-java-timezone-automation.md)。
- [OBJ-01-B：MySQL 持久化级时区无关性](objectives/OBJ-01-B-mysql-persistence.md)：部分通过，B01～B35 已验收（35/49），详见 [RPT-06](reports/RPT-06-mysql-native-time.md)、[RPT-07](reports/RPT-07-mysql-field-types.md)、[RPT-08](reports/RPT-08-jdbc-native-time.md)、[RPT-09](reports/RPT-09-persistence-framework-time.md)、[RPT-10](reports/RPT-10-order-time-persistence.md)；B36～B49 待验证。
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
| [EXP-11](experiments/EXP-11-order-time-query-statistics.md) | B36～B38 | order-lab | 第四阶段实现，无数据库审查准备 | [独立预期](experiments/EXP-11-order-time-query-statistics-expectations.md)，无运行证据 |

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

## 5.4 当前阶段：EXP-11 第四阶段实施收尾及无数据库审查准备

2026-12-13 用户确认研究决策：C01指定报表时区事件统计、C02订单自身业务结算日期统计；创建/支付/结算三指标，created/paid/expired三字段范围查询；左闭右开、月按日/年按月、完整桶补零；应用计算边界为正式主路径，MySQL当地时间GROUP BY为独立比较；严格微秒查询边界、纳秒ceil补充；5 JVM×3 Global×3存储×5业务区=225覆盖组合（15独立基础环境），NY/London各自DST；独立SQL种子及补充应用样本、物理值/成员/COUNT三层正确性、CLI/JDBC/Mapper独立核对、同数错成员与45组同错一致反例。详见[正式方案](experiments/EXP-11-order-time-query-statistics.md)与[独立预期](experiments/EXP-11-order-time-query-statistics-expectations.md)，16项拟验收标准。

用户已确认方案及独立预期。第一阶段1dc1200查询层/独立模型，第二阶段41c2e15完整正向矩阵和方案B，第三阶段fbc370f APP/精度/连接保护/真实反例及Java报表。第四阶段新增freeze.py（APP/PREC/NEG及28变异目标、逐环境语义键数量/摘要）、mutate.py真实完整归档副本变异与独立四维检查、recover_failed.py严格所有权恢复、实际ResultSet读值核对、历史源码差异审查及无数据库prepare入口。离线完整归档语义变异继续遍历45组合，真实失败保留现场。累计32 Python/6新增Java测试方法已编写，未执行；AI沙箱Java21、无Maven且GitHub DNS失败。当前下一步：用户在固定Ubuntu干净HEAD运行 python3 tools/order-query-timezone-matrix/run.py prepare，提供完整终端及prepare ZIP（不启动MySQL/Docker）。AI复核实际构建/测试、清单/哈希、证据容量与四维目标，修复并正式冻结后才开放候选入口。REVIEW_READY/POSITIVE_PASS均不代表验收；详见[工具README](../tools/order-query-timezone-matrix/README.md)及[覆盖审查](../tools/order-query-timezone-matrix/coverage-review.md)。原EXP-10受控代码及工具不改；B36～38待验收，仍35/49；B39～49留EXP-12～14，不提前定最终规范。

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

最新仓库 HEAD 以 Git 为准；后续纯文档提交不等于实验代码发生变化。

## 7. 新对话启动方式

在新对话发送：

> 继续 https://github.com/valuetodays/datetime-lab 的研究。先读取实际HEAD、README、AGENTS、PROGRESS、OBJ-01-B、RPT-05～10及EXP-11正式方案/独立预期。A01～34与B01～35已验收，EXP-11仅B36～38，研究决策与方案已确认，第四阶段实现已提交；先读工具README及覆盖审查，补齐缺项并冻结完整清单后才正式执行。未验收B36～49，不重做已验收实验，不提前制定最终规范。

如旧对话原始日志不可访问，重新上传所需文件即可。不依赖聊天记忆恢复实验结果。


### 2026-12-13 preparation review and pilot gate

Preparation passed at ec9a9e0; independent evidence review: [preparation-review](../tools/order-query-timezone-matrix/preparation-review.md). Full review manifest SHA-256 `2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a`. Next action: run `python3 tools/order-query-timezone-matrix/run.py pilot --sha256 2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a` in the fixed VM. This is a real database pilot (one environment, all logical corpus, 3 storage contracts); `PILOT_PASS` is not formal acceptance. Send ZIP, cleanup JSON and terminal output. Do not run full matrix/fault-suite until pilot evidence/capacity reviewed. No final freeze or acceptance yet. Current B01–35 only.
