# STD-08：时间范围查询及业务统计

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 查询与统计规则

| 编号 | 等级 | 规则 | 依据 |
|---|---|---|---|
| RULE-QRY-001 | MUST | 相邻时间区间采用[start,end)，禁止用BETWEEN划分相邻桶。 | F-A04，F-B11 |
| RULE-QRY-002 | MUST | 业务自然日/月/年由明确ZoneId及日历规则生成，不用固定24h/30d/365d替代。 | F-A04 |
| RULE-QRY-003 | SHOULD | 普通范围查询由应用计算边界，经对应Handler绑定，DB执行列范围。 | RPT-11，工程默认 |
| RULE-QRY-004 | MAY | SQL显式地区转换分组，须验证时区表/规则、Session、精度和实际SQL。 | F-B12 |
| RULE-QRY-005 | MUST | 边界精度、反向/空区间、NULL及相同时间不同ID处理明确。 | F-B09/11 |
| RULE-QRY-006 | MUST | 验收统计成员及COUNT、桶顺序/互斥/完整并集，必要零桶显式表示。 | F-B11/15 |
| RULE-QRY-007 | MUST | 业务DATE直接按其日历语义查询；计划截止不等于已过期。 | F-B10/11 |

## 2. 正确示例

~~~java
Instant start = date.atStartOfDay(businessZone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(businessZone).toInstant();
~~~

对于自然月取YearMonth.atDay(1)及plusMonths(1).atDay(1)，自然年取当地年初及下一年年初，再转换两个边界。地区规则可能使自然日非24小时；特殊跳日/歧义按业务规则与实际支持范围验证。

~~~sql
-- :start/:end为概念参数，实际通过Mapper/PreparedStatement绑定
SELECT id FROM orders
WHERE paid_at >= :start AND paid_at < :end;

SELECT COUNT(*) FROM orders
WHERE paid_at >= :start AND paid_at < :end;
~~~

同一契约下绑定两个边界，不能将Instant按默认环境转成字符串。UTC DATETIME使用UTC字段，TS用受控Timestamp绑定，BIGINT用微秒。DATE结算日查询直接使用LocalDate/DATE半开范围，不需要再把DATE解释为instant。

日报示例：Asia/Shanghai业务2027-01-01对应 UTC [2026-12-31T16:00:00Z, 2027-01-01T16:00:00Z)。UTC自然日不是该业务日。

## 3. 报表与边界

定义指标使用的时间字段（创建、支付、计划截止、结算日期等），及过滤状态、聚合粒度。对约定区间生成完整桶，零桶补齐仅在确认无成员时为0；验证总集合与桶并集一致、不交叠、不丢失重复时刻不同ID。COUNT不是唯一真值。起止相同为空集合；反向、NULL、非对齐端点默认拒绝。paid_at NULL不命中时间范围；不能将其转换为epoch 0。过期判断还必须考虑状态及明确截止边界，例如未付且now不早于expiresAt。

错误：
~~~sql
WHERE paid_at BETWEEN :start AND :end
~~~
相邻两个闭区间会重复统计边界上的事件。

应用区间与SQL显式CONVERT_TZ/DATE/GROUP BY两种路径在RPT-11指定样本已通过；选择SQL路径时须确认MySQL地区时区数据存在、规则与业务一致，以及BIGINT整数转换无浮点/隐式舍入。索引和性能需要项目实测。

## 4. 验收与依据

- [ ] 区间边界±1us、相等空区间、非法反向/NULL、重复时刻不同ID。
- [ ] 业务跨日/月/年、闰年及DST 23/25小时日、非整小时区。
- [ ] 月/年完整桶、空桶、成员及COUNT；相邻BETWEEN反例。
- [ ] CLI/实际SQL/绑定参数与独立预期一致。
- [ ] SQL地区分组如采用，地区表与规则实测；真实数据索引/性能另测。

证据：[RPT-04](../reports/RPT-04-java-time-boundaries.md)、[RPT-11](../reports/RPT-11-order-time-query-statistics.md)、[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)。报告验证正确性，不提供性能排名。
