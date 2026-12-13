# EXP-11 order query timezone matrix

状态：第二阶段实现（完整正向矩阵及独立数据库分组路径），**不是正式候选版**。依据[方案](../../docs/experiments/EXP-11-order-time-query-statistics.md)和[独立预期](../../docs/experiments/EXP-11-order-time-query-statistics-expectations.md)。剩余缺项见[覆盖审查](coverage-review.md)。

- model.py：确定性生成正向种子、范围、完整成员/COUNT及统计桶；明确区分显式报表与子桶，独立固定DST锚点。
- orderquery：隔离的Spring Boot/MP、24条静态XML查询映射，应用业务日历真实边界/offset证据及裸JDBC独立绑定。
- engine.py：代表切片。matrix.py：15个基础环境，每环境独立JVM/连接池，三契约，全部正向CAL/RANGE/SPARSE/MIX/SAMECOUNT；APP及PREC明确排除，留独立专项。UTC/+08 CLI批量UNION ALL保留每个独立实际成员和COUNT；4角色实际桶并集/互斥/总数及45组合比较。各组种子具有run/J/G/S命名空间，真实全行前后观察；完整观察后仅删除该组自己的种子，再进行下一组。失败资源保留，但之前已观察归档的组可能已删除其种子，不能声称保留所有物理行。
- grouping.py：方案B独立UTC CLI查询，数据库CONVERT_TZ/DATE及GROUP BY，微秒整数拆分，不使用应用Instant边界作为唯一过滤。完整转换、NULL诊断、稀疏结果、成员及独立总数；Python比较工具按日历补零并复核，不将其冒充Java最终报表API。m01实际地区规则预检、转移规则原始输出及容器TZif哈希入档；若不匹配停止，不改时区表。
- run.py：正向模式自测、原始转录、冻结前清单预览、逐事件离线重放、流式哈希及所有权清理。尚未实跑；每环境的单个Java stdout仍可能较大，需在正式候选开放前评估分块证据与归档体积。

## 无数据库检查命令（当前非正式交付）

```bash
python3 tools/order-query-timezone-matrix/run.py selftest
python3 tools/order-query-timezone-matrix/run.py manifest
python3 tools/order-query-timezone-matrix/run.py manifest --matrix
python3 tools/order-query-timezone-matrix/run.py manifest --slice
mvn -B -ntp -f order-lab/pom.xml -Dtest=QueryContractChecks test
```

manifest摘要提供当前正向设计清单数量和SHA-256；加 --full-json 输出完整对应模式JSON，尚不是EXP-11最终冻结清单。显式运行 positive-slice/positive-matrix --sha256 <已审查的对应清单哈希> 前必须由用户及AI确认该清单，当前不要求用户启动数据库。成功仅SLICE_PASS/POSITIVE_PASS，formalAcceptance=false。verify-slice/verify-matrix <原归档解压目录> 在同一被测HEAD离线复验。无candidate入口。失败资源保留并输出所有权信息，不手工清理其他运行或生产资源。

下一阶段：APP实际写入及独立JDBC/Mapper全行读、实际拒绝与ceil/错误量化、错误路径及45组同错一致、Java业务报表桶组装补零直接证据、连接保护/事务及来源审查、全归档故障注入、最终完整清单审查与冻结。当前沙箱GitHub DNS失败、Java21、无Maven，未执行仓库Python/Java/MySQL。不得以正向矩阵或切片代替正式验收。
