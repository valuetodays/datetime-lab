# EXP-10 第一次候选运行独立证据审查

- 被测提交 `69a3e8db0d48e6f5c6743e737b6776d5bb78c342`，归档 `20261213T112302Z-5cca0136.zip`，SHA-256 `5458505af58ad405c4b73700a6ad1faf108ab6cf3f6cee3886b905fde1052264`。用户真实 VMware Ubuntu 运行，CANDIDATE_PASS，19 Python/5 Java 自测通过，清理OK。
- AI 独立重算ZIP及74项原始文件SHA-256；清单 SHA-256 `decf44b07ecc6c51c8ed90f5c85cd66497c62ff8f05f4dfd03221c07d8d440d7`；161项输入哈希前后映射一致，受控工作树干净，fullStatus仅本地归档增加。未逐个对161文件重下载核算。外部cleanup JSON与ZIP内部对象相同，容器/卷/网络不存在检查全部true。
- 原始2141条转录：201 command、277 open、277 close、1386 SQL；65批、65 JVM、38221 TRACE、4623 STATE、1551 TX、1515 OP/APP/JDBC各一、315 REJECT。独立脚本按已确认11固定场景重建45组预期并直接解析原始事件、65 TSV及SQL，未调用被测Java或仓库同源校验器：1551唯一键全部符合，3102双CLI观察（3012实际行、90预期无行），1035核心快照、3105核心过期布尔；495创建、315支付、135窗口拒绝、45重复拒绝、45无写检查；23核心等价组全部一致。全部36量化值按边界复算，135精度拒绝，99独立种子及18 DST订单实际快照符合。
- 基线及版本证据：Java 25.0.2+10-LTS tzdb2025b、MySQL 8.4.11、Maven3.9.11、Python3.12.3、固定依赖及驱动 JAR SHA；实际依赖树、JAR哈希命令、5个Surefire方法、DDL及账号权限。19 Python及17故障注入记录全部通过（ALL_RESULT 正确性FAIL、一致性PASS），AI未在本机重跑同源工具或独立制造故障副本。
- NEG01 实际连接1672/1674错配，应用原时间17:30Z，独立JDBC为次日06:30Z（+13h），正常保护及独立CLI无行；池污染1681同ID、S=-05且C=UTC，拒绝且CLI无行，淘汰后1683，恢复正确。NEG10 45同错结算2026-12-31且应用全部INVALID_SETTLEMENT。NEG08真实getLong=0/wasNull=true，原Order拒绝错误epoch0。原始记录未见业务预期偏差。执行至封存前约256.64秒，不含后续注入及清理。

## 未闭合的原方案要求（不是业务结果失败）

1. AC07：原方案§3明确要求实际 MappedStatement/BoundSql。首轮实际JDBC SQL/绑定/结果证据齐全，但无运行时MappedStatement ID、ParameterMapping/resultMap记录；静态XML不能代替。
2. AC08：独立预期§4要求保存实际业务区offset。首轮36个纽约快照真实instant、ZoneId、日期及1800秒均正确，但没有直接采集从重载对象计算的offset；独立数学复算不能冒充实际Java输出。
3. AC09/11：原方案§3要求物理键包含run/环境/场景标识。首轮全新独占m01及初始无行证明实际隔离，但物理主键只有环境/场景，未包含runId。需补齐字面契约，不能默认为已验收。

## 收尾修订及执行预期

保留本次CANDIDATE_PASS、原ZIP与被测提交；不降低验收标准，不改变1551个固定逻辑键或任何业务时间、日期、状态、计数和精度预期。每次执行使用既有runId前缀构造真实主键（可逆映射，逻辑清单不变），live/replay依据实际runId验证。新增StatementHandler.prepare拦截实际MappedStatement、BoundSql、ParameterMapping和resultMap，逐条对照真实委托SQL及Handler，预期3230条MAP（每次实际Mapper SQL一条）；36条DST事件从重载行计算created/expired/paid实际offset，gap -18000/-14400、fold -14400/-18000，未付NULL。保留17原有故障注入，增加MAPPING与DST_OFFSET两项针对真实证据的语义变异（coverage/evidenceValid/consistency为true，correctness为false）。新增3个Python自测。原五领域/Handler源码不修改。

AI仅静态审查新代码，未执行新版本Maven、Python或MySQL。最终同一HEAD重新运行 candidate，待真实ZIP、cleanup与独立复核通过后签发RPT-10。当前B32～35仍待正式验收，OBJ-01-B 31/49。
