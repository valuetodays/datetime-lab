# EXP-11 order query timezone matrix

状态：第一阶段实现（正向查询及代表性切片），**不是正式候选版**。依据[方案](../../docs/experiments/EXP-11-order-time-query-statistics.md)与[独立预期](../../docs/experiments/EXP-11-order-time-query-statistics-expectations.md)。已完成部分与缺项见[覆盖审查](coverage-review.md)。

- model.py：独立整数微秒及Python日历模型；可确定性生成正向种子、查询、完整成员/COUNT与统计桶，固定NY/London DST锚点。逻辑清单与实际执行矩阵区分。
- orderquery：独立Spring Boot+MP入口，24条静态XML查询映射（三契约×四字段×成员/COUNT），隔离EXP-10扫描和XML资源；裸JDBC独立绑定冻结边界。
- engine.py / evidence.py / run.py：代表性正向切片，UTC JVM/+00 Global、三存储、独立SQL种子、双CLI、裸JDBC、Mapper、物理行/成员/COUNT、原始绑定、离线重放、所有权清理。该入口尚未经真实编译与VM执行。
- QueryContractChecks：5个显式运行的JUnit方法，不使用默认Surefire类名发现；原EXP-10的6个默认测试方法不改。Python自测独立。

## 当前可进行的无数据库检查

```bash
python3 tools/order-query-timezone-matrix/run.py selftest
python3 tools/order-query-timezone-matrix/run.py manifest
python3 tools/order-query-timezone-matrix/run.py manifest --slice
mvn -B -ntp -f order-lab/pom.xml -Dtest=QueryContractChecks test
```

manifest只输出当前正向设计级清单摘要及SHA-256；加 --full-json 输出可展开的数据，尚不是完整EXP-11冻结清单。实际切片入口 positive-slice --sha256 <已审查的切片清单哈希>，仅在用户和AI确认切片及哈希后执行；当前不要求用户启动数据库。即使成功仅SLICE_PASS，formalAcceptance=false，不能更新目标状态。verify-slice <原归档解压目录> 在同一被测HEAD离线复验。失败保留所有权资源及原始归档；不得手工清理其他运行或生产资源。没有candidate入口。

## 后续实施缺项

完整45组及225业务区实际执行、全部日/月/年桶实际聚合及独立关系复核、方案B MySQL地区时区转换/分组、原生精度与拒绝/ceil专项、补充真实应用写入、独立全行JDBC/Mapper种子读、完整真实NEG（含45组同错一致）、实际DST offset及gap/fold证据、归档故障注入与完整冻结清单尚未实现/核实。当前AI沙箱Java21、无Maven、无法解析github.com，未运行仓库Python/Java或MySQL；待实现收尾与静态审查后再交付正式VM候选入口。不得以切片代替验收。
