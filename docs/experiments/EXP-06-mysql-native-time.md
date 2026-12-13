# EXP-06：MySQL 原生时间机制

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 实验编号 | EXP-06 |
| 关联目标 | [OBJ-01-B：MySQL 持久化级时区无关性](../objectives/OBJ-01-B-mysql-persistence.md) |
| 覆盖范围 | B01～B08 |
| 前置依赖 | [RPT-05](../reports/RPT-05-java-timezone-automation.md)、[FND-01](../findings/FND-01-java-timezone-independence.md) |
| 设计基线 | a4e95a0b2680a03be24b4a06df01f1c76f26ef9f |
| 状态 | 已验收（12/12 基础组及命名时区专项通过） |
| 被测版本 | MySQL 8.4.11；固定 linux/amd64 与用户提供的镜像 digest，实际版本待运行验证 |
| 部署 | Docker Compose；三种 System × 四种 Global；固定偏移及命名时区均覆盖 |
| 正式报告 | [RPT-06](../reports/RPT-06-mysql-native-time.md) |

本方案记录独立预期与验收条件，不是实际实验结果。用户已确认版本系列、部署方式、12 组矩阵和命名时区范围。AI 负责方案及后续实现、验收；用户执行真实实验并提供证据。第 2～12 节保留实验设计、独立预期及执行要求；实际验收结论见第 13 节及 RPT-06。

## 2. 研究目的与边界

研究运维控制的服务端时区与应用可控制的会话时区之间的关系，验证普通账号能否在共享 MySQL 实例内建立独立时间环境。区分真实时间点、当地日期时间表示、变量配置与数据存储语义。统一 UTC 不是目标，也不提前选择最终存储类型。

| 编号 | 研究内容 |
|---|---|
| B01 | System 时区及其启动环境 |
| B02 | Global 时区及动态修改 |
| B03 | Session 时区及显式修改 |
| B04 | 新连接继承、旧连接保持、重连 |
| B05 | 普通账号权限边界 |
| B06 | 同账号及不同账号的会话隔离 |
| B07 | NOW()、UTC_TIMESTAMP() 等时间函数 |
| B08 | DEFAULT CURRENT_TIMESTAMP 自动初始化 |

仅使用真实 MySQL 服务端、原生 SQL 和 mysql CLI；Python 标准库仅负责进程编排、原始文本采集和独立断言。不使用 H2、Java、JDBC、MyBatis、Spring Boot、ORM 或驱动时间对象转换。B08 只使用最小 DATETIME/TIMESTAMP 默认值表，不扩展至显式类型映射、精度、边界、ON UPDATE、连接池或完整业务链路。Docker 只是部署与控制 mysqld 环境的工具，不代表 Docker 时区无关性已经验证。已验收 Java 实验保持不变，本阶段不重复运行。

## 3. 技术环境、安全及控制变量

已提供 [mysql-lab 独立部署配置](../../mysql-lab/README.md)：M01～M12 及 N01/N02 各有完整 Compose 文件。正式自动化仍可使用 M01/M05/M09 三套 SYSTEM 启动基线并动态切换 Global；固定 Global 的其余配置供单独启动及后续复用。B02 重启和 B04 继承专项必须在同一实例内执行。所有实例使用同一官方 mysql 镜像。可串行启动以节省资源；每种 System 必须是真实独立启动的 mysqld，不通过修改 Session 假冒 System 变化。用户已选定并安装 8.4.11，并提供 VMware Ubuntu 24.04.4 LTS/x86_64 预检及镜像 inspect 输出。14 份 Compose 已固定镜像引用 `mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364` 和平台 `linux/amd64`；详见 [环境基线](../../mysql-lab/environment-baseline.json)。正式运行仍须检查实际容器镜像、MySQL 服务端及客户端版本、时区规则与配置；实际版本不符不得正式 PASS。不使用浮动 latest 或仅凭 8.4 标签验收。

实例拥有独立数据目录、容器、网络和项目标识；优先通过 docker compose exec -T 运行镜像中的 mysql CLI，无需向外部网络公开宿主机端口；独立 Compose 默认绑定本机 127.0.0.1，固定端口 19001～19014。仅操作本实验自建实例及数据卷，不连接共享/生产数据库，不清理非本项目资源。按用户确认采用一次性本地实验配置，固定镜像、容器、端口、卷及公开测试凭证，不使用 .env 或可覆盖参数；公开实验凭证只用于隔离实验，不得复用于真实环境。真实密码、带秘密环境变量或连接串不得写入 Git、报告或日志；原始证据采集采用不含秘密的命令和选择性环境字段。完成实验并归档后可销毁对应实验容器及卷；B02 重启专项保留数据卷。

| 变量 | 受控方式 |
|---|---|
| System | 容器 TZ 与实际 mysqld 启动环境；固定镜像中的 zoneinfo |
| Global | 管理员 SET GLOBAL；启动基线 SYSTEM |
| Session | 默认继承、显式偏移、SYSTEM、命名时区 |
| 账号/连接 | 固定授权角色，真实独立连接、顺序及连接标识 |
| 时间来源 | 固定 epoch 与真实时钟分开 |
| 命名时区表 | 主矩阵已加载；独立无表实例作对照 |

固定条件：镜像与平台、SQL mode（ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION，已在部署配置固定，每次运行须核对实际生效）、explicit_defaults_for_timestamp=ON、init_connect 为空、正式动态矩阵及重启专项启动默认时区 SYSTEM（M01/M05/M09；独立固定 Global 配置除外）、sysdate-is-now 关闭、字符集及客户端选项、表定义、账号权限、SQL、样本、初始数据和预期清单。记录 Docker/Compose/Python/Git 版本、宿主机及容器 OS、架构、MySQL server/client 实际版本、镜像 ID/digest、zoneinfo 来源/版本或可核对的文件哈希、时区表加载来源和状态；不假定宿主时区等于容器时区。禁用 mysql 客户端自动重连及可能注入时区配置的选项文件（受控认证文件除外），保证同一连接内多步操作及标记顺序。记录连接 ID、服务端 UUID/容器标识；重启后连接 ID 可复用，不能仅凭数字区分跨实例连接。

## 4. 基础环境矩阵

System 环境以 UTC、Asia/Shanghai、America/New_York 三种真实启动环境为轴；Global 以 SYSTEM、+00:00、+08:00、-05:00 为轴。矩阵编号固定：

| System / Global | SYSTEM | +00:00 | +08:00 | -05:00 |
|---|---|---|---|---|
| UTC | M01 | M02 | M03 | M04 |
| Asia/Shanghai | M05 | M06 | M07 | M08 |
| America/New_York | M09 | M10 | M11 | M12 |

每组由管理员设置并读回 Global 后，创建新的普通连接执行默认继承及显式 Session 检查，不使用管理员旧连接代替新连接。组间关闭旧连接、恢复数据、重新确认 Global；B04/B06 的跨步骤连接仅在该专项内有意保留。每组基线验证 B02/B03/B05/B06/B07/B08；B01 按三个真实启动环境采集并在每组检查 System 不变；B04 的有序继承专项按每个 System 独立执行一次，不机械地重复 12 次。B02 重启专项及命名时区补充专项单独统计，不计入 12 组。

每组 Session 矩阵 S0～S5：S0 不显式设置，S1 SYSTEM，S2 +00:00，S3 +08:00，S4 -05:00，S5 +05:30。每个配置独立采集实际值；S0 与显式配置即使值相同也分别记录，不去重。S0 预期为该组 Global 字面值；S1～S5 为显式配置值。Global 为 SYSTEM 时，S0/S1 的当地时间依据真实 System 规则；Global 为固定偏移时，S0 依据该偏移，S1 仍依据 System。

主矩阵时区表加载且可用。命名时区有表/无表专项使用隔离的初始化数据目录（可使用同一 System=UTC 环境的额外临时实例），不通过删除主矩阵 mysql 系统表制造缺失状态。官方镜像可能自动加载时区表，必须显式控制初始化并检查实际表数据。加载使用镜像内相同 zoneinfo 与 mysql_tzinfo_to_sql；加载后重启，避免缓存；不修改 OS 时区文件。无表实例启动后由管理员检查 mysql.time_zone_name 等表为空，且使用命名时区确实被拒绝。有表实例检查目标名称存在及规则探针正确，不能只看表非空。

此 12 组是原生机制矩阵，与 OBJ-01-B 最终五 JVM × 三 Global 的 15 组业务矩阵独立；不把本阶段通过当成最终目标通过。

## 5. 独立预期与时间基准

固定真实时间沿用 OBJ-01-B，追加夏季样本用于区分地区时区与固定偏移。epoch 由独立日历计算得到，作为常量写入预期清单；禁止由被测 MySQL 的 UNIX_TIMESTAMP(date) 或第一组运行反推真值。

| 样本 | UTC | epoch 秒 |
|---|---|---:|
| T1 | 2026-12-31 17:30:00 | 1798738200 |
| T2 | 2026-07-01 17:30:00 | 1782927000 |

| 有效时区 | T1 当地日期时间 | T2 当地日期时间 | T1/T2 偏移秒 |
|---|---|---|---|
| +00:00 / UTC | 2026-12-31 17:30:00 | 2026-07-01 17:30:00 | 0 / 0 |
| +08:00 / Asia/Shanghai | 2027-01-01 01:30:00 | 2026-07-02 01:30:00 | 28800 / 28800 |
| -05:00 | 2026-12-31 12:30:00 | 2026-07-01 12:30:00 | -18000 / -18000 |
| America/New_York | 2026-12-31 12:30:00 | 2026-07-01 13:30:00 | -18000 / -14400 |
| +05:30 / Asia/Kolkata | 2026-12-31 23:00:00 | 2026-07-01 23:00:00 | 19800 / 19800 |

SYSTEM 的预期由所属 System 行决定，不能把启动时缩写（如 EST/EDT、CST）作为全年固定偏移。UTC_TIMESTAMP() 预期为样本 UTC 文本，UNIX_TIMESTAMP() 无参预期为样本 epoch，CURRENT_TIMESTAMP() 预期等于同语句 NOW()。T1/T2 不在纽约 DST 切换歧义区间，不扩大到全部时区历史或边界行为。

固定时间采用 SET SESSION timestamp = <epoch>，先以独立预期探测 NOW()/UTC_TIMESTAMP()/CURRENT_TIMESTAMP()/UNIX_TIMESTAMP() 是否确实使用注入的时间；同时用未注入的连接及 SYSDATE()（sysdate-is-now 关闭）检查真实时钟未被冻结。注入权限单独探测并记录；如果普通账号不能注入，使用仅限测试的独立授权/管理员固定时间连接完成函数或默认值实验，并保持 B05/B06 原普通账号权限不变；报告明确区分，禁止为了注入给普通账号管理权限。固定时钟探针不符时阻断对应确定性用例，分析原因、修订方案并重新运行，不用实际输出覆盖预期。每个样本后 SET SESSION timestamp = DEFAULT 或关闭连接；真实时钟实验使用新连接且不注入。

真实时钟：由 Python 在请求前后采集独立 UTC epoch（以及单调计时用于诊断），同一 SELECT 获取 UTC_TIMESTAMP(6)、NOW(6)、CURRENT_TIMESTAMP(6)、UNIX_TIMESTAMP()；UTC 文本按明确 UTC 解析，必须位于前后时间区间扩展预先固定的 ±2 秒容差内，无参秒级 epoch 另考虑最多 1 秒截断。NOW 与 UTC 的差值按有效时区规则验证，不使用返回值自证预期。纽约真实时钟偏移以镜像记录的规则及独立参考（实现阶段锁定参考 tzdata 或固定日期规则）决定，不能硬编码当前冬季。时钟异常或规则无法独立确定则阻断，不事后放大容差。真实时间值不要求跨组完全相同。

## 6. B01～B06：配置、权限及连接机制

### 6.1 B01 System

三实例分别检查容器 TZ、mysqld 实际进程 TZ（或可核对的启动配置）、OS zoneinfo、@@system_time_zone、启动 Global=SYSTEM、新连接 Session=SYSTEM。用 T1/T2 的实际 NOW()/UTC_TIMESTAMP() 差值分别匹配第 5 节 System 行，验证真正生效；缩写仅作 ENV，不断言完整地区名。每组 Global 或 Session 修改后重查 System 保持原值。尝试 SET GLOBAL system_time_zone，预期失败且不变（只读变量类别；MySQL 错误预期 1238/HY000，若版本差异需分析而非任意接受错误）。

### 6.2 B02 Global

各组管理员 SET GLOBAL time_zone 为矩阵值，查询 @@global.time_zone、@@system_time_zone、当前管理员 Session 及新建应用 Session；独立预期为 Global 更新、System 不变、现有 Session 不自动更改、新连接继承。额外在每个 System 下进行一次重启专项：启动基线 SYSTEM，无 SET PERSIST、无持久化覆盖，动态设置 +08:00（即使与系统有效偏移相同仍可区分字面值），确认后重启同一实验数据目录，Global 恢复 SYSTEM、普通连接继承 SYSTEM。记录重启前后容器、服务端身份、启动日志、配置与实际值，不把进程重启后的连接当作原连接。

### 6.3 B03 Session

每组 S0～S5 采集实际 Session、Global、System，并执行 T1/T2 的 B07 检查。固定当前组 Global，改变 Session 只影响当前连接。用非法名称 Lab/Invalid_Zone 和非法偏移 +99:00 分别尝试设置，预期错误 1298/HY000，失败前后 Session/Global/System 保持不变。补充测试显式设置后 SET SESSION time_zone=DEFAULT，预期回到当前 Global。

### 6.4 B04 新连接继承专项

每个 System 独立执行下列有序步骤：

| 顺序 | 操作 | 独立预期 |
|---|---|---|
| 1 | 管理员设 Global=+08:00，普通账号建立 A | A=+08:00 |
| 2 | 保留 A，管理员改 Global=-05:00 | A 仍 +08:00 |
| 3 | 同账号新建 B | B=-05:00，A 不变 |
| 4 | A 显式改为 +00:00 | B=-05:00，Global=-05:00 |
| 5 | A 执行 SET SESSION time_zone=DEFAULT | A=-05:00 |
| 6 | A 再设 +00:00，断开，建立 C | 新 C=-05:00，不保留 A 的显式值 |

记录各步连接 ID、实际账号、配置值与成功/失败状态；A/B 必须实际同时存活，断开前 A 的 ID 不变；C 是新的真实连接。最后恢复启动基线或下一组指定配置。

### 6.5 B05 权限

管理员 lab_admin（或受控初始化管理账号）管理本实验实例；lab_app_a、lab_app_b 只拥有实验业务 schema 内 SELECT/INSERT/UPDATE/DELETE 所需权限，无 SUPER、SYSTEM_VARIABLES_ADMIN、SESSION_VARIABLES_ADMIN 或间接角色授权。用 CURRENT_USER()、USER()、CURRENT_ROLE()、SHOW GRANTS 核对实际认证与授权。每组普通账号读 Global/Session、设置自身 time_zone 均预期成功；尝试将 Global 修改为与当前不同的合法值预期 1227/42000 权限拒绝，拒绝后其他连接和 Global 保持原值。管理员执行合法 Global 修改应成功。不得用 root 代替应用账号，不以任意 SQL 非零退出码充当预期权限错误。

### 6.6 B06 Session 隔离

每组保持 A1、A2（同为 lab_app_a）与 B1（lab_app_b）三个连接同时存活，另有管理员观察连接。初始均继承本组 Global。依次将 A1 设 +00:00、B1 设 -05:00、A2 设 +05:30，逐步读取所有连接的 Session 及 Global，并检查 ID 不变。再将 A1 改 +08:00，其他连接保持原值。对各应用连接采集同样固定样本的当地时间（若注入权限探针允许）或真实时间偏移；UTC 语义一致，允许当地表示不同。固定时间如需管理员专用连接补测，不取代上述真实普通连接隔离证据。

## 7. B07：原生时间函数

12 组 × 6 Session 配置 × 2 固定样本，预期 144 条独立配置/样本观测记录；每条包括实际 Session、NOW()、UTC_TIMESTAMP()、CURRENT_TIMESTAMP()、UNIX_TIMESTAMP() 无参、NOW 与 UTC 的秒差。对照第 5 节固定值，不能只比较函数之间相等。另每组每种 Session 执行至少一次独立真实时间观测（72 条），记录请求前后时间、时钟容差、实际偏移。探针、重复查询、专项及失败对照不计入这两个数量。

反面对照：故意把非零偏移 Session 的 NOW() 文本按 UTC 解释，使用独立解析得到错误 epoch，T1 东八区预期比真实 epoch 大 28800 秒，西五区小 18000 秒，半小时区大 19800 秒；UTC 组碰巧正确不代表方法正确。该错误解释只在实验验证器中模拟，不写入业务数据。

## 8. B08：CURRENT_TIMESTAMP 默认值

最小实验表定义（设计描述，非本轮实现）：

| 字段 | 类型 | 约束 |
|---|---|---|
| id | INT | 主键，显式实验记录号 |
| created_datetime | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP |
| created_timestamp | TIMESTAMP | NOT NULL DEFAULT CURRENT_TIMESTAMP |

固定 explicit_defaults_for_timestamp=ON，SHOW CREATE TABLE 核对真实定义。无 ON UPDATE，秒级精度，插入仅提供 id，不显式赋值两个时间字段。每组每个 S0～S5 用 T1/T2 分别插入独立记录（144 条固定样本记录），立即在写入 Session 读回两个字段，再由新建 +00:00 读取连接和 +08:00 读取连接交叉读取已提交记录。记录 writer/reader ID、实际 Session、主键、字段文本及 UNIX_TIMESTAMP(created_timestamp)。仅测试默认值自动生成，不宣称已完成 B09/B10/B15。

独立预期：DATETIME 字段保持写入时的当地文本，跨读取时区不变；TIMESTAMP 在写入连接的文本与当时 NOW 相同，在 +00:00 读取时为样本 UTC，在 +08:00 读取时为样本东八区文本，其 epoch 为固定样本值。比如 T1/+08:00 写入两个字段均显示 2027-01-01 01:30:00，UTC 读回分别为 2027-01-01 01:30:00 与 2026-12-31 17:30:00。不得把 DATETIME 的 UNIX_TIMESTAMP 结果当作其天然拥有的时间点。

另每组 S2/S3 各插入一次真实时钟记录（24 条），由独立前后 UTC 范围、固定偏移及秒级截断推导两个字段的预期范围；在两个读取连接检查时间点范围和当地表示关系。固定与真实数据分区、独立 ID，禁止旧数据充当本轮证据。反面对照：同一写入连接内两字段文本相等不能证明持久化语义相同；跨 Session 读回必须能揭示上述差异。

## 9. 命名时区专项（纳入正式验收）

独立无表及有表环境均保持 System=UTC、初始 Global=SYSTEM；除时区表状态及必要的初始化步骤外保持一致。主矩阵无需重复此额外变量。

| 用例 | 无表独立预期 | 有表独立预期 |
|---|---|---|
| Session SYSTEM / +00:00 / +08:00 / -05:00 / +05:30 | 成功 | 成功 |
| 普通账号设置 Session UTC / Asia/Shanghai / America/New_York / Asia/Kolkata | 1298/HY000，原值不变 | 成功，T1/T2 与第 5 节一致 |
| 管理员设置 Global 上述四个名称并创建新连接 | 1298/HY000，原值不变 | 成功，新连接继承名称 |
| 普通账号设置 Global（合法固定偏移） | 1227/42000 | 1227/42000 |
| 无效名称 Lab/Invalid_Zone | 1298/HY000 | 1298/HY000 |

有表环境同时对比 America/New_York 与 -05:00：T1 当地文本相同，T2 相差一小时；UTC 及 epoch 均不变。普通账号无需读取 mysql 系统表来设置有效命名时区，表状态由管理员采证。每次修改后验证失败未污染原状态，专项结束恢复 Global。若镜像无法提供所需 zoneinfo 或无法构造真实无表状态，则标记 BLOCKED，不能跳过后仍判 PASS。

## 10. 输出、自动化及证据

建议后续实现 mysql-lab/（Compose、SQL、说明）及 tools/mysql-timezone-matrix/（标准库编排、固定预期清单、校验器、自测）；允许等价目录调整，先提交独立预期再执行正式矩阵。入口 python3 tools/mysql-timezone-matrix/run.py、run.py verify <archive> 已实现；首次真实 MySQL 执行及用户本地同源离线复验已通过，详见第 13 节。

使用持续运行的 mysql CLI 子进程实现多个并存连接，批处理模式输出原始文本，明确逐步完成标记、超时、退出码及预期 SQL 错误；失败对照不能通过忽略所有错误实现。若客户端在预期错误后退出，按方案另建受控连接并说明哪些状态检查无法用该连接证明；实现必须保证需要检查失败前后同连接的用例能继续且逐条识别错误。禁止静默自动重连、合并不同实例数据或用预期值替代实际 SQL 输出。

ENV：实际环境、配置、账号/授权和连接身份。RESULT：固定样本 UTC 文本、epoch、B08 TIMESTAMP 统一读值等应一致的事实；CONTROL：当地时间、Session/Global、权限拒绝、DATETIME 写入差异、真实时间范围等应按各自独立预期验证；OBSERVE：不参与正式一致性比较的探索记录，不得用其掩盖必测失败。固定清单按矩阵/用例/样本/连接角色/字段定义键、类型、次数、独立值及规则，禁止去重或第一组学习；记录数与实际测试次数分别统计。

每轮生成 local-reports/EXP-06/<run-id>/，包含 Git HEAD、执行前后完整工作树及输入哈希、预期清单快照、版本/镜像/时区数据来源、容器与 SQL 真实生效证据、每组原始 stdout/stderr、SQL/步骤标识、连接身份、返回码、错误编号/SQLSTATE、真实时钟区间、运行元数据、原始证据哈希清单、validation.json 和 report.md。不得记录密码；原始证据默认本地保留，不入库。失败、未运行与阻塞分别记录；不覆盖先前归档。正式运行要求清洁受控工作树及同一提交，前后快照一致（不是全过程防篡改证明）。

离线复验不启动 MySQL、不改原归档，使用同提交可信预期，检查原始输出、数量、命令/环境关联、哈希及独立断言。工具自测至少覆盖：缺组/缺记录、重复或未知键、错误 Session、错误权限码、连接身份丢失/变化、单组错误、各组同错但一致、CONTROL 错误、动态时间越界、证据篡改、失败/中断报告。至少对真实归档的隔离副本注入单组 RESULT 错、同错但一致、CONTROL 错、哈希不符四类异常；对需要检验语义的副本可重建哈希以隔离故障，原始归档不修改。所有预期负例须被准确拒绝；不能把自测通过代替真实 MySQL 运行。

## 11. 反面对照与验收

| 编号 | 反面对照 | 独立预期 |
|---|---|---|
| NEG-01 | 修改 System 只读变量 | 只读错误且值不变 |
| NEG-02 | 普通账号改 Global | 权限错误且值不变 |
| NEG-03 | 默认 Session 随 Global 变化 | 新连接继承不同默认值 |
| NEG-04 | 假设 Global 同步旧连接 | 旧连接与新连接不同 |
| NEG-05 | 非法时区 | 指定错误且原值不变 |
| NEG-06 | NOW 文本误解为 UTC | 非零偏移造成已知 epoch 错误 |
| NEG-07 | 仅同 Session 读取默认值 | 跨连接出现预期字段差异 |
| NEG-08 | 无表使用命名时区 | 指定错误；固定偏移仍可用 |

| 验收编号 | 条件 |
|---|---|
| AC-EXP06-01 | B01～B08 全覆盖、真实 MySQL 8.4.x 证据齐全 |
| AC-EXP06-02 | M01～M12 实际生效；三真实启动环境与四 Global；命名时区有/无表专项均完成 |
| AC-EXP06-03 | System/Global/Session、默认恢复及重启符合独立预期 |
| AC-EXP06-04 | 三组 B04 有序专项，连接身份、继承、显式配置及重连正确 |
| AC-EXP06-05 | 普通账号真实授权与成功/拒绝边界正确 |
| AC-EXP06-06 | 12 组同账号及不同账号并存连接隔离符合预期 |
| AC-EXP06-07 | 144 条固定函数配置/样本记录正确，UTC/epoch 跨组一致，控制值按规则变化 |
| AC-EXP06-08 | 72 条真实时钟函数记录满足独立区间及偏移规则 |
| AC-EXP06-09 | 144 条固定默认值记录及 24 条真实记录，两个读取时区交叉读证据齐全、正确 |
| AC-EXP06-10 | NEG-01～08 均识别预期错误或差异，异常无静默吞掉 |
| AC-EXP06-11 | 自动化重复执行、工具自测及失败路径满足定义 |
| AC-EXP06-12 | 原始证据完整、真实归档故障注入及同源离线复验通过 |

正确性、一致性、执行完整性、证据完整性分别判定；所有必测项通过才可正式 PASS。相同错误即使跨组一致也必须失败；动态控制值不要求完全相同。环境不满足或缺证据标记 BLOCKED/未完成，真实行为不符合独立预期标记 FAIL 并分析；不能自动放宽标准。若 MySQL 补丁版本或错误码存在真实差异，先保留原证据并共同确认修订，正式矩阵使用同一最终代码/环境基线。最终仅验收 B01～B08 和本方案 AC，不提前宣布 AC-B06～AC-B16 或 OBJ-01-B 整体通过。

## 12. 参考资料与后续步骤

以下 MySQL 8.4 官方文档用于形成待验证假设，不替代真实实验：
- [Server Time Zone Support](https://dev.mysql.com/doc/refman/8.4/en/time-zone-support.html)
- [Server System Variables](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html)（system_time_zone、time_zone、timestamp、explicit_defaults_for_timestamp）
- [Using System Variables](https://dev.mysql.com/doc/refman/8.4/en/using-system-variables.html)
- [System Variable Privileges](https://dev.mysql.com/doc/refman/8.4/en/system-variable-privileges.html)
- [Date and Time Functions](https://dev.mysql.com/doc/refman/8.4/en/date-and-time-functions.html)
- [DATE, DATETIME, and TIMESTAMP Types](https://dev.mysql.com/doc/refman/8.4/en/datetime.html)
- [Automatic Initialization and Updating](https://dev.mysql.com/doc/refman/8.4/en/timestamp-initialization.html)

方案、固定预期、独立 Compose、SQL 初始化及执行工具已交付。用户已在 VMware 虚拟机完成首次正式运行并提供完整 ZIP，AI 已完成独立证据复核并提交 RPT-06。成功归档后只销毁本轮自建的五个实例；失败时保留环境。下一步为 EXP-07（B09～B15）方案讨论，暂不制定最终存储规范。


## 13. 正式执行及验收记录

2026-12-13 用户在 VMware 虚拟机执行，被测提交 a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd，归档 20261213T042926Z-242cebfe。12/12 基础组、384/384 记录、25/25 工具自测、四项真实归档故障注入通过；AI 独立复核证据、记录及输入哈希通过。正式结果、验证方式和限制见 [RPT-06](../reports/RPT-06-mysql-native-time.md)。本节记录实际结果，前述方案及预期保留为历史设计。验收后仅同步文档与环境基线状态；原始归档与正式被测提交不变，复验使用该原始提交的干净工作树。