# OBJ-01-B 综合验收记录

日期：2026-12-15。**OBJ-01-B 在已定义正式研究范围内通过：B01～B49（49/49），AC-B01～AC-B16（16/16）。** 本记录是目标综合验收，不是新增实验或 RPT-15，不替代各实验原始报告。OBJ-01 整体仍需单独审查 AC-01～08。

## 1. 审查依据与范围

- [OBJ-01-B 正式目标及16项标准](OBJ-01-B-mysql-persistence.md)、[OBJ-01-A](OBJ-01-A-java-application.md)、[OBJ-01](OBJ-01-timezone-independence.md)。
- 已确认的 [EXP-14 D01/D09及第9节](../experiments/EXP-14-integrated-timezone-acceptance.md)：历史正式证据复用、新综合矩阵、逐项验收，不重跑历史。
- [RPT-05](../reports/RPT-05-java-timezone-automation.md)～[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)；[历史正式证据索引](../../tools/integration-timezone-matrix/historical-evidence.json)及[引用审查](../../tools/integration-timezone-matrix/history-review.md)。
- 本轮读取实际 main `49e398ed38f44746c0a57205c7ca67698adc2eec`（RPT-14已签发），正式 Matrix 被测 `363712770fbd4d165d4af7870b10d84f47fd0d7e`。本记录为纯文档提交，不是新被测版本。
- 本轮复查正式报告、目标原文、方案、源树和构建输入；既有原始证据审查以各正式报告为准。本轮未重新取得历史 ZIP、未重新启动 Maven/MySQL、未重复执行已验收实验。RPT-14 原始独立核查范围及 FI 副本未独立重放等限制保持有效。

正式 B 基础矩阵仅改变五种 JVM 默认时区和三种 MySQL Global（+00:00、+08:00、-05:00）。15环境×三存储契约均已实际执行；K3、业务区、固定时间和输入等为应用契约或控制条件。OS/Docker/System时区全矩阵不属于本次综合验收，MySQL原生System补充实验仍以RPT-06范围为准。A与B是分阶段、独立工程的正式研究，各自保持其已定义执行条件，不把不同平台的实验拼为一次同平台执行。

## 2. AC-B01：前置 Java 应用级验收的持续有效性

原标准：“OBJ-01-A 的正式验收测试仍然全部通过”。

### 2.1 已有正式证据

RPT-05 正式被测 `bf72c8d8de7a9af2e9ae799de201e98fb5e7e951`；Windows 11 amd64、Temurin 25.0.2+10-LTS、Maven 3.9.11、Python 3.12.7、tzdb 2025b、zh_CN/UTF-8；两独立工程、五种 JVM 默认区、60个独立测试方法共300次执行、130份XML、990正式RESULT、38项Python自测、5项归档故障注入，A01～34和AC-A01～11正式通过。RPT-05 已有原始证据复核及同源核心离线复验，不是根据本轮聊天或新业务矩阵重新推定。

### 2.2 本轮实际 Git 连续性核对

比较 RPT-05 正式HEAD、EXP-14 正式 Matrix HEAD、当前 main 三棵未截断递归树。两次比较均为57个相关文件→57个，56个路径、模式和blob相同，无新增或删除；唯一内容变化为 tools/timezone-matrix/README.md（增加已验收记录）。两工程目录 tree 在三版本保持一致：

| 路径 | Git tree SHA-1 |
|---|---|
| java-lab/ | 746f51a48768528a99d0f30e222a366930fca5a5 |
| spring-boot-lab/ | 9ba536d772c4d3ccf68334065773fc83692c11b4 |

直接复查两个 POM：java-lab 目标release21、JUnit5.11.4、compiler3.13.0、Surefire3.5.2；spring-boot-lab Boot3.5.16 parent、relativePath为空、Java21、Surefire3.5.2。各自显式时区profile和实际测试JVM参数未变。不存在仓库根共享父POM或构建入口改变这两工程；根.gitignore只新增本地证据归档忽略规则。冻结清单、独立预期、Java源码、测试、构建配置与可执行工具未改变。RPT-05报告及历史索引受保护，本轮不改其验收记录。

### 2.3 执行条件与判定边界

| 条件 | A正式历史执行 | B最终矩阵 |
|---|---|---|
| OS | Windows 11 amd64 | Ubuntu 24.04.4 LTS amd64 |
| Python | 3.12.7 | 3.12.3 |
| Java运行时 / Maven / tzdb | 25.0.2+10-LTS / 3.9.11 / 2025b | 相同版本 |
| Boot / Spring Framework / Jackson | 3.5.16 / 6.2.19 / 2.21.4 | 相同已记录共同版本 |
| A工程、断言、固定清单 | RPT-05已验收 | 原样保留；本轮未重新执行A |
| DB/JDBC/ORM | 不在A范围内 | B独立工程实际验证 |

OBJ-01-A §8.2 要求操作系统及容器环境在其正式验收实验中固定；OBJ-01-B §10 规定 JVM/Global 组合；OBJ-01 §5.3 将OS、Docker专项列为未正式立项方向。上述原文并未要求在 B 所使用的 Ubuntu 环境重新执行全部 A 正式用例。D01 已明确复用历史正式证据，D09要求代码、依赖、输入与执行条件适用性审查。平台与Python版本不同是明确的范围边界，不是相同环境的新一轮复测；不存在将 A 的 Windows 证据扩展成 Ubuntu 证据的必要性。共同版本相同不等于重新核验 A 全部实际依赖二进制，亦不作此主张。

**判定：AC-B01 PASS（历史正式验收持续有效，限定原A正式范围）。** 理由为原正式结论存在、受保护实现和构建输入未改、B新增独立工程未改变A被测实现、A/B研究变量与固定条件分离、EXP-14正式方案允许历史证据复用。没有证据要求本轮改写A范围或重新运行。此判定绝不表示 A 的300次测试在Ubuntu又通过一遍，也不证明所有平台、Locale、JDK补丁、依赖解析或Python运行环境下都能通过。如果未来改变A的正式执行条件、源码、断言或依赖，须重新审查受影响部分，必要时定向补充。

## 3. AC-B02～AC-B16 逐项综合判定

以下均为指定范围 PASS；报告中各自的探索性观察、限制和反例不扩大为所有组合都可用。

| 编号 | 判定依据 | 结论 |
|---|---|---|
| AC-B02 | [RPT-06](../reports/RPT-06-mysql-native-time.md) B01～08、12/12 AC，System/Global/Session、普通账号、继承/重连、默认值；[RPT-07](../reports/RPT-07-mysql-field-types.md) B09～15、15/15 AC，2090写、11984读、类型/精度/边界。 | PASS |
| AC-B03 | [RPT-08](../reports/RPT-08-jdbc-native-time.md) B16～24，7457键、15基础环境、实际驱动转换/两协议、错配与显式Calendar；探索性观察单列，不宣称全部映射正确。 | PASS |
| AC-B04 | RPT-08原生类型及实际JDBC映射，正式可判定值与预期拒绝符合；NULL、精度、边界和非典型映射限制明确。 | PASS |
| AC-B05 | [RPT-09](../reports/RPT-09-persistence-framework-time.md) B25～31，18/18 AC，三个同HEAD归档、4842核心键、补充及收尾，MyBatis/MP/TypeHandler、应用/DB生成时间、连接池。 | PASS |
| AC-B06 | RPT-06普通账号SET GLOBAL拒绝；RPT-09、[RPT-13](../reports/RPT-13-cross-environment.md)、[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)：管理员仅为实验改变Global，K3应用控制自身Session，15环境均正确；不要求生产Global UTC，不将实验管理员权限当应用前提。 | PASS |
| AC-B07 | RPT-09实际Session/driver check-only、污染拒绝；RPT-13 B三次HTTP409且无业务SQL，A继续正常；RPT-14实际K3状态及NEG02 guard/08004。 | PASS |
| AC-B08 | RPT-09 P02/03/05正确重建、P04错误对照，原物理连接与新连接取证；RPT-13 A375→401、B377→412，旧连接关闭且新Session UTC，另一应用不受影响。 | PASS |
| AC-B09 | [RPT-10](../reports/RPT-10-order-time-persistence.md) 45契约、1551检查点；RPT-13 跨环境写读物理值；RPT-14 三契约同语义、1803 CLI、实际微秒、NULL、DATE及业务ZoneId。TS6展示差异不等于存储错误。 | PASS |
| AC-B10 | RPT-13 15条有向路径×3存储、45订单、A→B→A′真实独立进程与同物理行；双应用五阶段隔离。非225路径穷举或跨实例迁移。 | PASS |
| AC-B11 | [RPT-11](../reports/RPT-11-order-time-query-statistics.md) 16/16 AC、45存储组合、225业务区组合、应用区间与SQL分组；RPT-14 495范围、1260总量、15480桶、实际成员及COUNT，半开边界和零桶。 | PASS |
| AC-B12 | [RPT-12](../reports/RPT-12-http-time-api.md) 11/11 AC、45组合、137 HTTP（含反例）、精简时间传输契约；RPT-14 1035 HTTP及540 GET，真实业务时间点/NULL/DATE/状态与独立预期一致。 | PASS |
| AC-B13 | RPT-14 五实际JVM×三Global×三存储，45/45；270订单、20143动作、810正面过期、完整统计及四维PASS，独立原始证据审查通过。 | PASS |
| AC-B14 | RPT-06～14适用反例：默认Session、错配、同错往返、隐式业务日、单位/精度/NULL、污染/重建；RPT-14 G02四类12覆盖及G03十类注入，包括同错一致、同数错成员、无效证据。 | PASS |
| AC-B15 | 历史自动化工具与正式运行；EXP-14两次Prepare、失败诊断/定向清理、Pilot-02及Matrix真实闭环；固定输入与审查授权、运行时/离线复验、FI及报告；可重复执行不表示已重复全部正式矩阵。 | PASS |
| AC-B16 | RPT-06～14各实际被测HEAD、归档、独立预期、实际日志、失败和范围；历史九报告/十二ZIP引用/十被测HEAD，RPT-14原始ZIP/83封存/5伴随哈希及371输入前后映射；UTC与单调耗时、清理、实际报告。早期未独立重验的历史原档及缺少单列manifest哈希照实保留。 | PASS |

AC-B01与其余15项合计16/16。此验收没有修改目标标准、实验独立预期、冻结清单、历史报告或原始机器 formalAcceptance=false 记录。

## 4. 子项与正式报告闭合

| 实验 | 子项 | 正式结论 |
|---|---|---|
| EXP-06 | B01～B08（8） | RPT-06 PASS |
| EXP-07 | B09～B15（7） | RPT-07 PASS |
| EXP-08 | B16～B24（9） | RPT-08 PASS |
| EXP-09 | B25～B31（7） | RPT-09 PASS |
| EXP-10 | B32～B35（4） | RPT-10 PASS |
| EXP-11 | B36～B38（3） | RPT-11 PASS |
| EXP-12 | B39～B40（2） | RPT-12 PASS |
| EXP-13 | B41～B42（2） | RPT-13 PASS |
| EXP-14 | B43～B49（7） | RPT-14 PASS |

B01～49无缺漏、无重叠计数；实验9/9，子项49/49，目标AC16/16。OBJ-01-A原有34/34、11/11不变。总体83/83子项完成，但OBJ-01的8项AC尚须独立综合签发。

## 5. 研究结论与限制

在已验证版本、样本及正式运行环境中，正确的应用时间契约能够使订单的真实时间点、支付和过期、业务日期、物理存储语义、查询及统计、HTTP响应不依赖 JVM 默认时区或 MySQL Global 时区统一。关键在显式时间语义、真实Session与驱动契约、精度及独立预期，不是把所有系统设置成UTC。三个存储契约均有指定范围的正面证据，不提前选定唯一生产方案。正确性、环境一致性、覆盖、证据有效性是独立要求。

边界：不将本次通过推广为OS/Docker任意时区、任意数据库/驱动/版本/语言、所有日期/DST/非典型映射、全部跨环境路径、跨实例迁移、生产并发及性能、真实定时触发、所有时间类型范围均通过。系统时钟正常、时区规则固定是研究假设。MySQL System UTC是B最终矩阵控制条件而非生产必要条件。后续工程规范需要以研究发现和业务需求另行共同确认。

**下一步：** 根据OBJ-01原标准AC-01～AC-08与A/B正式结论进行最终综合验收，再整理研究发现及工程规范。无需用户重跑任何已验收实验。
