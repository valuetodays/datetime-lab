# EXP-09 persistence timezone matrix — 正式验收通过

**EXP-09 已正式验收：18/18 AC、B25～B31通过。** [RPT-09](../../docs/reports/RPT-09-persistence-framework-time.md) 为最终结论；以下历史候选/补充/收尾执行说明及阶段状态保留用于证据追溯。

三个模块及 G01～G10 主路径已经接入同一执行器：MyBatis 默认/自定义 Handler、独立 JDBC 种子普查、MP CRUD/Wrapper/XML、应用/数据库时间、连接池配置及物理重建、跨环境矩阵、反面对照和归档注入。当前候选版仍有覆盖审查列出的正式缺项，未实测，不能据此验收 B25～31。

## 用户真实环境执行

在此前 EXP-06～08 的同一 VMware Ubuntu 环境、干净 main 工作树：

```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/persistence-timezone-matrix/run.py
```

可选独立检查（不连接数据库）：

```bash
python3 tools/persistence-timezone-matrix/run.py selftest
python3 tools/persistence-timezone-matrix/run.py manifest
```

运行入口先执行自测、Maven 构建/依赖检查，再启动指定 m01。Python 标准库工具复用 EXP-06 的本地 Docker 所有权检查和记录/重放机制，禁止连接生产。若残留旧实验资源则停止，先核对归属，不要直接删除。失败保留资源及原始 ZIP；成功自动清理本次所有权资源。完整输出 `local-reports/EXP-09/<run-id>.zip` 与独立 cleanup JSON（如产生）。请上传 ZIP 和终端输出；失败也上传，不需要先自行改预期。

同一原始被测提交、干净工作树下可离线复验（不连接 DB）：

```bash
python3 tools/persistence-timezone-matrix/run.py verify local-reports/EXP-09/<run-id>
```

返回 CANDIDATE_PASS 仅表明当前实现的四维判定和20类注入通过；返回 FAIL 保留原始证据。本环境没有 Maven/依赖下载网络，AI 未实际编译、执行 Python 自测、数据库或归档注入，不声称运行通过。正式验收仍需完成[覆盖审查](coverage-review.md)中的缺项、真实运行与独立复核。

## EXP-09 补充执行及同提交回归

先阅读 [候选版运行审查](candidate-run-01.md) 与 [补充预期](supplement-expectations.md)。原候选归档 20261213T071337Z-36d65c76.zip 对应 aa92493，保留不改。

在原 VM、干净工作树执行：

```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/persistence-timezone-matrix/supplement_run.py && python3 tools/persistence-timezone-matrix/run.py
```

第一段仅执行补充专项，输出 SUPPLEMENT_PASS 或 FAIL。仅第一段退出码为0（包括成功清理）才执行第二段；第二段同一提交回归候选核心并输出 CANDIDATE_PASS 或 FAIL。分别上传 ZIP、完整终端、cleanup JSON（如有）。失败时保留本次实验资源，不手动删除或改预期。补充版离线验证：`python3 tools/persistence-timezone-matrix/supplement_run.py verify <archive-directory>`，须原被测 HEAD 与干净工作树。没有实际运行前不宣称通过；不自动提升 B25～31。

## AC02/04/09/15 定向收尾

同提交 f2c2038 的补充/核心回归均已实际通过；[第二次审查](candidate-run-02.md) 确认14项AC满足、4项待补证。[收尾冻结预期](closure-expectations.md) 和独立 closure_run.py 仅补四项证据，不扩大目标。

```bash
python3 tools/persistence-timezone-matrix/closure_run.py && \
python3 tools/persistence-timezone-matrix/supplement_run.py && \
python3 tools/persistence-timezone-matrix/run.py
```

先验证收尾，成功清理后才运行同最终HEAD的两段原矩阵回归。三个独立ZIP及cleanup JSON全部保留；失败即停止，提交失败原档。未真实执行前不宣称通过。RPT-09须全部正式AC复核后签发。

最终被测提交 c8a9f359a96baf54bbff532709222d1c8110fc4b；三个入口的 PASS 仍为机器判定，正式结论见报告。重放需相应原被测HEAD；无需重新执行已验收实验。
