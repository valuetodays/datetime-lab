# EXP-11 order query timezone matrix

状态：第三阶段实现（正向矩阵、APP/精度/连接及实际错误查询专项），**不是正式候选版**。依据[方案](../../docs/experiments/EXP-11-order-time-query-statistics.md)和[独立预期](../../docs/experiments/EXP-11-order-time-query-statistics-expectations.md)。剩余缺项见[覆盖审查](coverage-review.md)。

- model.py：独立正向种子、范围、成员/COUNT、统计桶与DST锚点；APP/PREC纳入矩阵，固定精度用例及额外跨午夜样本。
- orderquery：隔离Spring Boot/MP查询入口、24条显式查询映射；QuerySeedMapper独立写入及全行映射，QuerySpecialMain实际创建/支付/提交、池连接更换、Mapper/JDBC全行读取、严格拒绝、ceil/floor/round真实查询、污染保护与隔离TS错误查询。
- QueryReport：Java按日历独立枚举最终报表桶，从实际查询结果组装，包括空桶，输出顺序、COUNT、物理成员摘要、总数与分区关系；Python分别核验每桶及总量。
- matrix.py：15个基础环境、三存储，5业务区；每组实际SQL种子提交（APP不由CLI代写）、专项独立JVM、正向查询JVM、CLI双会话全行/成员/COUNT、四角色实际桶关系；失败组不删除，正常已完成组可清理本组命名空间。
- grouping.py：方案B独立UTC CLI，数据库CONVERT_TZ/DATE、GROUP BY、独立成员及总数，完整转换与NULL诊断；BIGINT整数微秒转换；实际地区规则预检，不修改时区表。
- negatives.py/specials.py：错误时区、闭区间、最后一秒、固定日/月/年长度、单位、错误字段、DST折叠去重、遗漏非空桶、隔离错误结算日期及回滚、实际严格拒绝及量化，45组同数错成员。正式候选前需冻结全部专项/反例逐键清单并独立核对具体覆盖。
- run.py：预审哈希门槛、逐事件重放、流式哈希、安全清理，仍无candidate入口。单环境Java stdout及全行Trace可能较大，正式候选前需分块/容量审查。

## 当前无数据库检查命令（非正式交付）

```bash
python3 tools/order-query-timezone-matrix/run.py selftest
python3 tools/order-query-timezone-matrix/run.py manifest --matrix
mvn -B -ntp -f order-lab/pom.xml -Dtest=QueryContractChecks test
```

manifest摘要提供当前正向及专项设计清单数量和SHA-256，--matrix --full-json可输出对应JSON；不是最终完整冻结manifest。当前不要求用户启动数据库。positive-slice/positive-matrix --sha256 <预审对应清单哈希> 仅在共同确认后使用，成功只SLICE_PASS/POSITIVE_PASS，formalAcceptance=false。verify-slice/verify-matrix <原归档解压目录> 在同一被测HEAD重放；失败保留该组数据库资源，之前完成组可能已清理，失败ZIP及外置cleanup记录不得丢弃。

## 后续

完整逐键预期与故障目标、实际归档变异、独立校验器自测、来源哈希与环境/事务/拒绝证据全面审查、证据容量及失败恢复清理、固定清单审查与冻结，之后才开放正式候选入口。AI沙箱已再次确认Java21、Python3.13.5、无Maven，直接GitHub DNS失败；仓库Python/Java/MySQL均未实际执行。不得以当前代码或切片代替B36～38验收。
