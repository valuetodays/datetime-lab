# RPT-11：数据库时间查询与业务统计实验报告

状态：2026-12-14（北京时间）正式验收通过。B36～B38、16/16 AC 满足，AC-B11 指定范围通过。OBJ-01-B累计38/49（77.55%），OBJ-01整体仍未通过。依据[正式方案](../experiments/EXP-11-order-time-query-statistics.md)、[独立预期](../experiments/EXP-11-order-time-query-statistics-expectations.md)、[准备审查](../../tools/order-query-timezone-matrix/preparation-review.md)、[预演审查](../../tools/order-query-timezone-matrix/pilot-review.md)、[完整候选审查](../../tools/order-query-timezone-matrix/candidate-review.md)。不制定最终生产规范。

## 1. 版本及原始证据

| 阶段 | 被测HEAD | 归档/文件 | SHA-256 | 结果 |
|---|---|---|---|---|
| 准备 | ec9a9e0d0a33b5f2d1266e5b0eafe825b41f2dbd | prepare-20261213T133048Z-3d6c9bc0.zip | 8f1ce6d012f5dbec91ade105346a0e321382abac6d666bbc2d1cef1a5c4135d8 | REVIEW_READY |
| 预演 | f79f9bd85a9e9145a11dd70a64afbd988ffac2e7 | 20261213T133708Z-5221bd2e.zip | 7071799b10b260a922fd3f363bc892926266cad77c74e97046ba5588f1925e25 | PILOT_PASS |
| 完整候选 | d82986edaad87822c1a068686f0af3143457f918 | 20261213T135508Z-937df9b0.zip | cf065301a84598c29bb2c7101dec88c72143337bb5fcf2e773405e413f86ce56 | POSITIVE_PASS |
| 28项原故障 | 同完整候选 | 20261213T135508Z-937df9b0-fault-suite.json | 92418d451c8c01ef8b182468015a190b54f94ee27899e235d76f8476f9c45da6 | 28/28 |
| 收尾 | 8249a6a92011f9bd2c965218c5835d98233b0e8c | 20261213T170501Z-cb9903d7.zip | 35e7360c81ce3dce7460b1f0f05754db5a88b8c3fdfd896a35e514302585909d | CLOSURE_PASS |
| SINGLE_BUCKET | 历史验证器 d82986edaad87822c1a068686f0af3143457f918 | 20261213T135508Z-937df9b0-closure-fault.json | c83d24fa70cbfe4b095762f5961bbf1ec62c67f17786371f7cdbe12e48ded034 | PASS |

主清单 SHA-256 2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a；收尾清单 SHA-256 ab95bea2120c6c0d68ad983570dad78535a8b615c04190d33d8be66c28247411，固定Git Blob 5a515d8da02bf04989950f39e37f2fbf7124b06b。主矩阵一次同HEAD完整执行；收尾独立冻结补原方案明确缺项，不修改主清单、原源码或原始结果。准备曾遇freeze语法错误（5dcfdeb）及测试键层级错误（4cbeefe），修复至4cbeefe、ec9a9e0；保留失败记录。

主矩阵41封存文件、197受控输入前后哈希一致；收尾11封存文件、202受控输入前后哈希一致。主/收尾ZIP与外置cleanup核验一致，容器、卷、网络已清理。32 Python及12 Java（6历史回归+6新增）测试通过，无失败、错误、跳过；不跨轮次累加方法数。机器formalAcceptance=false是设计要求；本报告是独立验收结论。

## 2. 固定条件

继承RPT-10：VMware Ubuntu24.04.4 LTS x86_64，Temurin25.0.2+10-LTS（release21、tzdb2025b）、Maven3.9.11、Python3.12.3、Docker29.5.2、Compose v5.1.4，Boot3.5.16、MP3.5.19、MyBatis3.5.19、MyBatis-Spring3.0.6、HikariCP6.3.3、Connector/J26.10.0、protobuf4.36.1、MySQL server/CLI8.4.11；固定镜像及驱动哈希见RPT-10与实际归档。MySQL System UTC、Global +00/+08/-05，JVM及业务时区取UTC/Asia/Shanghai/America/New_York/Europe/London/Asia/Kolkata。独立JVM及连接，K3转换区和正常Session UTC，forceConnectionTimeZoneToSession=true、preserveInstants=true、客户端PreparedStatement、严格SQL Mode。管理员改变Global，应用不改Global。三契约 TIMESTAMP(6)、UTC DATETIME(6)、BIGINT微秒，DATE保留结算业务日期独立语义。Python TZif及MySQL地区规则预检。

## 3. 主矩阵实际证据

| 项目 | 数量 |
|---|---:|
| 环境 / 存储 / 业务时区覆盖组合 | 15 / 45 / 225 |
| 数据集 / 逻辑种子 / 逻辑查询 / 逻辑B报表 | 17 / 11298 / 7649 / 576 |
| 冻结语义键 | 5169846 |
| 物理种子（含180 APP） | 508410 |
| A/J完整行 | 1016820 |
| 双CLI前后物理观察 | 2033640 |
| A/J查询（独立成员及COUNT） | 688410 |
| CLI查询（成员和COUNT各688410） | 688410 |
| A/J实际成员返回 | 6810480 |
| B数据库报表 / Java最终报表 | 25920 / 25920 |
| Java报表桶 | 344385 |
| 严格拒绝 | 270 |
| 精度查询 / TS错配 | 405 / 15 |
| 真实同错一致 | 45 |

主转录约7.8GB，ZIP约263MiB，执行约45分33秒（不含随后重放、压缩；非性能基准）。AI流式独立复算实际物理字段、日期区间、成员、COUNT、桶及专项，均与独立预期相符。主查询进一步核查688410 MAP、688410 SQL、688410 EXEC、688410 RAW_SQL、2144430 BIND及2144430 RAW_BIND，共7042500条；实际Handler、SQL、绑定顺序/类型/值及作用域、客户端PreparedStatement及warning符合预期。该计数不含专项写入等Trace，专项依据实际结果与工具证据。语义键不是SQL数、原始事件数或独立方法数。

## 4. 正式业务结论

- B36：created_at、paid_at、expired_at三列真实半开区间、±1us边界、NULL、重复时间不同ID、相等空区间及无匹配正确。expired_at是计划截止，不表示实际过期。数据库独立COUNT和完整成员查询，不能仅比较数量。严格微秒入口在业务SQL前拒绝反向、NULL、非对齐端点；补充ceil两端到微秒网格在合法且可表示范围内保持离散半开集合，不改变严格契约；实际截断/舍入可导致增漏。负epoch、long溢出为纯转换专项，不宣称三字段共享全部范围。
- B37：C01事件报表由显式业务Zone当地自然日起止生成真实Instant；C02结算按订单自身持久化DATE。仅相同订单集合、订单zone与报表zone一致及合法结算时要求相等。MIX上海2027-01-01创建6、支付5、结算1，其余四区对应2026-12-31，结算共4。业务时区差异非环境不一致。NY/London自然日23/25小时、gap跳变、fold两真实Instant相差3600秒及Kolkata半小时偏移正确。APP午夜前1us及恰好午夜的归属不同。
- B38：月按自然日、年按自然月，28/29/30/31日及365/366日均验证；桶有序、互斥、并集等于独立总集合，空桶补零不能掩盖非空遗漏。SPARSE上海2027-01创建5、支付/结算4，支付日桶1日2、3日1、5日1，其余0。方案A应用计算区间，方案B在UTC Session实际CONVERT_TZ/DATE/GROUP BY（BIGINT整数分解），C02直接DATE；两路径分别符合独立预期。未比较性能及索引优劣，不提前选定生产存储。

## 5. 真实反例及独立收尾

原NEG01～16的适用路径及45组真实同错一致通过：正确A/B/C、错误B/C/D、COUNT均3；错配保护拒绝及隔离错误查询、错误DATE回滚、非空桶遗漏均有实际证据。NEG11由原实际RANGE错列及CAL/APP同范围created与paid不同成员证据补足。

收尾固定3代表环境UTC/+08、Shanghai/-05、NY/+00，9存储组合，36逻辑种子、324物理行、1296双CLI物理观察，42范围、18fold、9相邻区间、3 TS错配保护及54实际绑定。执行55.94秒（2026-12-13T17:05:01.240987Z～17:05:57.183781Z），CLOSURE_PASS，独立原始SQL/Java证据复核通过。
- NEG05 NY/London春秋日差集边界：固定24小时春季A/B多到A/B/C/D，秋季A/B/C/D漏到A/B。
- NEG09/10独立差集起止及前1us，正确A/B/C/D，错误C/D/E/F；实际TS驱动污染拒绝无业务SQL，绕过错误、恢复正确。
- NEG12 两fold行A/B同01:30，错误GROUP BY保留MIN(ID)=A，遗漏B。
- NEG03正常相邻半开A/B与C/D不交叠，闭区间前桶A/B/C导致C重复。

## 6. 29项归档故障

| 类型 | 数量 | Evidence Valid | Coverage | Correctness | Consistency |
|---|---:|---|---|---|---|
| HASH | 1 | FAIL | 未判定 | 未判定 | 未判定 |
| 覆盖异常 | 11 | PASS | FAIL | 未判定 | 未判定 |
| 语义错误但规范结果一致 | 10 | PASS | PASS | FAIL | PASS |
| 单组规范结果差异 | 7 | PASS | PASS | FAIL | FAIL |

29/29通过、73处命中（ALL_RESULT=45，其余1）。Consistency是同业务键跨45组合的规范结果比较，不代表独立正确。仅改绑定/物理证据不必改变业务输出，但Correctness仍拒绝。SINGLE_BUCKET命中j0g0 TS SPARSE-Shanghai paid 2027-01-03日子桶A，将COUNT 1改2，成员保持，历史验证器退出1；诊断含count、ResultSet、子桶、reader equality、月报partition。变异转录SHA-256 86cb99503c484bfcea1cfe6b45e8bf6013d44c478129faceee9a09e8cd54d734。最后JSON哈希、原ZIP/主清单/历史报告身份、收尾清单目标均匹配；原档不变。AI直接核对全部29项报告的预期、实际及命中，未独立执行29个临时变异副本（工具按设计删除）；用户VM完成实际离线重放，AI独立解析原始业务证据，不重复执行数据库及Maven。

## 7. 验收结论

| AC-EXP11 | 结论 | 依据 |
|---|---|---|
| 01 | PASS | 固定环境、15/45/225、实际C/S |
| 02 | PASS | 隔离扩展、历史差异及回归 |
| 03 | PASS | 物理种子、APP、提交及独立读 |
| 04 | PASS | 三事件列成员与COUNT |
| 05 | PASS | 半开、微秒、NULL、同时间、空 |
| 06 | PASS | 拒绝、ceil及实际量化对照 |
| 07 | PASS | C01/C02、五业务区与MIX/APP |
| 08 | PASS | DST、半小时偏移及收尾fold |
| 09 | PASS | 自然月年、闰年及反例 |
| 10 | PASS | 完整桶、独立总数及集合关系 |
| 11 | PASS | CLI/JDBC/Mapper与B独立比较 |
| 12 | PASS | SQL、Handler、绑定、执行、连接及事务 |
| 13 | PASS | 45组合正确且一致 |
| 14 | PASS | 真实NEG与收尾、同错一致 |
| 15 | PASS | 清单、测试、原始证据、29注入、重放、清理 |
| 16 | PASS | 独立复核、局限及正式报告 |

B36～38验收；AC-B11指定范围通过；A01～34、B01～35历史结论不变，OBJ-01-B累计38/49。

## 8. 限制与下一步

结论限固定版本、平台、K3、三契约及指定业务时区和输入范围，不推广全部历史/未来日期或其他版本。无HTTP、跨环境交叉写读、多应用共享Session隔离、金额/退款、性能基准、最终生产规范。AI未在固定VM重跑，也不声称逐个远程下载全部受控输入复算；独立证据范围详见审查记录。原始日志本地保留，历史复验使用对应被测HEAD。下一步EXP-12仅B39～40（API请求至数据库、数据库至API响应），先共同讨论HTTP时间传输契约与独立预期；EXP-13 B41～42、EXP-14 B43～49待开展，整体仍未完成。
