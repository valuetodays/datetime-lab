# STD-05：数据库时间字段选型

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 默认选型及可选契约

| 规则 | 等级 | 要求 | 依据 |
|---|---|---|---|
| RULE-DB-001 | MUST | 每列明确业务语义、表示、精度、范围、NULL及映射。 | F-B03/08/09 |
| RULE-DB-002 | SHOULD | 普通新业务事件默认UTC DATETIME(6)。 | 工程默认，依据RPT-07/10/14 |
| RULE-DB-003 | MAY | 按实际范围及契约采用TIMESTAMP(6)或BIGINT epoch微秒。 | RPT-10/13/14 |
| RULE-DB-004 | MUST | DATETIME事件列仅按声明的UTC字段契约写读；当地列另行定义。 | F-B03/08 |
| RULE-DB-005 | MUST | TIMESTAMP验证实际Session/驱动转换与有效范围；BIGINT明确单位、溢出、NULL。 | F-B03/04/08/09 |
| RULE-DB-006 | MUST | 业务日期独立DATE，不能从任意展示时间推断。 | F-B10 |
| RULE-DB-007 | MUST | 数据库生成时间、默认值和ON UPDATE显式评审及实际验证。 | F-B02 |
| RULE-DB-008 | MUST | 迁移先识别旧语义及物理值、对账，禁止盲目改时区或列类型。 | F-B14，工程迁移流程 |

| 候选 | 语义及条件 |
|---|---|
| UTC DATETIME(6) | 默认推荐：保存UTC当地字段，以显式UTC还原Instant；可读性与范围是工程选型理由，不是性能结论。 |
| TIMESTAMP(6) | Session解释及显示，需匹配转换；必须核查2038边界和业务支持范围。 |
| BIGINT | 明确epoch微秒、带符号整数、负值/溢出、NULL、查询及可读性。 |

三种在指定45组合均通过；无吞吐、索引及真实迁移成本排名。RPT-07确认TIMESTAMP(0)秒级边界1970-01-01 00:00:01Z～2038-01-19 03:14:07Z；不能据此直接假定所有fsp边界细节相同，项目须检查实际列精度的合法端点。

## 2. DDL示例

~~~sql
CREATE TABLE orders (
    id BIGINT NOT NULL PRIMARY KEY,
    created_at DATETIME(6) NOT NULL COMMENT 'UTC event instant',
    expires_at DATETIME(6) NOT NULL COMMENT 'UTC planned deadline',
    paid_at DATETIME(6) NULL COMMENT 'UTC payment instant',
    settlement_date DATE NULL COMMENT 'Business settlement date',
    business_zone VARCHAR(64) NOT NULL COMMENT 'IANA region zone ID'
);
~~~

字段命名、注释和Handler共同定义UTC，不是DATETIME本身保存时区。UTC字段不得混入当地字段。选择其他契约时仅在独立设计中使用对应列（如 paid_at TIMESTAMP(6) 或 paid_at_epoch_micros BIGINT），不要为同一事件无理由同时存三份。

| 其他语义 | 推荐 |
|---|---|
| TM-02 当地预约 | DATETIME(6) + 地区区及必要消歧信息 |
| TM-03 | DATE |
| TM-04 | TIME，应用/数据库约束合法日内时刻 |
| TM-05 | BIGINT明确单位（如 validity_seconds） |
| 地区时区 | VARCHAR，合法ZoneId验证 |

MySQL TIME允许负值和超过24h，不能无条件映射LocalTime。实际经过时间TM-07若需保存，仅保存已计算的时长与单位，而非nanoTime绝对值。

## 3. 时间生成及反例

业务事件默认应用Clock生成后显式传入，便于同一采样、测试和精度控制。数据库生成时间MAY采用，但须确认生成方权威、函数与列的转换、真实Session、精度、默认值/更新路径以及事务语义；由实际CLI与独立读者验证。不能认为UTC_TIMESTAMP写任意TIMESTAMP都自动正确，或认为CURRENT_TIMESTAMP写任意DATETIME都保存UTC。避免无意ON UPDATE改变创建时间。

错误：存量列created_at是上海当地字段，直接改Handler为UTC或批量减8小时却无历史写入证据。正确：先确认每批记录写入语义、偏移及历史规则，执行STD-00迁移流程。

## 4. 验收与依据

- [ ] 所有时间字段契约与DDL、Handler、API一致。
- [ ] 实际NULL/0、微秒、范围、跨Session物理值及独立读回正确。
- [ ] 明确createdAt不被更新、paidAt缺失及结算日期规则。
- [ ] 若使用默认值/ON UPDATE，真实DML与独立读者验证。
- [ ] 存量迁移有原始证据、备份/回滚、对账。

证据：[RPT-06](../reports/RPT-06-mysql-native-time.md)、[RPT-07](../reports/RPT-07-mysql-field-types.md)、[RPT-09](../reports/RPT-09-persistence-framework-time.md)、[RPT-10](../reports/RPT-10-order-time-persistence.md)、[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)。实际生产迁移和性能未验收。
