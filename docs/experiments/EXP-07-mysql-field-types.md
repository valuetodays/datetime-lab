# EXP-07：MySQL 原生字段类型与时间语义

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 实验编号 | EXP-07 |
| 关联目标 | [OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md)，B09～B15 |
| 前置实验 | [EXP-06](EXP-06-mysql-native-time.md)、[RPT-06](../reports/RPT-06-mysql-native-time.md) |
| 设计基线 | 40178e47935d17dc568521ad0ddc8e11c3a061e4 |
| 状态 | 指定范围已验收，详见 RPT-07 |
| 环境 | MySQL 8.4.11、linux/amd64、VMware Ubuntu 24.04.4 LTS |

本文及[独立预期](EXP-07-mysql-field-types-expectations.md)共同定义实验。用户已确认方案并授权实现；实际执行和验收仍待完成。所有预期均为执行前假设，不是观测结论。最终仅验收 B09～B15；通过后 OBJ-01-B 为 15/49，不代表最终 15 组业务矩阵通过。

## 2. 目标和范围

区分输入时间语义、写入转换、字段语义、读取转换、业务解释。相同文本不必代表同一时间点；相同时间点可以有不同当地表示；当地日期时间并不天然拥有 epoch。区分值的正确性与跨环境一致性，不预选最终存储类型。

| 编号 | 正式覆盖 |
|---|---|
| B09 | DATETIME 无偏移文本、显式偏移文本、表达式与默认值 |
| B10 | TIMESTAMP Session 转换、相同文本与相同时间点、epoch |
| B11 | DATE 业务日期、TIME 当地时间与有符号时长 |
| B12 | BIGINT 有符号整数、秒/毫秒/微秒单位、函数范围区别 |
| B13 | DATETIME/TIMESTAMP/TIME 的 fsp 0～6、舍入、截断、跨界进位 |
| B14 | 各字段边界、越界、非法日期、严格/非严格模式及诊断 |
| B15 | 实际独立 Writer/Reader 跨 Session 读取，贯穿其他模块 |

只使用 MySQL 原生 SQL、镜像 mysql CLI、Python 标准库编排与独立验证；无 Java、JDBC、MyBatis、Spring Boot、ORM。无 ON UPDATE、连接池、索引/范围查询、存储空间或性能、完整业务链路、全部历史 DST 规则、最终工程规范。EXP-06 的时区变量、权限和默认值完整实验不重做；仅作环境确认及针对性的默认值对照。

## 3. 环境与变量

沿用 [environment-baseline.json](../../mysql-lab/environment-baseline.json) 的镜像 mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364、linux/amd64；Python 3.12.3、Docker 29.5.2、Compose v5.1.4、Git 2.43.0。记录实际宿主与容器版本、镜像 ID/digest、zoneinfo 哈希、命名时区表、启动 TZ、服务端 UUID、账号授权、字段 DDL、字符集 utf8mb4、排序规则 utf8mb4_0900_ai_ci、InnoDB、explicit_defaults_for_timestamp=ON、init_connect 为空。固定镜像及平台不符阻断；其他工具版本差异记录并审核。

沿用 14 份独立 Compose（127.0.0.1:19001～19014），正式只串行启动 M01/M05/M09 三个新实例，分别动态设置四种 Global。N01/N02 无表/有表机制已验收，本次不重复；纽约专项使用 M01 已加载的时区表。其余九份 Compose 不宣称实际启动过。每组先读回真实 System/Global，关闭旧组连接、清理本轮数据、再新建连接。不得以修改 Session 冒充 System 变化。

| System / Global | SYSTEM | +00:00 | +08:00 | -05:00 |
|---|---|---|---|---|
| UTC | M01 | M02 | M03 | M04 |
| Asia/Shanghai | M05 | M06 | M07 | M08 |
| America/New_York | M09 | M10 | M11 | M12 |

Writer 和 Reader 均采用 S0 不设置（继承 Global）、S1 SYSTEM、S2 +00:00、S3 +08:00、S4 -05:00、S5 +05:30。S0/S1 与显式时区值重复也不合并。纽约 SYSTEM 使用样本日期的真实地区规则，不以启动缩写代替偏移。Writer 使用 lab_app_a，Reader 使用 lab_app_b；同配置也使用不同真实连接，禁止自动重连。每组允许复用六个 Writer 和六个 Reader 的长连接，不要求每行重新连接；身份、ID、时区、SQL mode、提交与读取顺序必须有证据。每行单独 INSERT、autocommit=1，全部写入后按主键批量 SELECT 可节约往返；每个预期行×Reader 的原始值必须可逐条重建，不能只统计 SELECT 语句数。禁止跨组混读或用旧行填补缺失。

SQL mode（按集合核对，顺序不限）：
- SM01 = ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION。
- SM02 = SM01 + TIME_TRUNCATE_FRACTIONAL。
- SM03 = ONLY_FULL_GROUP_BY,NO_ENGINE_SUBSTITUTION（非严格且明确去掉两个零日期限制与 ERROR_FOR_DIVISION_BY_ZERO）。
仅改变专项 Writer 的 Session SQL mode，不改 Global；Reader 固定 SM01。记录 SET 自身诊断，和数据 INSERT 诊断分开。用例前后确认实际 mode，结束关闭或恢复。

## 4. 数据模型（设计，不是 DDL 交付）

所有表使用独立 exp07_ 前缀，主键为固定实验记录编号。由初始化管理员创建，不给普通账号 DDL/管理权限。现有 mysql-lab/sql/init.sql、default_times 表及 EXP-06 manifest 不改。新增 exp-07.sql 在本轮新实例就绪后由管理员执行，不修改 Compose。SHOW CREATE TABLE / INFORMATION_SCHEMA 核对真实类型、fsp、默认值与无 ON UPDATE。常规数据表不设置时间默认值，避免隐式赋值；各值字段 NOT NULL。

- exp07_pair: dt DATETIME(0), ts TIMESTAMP(0)。
- exp07_default: dt DATETIME(0), ts TIMESTAMP(0)，均 DEFAULT CURRENT_TIMESTAMP，无 ON UPDATE。
- exp07_date: DATE；exp07_time: TIME(6)；exp07_bigint: BIGINT SIGNED。
- exp07_precision_dt、_ts、_time：各七个同类字段 f0～f6，对应 fsp 0～6；每次以同一个原始输入分别直接写入七列，不先用另一列做转换。
- exp07_bound_*：各单字段独立表（DATE、DATETIME(0/6)、TIMESTAMP(0/6)、TIME(0/6)、BIGINT），失败时可确认目标行不存在；另有 DST/偏移非法输入独立记录，可复用对应表。
- exp07_business_date: 显式业务 DATE 与表达式 DATE(NOW()) 两列。

## 5. 主矩阵（B09/B10/B11/B12/B15）

具体输入和输出见独立预期文件 §2～§4。

P01/P02/P03：每组六 Writer、T1/T2、三族输入：相同无偏移 UTC 形状文本、同一 instant 对应 Writer 当地文本、同一带 +00:00 偏移文本。每行同时写 DATETIME 和 TIMESTAMP，六 Reader 逐行读取 dt、ts、UNIX_TIMESTAMP(ts)；额外取 UNIX_TIMESTAMP(dt) 作为受 Reader 时区影响的控制值，不能把它当作 DATETIME 固有 epoch。读取完整日期，不截去跨年部分。另在 M01 用 +08:00/-05:00 两种等价偏移文本扩展（P04/P05），六 Writer × 两样本 × 两输入。B15 以所有 Reader 实际记录验收，不重复写入。

D01～D03、TM01～TM07、I01～I10：每组每个 Writer 分别写入各 3/7/10 条合法数据，六 Reader 读取，保持 DATE/TIME/整数语义。BIGINT 以十进制整数直接输入，时间单位来自独立样本定义，不从长度推断。

| 模块 | 写入行 | 跨连接读取行 |
|---|---:|---:|
| P01～P03 | 12×6×2×3=432 | 2592 |
| P04～P05（M01） | 24 | 144 |
| DATE | 216 | 1296 |
| TIME | 504 | 3024 |
| BIGINT | 720 | 4320 |
| 主矩阵合计 | 1896 | 11376 |

上述读数是行×Reader，不是 SELECT 次数。B15 至少覆盖这 11376 个读键；不把同一记录对多个 B 编号的覆盖重复累加。

## 6. 专项矩阵

### 6.1 默认值与业务日期（B09/B10/B11）

M01/M05/M09，各 S2～S5，T1 固定时间注入；探针确认 NOW()/UTC_TIMESTAMP() 与独立真值匹配后，向 exp07_default 分别写 NOW()、UTC_TIMESTAMP()、省略两字段、显式 DEFAULT（F01～F04）。48 行、288 个六 Reader 读键。只做针对性固定时钟对照，不再次做 B08 真实时钟全矩阵。每连接注入前后记录与重置 timestamp，普通账号权限保持不变。

M01 S2～S5 同一 T1 注入，向 exp07_business_date 写固定上海业务日期 2027-01-01 与 DATE(NOW())，4 行、24 个六 Reader 读键。预期日期见独立预期；先验证生成值，再验证读回不随 Session 变化。默认值与日期专项合计 52 行、312 读键。

### 6.2 命名时区和 DST（B10/B15）

M01 普通 Writer 显式 America/New_York 或 -05:00，T1/T2、P01～P03：12 行，Reader UTC、America/New_York、-05:00 三种，共36读键。冬季相同、夏季有一小时差；以独立当地日期和 epoch 断言。

DST-F1/F2：纽约 2026-11-01 01:30:00-04:00 与 -05:00 两个偏移输入，Writer America/New_York，分别写 pair；Reader UTC/纽约，共2行4读键。预期两个 TIMESTAMP 的 epoch 差3600秒、纽约显示相同，DATETIME 当地文本相同；不依靠纽约歧义文本反算 epoch。DST-O1/O2：同一纽约 Writer 不带偏移的 2026-03-08 02:30:00（空缺）、2026-11-01 01:30:00（歧义），单独写 TIMESTAMP(0)，记录成功/拒绝、诊断、若成功则 UTC 与纽约读回；固定为2个探索尝试，记录实际结果，不预设具体消歧策略，不计正式正确性。不得因其观测值改写 F1/F2 真值。

### 6.3 精度（B13）

M01 Writer S2/S3，SM01/SM02，分别向三个精度表写入独立预期 §5 的 DATETIME 10、TIMESTAMP 10、TIME 12 个输入，每行七列。2×2×32=128行，Reader S2/S3 共256读键、1792字段值。TIMESTAMP 每列同时采集直接字段 epoch（精确十进制）；按 fsp 验证原始文本和精确数值。正负 TIME 按有符号时长检查；日期进位检查完整日历。另管理员分别尝试 DATETIME(7)、TIMESTAMP(7)、TIME(7) DDL，3次预期拒绝，确认表不存在；独立测试表名，不影响正常表。未研究超过6位的输入解析、微秒时钟漂移或驱动精度。

### 6.4 边界与 SQL mode（B14）

M01 S2 依次执行独立预期 §6 的边界表，SM01 严格、SM03 非严格两种按清单选择，不盲目做全笛卡尔积。另 S3/S4/S5 写同一 TIMESTAMP 下界、上界、上界+1秒（9次），统一 UTC Reader；验证真实时间点而不是当地日期决定合法范围。所有边界成功行由新建/独立 UTC Reader 读回，失败行确认主键不存在；每个尝试以固定键核对诊断、行数、存储值。精度上界附近超出文档支持区间的行为单列 OBSERVE；不把探索结果当作正式 PASS。TIME 微秒上界也作同样区分。

### 6.5 SQL 时间函数范围（B12 补充）

M01 S2/S3，独立预期 §7 固定输入，验证 FROM_UNIXTIME 与 UNIX_TIMESTAMP 对普通样本、2038 年后日期及负 epoch 的行为；不把函数边界等同于 BIGINT 或 TIMESTAMP 字段边界。64位极限附近的具体失败返回形态列 OBSERVE，理由见预期。不得把 SQL 函数输出作为同一 SQL 的独立预期。

## 7. 独立预期与校验

独立预期文件给出全部正式输入与公式/常量、允许的诊断类别及探索范围。实现阶段在执行前把这些展开为专属 exp-07-manifest.json，固定唯一键集合、各类数量、字段类型、规范格式、期待诊断、来源；manifest 提交先于真实执行。预期与被测 SQL 独立，使用整数微秒/精确十进制与独立日历偏移，不使用 MySQL 返回值、第一组结果或浮点时间戳作为真值。两文件不一致必须先修订并审查，不静默覆盖。

正式成功写入行总数（不含边界与函数专项）：1896+52+12+2+128=2090；对应读键11376+312+36+4+256=11984。精度七列的字段断言不另计行。边界尝试、诊断、DDL、函数、反面对照、探索及预检单独统计，独立预期列出精确集合；不得把拒绝尝试计为成功插入。执行统计区分计划键数、实际 INSERT 尝试/成功/拒绝、读取行数、SQL 命令数、独立测试方法及自测执行次数。

RESULT：有明确契约的固定数据或规范化时间点；CONTROL：各 Session 表示、带时区的转换差异、预期拒绝/警告、语义反面对照；ENV：实际环境及身份；OBSERVE：执行和证据仍必需，但没有独立精确真值的探索样本。正确性逐键校验；一致性只比较同契约同输入的规范值，例如 P02/P03 TIMESTAMP epoch、DATE/TIME/BIGINT 原值，P01 TIMESTAMP 按写入有效偏移分组，DATETIME 按各输入及写入规则分组。不能要求所有原始字符串一致；不能因为一致就通过正确性。

## 8. 诊断、反面对照及故障注入

逐条 INSERT 单行（无 IGNORE），预期错误必须匹配独立清单的码/SQLSTATE 或明确有限类别；其余错误失败。非严格调整需核对具体存储值与警告码/级别/消息归属；不以任意非零退出或任意 warning 当作通过。SHOW WARNINGS 或 GET DIAGNOSTICS 必须紧邻被测语句，**在会覆盖 diagnostics area 的 SELECT 完成标记或状态探针之前**；若原 transport 每条 SQL 自动插入标记，EXP-07 必须提供原子语句+诊断采集，且离线重放也验证顺序；不得直接套用丢失警告的接口。警告 SQLSTATE 通过 GET DIAGNOSTICS 或官方错误码映射注明来源，不能伪称 SHOW WARNINGS 自带 SQLSTATE。检查实际连接仍有效、行存在性、成功/失败原始返回、字段值、mode。日志保留原文，消息匹配语义而非固定语言全文。

NEG-01 同文本 TIMESTAMP 写入时区差；NEG-02 当地 DATETIME 当 UTC；NEG-03 同 Session 写读相等掩盖跨读错误；NEG-04 UTC_TIMESTAMP() 写非 UTC TIMESTAMP；NEG-05 带偏移 DATETIME 写入转换；NEG-06 秒毫秒微秒误解；NEG-07 舍入与截断及跨日；NEG-08 TIMESTAMP 2038 越界；NEG-09 TIME 负数/超过24小时不是当地时刻；NEG-10 UTC 日期不是上海结算日期。每项使用独立预期 §8 的固定实例与差值验证，而非故意留下失败测试。

对正式归档的临时副本注入至少10类错误：单项 RESULT、所有同类 RESULT 同错仍一致、CONTROL、原始哈希、缺失读键、重复键、微秒末位、Reader Session 标识、删诊断、整数单位误记。语义/结构注入重建哈希以隔离验证维度；HASH 注入不重建。原始归档不可修改。每项明确哪个维度必须失败；同错场景一致性仍通过但正确性失败。执行不完整或证据错误导致未能判断的维度标记未判定，不伪造失败或通过。

## 9. 工程隔离、证据与交付

建议新增 mysql-lab/sql/exp-07.sql、mysql-lab/expectations/exp-07-manifest.json、tools/mysql-field-type-matrix/ 独立入口及自测。尽量复用 EXP-06 transport/环境检查的思想与底层能力，不改旧入口或旧清单；若需抽取共享模块，先明确依赖、最小改动及针对性回归。EXP-06 原始归档仍用其正式被测提交 a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd 的干净工作树复验；当前文档/元数据变更不应假称历史输入哈希仍匹配。不要求用户重新启动 EXP-06。只使用固定公开测试凭证与本轮自建资源，冲突即停止，不自动删旧容器/卷；不触及生产/共享实例。

计划入口 python3 tools/mysql-field-type-matrix/run.py，支持 selftest 与 verify <archive>；不是已经存在的命令。成功/失败均尽量保留 local-reports/EXP-07/<run-id>/ 与 ZIP。证据：前后 HEAD、工作树、全部受控输入 SHA-256、环境基线及实际版本、DDL、固定预期、自测原始日志、完整 SQL/外部命令转录（连接身份、序号、时区与 mode、输入、诊断、行值、退出码）、执行状态、证据哈希、派生报告、注入报告。敏感信息脱敏，原始记录不能由期望代填。离线验证无 Docker、重建原始记录、检查执行与证据完整性；AI 收到 ZIP 后独立复核，区分用户同源重放和 AI 独立解析，不能把无法运行说成通过。成功归档及复验后仅清理本轮资源，另存清理 JSON；失败保留资源及证据。清理证据在 ZIP 后生成，需用户一并提供或附终端输出。

## 10. 验收标准

| 编号 | 条件 |
|---|---|
| AC-EXP07-01 | 真实 MySQL 8.4.11、镜像、平台、版本与关键配置可追溯 |
| AC-EXP07-02 | 12/12 基础组及六 Writer/Reader 生效 |
| AC-EXP07-03 | B09 各正式写入族、默认值、DATETIME 控制值正确 |
| AC-EXP07-04 | B10 TIMESTAMP 文本与独立 epoch 正确，命名/DST 正式样本通过 |
| AC-EXP07-05 | B11 合法 DATE/TIME 及业务日期生成/读取正确 |
| AC-EXP07-06 | B12 BIGINT 精确整数及单位、函数范围对照通过 |
| AC-EXP07-07 | B13 128行/256读键/1792字段及3项非法 fsp DDL 满足预期 |
| AC-EXP07-08 | B14 全部正式边界、SQL mode、行状态与预期一致；探索单独记录 |
| AC-EXP07-09 | 主矩阵1896行/11376读键、其他正式读键及连接身份完整 |
| AC-EXP07-10 | 每个预期拒绝与警告诊断真实、归属正确，无未预期 SQL 错误 |
| AC-EXP07-11 | NEG-01～10 均揭示独立预期差异 |
| AC-EXP07-12 | 自测全通过、真实自动化执行完整、无未解释跳过 |
| AC-EXP07-13 | 正确性与一致性独立通过 |
| AC-EXP07-14 | 执行/证据完整、离线复验与至少10种真实归档故障注入通过 |
| AC-EXP07-15 | EXP-06 既有实验与原提交复验能力保留，必要时针对性回归 |

四维全部通过才正式 PASS；环境/证据缺失为 BLOCKED/INCOMPLETE，行为违背既定正式预期为 FAIL。探索没有精确预期不是正式通过的证据，报告必须列明限制。差异先保留原始证据，分析官方资料、代码、配置后共同确认修订，使用同一最终提交重新执行受影响矩阵。不得删有效用例、降低标准或将首次输出设为正确值。RPT-07 尚未创建；只有验收后才更新目标进度。

## 11. 资料及下一步

- [MySQL 8.4 DATE/DATETIME/TIMESTAMP](https://dev.mysql.com/doc/refman/8.4/en/datetime.html)
- [日期时间字面值与偏移](https://dev.mysql.com/doc/refman/8.4/en/date-and-time-literals.html)
- [TIME](https://dev.mysql.com/doc/refman/8.4/en/time.html)
- [小数秒](https://dev.mysql.com/doc/refman/8.4/en/fractional-seconds.html)
- [SQL Modes](https://dev.mysql.com/doc/refman/8.4/en/sql-mode.html)
- [数值越界](https://dev.mysql.com/doc/refman/8.4/en/out-of-range-and-overflow.html)
- [日期时间函数](https://dev.mysql.com/doc/refman/8.4/en/date-and-time-functions.html)
- [自动初始化](https://dev.mysql.com/doc/refman/8.4/en/timestamp-initialization.html)
- [MySQL 8.4 错误码](https://dev.mysql.com/doc/mysql-errors/8.4/en/server-error-reference.html)

用户已确认方案，首版专属清单、SQL、自动化、自测已交付。下一步用户在 VMware 执行入口并提供证据；AI 独立验收及报告。AI 沙箱 GitHub DNS 不可用，尚未实跑 Python 自测；运行入口会先执行自测。具体命令见 [工具说明](../../tools/mysql-field-type-matrix/README.md)。

## 12. 首次执行与修复记录

首次运行 20261213T050252Z-ba3dc550 已完整执行但自动验收 FAIL（四项非严格日期时间警告码不符）。详见[独立预期第9节](EXP-07-mysql-field-types-expectations.md#9-首次执行后的诊断预期修订2026-12-13)。修订范围仅四个诊断键，保留所有独立字段值、样本、范围及旧失败证据；新增六项自测，计划重新执行全矩阵。原容器 m01/m05/m09 因失败保留，须先确认容器 ID 及卷归属后，仅清理本轮一次性资源，再启动新运行。EXP-06 不重做。首次运行时尚未验收；正式复验见下节。

## 13. 正式复验及验收

修复提交 d2797d272581f7426909682b3e6dad79bc6ccdbf 于2026-12-13完成全矩阵，归档 20261213T050851Z-74f12efe，25/25 自测、12/12组、2090/2090写、11984/11984读、73/73边界、10/10故障注入均通过。详见 [RPT-07](../reports/RPT-07-mysql-field-types.md)，其中明确证据与设计实施差异。B09～B15 已验收；历史归档使用该被测提交复验。
