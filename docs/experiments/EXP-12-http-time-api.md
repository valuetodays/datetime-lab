# EXP-12：HTTP API 时间传输与运行环境时区配置实验

状态：方案及独立预期已确认；首版无数据库准备阶段 PREPARE_PASS，等待单环境真实 HTTP/MySQL 预演；尚未完成真实执行或验收。
研究目标：OBJ-01-B / B39、B40。
设计基线：datetime-lab main，提交 `8c4dcfc16481113c8e28955e3ec911a532d34457`。
前置正式报告：[RPT-05](../reports/RPT-05-java-timezone-automation.md)～[RPT-11](../reports/RPT-11-order-time-query-statistics.md)。
独立预期：[EXP-12 独立预期](EXP-12-http-time-api-expectations.md)。

## 1. 目标与范围

本实验只正式验收：

| 编号 | 目标 | 验证链路 |
|---|---|---|
| B39 | API 请求至数据库完整链路 | HTTP JSON → Spring MVC/Jackson → Java DTO/业务对象 → MyBatis → JDBC Driver → MySQL Session → MySQL 字段 |
| B40 | 数据库至 API 响应完整链路 | MySQL 字段 → JDBC Driver → MyBatis → Java 对象/响应 DTO → Jackson → HTTP JSON |

本次研究重点收敛为两件事：

1. 业务时间字段应该使用什么 Java 类型、MySQL 类型及明确映射。
2. Docker、Linux、JVM、JDBC Driver 的时区配置如何配合，才能保证真实时间点和业务日期不受 JVM 默认时区及 MySQL Global 时区变化影响。

不重新研究 EXP-01～EXP-11 已验收的原生时间、JDBC、持久化框架、订单生命周期和统计查询机制。只复用其结论及必要代码。

### 1.1 明确不做

- 不建立真实用户、账号或认证系统。
- 不开发浏览器页面或时间选择器。
- 不实现账户时区设置功能；账户时区只作为客户端显示规则的既定设计背景。
- 本实验按已实现且已测试的候选契约，额外保存 paid_at_original；它仅用于无损回显，不参与领域计算。是否生产采用该列不属于本实验最终结论。
- 不增加复杂的时间格式兼容层。
- 不重复开展完整 DST、日历统计或跨环境交叉读取矩阵。
- 不开展性能基准、并发、分布式时钟或多应用 Session 隔离。
- 不验收 B41～B49，不形成最终生产环境规范。

浏览器时间选择器应按当前账户 IANA ZoneId 解释用户选择的当地时间，并向 API 发送带明确 offset 的时间戳。API 返回真实时间点，客户端按当前账户时区展示。账户设置及浏览器转换不在本实验的被测范围内。

## 2. 已有基础及复用约束

EXP-10 已验收订单创建、支付、过期、结算日期及三种存储契约；EXP-11 已验收时间范围查询、日报、月报和年报。order-lab 已有：

- 不可变 Order 领域对象及 OrderTimeService。
- Clock、显式业务 ZoneId、30 分钟有效期和支付区间规则。
- Instant、LocalDate、businessTimeZone 的既有模型。
- TIMESTAMP(6)、UTC DATETIME(6)、BIGINT epoch 微秒三种 Handler。
- DATE 映射、K3 JDBC 连接契约、真实 Session 检查、SQL/绑定/读取证据机制。

新增 HTTP 入口及 EXP-12 表、Mapper、测试、自动化工具必须与历史入口隔离。不得修改 EXP-10/11 的业务语义、DDL、Mapper、工具、冻结清单或历史归档。

## 3. 时间数据类型候选契约

本节是 EXP-12 的待验证设计，不是已经形成的最终工程规范。

### 3.1 Java 类型职责

| 业务含义 | 候选 Java 类型 | 说明 |
|---|---|---|
| 创建、支付、过期等真实事件时间 | Instant | 领域层统一表示真实时间点 |
| HTTP 支付时间请求字段 | String | 保留 JSON 解码后的原始文本；边界解析为 OffsetDateTime，再转换为 Instant |
| 结算日期 | LocalDate | 纯业务日历日期，不解释为 UTC 午夜 |
| 订单业务地区 | ZoneId | 参与结算日期计算，持久化为 IANA ZoneId 字符串 |
| 用户账户显示时区 | ZoneId | 客户端显示偏好；本实验不建立账户表、不持久化到订单 |

LocalDateTime 不用于表达已经确定的真实事件时间。用户在时间选择器中选择当地日期时间后，客户端应结合账户 ZoneId 解析并形成带 offset 的请求时间。

### 3.2 HTTP 传输约定

支付请求 DTO 采用 String，保留 JSON 解码后的原始文本。服务层解析 OffsetDateTime 后转换为 Instant；四种等价输入见独立预期与冻结 manifest。

进入业务层后执行 OffsetDateTime.toInstant()，后续只使用 Instant。响应中的真实事件时间使用 Instant，由 Jackson 输出 ISO-8601 UTC 字符串；业务日期使用 LocalDate；业务时区使用 ZoneId 字符串。

请求不得使用无 offset 的当地日期时间或 Epoch 数值。原始文本与规范化时间在同一事务保存。GET 的 paidAt 返回原始文本，paidAtInstant 返回 UTC Instant；不得以规范化值替代原始文本。Jackson 必须使用字符串日期时间表示，不允许将 Instant 输出为 JSON 数值时间戳。

### 3.3 精度

继承 EXP-10 已验收的严格微秒契约：

- 数据库事件时间为微秒精度。
- HTTP 输入可被精确表示为微秒时才允许写入。
- 纳秒字段不满足 nano % 1000 == 0 时，在任何业务 DML 前拒绝。
- 不截断、不四舍五入、不依赖 MySQL 隐式量化。
- 小数位超过六位但多余位全为零时允许无损保存（如 .654321000）；非零亚微秒输入拒绝。

## 4. 数据库存储契约

三种候选存储契约全部复用 EXP-10 已验证的映射，不在本实验预先选择唯一优胜者。

| 契约 | 事件时间字段 | Java 映射 | 语义 |
|---|---|---|---|
| S01 | TIMESTAMP(6) | Instant / TimestampInstant | MySQL 按 Session 时区显示转换，代表真实时间点 |
| S02 | DATETIME(6) | Instant / UtcDatetime | 字段内容明确按 UTC 编码，不依赖 Session 转换 |
| S03 | BIGINT | Instant / EpochMicros | 有符号整数 epoch 微秒，禁止浮点换算 |
| 共用 | paid_at_original VARCHAR(64) ASCII ascii_bin | String | 原始时间文本 |
| 共用 | settlement_date DATE | LocalDate | 业务结算日期 |
| 共用 | business_time_zone VARCHAR(64) | ZoneId | 订单业务地区 |

EXP-12 新建独立 exp12 表，不复用或修改 exp10、exp11 历史表。三种表的逻辑列相同：order_id、created_at、expired_at、paid_at、paid_at_original、settlement_date、business_time_zone。时间列不使用数据库自动时间默认值或 ON UPDATE。

## 5. 固定环境与时区配置

继承 RPT-10/RPT-11 固定技术基线；实际执行时重新检查版本、镜像 digest、JAR SHA-256、tzdb 和实际生效配置。

| 层级 | 本实验固定或变化的设置 | 验证方式 |
|---|---|---|
| Linux 宿主机 | 固定 UTC | timedatectl、/etc/localtime、date、系统环境 |
| Docker MySQL 容器 | 固定 TZ=UTC，沿用固定 MySQL 8.4.11 镜像 | Compose 配置、容器环境、容器 date、/etc/localtime |
| MySQL System | 预期 UTC | @@system_time_zone |
| MySQL Global | +00:00、+08:00、-05:00 三种 | @@global.time_zone |
| MySQL Session | 由 K3 驱动建立为 UTC | 每个实际物理连接查询 @@session.time_zone |
| JVM 默认时区 | UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata | 五种独立 JVM 进程；记录 user.timezone、TimeZone.getDefault、ZoneId.systemDefault、tzdb |
| JDBC Driver | 固定 K3 | 读取驱动实际属性并检查 MySQL Session |

K3 固定属性：

~~~properties
connectionTimeZone=UTC
forceConnectionTimeZoneToSession=true
preserveInstants=true
sendFractionalSeconds=true
useServerPrepStmts=false
~~~

Linux、Docker 容器及 MySQL System 时区固定 UTC，不作为本轮笛卡尔积变量；JVM 默认时区和 MySQL Global 时区按矩阵变化。应用不得修改 MySQL Global。每次 Global 切换前停止应用并关闭连接池，切换后启动新的 JVM 和物理连接。

Docker 覆盖范围明确限定为现有 m01 MySQL 容器的 TZ/System 时区配置。本实验的 Spring Boot HTTP JVM 作为 VMware Ubuntu 宿主机上的独立进程运行，不额外构建应用 Docker 镜像；因此不宣称验证了应用容器化部署的全部行为。

## 6. 最小 HTTP 实验入口

新增独立 OrderApiMain Web 启动入口及 orderapi 包，保留 OrderMain、OrderQueryMain 的非 Web 启动行为。order-lab POM 已引入 Spring Boot Web 依赖，并检查实际依赖树、Jackson 版本和运行 JAR 哈希，不手动猜测依赖收敛结果。

建议的实验接口：

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | /api/exp12/{storage}/orders | 使用固定 Clock 创建订单并写入数据库 |
| POST | /api/exp12/{storage}/orders/{id}/payment | 接收带 offset 的支付时间并更新数据库 |
| GET | /api/exp12/{storage}/orders/{id} | 从数据库重新读取并返回订单 |

storage 仅用于实验中选择 ts、dt、us 三种独立表，不代表生产 API 设计。

创建请求：

~~~json
{
  "orderId": "EXP12-ORDER-001"
}
~~~

支付请求：

~~~json
{
  "paidAt": "2027-01-01T01:45:00.654321+08:00"
}
~~~

支付请求 DTO 使用 String；边界解析为 OffsetDateTime 并转换为 Instant。业务时区在本轮固定为 Asia/Shanghai，由实验配置提供，不从用户显示时区推导。

GET 响应候选：

~~~json
{
  "orderId": "EXP12-ORDER-001",
  "createdAt": "2026-12-31T17:30:00.123456Z",
  "expiredAt": "2026-12-31T18:00:00.123456Z",
  "paidAt": "2027-01-01T01:45:00.654321+08:00",
  "paidAtInstant": "2026-12-31T17:45:00.654321Z",
  "settlementDate": "2027-01-01",
  "businessTimeZone": "Asia/Shanghai"
}
~~~

GET 必须在先前事务提交后通过新的 HTTP 请求执行实际 SELECT，不得直接返回 POST 请求中的内存对象，不得依赖 MyBatis 缓存。B40 以数据库真实读取值为响应来源。

## 7. 固定环境矩阵及执行规模

| 维度 | 取值 | 数量 |
|---|---|---:|
| JVM 默认时区 J | UTC、Shanghai、New_York、London、Kolkata | 5 |
| MySQL Global G | +00:00、+08:00、-05:00 | 3 |
| 存储契约 S | TS6、UTC DT6、BIGINT 微秒 | 3 |
| Linux / Docker / MySQL System | UTC 固定 | 1 组固定基线 |
| JDBC K3 / MySQL Session | UTC 固定 | 1 组固定契约 |

正式环境/存储组合：5 × 3 × 3 = 45；每组合四种原始文本，共 180 个订单案例。

每个 J/G 组合启动一个独立 JVM HTTP 进程，在该进程中分别执行三种存储契约；共 15 个 JVM 进程、180 个订单。

每个订单执行：
1. HTTP POST 创建订单。
2. HTTP POST 支付订单。
3. 等待事务提交。
4. 使用独立 MySQL CLI UTC Session 和 +08:00 Session 检查物理值。
5. 发起新的 HTTP GET，核对原始 JSON 响应。

设计基数为 180 次创建请求、180 次支付请求、180 次 GET，共 540 次正式 HTTP 请求；另有两个代表环境下的非法请求控制。环境健康检查及连接状态查询不计入业务请求数。

## 8. 固定独立业务样本

业务时区固定 Asia/Shanghai，有效期继承 30 分钟。创建时间由实验注入的固定 Clock 产生，支付时间由 HTTP 请求提供。

| 名称 | UTC 时间 | Epoch 微秒 |
|---|---|---:|
| 创建 T0 | 2026-12-31T17:30:00.123456Z | 1798738200123456 |
| 支付 P0 | 2026-12-31T17:45:00.654321Z | 1798739100654321 |
| 过期 E0 | 2026-12-31T18:00:00.123456Z | 1798740000123456 |

独立预期：
- V01～V04 均转换为 P0，原始文本见独立预期，必须独立保存并逐字符回显。
- E0 = T0 + 1800 秒。
- 支付位于 [T0,E0) 内，订单支付成功。
- P0 在 Asia/Shanghai 的结算日期为 2027-01-01。
- JVM、Linux、Docker、MySQL Global 的时区变化不得改变上述真实时间点及业务日期。

## 9. 证据要求

每个正式订单必须能够关联以下证据：

1. 实际 HTTP 方法、URL、请求 Header、原始 JSON Body、状态码、响应 Header 和原始响应 Body。
2. DTO 实际 Java 类型、OffsetDateTime 转 Instant 的值、业务层 Order 字段。
3. 实际 Mapper statement、SQL、参数类型和值、TypeHandler、JDBC bind/read 调用。
4. 事务提交记录、真实连接 ID、账号、驱动版本及实际 Driver 属性。
5. @@system_time_zone、@@global.time_zone、@@session.time_zone 和 MySQL 物理字段。
6. UTC 和 +08:00 两个独立 CLI Session 的实际查询结果。
7. HTTP GET 重新读取数据库后的完整 JSON 响应。
8. 前后 Git HEAD、工作树、输入哈希、环境版本、原始日志及归档哈希。

不能仅凭 HTTP 状态码、应用日志或 GET 与 POST 的字符串相等证明正确。必须分别核对独立时间预期、数据库物理值和 API 响应。

## 10. 正反面验证

正式正向矩阵中，所有输入均使用明确 offset、微秒对齐的固定值。

仅安排两个代表环境反例：
- 缺少 offset 的当地日期时间：HTTP 请求必须被拒绝，且不得执行业务 INSERT/UPDATE。
- 超出微秒精度的时间：HTTP 请求必须在任何业务 DML 前拒绝，数据库原记录不变。

必须记录原始 HTTP 请求、响应、异常类型及 SQL trace。缺少 offset 应在 DTO 绑定/解析阶段拒绝；超微秒精度应在业务 DML 前拒绝。不得将数据库报错当作正确的输入拒绝。

不重复 EXP-10 的完整业务反例，不重复 EXP-11 的统计反例。DST gap/fold、完整地区规则和复杂参数矩阵不纳入本实验。

## 11. 四维验收与正式标准

Coverage、Correctness、Consistency、Evidence Valid 必须独立判断。

| 标准 | 验收要求 |
|---|---|
| AC-EXP12-01 | 固定技术版本、镜像、Linux、Docker、MySQL、JVM、Driver 实际配置均有证据 |
| AC-EXP12-02 | 五种 JVM 时区均由独立进程运行；MySQL Global 三种取值均实际生效 |
| AC-EXP12-03 | K3 驱动属性及每个物理连接的 Session UTC 均实际核实 |
| AC-EXP12-04 | HTTP 请求真实经过 Spring MVC/Jackson，OffsetDateTime 正确转换为 Instant |
| AC-EXP12-05 | 严格微秒契约生效；原始文本无损写读及回显；非法输入在业务 DML 前拒绝 |
| AC-EXP12-06 | 三种数据库存储契约的真实物理值、DATE 和业务 Zone 均符合独立预期 |
| AC-EXP12-07 | B39 的 HTTP 请求、业务对象、SQL/绑定、提交和数据库实际值形成完整证据链 |
| AC-EXP12-08 | B40 的新 HTTP GET 实际读取数据库，Instant、LocalDate、业务 Zone 的 JSON 响应正确 |
| AC-EXP12-09 | 180 个 J/G/S/原始表示案例全部符合独立预期，等价业务值跨环境一致 |
| AC-EXP12-10 | 反例、归档自测、原始证据哈希、四维验证及资源清理符合预期 |
| AC-EXP12-11 | EXP-10/11 历史实现及归档保持不变；不扩大到 B41～B49 或最终规范 |

全部满足后才可在 RPT-12 中正式验收 B39、B40，OBJ-01-B 变为 40/49。机器工具的 PASS 不代表正式验收。

## 12. 实施路线

1. 用户审阅并确认本方案及独立预期。
2. AI 在 order-lab 增加独立 HTTP 入口、DTO、Mapper、exp12 DDL、测试及自动化工具；不修改历史入口。
3. AI 完成无数据库准备验证：Python 自测、Maven 构建/测试、依赖树、Jackson/Driver JAR 哈希、固定清单静态审查。
4. 用户在固定 VMware Ubuntu 环境执行无数据库准备验证并提供完整日志。
5. AI 修复问题并完成独立静态覆盖审查。
6. 用户执行单环境真实 MySQL 预演，覆盖三种存储契约。
7. AI 审查预演及容量，确认后执行完整 45 组合、180 案例。
8. 用户执行正式矩阵并提供原始 HTTP/SQL/CLI 日志、ZIP 和独立清理结果。
9. AI 独立复核四维、编写 RPT-12 并同步进度。

方案及独立预期已于 2026-12-14 确认。无数据库准备已通过；单环境预演选 JVM Asia/Shanghai、Global +08:00，三种存储×四种输入，覆盖 12 订单、36 正式路径请求；此预演不替代完整矩阵。

## 13. 明确限制

本实验只覆盖固定版本、固定平台、Linux UTC、Docker MySQL UTC、五种 JVM 默认时区、三种 MySQL Global、K3 Driver、三种既有存储契约和固定业务样本。应用 JVM 在 Linux 宿主机运行；不覆盖应用容器化部署。账户时区管理及浏览器显示不执行真实 UI 验证。实验结论不代表所有 MySQL/Connector/J 版本、操作系统、Docker 镜像、时区数据库或未来生产场景。
