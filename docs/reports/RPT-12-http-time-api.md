# RPT-12：HTTP API 时间传输与运行环境时区配置

验收日期：2026-12-14。EXP-12 指定范围正式通过，11/11 AC；B39、B40 已验收。OBJ-01-B 累计40/49（81.63%），总体目标仍未整体通过。

[方案](../experiments/EXP-12-http-time-api.md) / [独立预期](../experiments/EXP-12-http-time-api-expectations.md)。

## 1. 被测版本与证据

实际 HEAD 4eaae01e3888a2ff466f7e9b8f924764ffb90ae4，工作树干净。
归档 matrix-20261214T125728Z-9b7f6c03.zip，SHA-256 1641b931b3a331f8ff39f96917bd5dfc96940c7d4cfc9427a81d5d44f184fd98；33文件（32封存文件及哈希清单），解压1,202,238字节。
verify JSON SHA-256 37908992c11797490d999fc0d446fc8fd4dab115088753e407bb7d0c4f15f972；cleanup JSON SHA-256 1b335bfcf173c776fb4835f30279830d3d7d8cd0a52044d3c0fdf07832748c86。
冻结 manifest schemaVersion=2，SHA-256 82ca16da27f3db3cf27706d61adab781f6a63b597df14ccbd5065e31dabce868。AI重算上述哈希及32封存文件，核对67输入前后映射一致；原始归档由用户本地保留，不入库。

历史编译失败和180案例原始文本探索版的12案例预演保留，见[探索预演](../../tools/http-time-api-matrix/pilot-review.md)、[精简回归预演](../../tools/http-time-api-matrix/pilot-review-02.md)。最终版恢复用户确认的精简契约：不保存原始字符串，账户显示时区与订单业务时区分离；不开发账户或浏览器UI。

## 2. 实际环境与配置

VMware Ubuntu基线，Linux/MySQL Docker/MySQL System均UTC。MySQL 8.4.11固定镜像digest 0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364，Docker 29.5.2、Compose 5.1.4；Temurin 25.0.2+10-LTS、tzdb 2025b、Maven 3.9.11、Python 3.12.3、Java release21。Boot 3.5.16、MVC 6.2.19、Tomcat 10.1.55、Jackson databind/core/jsr310 2.21.4（annotations 2.21）、MyBatis/MyBatis-Plus 3.5.19、HikariCP 6.3.3、Connector/J 26.10.0。79个依赖JAR记录哈希，Connector/J记录值与既有基线一致。

| 维度 | 实际配置 |
|---|---|
| JVM | UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata |
| MySQL Global | +00:00、+08:00、-05:00 |
| JDBC K3 | connectionTimeZone=UTC、forceConnectionTimeZoneToSession=true、preserveInstants=true、sendFractionalSeconds=true、useServerPrepStmts=false |
| 应用 Session | +00:00 |
| 存储 | TIMESTAMP(6)、UTC DATETIME(6)、BIGINT epoch微秒；DATE；业务ZoneId文本 |

15个不同PID顺序启动/停止，生命周期无重叠，实际ENV全部匹配；正常SIGTERM退出码143。首个JVM启动至末个停止约47.97秒，不含构建、数据库准备和归档验证。136 STATE涉及15个应用物理连接，全部K3及Session正确；138个独立CLI连接与应用ID不同，全部指向同一server UUID。

## 3. 全量证据统计

| 项目 | 实际结果 |
|---|---:|
| JVM/Global | 15/15 |
| J/G/S订单 | 45/45 |
| HTTP创建/支付/GET | 45/45/45 |
| 非法HTTP | 2 |
| MAP/SQL/EXEC（各） | 180 |
| BIND / READ（含next/wasNull） | 495 / 810 |
| DTO / DOMAIN / DML | 45 / 135 / 90 |
| STATE / TX | 136 / 136 |
| COMMIT / ROLLBACK | 135 / 1 |
| CLI | 138（45不存在、90支付后双会话、3反例前后） |
| Python / Java | 11/11、22/22 |
| 封存哈希 / 输入前后映射 | 32/32、67/67 |

5份Surefire XML零失败、错误、跳过，Java含EXP-10 6、EXP-11显式6、EXP-12 10。AI独立解析137客户端与服务端HTTP、全部495绑定、810读取（含NULL/wasNull）、135领域值、180 Mapper/SQL及138 CLI，核对Handler、真实连接、事务和实际值。180 SQL为45 INSERT、45支付前SELECT、45 UPDATE、45 GET SELECT。没有仅以工具汇总替代原始证据。

## 4. 独立预期及实际业务结果

| 字段 | UTC Instant | Epoch微秒 |
|---|---|---:|
| createdAt | 2026-12-31T17:30:00.123456Z | 1798738200123456 |
| expiredAt | 2026-12-31T18:00:00.123456Z | 1798740000123456 |
| paidAt | 2026-12-31T17:45:00.654321Z | 1798739100654321 |

支付输入 2027-01-01T01:45:00.654321+08:00。AI独立以Python datetime及整数微秒计算；1800秒有效期、支付处于左闭右开区间、结算日期2027-01-01，45案例均符合。

| 支付字段存储 | CLI Session +00:00 | CLI Session +08:00 |
|---|---|---|
| TIMESTAMP(6) | 2026-12-31 17:45:00.654321 | 2027-01-01 01:45:00.654321 |
| UTC DATETIME(6) | 2026-12-31 17:45:00.654321 | 2026-12-31 17:45:00.654321 |
| BIGINT | 1798739100654321 | 1798739100654321 |

创建/过期同样符合预期；DATE均2027-01-01，订单ZoneId Asia/Shanghai。45个新GET实际SELECT后返回UTC Instant字符串、LocalDate字符串及业务ZoneId，仅订单ID变化；无paid_at_original列、无额外paidAtInstant字段。TIMESTAMP显示变化不等于真实时间点变化。

## 5. 反例、四维与清理

缺offset：Jackson绑定阶段HTTP400 INVALID_REQUEST，无业务事务。亚微秒精度：HTTP400 INVALID_ARGUMENT、业务层拒绝并回滚。两者无业务SQL/DML，CLI前后物理行不变。

MATRIX_PASS / VERIFY_PASS，四维PASS、错误数组为空。五项实际归档副本变异：

| 变异 | Coverage | Correctness | Consistency | Evidence Valid |
|---|---|---|---|---|
| missing-get | FAIL | PASS | FAIL | PASS |
| wrong-jvm | FAIL | PASS | PASS | PASS |
| one-wrong-response | PASS | FAIL | FAIL | PASS |
| all-wrong-response | PASS | FAIL | PASS | PASS |
| hash-tamper | PASS | PASS | PASS | FAIL |

缺失记录时Correctness PASS仅表示现存记录无错误，Coverage/Consistency FAIL阻止验收。全组同错时一致性不等于正确性。AI核对用户实际注入报告，未在AI环境重跑同源五项注入。独立cleanup JSON与归档一致，Global先恢复SYSTEM，仅本次拥有的m01容器、卷、网络删除，其他资源保留。

## 6. 正式验收

| AC | 结论 | 依据 |
|---|---|---|
| AC-EXP12-01 | PASS | 实际版本、镜像、宿主/容器及连接配置 |
| AC-EXP12-02 | PASS | 15 PID及生命周期、实际ENV/Global |
| AC-EXP12-03 | PASS | 136 STATE、15物理连接、K3/Session |
| AC-EXP12-04 | PASS | 45真实支付HTTP及OffsetDateTime→Instant |
| AC-EXP12-05 | PASS | 精确微秒及两非法输入拒绝 |
| AC-EXP12-06 | PASS | 90支付后双CLI、DATE/ZoneId |
| AC-EXP12-07 | PASS | HTTP写链路、90 DML、绑定、提交、CLI |
| AC-EXP12-08 | PASS | 45新GET、实际SELECT、读取及JSON |
| AC-EXP12-09 | PASS | 45/45独立预期及跨环境一致 |
| AC-EXP12-10 | PASS | 四维、5/5注入、封存哈希及cleanup |
| AC-EXP12-11 | PASS | 与EXP-11完成基线8c4dcfc比较71项历史源码/SQL/工具/报告方案Git blob均相同；仅B39/B40 |

## 7. 候选工程结论与限制

HTTP采用明确offset的ISO字符串、OffsetDateTime接收；领域真实事件及响应采用Instant；纯业务日期LocalDate/DATE；业务地区独立ZoneId。三种存储均可正确工作，不选择唯一优胜者。K3固定实际Session UTC；JVM默认时区和Global不必相同。Linux/MySQL Docker UTC是本轮控制条件，不是已证明必须配置UTC。账户显示时区是客户端偏好，订单业务区独立，不需要原始输入列。

AI独立核对用户原始运行证据、数学值及Git树，不在AI环境启动VMware/MySQL或重跑Maven/同源注入；没有原始JAR以重算其自身哈希，67输入核对前后映射及HEAD而非逐个从GitHub重算SHA-256。未重跑历史完整矩阵，只执行本次回归方法。未验证应用Docker镜像、Linux/Docker/System时区变化、浏览器UI、账户持久化、全DST及所有时间范围。B41/B42跨环境写读与多应用Session隔离留EXP-13；B43～49留EXP-14。OBJ-01-B及OBJ-01仍未整体通过，不提前制定最终规范。
