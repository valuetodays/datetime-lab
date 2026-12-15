# STD-01：时间语义与 Java 时间类型

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 时间语义分类

| 编号 | 语义 | 示例 | Java推荐 |
|---|---|---|---|
| TM-01 | 真实时间点 | 创建、支付、计划截止 | Instant |
| TM-02 | 当地日期时间 | 当地预约意图 | LocalDateTime，按需配ZoneId |
| TM-03 | 日历日期 | 生日、结算日 | LocalDate |
| TM-04 | 当地时刻 | 每日营业9点 | LocalTime |
| TM-05 | 固定时长 | 有效期30分钟 | Duration |
| TM-06 | 日历周期 | 下个月同一天 | Period |
| TM-07 | 实际经过时间 | 请求执行耗时 | 单调时钟差值 / Duration |

ZoneId表示地区规则，ZoneOffset表示偏移。OffsetDateTime可确定时间点及偏移；ZonedDateTime还保留地区规则关联。不能把固定偏移当作地区未来规则。

| 规则 | 等级 | 要求 | 依据 |
|---|---|---|---|
| RULE-SEM-001 | MUST | 先确定时间语义，再选类型；当地值不得无条件当作真实时间点。 | F-A02～07 |
| RULE-SEM-002 | MUST | Java、HTTP、SQL及数据库表示可不同，但业务语义保持一致。 | F-B08/10/13 |
| RULE-SEM-003 | SHOULD | 新领域模型按表使用java.time；旧Date/Calendar/Timestamp仅在明确兼容边界使用。 | F-A02，F-B05/09 |
| RULE-SEM-004 | MUST | 固定时长与自然日历周期区分，月末调整、DST歧义应有业务规则。 | F-A04/05/06 |
| RULE-SEM-005 | MUST | 区分计划截止、真实发生时间及缺失值，不以epoch 0代替NULL。 | F-B09/10 |

## 2. 正确示例

~~~java
record OrderTimes(
    Instant createdAt,
    Instant expiresAt,
    Instant paidAt,           // 未支付为 null
    LocalDate settlementDate,  // 未结算为 null
    ZoneId businessZone
) {}

Instant expires = createdAt.plus(Duration.ofMinutes(30));
LocalDate settlement = paidAt.atZone(businessZone).toLocalDate();
~~~

结算示例假定业务按支付当地日期结算；工作日顺延或清算批次等规则由业务明确。

~~~java
Instant after24Hours = instant.plus(Duration.ofHours(24));
ZonedDateTime tomorrow = instant.atZone(zone).plusDays(1);
LocalDate nextMonth = date.plusMonths(1);
~~~

三个表达式分别是固定时长、地区日历、日历月份，不可相互替换。plusDays/plusMonths的默认歧义及月末策略必须符合需求。

## 3. 反例

~~~java
LocalDateTime paidAt = LocalDateTime.now();
Instant event = paidAt.atZone(ZoneId.systemDefault()).toInstant();
long monthMillis = 30L * 24 * 60 * 60 * 1000;
~~~

这些表达式若用于真实事件或自然月业务，会引入隐式环境解释或错误固定长度。LocalDateTime本身并非错误类型；错误在于未声明语义、区或转换策略。

## 4. 验收与依据

- [ ] 对每个时间字段填写TM分类及对应跨层契约。
- [ ] 验证同一instant在不同地区表示时语义不变。
- [ ] 验证日历/固定时长、月末、DST、NULL与0反例。
- [ ] 传统类型转换检查精度和类型范围。

证据：[RPT-01](../reports/RPT-01-java-native-time.md)、[RPT-02](../reports/RPT-02-java-business-time.md)、[RPT-04](../reports/RPT-04-java-time-boundaries.md)、[RPT-10](../reports/RPT-10-order-time-persistence.md)。新示例为参考片段，不是本轮新增实测；不外推所有日期和时区。
