# STD-03：HTTP API 时间传输

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 传输契约

| 规则 | 等级 | 要求 | 依据 |
|---|---|---|---|
| RULE-API-001 | MUST | API字段声明TM语义、空值、格式、精度及范围。 | F-A08，F-B13 |
| RULE-API-002 | SHOULD | 普通业务事件使用带偏移ISO 8601字符串。 | RPT-12/14 |
| RULE-API-003 | MUST | 字符串真实时间点必须有明确偏移（含Z）。 | RPT-12 |
| RULE-API-004 | SHOULD | 事件响应规范化为UTC ISO 8601。 | RPT-12/14 |
| RULE-API-005 | MUST | 整数时间戳明确单位、范围、客户端表示及精度。 | F-B03/09，工程契约 |
| RULE-API-006 | MUST | 不用JVM默认区补齐缺失的事件偏移。 | F-A08，RPT-12 |
| RULE-API-007 | MUST | 明确非法日期、超精度及DST歧义拒绝/处理策略。 | F-A05，F-B09/13 |
| RULE-API-008 | MUST | 业务日期、业务区、偏移与展示偏好不混淆。 | F-B10/13 |
| RULE-API-009 | MUST | 前后端精度契约一致，禁止静默损失。 | RPT-10/12 |

## 2. 推荐格式

| 语义 | JSON参考 | Java DTO |
|---|---|---|
| TM-01 请求 | "2027-01-01T01:45:00.654321+08:00" | OffsetDateTime |
| TM-01 响应 | "2026-12-31T17:45:00.654321Z" | Instant |
| TM-02 | "2027-03-15T09:00:00" + appointmentZone | LocalDateTime + ZoneId |
| TM-03 | "2027-01-01" | LocalDate |
| TM-04 | "09:00:00" | LocalTime |
| TM-05 | "PT30M" | Duration |
| TM-06 | "P1M" | Period |
| TM-07 | elapsedMillis: 125 | long/Duration |

真实时间点和业务DATE为EXP-12/14已验证契约；其他格式为按语义制定的参考选择，项目需实际验证序列化、解析及校验。

~~~java
record PaymentRequest(OffsetDateTime paidAt) {}
record PaymentResponse(Instant paidAt, LocalDate settlementDate) {}

Instant paid = request.paidAt().toInstant();
// 先按STD-06验证微秒及有效范围，再执行业务。
~~~

~~~yaml
spring:
  jackson:
    serialization:
      write-dates-as-timestamps: false
~~~

配置只是参考，必须通过实际Boot ObjectMapper、MVC/Jackson绑定和响应序列化验证；若需拒绝数字、无偏移、非规范日期或超约定小数位，配置严格解析/校验器。不要仅依赖Jackson默认宽松转换。允许0～6位小数秒（默认微秒契约），不要求永远固定六位；若需固定宽度另行明确格式并测试。

请求示例：
~~~json
{"paidAt":"2027-01-01T01:45:00.654321+08:00"}
~~~
响应示例：
~~~json
{"paidAt":"2026-12-31T17:45:00.654321Z","settlementDate":"2027-01-01"}
~~~

## 3. 整数时间戳与前端

MAY使用整数时间戳，如 createdAtEpochMillis: 1798738200123；这仅适用于毫秒契约，不能承诺微秒原样保留。JavaScript Number安全整数范围为±(2^53-1)，超范围使用十进制字符串或明确的大整数编码；禁止用普通Number承载任意long。浏览器Date通常为毫秒精度，保留微秒时需保留原字符串或采用支持精度的库。此处为工程兼容性注意点，不是本实验的浏览器验收结果。

## 4. 反例与验收

| 输入（TM-01） | 默认处理 |
|---|---|
| 2027-01-01T01:30:00 | 400，缺偏移 |
| 2027-02-30T09:00:00Z | 400，非法日期 |
| 2026-12-31T17:30:00.123456789Z | 400，超微秒 |
| 数字1798738200但未定义单位 | 拒绝，不猜测 |
| null | 按字段是否可空，不转epoch 0 |

预约若要确定instant，必须有明确ZoneId或业务定义的区；按STD-09处理gap/overlap。禁止用LocalDateTime解析真实事件后默认atZone(systemDefault)。

- [ ] 正负偏移及Z表达同一instant，真实HTTP请求响应一致。
- [ ] 逐字段实际精度、NULL、无效日期/偏移/超精度测试；错误不产生业务DML。
- [ ] 整数替代协议有明确单位并验证客户端精度。
- [ ] 验证服务端真实时间点、库值及HTTP响应的独立一致性。

证据：[RPT-03](../reports/RPT-03-spring-boot-time.md)、[RPT-12](../reports/RPT-12-http-time-api.md)、[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)。不宣称所有客户端、Jackson版本与ISO语法变体已验证。
