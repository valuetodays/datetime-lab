# STD-02：Clock 与业务时区

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 规则

| 编号 | 等级 | 规则 | 依据 |
|---|---|---|---|
| RULE-CLK-001 | MUST | 核心业务当前时间可替换、可测试；外部事件时间与本地接收时间分开。 | F-A03 |
| RULE-CLK-002 | SHOULD | Spring Boot注入Clock，默认Clock.systemUTC()。 | F-A03，工程默认 |
| RULE-CLK-003 | MUST | 同一事件要求一致的字段使用同一次规范化采样。 | F-A03，F-B09/10 |
| RULE-CLK-004 | MUST | 业务ZoneId具有明确来源；无有效配置时不得隐式回退环境区。 | F-A03/04 |
| RULE-CLK-005 | MUST | 业务结果不得隐式依赖JVM默认区。 | F-A01 |
| RULE-CLK-006 | MUST | 业务区与用户显示偏好独立；展示不得改写事件时间或已确定业务日期。 | F-B10/13 |
| RULE-CLK-007 | MUST | 程序执行耗时采用单调时钟，不以墙上时钟差值代替。 | F-A06，F-B16 |
| RULE-CLK-008 | SHOULD | 明确历史订单的业务时区归属及配置变更策略。 | 工程决策，F-B10 |

## 2. 实现参考

~~~java
@Configuration
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}

@Service
class OrderService {
    private final Clock clock;

    OrderService(Clock clock) {
        this.clock = clock;
    }

    Instant newCreatedAt() {
        return clock.instant().truncatedTo(ChronoUnit.MICROS);
    }
}
~~~

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-12-31T17:30:00.123456Z"),
    ZoneOffset.UTC);
Instant now = clock.instant().truncatedTo(ChronoUnit.MICROS);
Instant createdAt = now;
Instant expiresAt = now.plus(Duration.ofMinutes(30));
LocalDate date = now.atZone(ZoneId.of("Asia/Shanghai")).toLocalDate();
// 2027-01-01
~~~

Clock的zone不等于业务区，systemUTC不修改JVM默认区。Clock只提供系统时间来源，不能保证时钟同步或分布式事件顺序。收到支付渠道可信时间时按业务契约保留其事件时刻，而非统一替换成接收时间。

| 来源 | 用途 |
|---|---|
| 系统/租户/订单明确配置 | 业务区，需确定优先级 |
| 用户偏好 | 展示区，不决定结算 |
| JVM/OS/容器默认区 | 诊断或明确环境展示 |
| Clock.instant() | 应用自身事件时间 |

历史归属可以保存订单ZoneId及必要的业务规则版本/已确定业务日期；业务区变更需单独设计，未专项验证动态修改全过程。

~~~java
long start = System.nanoTime();
try {
    executeTask();
} finally {
    Duration elapsed = Duration.ofNanos(System.nanoTime() - start);
    recordElapsed(elapsed);
}
~~~

nanoTime只用于同一JVM的相对经过时间，绝对值不可作为时间戳、跨进程比较或持久化事件时间。

## 3. 错误示例

~~~java
LocalDate settlement = LocalDate.now(); // 隐式环境区
Instant created = clock.instant();
Instant expires = clock.instant().plusSeconds(1800); // 两次采样
long elapsed = System.currentTimeMillis() - startMillis; // 非单调
~~~

## 4. 验收与依据

- [ ] Clock.fixed下创建、过期及结算边界可重现。
- [ ] 同一事件采样一次并按STD-06统一精度。
- [ ] 五JVM区下业务日相同，显示偏好变化不修改业务值。
- [ ] 显式业务区无效时拒绝，不回退systemDefault；验证配置变更策略。

证据：[RPT-02](../reports/RPT-02-java-business-time.md)、[RPT-04](../reports/RPT-04-java-time-boundaries.md)、[RPT-10](../reports/RPT-10-order-time-persistence.md)、[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)。未验证系统时钟回拨下整个业务系统的行为。
