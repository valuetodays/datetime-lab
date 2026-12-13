# RPT-07：MySQL 原生字段类型与时间语义实验

## 1. 结论与证据定位

- 实验：[EXP-07](../experiments/EXP-07-mysql-field-types.md)，[独立预期](../experiments/EXP-07-mysql-field-types-expectations.md)。
- 目标：[OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md) 的 B09～B15，指定范围验收通过；累计 B01～B15（15/49），整体目标未通过。
- 实验日期：2026-12-13（北京时间）。正式被测提交 [d2797d272581f7426909682b3e6dad79bc6ccdbf](https://github.com/valuetodays/datetime-lab/commit/d2797d272581f7426909682b3e6dad79bc6ccdbf)。
- 正式归档：20261213T050851Z-74f12efe.zip，SHA-256 `369d6fb760a765bf1ee391ce764a0b662dda9c58c89072b44b28915d8afa43c3`；用户本地保留 ZIP 与原始目录，不将原始日志提交仓库。
- 自动化 PASS，25/25 自测，12/12 基础组，2090/2090 正式写入、11984/11984 跨连接读键（不含边界），73/73 边界尝试，10/10 反面对照，10/10 归档故障注入。终端 Cleanup: OK；独立 cleanup JSON 未提供，不宣称核对了该文件。
- AI 独立核对 ZIP、五项原始证据哈希及41项输入 SHA-256（前后快照与 GitHub 被测提交逐文件一致），独立解析原始转录、用 Python datetime / zoneinfo / Decimal（非被测 model.py）复算所有11984正式读取记录与73边界尝试，核对实际连接及12组 Session 向量，未发现不符。用户本地同源离线复验通过；AI 沙箱无法解析 github.com，未执行同源入口，独立解析与用户同源重放不可混称。故障注入结果依据用户归档报告，AI 核对各维度和故障类型，不宣称在 AI 环境重新执行十次同源注入。

## 2. 被测环境

VMware Ubuntu 24.04.4 LTS / x86_64；MySQL server 和 CLI 8.4.11；Docker 29.5.2 build 79eb04c，Compose v5.1.4，Python 3.12.3，Git 2.43.0。镜像及平台：mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364、linux/amd64。实际镜像 ID、digest、平台符合[基线](../../mysql-lab/environment-baseline.json)，三实例真实版本一致，启动 System 分别为 UTC/CST/EST（容器 TZ 为 UTC/Asia/Shanghai/America/New_York）。SYSTEM 不按缩写固定偏移推断；夏冬两固定样本验证纽约 DST。三实例各使用四 Global，12组；各组 S0～S5 Writer 和独立 Reader，lab_app_a/lab_app_b，连接身份及 autocommit 均有转录。SM01 严格、SM02 加 TIME_TRUNCATE_FRACTIONAL、SM03 非严格按方案选择。InnoDB、显式时间戳默认规则、utf8mb4 与 utf8mb4_0900_ai_ci、命名时区表及最小授权通过自动核查。

实际启动 M01/M05/M09，其他11个 Compose 配置未在本轮独立启动（包括 N01/N02；其机制由 EXP-06 研究）。本轮实例顺序启动、最终统一清理，运行中可共存；每组使用唯一键及 WHERE 限定本组样本，而非每组清空表。此实现与方案中“串行启动/清理本轮数据”的字面设计有差别；原始读键对应本组写入、无重复或缺失，未发现跨组污染，不据此声称测试了每组全新空表或仅一实例运行。

## 3. 两次执行及诊断修复

| 执行 | 被测提交 | 归档 | 结果 |
|---|---|---|---|
| 首次 | 60af0f5e88f9bf8f121898784dbc4d7e49cf66a9 | 20261213T050252Z-ba3dc550 | 19/19 自测；完整执行，正确性 FAIL，其他三维通过；故障注入未执行 |
| 正式 | d2797d272581f7426909682b3e6dad79bc6ccdbf | 20261213T050851Z-74f12efe | 25/25 自测、全部正式实验及10类注入 PASS |

首次 ZIP SHA-256 77c902c3450d4def27072e13b6220be21a4d5cae9abd49d1dd89be2c52c43f0c。四键 BD03-DATE-0、BD03-DATE-1、BT03-DATETIME0-0、BS03-TIMESTAMP0-0 的存储零值本来就正确，但非严格模式原允许1265/1292，实际为 Warning 1264。根据 MySQL 8.4 手册及8.4.11 sql/field.cc Field_temporal::set_warnings 对范围/零日期标志的诊断映射，修订四键必须恰好一条 Warning 1264，指明 v 列及 row 1；保持原输入、值、其他诊断、矩阵不变，新增六项自测，保留首次 FAIL。详见独立预期第9节。

正式转录中四次 INSERT 紧接 SHOW WARNINGS，均得到 Warning 1264 / Out of range value for column 'v' at row 1；不同 Reader 读取对应 DATE 零值或 DATETIME/TIMESTAMP 零值，精确符合原存储预期。无异常 SQL error。首次失败未被追认为 PASS。

## 4. 执行统计

run.json 起止 UTC 2026-12-13T05:08:51.882372Z 至 05:09:41.978206Z，50.095834秒（不含后续离线复验、注入和清理）。

| 模块 | 正式写入行 | 跨连接读键 |
|---|---:|---:|
| P01～P05 DATETIME/TIMESTAMP | 456 | 2736 |
| DATE | 216 | 1296 |
| TIME | 504 | 3024 |
| BIGINT | 720 | 4320 |
| F01～F04 与业务日期 | 52 | 312 |
| 命名时区 | 12 | 36 |
| DST 确定性 | 2 | 4 |
| 精度 | 128 | 256 |
| 合计 | 2090 | 11984 |

主矩阵1896写、11376读。每主矩阵写入行由六个独立 Reader 读取，读键不等于 SELECT 次数。精度256读键包含1792个时间字段值（另有 TIMESTAMP epoch 控制字段）。独立解析所有正式读行合计23292个值/控制字段。正式边界64（27正常、28拒绝、9警告调整），探索9，总73；函数14（正式10、探索4）；DST 探索2；非法 fsp DDL 3。自动计数 insertAttempts=2154（2090+64），successfulInserts=2126（2090+27+9），rejectedInserts=28，不含探索11次；原始 INSERT 总2165，其中2125无诊断、9警告、31错误（含探索3次拒绝）。无把拒绝计成成功。

原始转录5765事件：4892 SQL、389 open、389 close、95 command；949次 EXP-07 Session 配置查询（不含其他旧式状态/身份查询），389个连接的序号、完成标记、物理连接 ID、用户可重建；无未关闭连接。25自测无 failure/error/skip，validation.json 无 issues、missing=0。

## 5. B09～B15 实际研究结论

### B09 / B10：写入语义及读取转换

以 T1=2026-12-31T17:30:00Z、epoch=1798738200，Writer +08:00，Reader UTC 为例。

| 输入族 | 写入文本或表达式 | DATETIME | TIMESTAMP UTC / epoch |
|---|---|---|---|
| P01 | 2026-12-31 17:30:00 | 2026-12-31 17:30:00 | 2026-12-31 09:30:00 / 1798709400 |
| P02 | 2027-01-01 01:30:00 | 2027-01-01 01:30:00 | 2026-12-31 17:30:00 / 1798738200 |
| P03 | 2026-12-31 17:30:00+00:00 | 2027-01-01 01:30:00 | 2026-12-31 17:30:00 / 1798738200 |
| P04 | 2027-01-01 01:30:00+08:00 | 同 P03 | 同 P03 |
| P05 | 2026-12-31 12:30:00-05:00 | 同 P03 | 同 P03 |

无偏移 DATETIME 文本不随读取 Session 转换；带偏移文本在写入 DATETIME 时转成 Writer 当地值，不保存原始偏移。TIMESTAMP 无偏移写入按 Writer Session 解释，带偏移写入按显式偏移代表的时间点；直接字段 UNIX_TIMESTAMP(ts) 保留该时间点，显示随 Reader Session 变化。UNIX_TIMESTAMP(dt) 依 Reader Session 解释 DATETIME，不是 DATETIME 内在 epoch。P01 相同文本并不保证同一 instant；P02～05 同一 instant 的 TIMESTAMP 正确规范化。T2 纽约夏季 -04:00，与固定 -05:00 相差一小时。

F01 NOW()、F03 省略列、F04 DEFAULT 在固定时间注入下与 P02 同义；F02 UTC_TIMESTAMP() 的裸 UTC 文本写入非 UTC TIMESTAMP 会被 Writer 误按当地时间解释。东八区例中偏早8小时。故“使用 UTC_TIMESTAMP() 就一定正确存储时间点”不成立。仅为指定字段/输入方式的原生 SQL 结论，尚无 JDBC 映射结论。

DST 两个显式偏移 2026-11-01 01:30:00-04:00/-05:00 都写入成功；UTC 分别05:30、06:30，epoch 1793511000/1793514600，相差3600秒；纽约读取 TIMESTAMP 同为01:30，DATETIME 同样保存01:30。字符串相等不是 instant 相等。

### B11：DATE/TIME

DATE 三个合法样本在所有 Writer/Reader 保持原值；但 DATE(NOW()) 依生成 Session。T1 UTC 日期2026-12-31，上海业务日期2027-01-01；显式业务日期读取稳定，自动生成日期不天然符合业务时区。TIME 七样本含24:00:00、36:30:00、-01:30:00 和微秒，读回稳定；TIME 可以表达有符号时长，不能全部解释为一天内 LocalTime。

### B12：BIGINT 与函数范围

10个 signed BIGINT 样本精确读回，包含0、-1、2147483648、上下界及秒/毫秒/微秒约定；不自动推断单位。FROM_UNIXTIME(2147483648) UTC 返回2038-01-19 03:14:08，但相同时间点超出 TIMESTAMP(0) 范围；UNIX_TIMESTAMP('2100-01-01 00:00:00') UTC=4102444800，东八区=4102416000；负 epoch 前日期的 UNIX_TIMESTAMP 返回0，不是 BIGINT 的-1。整数存储范围、字段范围、函数范围是三个契约。

### B13：精度

DATETIME/TIMESTAMP/TIME fsp 0～6 全部通过；SM01 舍入、SM02 截断。正常降低精度没有警告。2026-12-31 23:59:59.999999 写入 DATETIME(3)，SM01=2027-01-01 00:00:00.000，SM02=2026-12-31 23:59:59.999；闰日跨月同样验证。TIME 负数 -.123500 毫秒舍入为 -.124、截断 -.123，24小时进位亦通过。TIMESTAMP 微秒值按独立 epoch 验证，跨 Reader 仍保留 instant。fsp=7 的三个 DDL 均以1426/42000拒绝，无表产生。

### B14：边界与 SQL mode

正式边界清单全部通过：DATE/DATETIME 文档支持区间、非法日期、严格零日期/部分零日期；TIMESTAMP(0) UTC 下界1970-01-01 00:00:01（epoch=1）、上界2038-01-19 03:14:07（2147483647），epoch=0、此前及上界+1秒拒绝；不同 Writer 当地文本仍由同一 UTC 时间点决定。TIME(0) ±838:59:59，越界/非法分钟严格拒绝；非严格调整按清单。BIGINT ±2^63 边界（上界2^63−1）精确，越界严格拒绝/非严格夹取。零值和警告是明确的非严格对照，不是推荐生产配置。

### B15：实际跨 Session 读取

12基础组每组六个真实 Writer、六个真实 Reader，主矩阵每行6读键；各 Session 状态可验证，同一配置也不同真实连接/账号。独立解析核对读键、值及连接身份无不符。区别必须一致的规范值与应变化的显示/控制值；不要求所有显示字符串相同，不将跨 Session 同值等同于跨 JVM 或跨不同 MySQL 实例应用语义已经通过。

## 6. 探索结果（OBSERVE，非扩大验收契约）

| 样本 | 本版本实际结果 |
|---|---|
| DATE 0999-12-31、0001-01-01 | 均成功 |
| DATETIME 0999-12-31 23:59:59 | 成功 |
| DATETIME(6) 9999-12-31 23:59:59.500000/.999999 | 均成功 |
| TIMESTAMP(6) 2038-01-19 03:14:07.500000/.999999 | 均成功 |
| TIME(6) ±838:59:59.000001 | 均拒绝1292/22007 |
| 纽约 2026-03-08 02:30:00 无偏移 | 拒绝1292/22007 |
| 纽约 2026-11-01 01:30:00 无偏移 | 成功，UTC 05:30、epoch 1793511000 |
| FROM_UNIXTIME(-1) UTC/东八区 | NULL |
| FROM_UNIXTIME(32536771199.999999) UTC | 3001-01-18 23:59:59.999999 |
| FROM_UNIXTIME(32536771200) UTC | NULL |

不将探索性接受值扩大为 MySQL 文档保证范围，不推广到其他补丁版本/平台/地区或所有 DST 消歧策略。

## 7. 反面对照、离线复验与证据

NEG-01～10 全部通过：同文本时间点偏移、当地 DATETIME 当UTC、同 Session 掩盖错误、UTC_TIMESTAMP 误写、偏移 DATETIME 转换、单位混用、舍入/截断、2038越界、TIME时长、UTC/上海日期差异。

用户运行器在正式归档上同源重放并生成故障注入报告，10类均符合预定拒绝条件：

| 故障 | 覆盖 | 正确性 | 一致性 | 证据哈希 |
|---|---|---|---|---|
| SINGLE_RESULT | 通过 | 失败 | 失败 | 通过 |
| ALL_RESULT（432条同错） | 通过 | 失败 | 通过 | 通过 |
| CONTROL | 通过 | 失败 | 通过 | 通过 |
| HASH | 未判定 | 未判定 | 未判定 | 失败 |
| MISSING | 失败 | 失败 | 通过 | 通过 |
| DUPLICATE | 失败 | 失败 | 通过 | 通过 |
| MICRO | 通过 | 失败 | 通过 | 通过 |
| READER_SESSION | 失败 | 未判定 | 未判定 | 通过 |
| DIAGNOSTIC | 通过 | 失败 | 通过 | 通过 |
| UNIT | 通过 | 失败 | 失败 | 通过 |

其中同错仍一致验证正确性与一致性独立。归档包含 manifest、baseline、run.json、selftest.log、transcript.jsonl 五原始文件和派生报告；AI 重算全部五原始哈希、ZIP 哈希，41项输入以 GitHub 固定提交重新计算文件 SHA-256，和运行前后映射均一致。原始 ZIP 未修改。独立解析以归档中已验证的 manifest、文档公式及另行实现的日历和十进制定量计算为依据；不是从实际首组取真值。独立核查不等同于完整同源 replay 或独立重演每个 fault，详见限制。

## 8. 验收矩阵

| 标准 | 结论及依据 |
|---|---|
| AC-EXP07-01 | PASS，固定版本/镜像/平台及实际配置 |
| AC-EXP07-02 | PASS，12组6×6会话实际向量 |
| AC-EXP07-03 | PASS，DATETIME 及表达式 |
| AC-EXP07-04 | PASS，TIMESTAMP、命名区与确定性 DST |
| AC-EXP07-05 | PASS，DATE/TIME、业务日期 |
| AC-EXP07-06 | PASS，BIGINT 与函数 |
| AC-EXP07-07 | PASS，128写、256读、1792精度值、3非法DDL |
| AC-EXP07-08 | PASS，73边界完整，64正式符合预期，9探索单列 |
| AC-EXP07-09 | PASS，1896/11376主矩阵，2090/11984总正式记录及真实连接 |
| AC-EXP07-10 | PASS，预期诊断，四键修复后符合 |
| AC-EXP07-11 | PASS，10/10 NEG |
| AC-EXP07-12 | PASS，25/25自测、执行完整 |
| AC-EXP07-13 | PASS，正确性和一致性均通过 |
| AC-EXP07-14 | PASS，五原始哈希、41输入、用户同源复验及10注入、AI独立解析；清理终端OK，未提供独立cleanup JSON |
| AC-EXP07-15 | PASS，旧EXP-06工具/SQL/清单/Compose未改，历史被测提交保留；未重做已验收实验 |

在指定范围15/15验收通过，B09～B15通过。接受的限制：清理仅终端证据（cleanup JSON 建议用户本地保留），AI 沙箱 DNS 阻断同源 Git 工作树复验（用户本地通过），独立解析不等于重新执行 MySQL。原始运行数据的分组隔离按唯一键实现，见§2。不得宣称 OBJ-01-B 全通过或扩大到跨 JVM、JDBC、ORM、完整业务15组矩阵。

## 9. 下一阶段

进入 EXP-08 方案讨论（拟 B16～B24，JDBC 原生驱动行为），先共同确定 Connector/J 版本、参数与组合、JVM/Session/连接时区、Java 字段映射、独立预期及边界。尚未设计或实现 EXP-08。暂不制定最终时间字段存储规范。用户无需重新执行 EXP-07；若以后要对本归档用同源入口复验，使用被测提交 d2797d272581f7426909682b3e6dad79bc6ccdbf 的干净工作树（本报告的纯文档变更将改变受控输入哈希）。
