# EXP-09 定向收尾补证（AC02/04/09/15）

## 1. 范围与状态

2026-12-13，用户确认继续完成 [第二次运行证据审查](candidate-run-02.md) 列明的四项缺口。核心及补充版 f2c2038f78dd8824aff1b0a9af72b38b3053ca12 已同提交真实通过。此前证据原样保留，不把旧运行归档改绑到新提交。本次不重做设计，不扩大 B25～31，不新增非典型DST/gap目标；原 AC、原矩阵与测试判定不降级。以下是执行前冻结的预期，尚非运行结论。

## 2. 固定输入和独立预期

| 缺口 | 定向探针 | 预期及证据 |
|---|---|---|
| AC02 R02 | UTC JVM，K3，util.Date 输入 T1，显式 jdbcType DATE/TIME，两个独立协议 | DateOnlyTypeHandler 实际 setDate/getDate，库 DATE=2026-12-31，读 util.Date 00:00Z；TimeOnlyTypeHandler 实际 setTime/getTime，库 TIME=17:30:00.000000，读 util.Date 1970-01-01T17:30:00Z。非目标列 NULL；legacy 时间点仅限定本 UTC 组合，不当作可移植契约。 |
| AC02 R03/R04 | 独立工厂仅 Instant+TIMESTAMP 注册 CalendarInstant；显式 DATE hint 与 TIMESTAMP hint 均写真实 TS6 | DATE hint 仍默认 InstantTypeHandler，实际 setTimestamp/getTimestamp 无 Calendar，真实 BindValue TIMESTAMP；TIMESTAMP 精确命中 CalendarInstant，实际 UTC Calendar overload。两个路径真实 epoch=1798738200，Java instant=T1；映射中的 JDBC 类型、实际 Handler、API、实际 bind 分别记录。 |
| AC04 MP10 | 独立 CLI seed，UTC/+00 与 Shanghai/-05，K3，真实 XML SELECT resultType 与 resultMap | normal 自动 TS 字段正确；automatic 同 seed 含 epoch_ms BIGINT，默认 Instant 读取 getTimestamp 导致 22018，必须有具体列和实际异常调用；已有 XML 显式 ResultMap 正确 getLong 和 typed getObject(LocalDateTime.class)，还原 T1。自动错误不能靠伪造异常或 BaseMapper 替代。 |
| AC09 LC02 | Shanghai/-05，K3，size1，Session污染为-05、marker changed，逻辑关闭/再借同ID | 写 T1，原物理连接读回 T1；独立非池化 UTC JDBC 连接读同一行实际 2026-12-31T22:30:00Z，CLI epoch=1798756200。确认 C=UTC/S=-05、marker保持，独立读者物理ID不同。 |
| AC15 协议 | client/server 独立连接，每组4真实写+4真实读；禁用 prepared cache，禁止不支持时模拟服务端 | 真实语句类分别 ClientPreparedStatement/ServerPreparedStatement；同连接 SHOW SESSION STATUS 的 Com_stmt_prepare/execute/close 前后差值分别 0/0/0 与 8/8/8，所有读写值/SQL列一致。计数以 Statement 采集，不计入被测 PreparedStatement；不以配置推断协议。 |
| AC15 生命周期配对 | softEvict 与真实连接终止，各 trace/plain 两独立池，共4场景；同一污染行独立读；替换后再写/读 | 真实旧ID先存在、poll最多30次/100ms观察退出、新ID不同、marker initial、C/S恢复UTC，独立UTC JDBC与双CLI均回到 E。终止仅由同受限实验账号独立连接操作本次池自身获取的ID，记录 KILL 与旧连接实际错误；此前75组管理员 KILL 证据仍有效。两种机制内 trace/plain 值及生命周期顺序一致，不要求不同池物理ID相同。 |

## 3. 数量与自动验证

- 5个独立 JVM 批次：2协议、2 XML 环境、1池化批次（含4场景）。
- 8 Native 写行+8读；2独立 XML seed + 6查询（4成功、2预期拒绝）；8池化写行+8原池读+8独立UTC JDBC读。
- 共18数据库行键（8+2+8），36条独立双 Session CLI 观察；4新增 Python 模型单测，原29保留，原Java 13测试保留。
- 6归档副本定向注入：MISSING_MAPPING/POOL_ORDER→coverage FAIL；WRONG_COUNTER/WRONG_XML/WRONG_UTC_READER→correctness FAIL；HASH→evidenceValid FAIL。检查具体维度，除 HASH 外重新封存副本，原档不改。原25种注入仍在原入口回归。

机器清单由 closure_model.py 在数据库启动前展开并归档，closure_engine.py 同源离线重放且核对独立预期。仅输出 CLOSURE_PASS 或 FAIL，不自动验收 B 项。AI 未在原VM运行Java/Maven/MySQL；新探针与具体计数待真实验证，不以本文件预期当实测。

## 4. 执行顺序

在原 VM、干净 main 工作树，先运行 `python3 tools/persistence-timezone-matrix/closure_run.py`。通过且清理成功之后，再按正式方案同一最终 HEAD 执行原 supplement_run.py 与 run.py 回归（原核心及补充代码不改；新增 XML mapper 与公共构建输入需回归确认）。三份归档分别保留并上传，任何一段失败则停止并保留证据。离线复验 `python3 tools/persistence-timezone-matrix/closure_run.py verify <archive-directory>` 需要相应原被测HEAD、干净工作树；不连接DB。

全部通过仍由 AI 独立复核原始数据和18项AC后签发 RPT-09；不提前提升24/49的正式进度。
