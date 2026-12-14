# EXP-12 独立预期：HTTP API 时间传输与运行环境时区配置

状态：设计级独立预期已确认并冻结；不是实际输出或实验验收结果。
关联方案：[EXP-12](EXP-12-http-time-api.md)。
基准提交：8c4dcfc16481113c8e28955e3ec911a532d34457。

本文件中的所有预期均在真实 HTTP/MySQL 执行前固定。独立模型不得调用被测 Java DTO、Jackson、TypeHandler、Mapper 或 SQL 查询生成预期。

## 1. 独立语义模型

真实事件时间统一用 Instant 语义表达。Python 独立模型使用带 UTC 时区的 datetime 和整数微秒，不使用浮点 timestamp。

业务时区固定为 Asia/Shanghai。订单规则继承 EXP-10：
- 创建时间 T0。
- 过期时间 E0 = T0 + 1800 秒。
- 支付时间 P0 必须满足 T0 <= P0 < E0。
- 结算日期为 P0 在 Asia/Shanghai 下的 LocalDate。
- 已支付订单 settlement_date 非 NULL；本次没有未支付报表或统计实验。

Java 预期类型：
- HTTP 支付 DTO：String，边界解析为 OffsetDateTime。
- 领域事件时间：Instant。
- 结算日期：LocalDate。
- 订单业务时区：ZoneId。
- 数据库事件时间：三种既有存储契约之一。
- paid_at_original 保存原始文本；paidAt 原样回显，paidAtInstant 为规范化 UTC 时间点。

## 2. 固定样本及独立计算

| 名称 | 固定值 |
|---|---|
| T0 | 2026-12-31T17:30:00.123456Z |
| P0 | 2026-12-31T17:45:00.654321Z |
| E0 | 2026-12-31T18:00:00.123456Z |
| 支付 HTTP 输入 | 2027-01-01T01:45:00.654321+08:00 |
| 业务 ZoneId | Asia/Shanghai |
| 结算日期 | 2027-01-01 |
| 有效期 | 1800 秒 |

独立整数微秒：

| 值 | Epoch 微秒 |
|---|---:|
| T0 | 1798738200123456 |
| P0 | 1798739100654321 |
| E0 | 1798740000123456 |

四种原始输入均解析为 P0，同时必须逐字符保留：

| 变体 | 原始文本 |
|---|---|
| V01 | 2027-01-01T01:45:00.654321+08:00 |
| V02 | 2027-01-01T01:45:00.654321000+08:00 |
| V03 | 2026-12-31T17:45:00.654321Z |
| V04 | 2026-12-31T17:45:00.654321+00:00 |

原始文本不参与时间计算；V02 超出六位的小数全为零，精确微秒契约允许它。

## 3. 环境配置独立预期

正式矩阵包含 15 个 JVM/MySQL Global 环境组合：

| 维度 | 预期取值 |
|---|---|
| Linux 宿主机 | UTC，整个矩阵不变 |
| Docker MySQL 容器 TZ | UTC，整个矩阵不变 |
| MySQL System | UTC，整个矩阵不变 |
| JVM 默认时区 | UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata |
| MySQL Global | +00:00、+08:00、-05:00 |
| JDBC connectionTimeZone | UTC |
| forceConnectionTimeZoneToSession | true |
| preserveInstants | true |
| MySQL Session | UTC |

每个 J/G 组合必须由独立 JVM 进程执行。不得在一个 JVM 中动态修改 TimeZone 默认值来代替独立进程。

每个实际物理数据库连接都必须读取并保存：
- Connection ID；
- MySQL System、Global、Session 时区；
- Connector/J 实际 connectionTimeZone、forceConnectionTimeZoneToSession、preserveInstants；
- Driver 版本；
- SQL Mode；
- 实际 JVM 默认时区。

不能仅以启动参数、Docker Compose 或 JDBC URL 作为配置生效证据。

## 4. 45 组合、180 案例及业务请求基数

JVM 5 种 × MySQL Global 3 种 × 存储契约 3 种 = 45 个环境/存储组合；各乘四种原始文本，共 180 个独立业务案例。

每个 J/G 进程内执行 TS6、UTC DT6、BIGINT 三种存储，每种存储和输入变体使用唯一订单键。

| 项目 | 预期数量 |
|---|---:|
| 独立 JVM 进程 | 15 |
| JVM/Global 基础环境组合 | 15 |
| 存储契约/输入案例 | 180 |
| 成功创建请求 | 180 |
| 成功支付请求 | 180 |
| 成功 GET 请求 | 180 |
| 正式 HTTP 请求总数 | 540 |
| 每行 UTC/+08 CLI 物理观察 | 2 |
| CLI 物理观察总数 | 360 |

每个案例顺序固定：
1. 开始前确认物理表中不存在该订单键。
2. POST 创建，服务端固定 Clock 产生 T0，事务提交。
3. POST 支付，解析请求 OffsetDateTime 为 P0，业务计算结算日期，更新并提交。
4. 使用独立 UTC 和 +08 CLI Session 检查完整物理行。
5. GET 发起新的 HTTP 请求，必须实际 SELECT 数据库行。
6. 独立验证 HTTP 原始响应 JSON。

预期 Mapper 业务 SQL：180 INSERT、180 支付前 SELECT、180 UPDATE、180 GET SELECT。环境检查 SQL、连接检查及健康检查另计。实际执行数量必须由真实 trace 统计，不得以设计数量填充实际结果。

## 5. 三种存储契约的物理预期

### S01：TIMESTAMP(6)

| 字段 | UTC CLI Session | +08 CLI Session |
|---|---|---|
| created_at | 2026-12-31 17:30:00.123456 | 2027-01-01 01:30:00.123456 |
| expired_at | 2026-12-31 18:00:00.123456 | 2027-01-01 02:00:00.123456 |
| paid_at | 2026-12-31 17:45:00.654321 | 2027-01-01 01:45:00.654321 |
| settlement_date | 2027-01-01 | 2027-01-01 |
| business_time_zone | Asia/Shanghai | Asia/Shanghai |

TIMESTAMP 的两种 CLI 显示不同，但真实 Instant 和 epoch 微秒必须相同。

### S02：UTC DATETIME(6)

两个 CLI Session 下，created_at、expired_at、paid_at 的字段文本均为对应 UTC 日期时间。DATETIME 不因 Session 时区变化而转换；字段值按 UTC 编码解释。

### S03：BIGINT epoch 微秒

两个 CLI Session 下，事件字段均为相同整数：

| 字段 | 值 |
|---|---:|
| created_at | 1798738200123456 |
| expired_at | 1798740000123456 |
| paid_at | 1798739100654321 |

DATE 与 business_time_zone 三种契约均相同。两 CLI Session 中 paid_at_original 均等于该案例原始文本。

## 6. HTTP 响应独立预期

GET 必须从数据库重新读取。对每个 180 案例，HTTP JSON 业务字段应规范化为：

~~~json
{
  "orderId": "<该案例固定订单键>",
  "createdAt": "2026-12-31T17:30:00.123456Z",
  "expiredAt": "2026-12-31T18:00:00.123456Z",
  "paidAt": "<本案例原始时间文本>",
  "paidAtInstant": "2026-12-31T17:45:00.654321Z",
  "settlementDate": "2027-01-01",
  "businessTimeZone": "Asia/Shanghai"
}
~~~

orderId 和 paidAt 按案例不同；其余字段必须符合独立预期。

- createdAt、expiredAt、paidAt 必须是 JSON 字符串，不是数值时间戳。
- createdAt、expiredAt、paidAtInstant 使用 UTC Instant；paidAt 保留原始文本。
- settlementDate 是纯日期字符串。
- businessTimeZone 是 IANA ZoneId 字符串。
- paidAt 等于数据库 paid_at_original，且与对应请求文本逐字符相等。
- API 响应必须来自实际 Mapper SELECT，不得直接回显请求对象或使用缓存。

账户显示时区由客户端另行应用；本实验不比较浏览器渲染结果，也不将账户时区写入订单行。

## 7. HTTP 反例预期

只安排两个代表环境反例：

| 反例 | 输入 | 预期 | 数据库预期 |
|---|---|---|---|
| N01 缺失 offset | 2027-01-01T01:45:00.654321 | HTTP 400 或明确的参数校验错误 | 不发生业务 INSERT/UPDATE，原行不变 |
| N02 超微秒精度 | 2027-01-01T01:45:00.654321001+08:00 | HTTP 400 或明确的精度校验错误 | 不发生业务 INSERT/UPDATE，原行不变 |

必须记录原始 HTTP 请求、响应、异常类型及 SQL trace。N01 应在 DTO 绑定/解析阶段拒绝；N02 应在业务 DML 前拒绝。不得将数据库报错当作正确的输入拒绝。

## 8. 四维独立判断

### Coverage
- 15 个 JVM/Global 环境组合全部真实启动。
- 180 个 J/G/S/原始表示案例全部有 POST 创建、POST 支付、提交、双 CLI、GET。
- 所有环境及物理连接实际时区属性均有证据。
- 两个反例实际执行。

### Correctness
- String 请求解析为 OffsetDateTime 后转换为独立预期 P0；原始字符串单独检查。
- Java 领域值、实际 SQL 绑定和数据库物理值符合 T0/P0/E0。
- DATE 和业务 ZoneId 正确。
- GET JSON 每个字段符合独立预期。
- 非法请求没有业务 DML。

### Consistency
- 同一变体跨 45 组合原始文本相等；全部 180 案例规范化业务时间相等。
- TIMESTAMP 不同 CLI 显示按真实 Instant 归一化后相等。
- DATETIME 按 UTC 字段语义比较。
- BIGINT 按整数微秒比较。
- 语义相同但环境相关的诊断字段不参与业务结果相等比较。

### Evidence Valid
- HEAD、工作树、输入文件、JAR、镜像和归档哈希可核验。
- 原始 HTTP、SQL、参数绑定、事务、CLI、连接状态和响应记录齐全。
- 归档内计数可由原始事件重建，不能信任 summary。
- 只清理本次创建的资源，提供独立清理结果。

## 9. 最小验证器自测及归档变异预期

不复制 EXP-11 的大规模故障注入。至少覆盖以下五种：

| 变异 | 预期检测结果 |
|---|---|
| 删除一个正式 HTTP 请求或 GET 结果 | Coverage FAIL |
| 将实际 JVM/Session/Driver 时区证据改错 | Coverage FAIL；不得继续将该案例当作有效环境 |
| 单个数据库或响应时间值改错 | Correctness FAIL；相应等价组 Consistency FAIL |
| 将全部等价案例同步改成同一个错误时间 | Correctness FAIL，Consistency PASS |
| 原始字符串被规范化，即使 Instant 不变 | Correctness FAIL |
| 修改原始证据文件而不更新哈希 | Evidence Valid FAIL |

以上变异在归档副本执行，原始归档不变。语义变异重算副本哈希，哈希变异不重算。缺失证据不得被当作语义正确。

## 10. 正式验收边界

本预期只覆盖 B39、B40。即使 180 案例全部通过，也不能据此验收：
- B41 不同环境交叉写读；
- B42 多应用共享实例 Session 隔离；
- B43～B49 自动化综合验收；
- 应用运行于 Docker 容器内部的全部时区行为；
- 账户系统及浏览器时间选择器；
- 全部 DST gap/fold、未来时区规则及所有日期范围；
- 最终生产时间处理规范。

用户在方案审阅后确认本预期，才可将其冻结并据此生成机器 manifest。真实执行前不得从被测输出反推或修改独立值。
