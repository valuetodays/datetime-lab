# STD-06：时间精度及转换规则

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 默认微秒契约

| 编号 | 等级 | 规则 | 依据 |
|---|---|---|---|
| RULE-PRE-001 | MUST | 每字段声明精度、合法范围、量化及非法输入策略。 | F-B09 |
| RULE-PRE-002 | SHOULD | 普通业务事件统一微秒；HTTP最多六位小数秒，DB fsp=6或epoch微秒。 | RPT-10/12/14 |
| RULE-PRE-003 | MUST | 在执行依赖精度的业务判定及DML前验证输入；不得隐式依赖驱动/DB舍入。 | F-B09 |
| RULE-PRE-004 | SHOULD | 外部超约定精度默认拒绝，自产时间在采样时显式规范化。 | RPT-10/12，工程默认 |
| RULE-PRE-005 | MUST | 整数单位、负epoch、溢出、NULL/0及支持范围明确。 | RPT-07/08/09 |
| RULE-PRE-006 | MUST | 查询边界与存储精度契约一致；变更量化策略须验证成员及业务截止。 | RPT-11 |

## 2. 参考实现

~~~java
static Instant requireMicros(Instant value) {
    Objects.requireNonNull(value, "instant");
    if (value.getNano() % 1_000 != 0) {
        throw new IllegalArgumentException("sub-microsecond precision");
    }
    return value;
}

Instant now = clock.instant().truncatedTo(ChronoUnit.MICROS);
Instant deadline = now.plus(Duration.ofMinutes(30));
~~~

若字段可空，在调用前显式处理NULL；还须检查业务和具体列的支持范围。API语法限制最多6位与语义对齐检查不同，例如7位末尾0可能精确对齐但仍不满足约定语法。自产截断是一项明确的工程策略，并不表示所有场景都可截断真实外部事件。

BIGINT微秒的可逆参考（使用BigInteger避免Long.MIN_VALUE附近乘法中间值溢出）：

~~~java
static long toEpochMicros(Instant value) {
    requireMicros(value);
    return BigInteger.valueOf(value.getEpochSecond())
        .multiply(BigInteger.valueOf(1_000_000L))
        .add(BigInteger.valueOf(value.getNano() / 1_000))
        .longValueExact();
}

static Instant fromEpochMicros(long micros) {
    return Instant.ofEpochSecond(
        Math.floorDiv(micros, 1_000_000L),
        Math.floorMod(micros, 1_000_000L) * 1_000L);
}
~~~

该参考算法是明确的精确整数实现，不是本轮新增编译测试。单位换算及溢出要有独立预期，禁止 double 浮点中转或先取毫秒丢失微秒。

## 3. 边界反例

截止 E=2026-12-31T18:00:00Z，输入 17:59:59.999999999Z：

| 策略 | 结果 |
|---|---|
| 严格微秒契约 | 拒绝超精度 |
| 显式截断 | 17:59:59.999999Z |
| 半入到微秒 | 18:00:00Z |

后两者可能改变支付是否到期，因此不能由DB隐式量化决定业务结果。按业务已批准的规则才允许替代方案。原始时间点若必须保留纳秒，需另设支持范围、API与存储方案并实测。

## 4. 验收与依据

- [ ] 微秒对齐、±1us、跨日/截止、亚微秒拒绝，拒绝前无业务DML。
- [ ] 秒/毫秒/微秒单位混用、负epoch、Long上下界及越界、NULL和0。
- [ ] 实际绑定、驱动/DB物理值、HTTP读取均保真。
- [ ] 半开查询边界采用严格精度，替代量化经过成员级验证。

证据：[RPT-07](../reports/RPT-07-mysql-field-types.md)、[RPT-08](../reports/RPT-08-jdbc-native-time.md)、[RPT-10](../reports/RPT-10-order-time-persistence.md)、[RPT-11](../reports/RPT-11-order-time-query-statistics.md)、[RPT-12](../reports/RPT-12-http-time-api.md)。并非所有类型具有相同范围；具体实现应测试，不以纳秒测量能力推导数据库纳秒存储能力。
