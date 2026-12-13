# RPT-06：MySQL 原生时间机制实验报告

## 1. 基本信息

| 项目 | 内容 |
|---|---|
| 实验 | [EXP-06](../experiments/EXP-06-mysql-native-time.md) |
| 关联目标 | [OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md) / B01～B08 |
| 正式被测提交 | [a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd](https://github.com/valuetodays/datetime-lab/commit/a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd) |
| 执行时间（UTC） | 2026-12-13 04:29:26.488310 ～ 04:31:00.480192 |
| 执行时间（北京时间） | 2026-12-13 12:29:26 ～ 12:31:00 |
| 归档 ID | 20261213T042926Z-242cebfe |
| ZIP SHA-256 | 0ce3a51a3640545c37234e8a353452d4bc4243f6be3d3b7bc697e54401ff0b8f |
| 执行状态 | COMPLETE，自动验收 PASS，独立复核 PASS |
| 清理状态 | 用户终端显示 Cleanup: OK（清理发生于 ZIP 生成后，清理 JSON 未包含在本次上传的 ZIP 中） |
| 研究结论 | B01～B08 在指定环境、样本和范围通过；OBJ-01-B 整体仍在验证中 |

本报告以用户提供的 ZIP、控制台输出和 GitHub 被测提交为依据，原始日志不入库。用户环境中的同源离线复验与四项真实归档故障注入均通过；AI 使用独立 Python 解析器重新解析转录并核验固定/真实时间、连接标记、时区状态和跨连接读值，同时通过 GitHub 读取被测提交并独立核对 31 项输入哈希。AI 沙箱无法直接 clone GitHub（DNS 不通），未在 AI 环境重新执行仓库的同源 Python 复验入口或 MySQL；不得将独立解析描述成另一次真实执行。

## 2. 环境与证据

| 属性 | 实际值 |
|---|---|
| 宿主环境 | VMware / Ubuntu 24.04.4 LTS / x86_64 |
| Docker | 29.5.2，79eb04c |
| Docker Compose | v5.1.4 |
| Python / Git | 3.12.3 / 2.43.0 |
| 服务端与 CLI | MySQL Community Server 8.4.11 |
| 镜像平台 | linux/amd64 |
| RepoDigest 与 image ID | sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364 |
| 固定 SQL Mode | ONLY_FULL_GROUP_BY, STRICT_TRANS_TABLES, NO_ZERO_IN_DATE, NO_ZERO_DATE, ERROR_FOR_DIVISION_BY_ZERO, NO_ENGINE_SUBSTITUTION |
| explicit_defaults_for_timestamp | 1 |
| init_connect | 空 |
| 字符集 / 排序规则 | utf8mb4 / utf8mb4_0900_ai_ci |

实际启动五个隔离实例 M01、M05、M09、N01、N02，前三个实例各动态切换四种 Global，另外两个验证有表/无表。没有同时启动 14 个实例，也未独立启动其余九份固定 Global 配置。时区规则文件哈希见转录中的 sha256sum 命令输出；System 标签分别为 UTC、CST、EST（运行日为冬季），由实际进程配置及冬夏固定样本确认其含义，不仅凭标签推断。

ZIP 共 9 文件（解压总大小 1,929,585 字节）；5 项原始证据（environment-baseline.json、manifest.json、run.json、selftest.log、transcript.jsonl）哈希全匹配。其余是哈希清单、派生报告和故障注入报告。执行前后 HEAD 相同、受控工作树干净、31 项输入 SHA-256 一致；AI 从被测提交读取全部 31 项并计算 SHA-256，比对归档记录全部一致。归档完整性是快照证据，不宣称防止有能力重写全部证据的篡改。

run.json 执行区间耗时 93.991882 秒（约 1 分 34 秒），包括自测与实际编排，不含后续最终复验、ZIP 和清理的完整外部耗时。未测量独立各阶段耗时，也不是性能基准。

## 3. 矩阵和执行统计

| System | Global=SYSTEM | +00:00 | +08:00 | -05:00 |
|---|---|---|---|---|
| UTC | M01 PASS | M02 PASS | M03 PASS | M04 PASS |
| Asia/Shanghai | M05 PASS | M06 PASS | M07 PASS | M08 PASS |
| America/New_York | M09 PASS | M10 PASS | M11 PASS | M12 PASS |

每组 S0～S5：默认继承、SYSTEM、+00:00、+08:00、-05:00、+05:30；T1/T2 分别为 2026-12-31 17:30:00 UTC（1798738200）及 2026-07-01 17:30:00 UTC（1782927000）。

| 记录类型 | 预期 | 实际复核 |
|---|---:|---:|
| B07 固定时间函数 | 144 | 144 |
| B07 真实时间函数 | 72 | 72 |
| B08 固定默认值 | 144 | 144 |
| B08 真实默认值 | 24 | 24 |
| 合计 | 384 | 384 |

每组 32 条正式记录（12 固定函数、6 真实函数、12 固定默认值、2 真实默认值）；168 条实际插入，504 次 writer/UTC/east 读取，三个读取角色由不同真实连接 ID 证明。独立解析以实际 DELETE/COUNT 边界、INSERT id、读回行及真实时间前后区间重建 384 个唯一键，并逐项核对全部字段，不将任何实际输出学习为预期。固定 UTC/epoch 正确且一致；当地时间及真实时钟按独立规则校验，不要求真实时钟数值一致。

转录共有 6,033 个事件：4,552 SQL、654 open、654 close、173 外部命令。所有连接完成标记与序号、同连接 ID 不变、真实账号及并存连接 ID 区别均复核通过；1,666 次时区状态查询按 System/Global/Session 独立状态模型验证通过。63 次预期 SQL 拒绝（1238/HY000 3 次、1227/42000 26 次、1298/HY000 34 次），不是实验失败。外部命令有 4 次初始化 readiness 探针非零退出，后续重试成功；不是四项正式用例失败。

## 4. B01～B08 实际结果

### B01 System

三种真实启动环境均生效；Global 和 Session 修改未改变 System，三次修改 system_time_zone 均返回 1238/HY000 且状态不变。SYSTEM 实际偏移随地区规则；纽约 T1 为 -18000 秒、T2 为 -14400 秒。

### B02 Global

12 组 Global 设置及读回通过。三种 System 下，启动 Global=SYSTEM，运行时 SET GLOBAL 为 +08:00 后重启同一实例，Global 和新普通连接 Session 均恢复 SYSTEM；普通 SET GLOBAL 未持久化。此次没有研究 SET PERSIST 行为。

### B03 Session

72 个配置成功，24 次非法名称/偏移设置返回 1298/HY000、失败后值不变，12 次恢复 DEFAULT 正确继承当前 Global。应用连接使用固定偏移、SYSTEM 和已加载的命名时区，均不需要改变服务端全局值。

### B04 继承与重连

3 个 System × 6 个有序步骤（18 步）通过。实际 M01 示例如下（A、B、C 为独立连接角色；实际连接 ID 见转录）：

| 操作 | Global | A | B | C |
|---|---|---|---|---|
| 创建 A | +08:00 | +08:00 | — | — |
| 管理员动态修改 Global | -05:00 | +08:00 | — | — |
| 创建 B | -05:00 | +08:00 | -05:00 | — |
| A 显式修改 | -05:00 | +00:00 | -05:00 | — |
| A 设置 DEFAULT | -05:00 | -05:00 | -05:00 | — |
| A 再显式设 +00:00 后断开，新建 C | -05:00 | 已断开 | -05:00 | -05:00 |

新连接继承当前 Global；存量连接不随 Global 自动变化；DEFAULT 显式重取当前 Global。不能从重连自动继承推导出应用已经有稳定的 Session 契约。

### B05 普通账号权限

12 组 × 两账号的 24 项验证通过。实际 SHOW GRANTS 仅全局 USAGE 及 datetime_lab.* 的 SELECT/INSERT/UPDATE/DELETE，CURRENT_ROLE()=NONE。普通账号可查询时区、修改自己的 Session；SET GLOBAL 被 1227/42000 拒绝且值不变。N01/N02 额外各一次相同拒绝。五个实例的固定时钟权限探针均通过，实际 B07/B08 固定时钟使用 lab_app_a，无需管理员回退；此为本实验具体版本及权限配置下的事实。

### B06 隔离

12 组 × 五个有序步骤（60 步）通过；三个同时存活的应用连接（A1/A2 同账号、B1 不同账号）加管理员观察连接，逐个改为 +00:00、-05:00、+05:30，再改变 A1 为 +08:00，其他连接及 Global 不变。实际不同当地表示符合规则，真实时间探针不要求相同数值。

### B07 原生时间函数

固定时间注入在五实例均生效：NOW()、CURRENT_TIMESTAMP()、UTC_TIMESTAMP()、无参 UNIX_TIMESTAMP() 与独立预期匹配；SYSDATE(6) 保持实际时钟，重置 timestamp 后恢复真实时间。144 固定、72 真实函数记录全部通过。

T1 实际结果示例：

| Session | NOW / CURRENT_TIMESTAMP | UTC_TIMESTAMP | UNIX_TIMESTAMP() |
|---|---|---|---:|
| +00:00 | 2026-12-31 17:30:00 | 2026-12-31 17:30:00 | 1798738200 |
| +08:00 | 2027-01-01 01:30:00 | 2026-12-31 17:30:00 | 1798738200 |
| -05:00 | 2026-12-31 12:30:00 | 2026-12-31 17:30:00 | 1798738200 |
| +05:30 | 2026-12-31 23:00:00 | 2026-12-31 17:30:00 | 1798738200 |

将当地 NOW 文本误认 UTC 的 36 项反面对照均检测出独立预期偏差（东八区 +28800 秒、西五区 -18000 秒、半小时区 +19800 秒）。

### B08 默认值

144 固定插入与 24 真实插入通过。最小表的 DATETIME 与 TIMESTAMP 均为 NOT NULL DEFAULT CURRENT_TIMESTAMP，秒级精度，无 ON UPDATE；插入仅指定 id。M07/S0/T1（东八区写入）实际转录：

| 读取 Session | created_datetime | created_timestamp | UNIX_TIMESTAMP(created_timestamp) |
|---|---|---|---:|
| 写入 +08:00 | 2027-01-01 01:30:00 | 2027-01-01 01:30:00 | 1798738200 |
| 新连接 +00:00 | 2027-01-01 01:30:00 | 2026-12-31 17:30:00 | 1798738200 |
| 新连接 +08:00 | 2027-01-01 01:30:00 | 2027-01-01 01:30:00 | 1798738200 |

DATETIME 保存当地日期时间文本语义，读回不因读取 Session 改变；TIMESTAMP 在指定样本及范围内保留时间点语义，展示随读取 Session 改变。同 Session 下两个字段相等不足以证明语义相同，36 项非零偏移反面对照均揭示差异。这里只验证数据库默认值；显式写入、精度、范围、DATE/TIME/BIGINT、ON UPDATE 等仍待后续实验，不预选最终存储类型。

## 5. 命名时区专项

N01 实际 mysql.time_zone_name 为 0，其他时区相关表也为空；N02 为 1795（主矩阵三个实例也为 1795）。两环境均可设置 SYSTEM 和四个固定偏移（共 10 项）；无表环境四种名称的 Session、Global 设置分别被 1298/HY000 拒绝且原值不变。有表环境四名称均成功，Global 名称由新连接继承，8 个固定命名样本正确。

| 命名 / 偏移 | T1 当地时间 | T2 当地时间 |
|---|---|---|
| America/New_York | 12:30 | 13:30 |
| -05:00 | 12:30 | 12:30 |

UTC 与 epoch 不变。N01/N02 分别验证无效名称及普通账号权限拒绝。命名时区可用依赖实际时区表及规则，不应将地区名与固定偏移混同。

## 6. 自动化验收、故障注入

25/25 Python 工具自测通过（0.039 秒）。用户本地程序执行完整矩阵、同源离线重放，并对真实归档副本注入四类故障。fault-injection.json 实际结果：

| 故障 | 覆盖完整性 | 正确性 | 一致性 | 证据完整性 | 判定 |
|---|---|---|---|---|---|
| SINGLE_RESULT | true | false | false | true | FAIL（预期） |
| ALL_RESULT（72 条 T1 固定函数 UTC 同错） | true | false | true | true | FAIL（预期） |
| CONTROL（当地 NOW 错） | true | false | true | true | FAIL（预期） |
| HASH | false（未继续检查） | false（未继续检查） | 未判定 | false | FAIL（预期） |

语义注入副本重建哈希、HASH 注入不重建，原始归档未改变。AI 核对四项派生报告及原始哈希，并以独立解析器重建记录；未在 AI 沙箱运行同一工具故障注入入口，不把用户本地报告视为 AI 独立复跑。相同错误即使跨组一致仍不通过。

## 7. 正式验收

| 标准 | 实际证据 | 结果 |
|---|---|---|
| AC-EXP06-01 | B01～B08、真实 MySQL 8.4.11 | PASS |
| AC-EXP06-02 | 12/12 动态组，三 System，N01/N02 | PASS |
| AC-EXP06-03 | System 只读、Global/Session 及三次重启 | PASS |
| AC-EXP06-04 | 三组 18 个有序继承/重连步骤 | PASS |
| AC-EXP06-05 | 24 项主矩阵权限及两专项拒绝 | PASS |
| AC-EXP06-06 | 12 组 60 步同/不同账号隔离 | PASS |
| AC-EXP06-07 | 144/144 固定函数，UTC/epoch 正确且一致 | PASS |
| AC-EXP06-08 | 72/72 真实函数，时间区间及偏移正确 | PASS |
| AC-EXP06-09 | 144/144 固定默认值、24/24 真实默认值，504 次读取 | PASS |
| AC-EXP06-10 | NEG-01～08 均识别预期拒绝或差异 | PASS |
| AC-EXP06-11 | 自动执行入口、25 项自测、故障识别与重放；一次完整真实运行 | PASS（可自动执行，未证明多次真实运行稳定性） |
| AC-EXP06-12 | 5 项证据与 31 项输入哈希匹配，用户同源复验及四项注入通过，AI 独立解析通过 | PASS |

B01～B08 及 EXP-06 的 12 项验收标准在指定范围通过。AC-B02 的原生时间机制子范围已完成；B09～B49、完整 JDBC/框架及 15 组业务矩阵仍待验证，不宣布 OBJ-01-B 整体通过，也不以此次 MySQL 实验代替 OBJ-01-A 回归。

## 8. 研究边界与下一步

- 仅适用于所测 MySQL 8.4.11 镜像、Linux/amd64、所列 System/Global/Session 配置、账户权限、秒级字段和 T1/T2/本次真实时钟；未验证任意时区历史、DST 歧义/空缺、其他补丁、操作系统或网络连接。
- 没有使用 JDBC、MyBatis、连接池或 Spring Boot；没有验证客户端类型映射或完整业务时间契约；也没有实测剩余九份独立 Compose 文件的启动。
- 本次成功仅为首次正式执行；清理结果来自用户终端，ZIP 在清理前生成。原始 ZIP 由用户保存。
- 下一步讨论 EXP-07（B09～B15：MySQL 字段类型），先确定显式写入/读取、跨 Session、精度及边界的独立样本与验收方案，再实现。暂不制定最终存储规范。

