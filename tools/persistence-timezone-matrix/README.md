# EXP-09 persistence timezone matrix — execution candidate

**已交付首次真实环境执行候选版，不是正式验收结果。** 参见 [实验方案](../../docs/experiments/EXP-09-persistence-framework-time.md)、[独立预期](../../docs/experiments/EXP-09-persistence-framework-time-expectations.md) 和[覆盖审查](coverage-review.md)。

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
