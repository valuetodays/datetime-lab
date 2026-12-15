# RPT-14：订单综合业务运行环境时区无关性最终矩阵

2026-12-15 正式验收：**EXP-14 在指定范围通过，B43～B49 全部通过**（AC14-01～10）。依据[正式方案](../experiments/EXP-14-integrated-timezone-acceptance.md)、[独立预期](../experiments/EXP-14-integrated-timezone-acceptance-expectations.md)、真实执行和独立原始证据审查。OBJ-01-B 子项49/49、OBJ-01子项83/83；各级目标的综合AC状态单独判定，不以本报告直接宣告OBJ-01-B或OBJ-01整体通过。AC-B01执行条件适用性仍待最终专项判断。

## 1. 被测提交及证据身份

正式被测 HEAD [363712770fbd4d165d4af7870b10d84f47fd0d7e](https://github.com/valuetodays/datetime-lab/commit/363712770fbd4d165d4af7870b10d84f47fd0d7e)，运行前后相同、工作树干净；本报告提交不是被测HEAD。原始归档留在用户本地 local-reports/EXP-14/，不提交 Git。

| 证据 | SHA-256 |
|---|---|
| matrix-20261215T125603Z-28949ced.zip | caec5f94a90ecf3e78522d40647aacd2fd1341e422a2d3273d3f86ffef778dd1 |
| matrix-20261215T125603Z-28949ced-execution.json | a52490c63bf2fa645a5c376d4998f083d3633f67e30d067dcf6825a9374a2ff1 |
| 冻结 Matrix manifest | 6263808431d5b43a14121f906751d052cbfc41b2b01b190cbcf1fe51c0b4853b |
| 冻结 Pilot manifest | 886e837dada8011a846e2f04d39ba1678b698e211aa6e2acbf307f095c1b9467 |
| historical-evidence.json | a40e8b28f3d4e24879635b2031cb768e9889c88f41eda47bd60f207949b91e96 |
| Matrix 外部审查授权 | 400c52fa5d41f30902adb55555e9535be17aa32e84ccb13ded433a6be008a8c8 |
| Prepare-02 ZIP | c8b13734f47b9e8ab1a68af7a557238828e8a00463573040359fdf0b2eb3bb1f |
| Pilot-02 execution.json | 709b261f0b19717c8b2209c40935da9ce522a50f063c5150c7b3ab31e065585f |
| Pilot-02 ZIP | 0a77e43e174ad32c9338a17fb4e5c118ad7d29328f2f70dd28e798cafcf1b2a7 |

原档 5,189,389 字节，84 项文件、解压 140,296,439 字节；83 封存文件 SHA-256 全匹配，哈希清单不自引用。外部 execution.json 中五伴随文件哈希全部重新计算匹配；外部 cleanup.json 与 ZIP 内一致。受控输入 371 项前后哈希映射相同；AI 核查映射、实际 Git 树与受保护范围，未逐一下载全部371项Git文件再做SHA-256。实际 main 到历史正式基线的既有文件差异仅 PROGRESS、实验索引及 order-lab README；九份历史报告 blob 均未变。历史证据仅引用复核，原始历史 ZIP 本轮不重验。

## 2. 执行历史与失败保留

| 轮次 | 被测HEAD | 状态与端到端耗时 |
|---|---|---|
| Prepare-01 | 1cc438308c89667414a3c109749c789dfbd7f84f | PREPARE_CANDIDATE，12.941s |
| Pilot-01 | 1cc438308c89667414a3c109749c789dfbd7f84f | RUNTIME_FAIL，34.395s；真实业务完成，验证器 Counter(mapping) 类型错误 |
| 原档诊断 | 原被测同上；修正版 363712770fbd4d165d4af7870b10d84f47fd0d7e | DIAGNOSTIC_PASS，四维通过（排除cleanup与FI），诊断0.222s |
| Pilot-01恢复清理 | 原失败资源 | RECOVERY_CLEANUP_PASS，1.785s（用户终端毫秒记录） |
| Prepare-02 | 363712770fbd4d165d4af7870b10d84f47fd0d7e | PREPARE_CANDIDATE，10.513s；34 Python/31 Java |
| Pilot-02 | 363712770fbd4d165d4af7870b10d84f47fd0d7e | PILOT_CANDIDATE_PASS，38.987s；四维、10 FI、cleanup OK |
| Matrix（正式） | 363712770fbd4d165d4af7870b10d84f47fd0d7e | MATRIX_CANDIDATE_PASS，276.880s；四维、10 FI、cleanup OK |

Pilot-01原档 SHA-256 dc6f22d69e4f6b34975209d04ecd201b7ab750ea6f920065b04d7323fe602086，保持失败状态；修复仅验证器按键计数、回归测试及诊断入口，不修改业务Java、独立模型、冻结清单、历史索引。Prepare-02、Pilot-02和Matrix使用同一HEAD。历史失败/Pilot覆盖不得累加到正式覆盖。

## 3. 实际环境、G01 及覆盖

VMware Ubuntu 24.04.4 LTS amd64、Temurin25.0.2+10-LTS、tzdb2025b、Maven3.9.11、Python3.12.3；Boot3.5.16、Spring6.2.19、Jackson2.21.4、MyBatis3.5.19、MyBatis-Plus3.5.19、Hikari6.3.3、Connector/J26.10.0、MySQL8.4.11。实际驱动JAR SHA-256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e，固定MySQL镜像 sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364。单独实例 UUID e998e22c-f886-11f1-89d1-0afcdc1abe5a，System UTC，实验控制器切换Global，应用账号lab_exp10@%只获业务库DML；K3 Connection UTC/force=true/preserve=true，实际 Session +00:00、driver cached UTC。每环境同一实例内HTTP退出、独立Reader读同一物理数据；未重种子或拷贝。31 JVM为15 HTTP、15 Reader、1隔离Writer；全部有退出记录，HTTP为预期终止，Reader/Writer正常退出。

| 实际 JVM 默认区 | Global +00:00 | Global +08:00 | Global -05:00 |
|---|---|---|---|
| UTC | 3/3 | 3/3 | 3/3 |
| Asia/Shanghai | 3/3 | 3/3 | 3/3 |
| America/New_York | 3/3 | 3/3 | 3/3 |
| Europe/London | 3/3 | 3/3 | 3/3 |
| Asia/Kolkata | 3/3 | 3/3 | 3/3 |

每格为TS6/UTC DT6/BIGINT微秒；DATE和业务区独立保留。15环境、45组合全部真实执行，无缺键/重键。

| 正式计数 | 实际 |
|---|---:|
| 唯一业务及观察动作 | 20143 |
| HTTP（创建/成功支付/拒绝/GET） | 1035（270/180/45/540） |
| CLI | 1803（含3条NEG02） |
| Reader（正面/负面） | 17304（17280/24） |
| 隔离错误Writer | 1 |
| 正面订单/最终已付/未付 | 270/180/90 |
| 快照行（正面/错误） | 270/1 |
| 过期（正面/错误） | 810/3 |
| 范围/总量/桶 | 495/1260/15480 |
| Reader查询结果（含反例、不含快照） | 17258 |
| HTTP业务SQL/Reader SELECT/错误INSERT | 1215/34567/1 |
| 全部SQL/EXEC | 35783/35783 |
| MAP/BIND/READ/TX | 35782/106530/105812/18340 |
| 语义比较值/同存储组/跨存储组（同源verify实际计数） | 20142/1341/407 |

最后一行组数为等价键组数量（含单例控制组），非运行次数。原报告 observed 未独立计所有设计字段，本表由AI读取原始事件重新统计并校验，不将设计计数直接冒充实际。所有45组正面值对相同独立预期一致，三层各自正确且交叉关联；跨层物理展示差异不误判为业务时间差异。

T0=2026-12-31T17:30:00.123456Z，P0=17:45:00.654321Z，E0=18:00:00.123456Z；有效期1800s。O01 T0支付、O02/O03 P0以不同offset输入、O04 E0-1us支付，O05未付、O06 E0拒绝且未付。支付业务日期2027-01-01（Shanghai）；未付paid与DATE为NULL。TS6两个CLI Session显示差8h但epoch一致，UTC DT6无时区字段显示不变，BIGINT微秒精确一致。Reader重建领域对象与数据库DATE相符。正面过期在E0-1/E0/E0+1：已付全部false，未付false/true/true。Q01～11成员数依次6/0/4/1/3/2/1/0/0/6/4；Q06成员O02/O03。C01按Shanghai显式业务日期区间、C02直接DATE区间；2027-01-01/2027-01对应created/paid/settlement/expired=6/4/4/6，其余相应桶零；所有年月日完整桶含零桶，以半开区间避免重叠和遗漏。全部查询同时实际执行成员SQL及COUNT SQL。

## 4. G02 真实反例（4类/12覆盖组合）

| 类型 | 实际证据与结论 |
|---|---|
| NEG01 5 JVM | 由真实P0按JVM默认区取日期，UTC/New York/London/Kolkata=2026-12-31、错误Shanghai日查询0；Shanghai=2027-01-01、偶然正确4。不能从单一环境正常推断时区无关。 |
| NEG02 1隔离ts | 同连接先UTC再Session -05:00，驱动仍UTC；guard明确拒绝EXP13_SESSION_CONTRACT/08004，独立反例入口随后实际绑定原T0/E0/P0并提交。正确Reader/CLI实际读出各+5h（1798756200123456/1798758000123456/1798757100654321），DATE仍2027-01-01，原P0区间0、偏移后区间1、正确Shanghai日报仍1。不能靠正确读取或日报自动修正错写。 |
| NEG03 3存储 | 错用UTC自然日查询2027-01-01，实际C/P/E均0；正确Shanghai C/P/E为6/4/6。 |
| NEG04 3存储 | 实际BETWEEN两相邻区间得O01/O02/O03与O02/O03/O04，交集2、COUNT和6；正确半开Q04/Q05不重叠、和4。 |

NEG02隔离故意绕过guard的写入不是正常业务能力；正常契约保护依据真实拒绝、历史EXP13业务拒绝路径及原始证据。反例不计入正常270行。

## 5. G03 原始归档副本变异

Coverage/Correctness/Consistency/Evidence Valid 实际四维结果与冻结预期一致；P=PASS、F=FAIL、N=NOT_EVALUATED。

| FI | 命中 | C/K/I/E | 诊断 |
|---|---:|---|---|
| 01 | 1 | F/N/N/F | MISSING_KEY |
| 02 | 1 | F/N/N/F | DUPLICATE_KEY |
| 03 | 1 | F/N/N/F | ENVIRONMENT_MISMATCH |
| 04 | 1 | P/F/F/P | WRONG_VALUE |
| 05 | 45 | P/F/P/P | WRONG_VALUE |
| 06 | 1 | P/F/F/P | WRONG_MEMBER |
| 07 | 1 | P/F/F/P | WRONG_BUCKET |
| 08 | 1 | P/P/P/F | SESSION_CONTRACT |
| 09 | 1 | P/P/P/F | HISTORICAL_REFERENCE |
| 10 | 1 | N/N/N/F | HASH_MISMATCH |

10/10，54处总变异命中。FI05同时覆盖全部45组合相同错误，Consistency仍PASS、Correctness FAIL。FI06保持COUNT不变但替换成员被识别；FI08/09只影响证据契约，FI10不重封导致其余维度未评估。用户真实FI副本验证报告与外部哈希匹配，原始ZIP SHA未变；AI独立核对10条命中、诊断及四维传播，不独立重跑未上传的10个副本ZIP，亦不重新运行Java/MySQL。

## 6. 耗时、资源、自动化

实际 UTC 2026-12-15T12:56:03.636640Z～13:00:40.517099Z，端到端单调时钟276880456483ns（276.880s，4分36.880秒）。Core封存前223.998s，封存及哈希后终端224.734s；不将core视为全程。

| 主要阶段 | 秒 |
|---|---:|
| preflight / selftest / historical review | 0.250 / 0.721 / 0.083 |
| Maven build / manifest / external review | 9.257 / 0.269 / 0.346 |
| MySQL startup | 9.032 |
| 15环境实际业务 | 197.774 |
| runtime verification | 4.792 |
| cleanup | 1.380 |
| archive | 0.646 |
| offline verification | 3.885 |
| fault injection | 48.191 |
| report generation | 0.062 |

15环境分别约12.918～14.039s。Reader逐动作纳秒证据17304/17304与原始JVM trace及分组汇总一致；TS/DT/US分别5774/5765/5765动作、累加18.531/11.315/9.238s，不含JVM bootstrap，非独立性能基准（顺序、预热、反例不同）。34 Python自测（11/6/10/4/3）及31 Java测试（7套XML、0失败/错误/跳过）。命令时间记录1963条，1959退出0，4次MySQL启动未就绪探测退出1后成功，非业务失败。原始命令显示Global恢复SYSTEM且UUID不变，实例容器/卷/网络均删除，其他容器/卷未被定向清理；cleanup OK。所有正式阶段SUCCESS，实际心跳及失败记录均保留。prepare/pilot/matrix真实运行，matrix内自动离线verify、FI、报告已执行；未另行重复运行独立verify/report CLI。

## 7. 四维独立审查范围

AI读取原始ZIP、外部执行和伴随文件；重新计算ZIP/83封存/5伴随/manifest/history/review/execution SHA，与终端一致；核对371输入前后映射、九历史报告实际Git blob、57项EXP05源树、测试XML、命令、资源与UTC/单调时间。独立Python检查不导入项目model.py或verify.py：以固定T0/P0/E0、微秒算术及Shanghai日历独立枚举20143键（含所有零桶）；重算1035 HTTP状态/响应/SQL操作序/事务、1803 CLI物理值及Session/UUID、765 HTTP实际JDBC读取行与2925 HTTP绑定、46快照共271行及813过期、17258查询实际成员/COUNT/两个SELECT的边界绑定、5真实默认区日期、错写前后连接与原始值及31 JVM环境/角色。与实际正面及负面预期一致。已核查17304 Reader动作计时与源trace一致。原始MAP、每一项SQL文本及全部BIND/READ细粒度签名、连接身份全约束依据用户同源验证与上述独立实值复核结合，未声称完全独立重演每一条驱动trace断言。机器运行时与离线结果JSON相同，四维均PASS、错误空。独立比较不依赖首组实测值充当真值。外部授权是程序化审查记录而非数字签名；哈希保证已记录的完整性而非对抗全部恶意重写。

## 8. 正式验收标准

| 标准 | 结论 | 依据 |
|---|---|---|
| AC14-01 | PASS | §1/3/7，冻结输入及历史保护，实际版本 |
| AC14-02 | PASS | §3，15基础环境×3存储 |
| AC14-03 | PASS | §3/7，270同批订单，HTTP/SQL/CLI/Reader/事务及45拒绝 |
| AC14-04 | PASS | §3/7，微秒、NULL、DATE、物理值、Session |
| AC14-05 | PASS | §3/7，810正面过期、495范围、1260总量、15480桶 |
| AC14-06 | PASS | §4，4类真实反例/12组合 |
| AC14-07 | PASS | §3/5/7，三层语义、四维、10 FI |
| AC14-08 | PASS | §1/2/6，实际闭环、清理、端到端、自动化工具及证据 |
| AC14-09 | PASS | §9，逐项证据映射、历史连续性与限制 |
| AC14-10 | PASS | §7，本报告签发，机器PASS不等于正式结论 |

| 子项 | 结论 | 证据 |
|---|---|---|
| B43 | PASS | 5真实JVM默认区 |
| B44 | PASS | 3真实Global |
| B45 | PASS | 15×3完整矩阵 |
| B46 | PASS | G01实际完整业务链 |
| B47 | PASS | G02/G03、历史反例 |
| B48 | PASS | 独立预期与同存储/跨存储、跨环境业务比较 |
| B49 | PASS | 自动化报告、复验、可追溯、计时及资源 |

## 9. 各级目标综合验收证据映射（待单独签发）

| AC-B | 证据 | 当前审查 |
|---|---|---|
| 01 | RPT-05、历史连续性审查 | 待最终执行条件适用性判断 |
| 02 | RPT-06/07 | 既有正式证据适用 |
| 03/04 | RPT-08 | 既有正式证据适用 |
| 05 | RPT-09 | 既有正式证据适用 |
| 06/07 | RPT-09/13/14 | 证据齐备，待综合签发 |
| 08 | RPT-09/13 | 既有重连证据适用 |
| 09 | RPT-10/13/14 | 证据齐备 |
| 10 | RPT-13 | 既有跨环境证据适用 |
| 11 | RPT-11/14 | 证据齐备 |
| 12 | RPT-12/14 | 证据齐备 |
| 13 | RPT-14 | 15环境全部通过 |
| 14 | RPT-06～14 | 适用真实反例与变异 |
| 15 | RPT-05～14及工具 | 自动化可重复证据 |
| 16 | RPT-06～14及索引 | 追溯证据 |

AC-B01：实际 EXP05 正式HEAD bf72c8d8de7a9af2e9ae799de201e98fb5e7e951 至 Matrix HEAD 的57项源码/配置/工具，56 blob相同，仅 tools/timezone-matrix/README.md不同；两 Java 工程 tree 完全相同，根无共享构建配置，.gitignore仅新增 /local-reports/；历史冻结清单及报告不变。RPT-05 实际 Windows11/Python3.12.7；本次 Ubuntu24.04.4/Python3.12.3，Java/Maven/tzdb及共同Spring依赖版本相符，但本轮未执行A原始矩阵。不得称为新的Windows或Ubuntu A复测；根据D01，下一步明确历史正式范围与当前B运行平台分离的适用性判断，不自动重跑历史。

OBJ-01 AC-01 待子目标整体签发；AC-02/03 RPT-05、10～14独立正确性与一致性；AC-04 RPT-05/09/13/14外部时区与应用控制边界；AC-05 历史反例及G02/G03；AC-06 历史工具及EXP14；AC-07 证据/哈希/计时/报告；AC-08 历史发现与RPT-14明确可形成工程规范的结论及限制。当前只完成子项计数，AC-B及OBJ整体需独立签发。

## 10. 结论及限制

B43～49正式通过，B01～49全体子项已有正式报告，A34/34+B49/49=83/83。不要将子项100%当成整体AC验收通过。本轮结果限于固定技术版本、五JVM、三Global、MySQL System UTC控制条件、K3、Shanghai固定业务样本、三存储契约与历史报告的各自范围。未验证OS/Docker时区全矩阵、其他数据库/版本/语言、并发同单支付、跨实例迁移、所有环境对、吞吐性能、生产监控和运维条件。三种存储方案在该范围均可正确工作，不提前选择唯一生产方案。后续仅做OBJ-01-B/OBJ-01综合AC审查及结论整理；工程规范随后共同确认。无须重跑EXP-01～14。
