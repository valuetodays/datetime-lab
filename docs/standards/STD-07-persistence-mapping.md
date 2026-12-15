# STD-07：MyBatis / MyBatis-Plus 与 TypeHandler

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 映射契约

| 编号 | 等级 | 规则 | 依据 |
|---|---|---|---|
| RULE-MAP-001 | MUST | JavaType/JdbcType/列语义及真实Handler一致。 | F-B05 |
| RULE-MAP-002 | SHOULD | UTC DATETIME(6) 使用显式Instant Handler，UTC字段与Instant双向转换。 | RPT-09/10 |
| RULE-MAP-003 | MUST | NULL保留，整数读值使用wasNull等机制区分NULL/0。 | F-B09 |
| RULE-MAP-004 | MUST | 同一契约覆盖INSERT/UPDATE/SELECT、参数绑定、ResultMap、BaseMapper、Wrapper及实际使用的批处理。 | F-B05 |
| RULE-MAP-005 | MUST | 不以框架自动映射或同连接往返成功作为唯一证明，独立观察物理值。 | F-B04/05/14 |

| Java | DB | 绑定与读取参考 |
|---|---|---|
| Instant | UTC DATETIME(6) | UTC LocalDateTime，typed getObject |
| Instant | TIMESTAMP(6) | Timestamp.from / toInstant，符合K3 |
| Instant | BIGINT微秒 | 精确整数转换，getLong+wasNull |
| LocalDate | DATE | typed LocalDate |
| LocalDateTime | 当地 DATETIME | 原字段语义，不自动套UTC |

## 2. UTC DATETIME Handler示例

~~~java
// imports: java.sql.*, java.time.*,
// org.apache.ibatis.type.BaseTypeHandler, JdbcType
public final class UtcInstantTypeHandler
        extends BaseTypeHandler<Instant> {
    @Override
    public void setNonNullParameter(PreparedStatement ps, int i,
            Instant value, JdbcType jdbcType) throws SQLException {
        if (value.getNano() % 1_000 != 0) {
            throw new SQLException("sub-microsecond instant");
        }
        ps.setObject(i, LocalDateTime.ofInstant(value, ZoneOffset.UTC));
    }

    private static Instant decode(LocalDateTime value) {
        return value == null ? null : value.toInstant(ZoneOffset.UTC);
    }

    @Override
    public Instant getNullableResult(ResultSet rs, String name)
            throws SQLException {
        return decode(rs.getObject(name, LocalDateTime.class));
    }

    @Override
    public Instant getNullableResult(ResultSet rs, int index)
            throws SQLException {
        return decode(rs.getObject(index, LocalDateTime.class));
    }

    @Override
    public Instant getNullableResult(CallableStatement cs, int index)
            throws SQLException {
        return decode(cs.getObject(index, LocalDateTime.class));
    }
}
~~~

调用前仍需校验列范围、业务精度及STD-04连接契约。以上为参考片段，非实验源码复制；实际SQL NULL绑定、CallableStatement路径及目标版本必须验证。

## 3. 显式映射参考

~~~xml
<resultMap id="orderTimes" type="com.example.Order">
    <id column="id" property="id"/>
    <result column="paid_at" property="paidAt"
            jdbcType="TIMESTAMP"
            typeHandler="com.example.UtcInstantTypeHandler"/>
</resultMap>
<update id="updatePaid">
    UPDATE orders
    SET paid_at = #{paidAt,jdbcType=TIMESTAMP,typeHandler=com.example.UtcInstantTypeHandler}
    WHERE id = #{id}
</update>
~~~

MyBatis的JdbcType.TIMESTAMP是JDBC类型标记，不是要求物理列为MySQL TIMESTAMP；示例物理列为UTC DATETIME。查询参数同样指定符合契约的Handler。以上SQL仅展示映射，不是完整并发安全支付更新实现。

~~~java
@TableName(value = "orders", autoResultMap = true)
class OrderEntity {
    @TableField(value = "paid_at", jdbcType = JdbcType.TIMESTAMP,
                typeHandler = UtcInstantTypeHandler.class)
    private Instant paidAt;
}
~~~

MP注解的适用范围须验证；自定义XML、Wrapper和批量路径不能仅凭注解推断采用相同Handler。不同物理时间契约并存时不要将Instant Handler全局注册为单一UTC DATETIME后误作用于TIMESTAMP或BIGINT。

## 4. 反例与验收

错误：对epoch微秒列调用getTimestamp或对无偏移UTC字段按系统区转换。错误：getLong得到0后不检查wasNull。正确：按具体字段契约绑定、读取并验证原始库值。

- [ ] 实际Mapper及绑定/读取API与所选Handler一致。
- [ ] 所有使用的写/读/过滤/批处理入口单独测试，检查真实SQL和参数。
- [ ] 独立CLI核对微秒、NULL、单位、实际Session和事务。
- [ ] 不同存储契约并存时映射互不覆盖。
- [ ] 连接污染按STD-04拒绝，无业务DML。

证据：[RPT-08](../reports/RPT-08-jdbc-native-time.md)、[RPT-09](../reports/RPT-09-persistence-framework-time.md)、[RPT-10](../reports/RPT-10-order-time-persistence.md)、[RPT-11](../reports/RPT-11-order-time-query-statistics.md)。不宣称所有MP Wrapper、CallableStatement或第三方Mapper已经验收。
