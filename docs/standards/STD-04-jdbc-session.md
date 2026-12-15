# STD-04：JDBC 与 MySQL Session

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 连接契约

C = 驱动实际转换区；S = 真实MySQL Session区；J = JVM默认区；Global及System是服务端独立配置。正确业务契约不等于全环境UTC。

| 规则 | 等级 | 要求 | 依据 |
|---|---|---|---|
| RULE-JDBC-001 | MUST | 定义并实际检查驱动转换与Session契约；URL不是实际连接的唯一证据。 | F-B04/06/07 |
| RULE-JDBC-002 | SHOULD | 已测栈默认K3，见下方完整参数。 | F-B07 |
| RULE-JDBC-003 | MUST NOT | 应用不得以SET GLOBAL修复自身时间契约。 | F-B01/07 |
| RULE-JDBC-004 | MUST | 新建、重建、借用及业务SQL执行前保证实际连接满足契约；失配阻止相关业务SQL。 | F-B06/14 |
| RULE-JDBC-005 | MUST | 连接污染只能受控恢复并复查，或隔离/淘汰物理连接后重建。 | RPT-09/13 |
| RULE-JDBC-006 | MUST | 记录实际驱动、数据库、SQL Mode、协议、小数秒参数及账户权限；变化需验收。 | F-B04/09/16 |

## 2. 默认配置参考

正式K3矩阵使用下列参数（客户端PreparedStatement），其他协议及配置不能仅凭相同属性名继承完整业务验收。

~~~yaml
spring:
  datasource:
    url: "jdbc:mysql://db.example:3306/app?connectionTimeZone=UTC&forceConnectionTimeZoneToSession=true&preserveInstants=true&sendFractionalSeconds=true&useServerPrepStmts=false&autoReconnect=false"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"
~~~

部署连接安全、TLS、认证、超时由实际环境定义；示例无真实凭据。默认不强制Global为UTC；应用只需适当业务权限及自身Session控制能力。基线严格SQL Mode包含 STRICT_TRANS_TABLES、NO_ZERO_IN_DATE、NO_ZERO_DATE、ERROR_FOR_DIVISION_BY_ZERO、NO_ENGINE_SUBSTITUTION，正式业务使用ONLY_FULL_GROUP_BY，不启用TIME_TRUNCATE_FRACTIONAL。实际精度入口见STD-06，不靠SQL Mode弥补。

~~~sql
SELECT CONNECTION_ID(), @@server_uuid,
       @@session.time_zone, @@global.time_zone,
       @@system_time_zone, @@session.sql_mode;
~~~

此SQL只能证明当前连接的服务器状态，不能证明驱动实际转换区C。驱动属性、缓存及协议需通过当前Connector/J版本支持的诊断接口取证；参考正式实现 [Exp13SessionGuard](../../order-lab/src/main/java/io/github/valuetodays/datetime/ordercross/Exp13SessionGuard.java)。它检查实际状态、驱动属性、版本、模式、协议等；不要把实验固定版本 guard 原样用于不同版本却不验证。

## 3. 运行时控制

实现检查时应在即将执行相关业务的同一物理连接（如事务绑定连接）上获取状态并验证C/S。检查成功到业务SQL期间禁止其他代码改变Session或绕开保护；查询/写入/批处理使用的连接均须纳入。连接池初始化只覆盖创建时点，不能替代污染检查；生产检查频率及开销由实际架构验证，但不得弱化契约保证。失败回滚，隔离/驱逐失配物理连接，重新建立后验证，再由明确的重试和幂等策略处理业务。不要仅将逻辑Connection.close()当作物理驱逐。

反例：

~~~sql
-- 错误：应用发现自己的连接不符合契约后修改所有新连接的默认值。
SET GLOBAL time_zone = '+00:00';

-- 错误：驱动缓存为UTC的连接被手工改为-05:00后继续业务。
SET SESSION time_zone = '-05:00';
~~~

RPT-13/14错误Writer真实产生+5h偏移，正确读取者无法自动恢复。Global变化本身不是K3业务拒绝条件。连接污染检测拒绝不是修复已有历史错误数据。

## 4. 验收与依据

- [ ] 实测五JVM×三Global，应用实际Session为约定UTC，C匹配，Global不被业务修改。
- [ ] 独立CLI观察物理时间及微秒，识别同错往返。
- [ ] 同一连接污染、归还再借、正常拒绝且无DML、真实新物理连接恢复。
- [ ] 双应用会话隔离，另一连接不受影响；记录原/新连接ID。
- [ ] 配置、实际版本、驱动/协议/SQL Mode证据与声明一致。

证据：[RPT-06](../reports/RPT-06-mysql-native-time.md)、[RPT-08](../reports/RPT-08-jdbc-native-time.md)、[RPT-09](../reports/RPT-09-persistence-framework-time.md)、[RPT-13](../reports/RPT-13-cross-environment.md)、[RPT-14](../reports/RPT-14-integrated-timezone-acceptance.md)。未验证所有连接池、驱动版本及检查成本。
