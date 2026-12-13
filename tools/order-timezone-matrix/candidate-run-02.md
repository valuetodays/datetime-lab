# EXP-10 第二次候选运行：DATE 参数显式映射缺失

## 原始运行

- 被测 HEAD `bc9e33363df4eee416bc6d10e84ae613ad827b0d`；归档 `20261213T113838Z-9758fbd2.zip`，SHA-256 `93f39dba615312d3f1a4680da2c35173adf99f2b013dfd290462d9685b957558`。AI 从上传 ZIP 重算一致；74 个 sealed 文件逐项哈希一致，163 输入哈希前后映射一致，原冻结 manifest SHA-256 不变。
- 用户真实运行 22 Python/5 Java 自测通过；execution=COMPLETE，约234.45秒。coverage=true，correctness=false，consistency=true，evidenceValid=true；fault-injection.json为空（正常路径未通过，未执行19类注入）。清理 NOT_ATTEMPTED，外部cleanup与封存记录一致，保留容器ID `854b8f991403769bbc46a00bca6abb3ae7b402bda087ba35c4d89cd97d6c9f09`。
- 全部1551检查点执行，1515 APP/JDBC/OP各一、1551 TX、3230 MAP（2175 SELECT、665 INSERT、387正常或日期反例pay、3 badPay）、36 DST、3012实际CLI行、3105核心过期断言。AI直接解码原始事件计数、核对新增DST及run前缀；本轮未重新独立计算全部业务字段，也未重放同源验收器。
- 36 DST实际证据分布：gap创建9(-18000,-14400,NULL)、gap支付9(-18000,-14400,-14400)、fold创建9(-14400,-18000,NULL)、fold支付9(-14400,-18000,-18000)。764个不同非空APP物理键全部以本次runId开头。

## 根因

1055条 issues 全部为 actual DATE parameter Handler。真实 MAP：665 insert、387 pay、3 badPay 的 settlement|DATE|org.apache.ibatis.type.UnknownTypeHandler；2175 SELECT resultMap 均为 LocalDateTypeHandler。真实委托绑定665次setNull/NULL、390次setObject/DATE。即 JDBC实际值未见该问题导致偏差，但写入 ParameterMapping 没有固定所要求的 Handler。XML 的 insert/pay/badPay 三契约九处仅声明 settlement,jdbcType=DATE；缺少明确 javaType/Handler，故静态参数映射实际为UnknownTypeHandler。不能以运行期动态分派的正确行为代替已冻结的显式映射断言。

## 修复及回归

九处参数改为 `#{settlement,javaType=java.time.LocalDate,jdbcType=DATE,typeHandler=org.apache.ibatis.type.LocalDateTypeHandler}`。不改验收器的映射断言、原1551清单或19类注入。新增 OrderMapperContractTest，使用 MybatisConfiguration+XMLMapperBuilder 在无数据库情况下解析实际XML，检查9条写语句各null/non-null的BoundSql参数和3条select resultMap；Java方法数由5增至6。仍须用户真实Maven/VM验证，AI无Maven未编译。保留失败原档，不重封、不覆盖。新增 recover_failed.py 只在用户显式执行并匹配失败ZIP SHA、封存哈希、容器完整ID及Compose标签时调用既有所有权清理；另存 recovery-cleanup JSON，原档不变。

本轮不能签发RPT-10。修复后清理本次失败保留资源，再在同一新HEAD执行完整candidate，提交新ZIP及cleanup。正式B31/49保持不变。
