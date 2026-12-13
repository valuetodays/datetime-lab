# EXP-10 order timezone matrix

[正式方案](../../docs/experiments/EXP-10-order-time-persistence.md) / [独立预期](../../docs/experiments/EXP-10-order-time-persistence-expectations.md) / [覆盖审查](coverage-review.md)。

用户已确认方案，实验代码、冻结清单和候选执行入口已提交。首轮真实运行 CANDIDATE_PASS，见 [证据审查](candidate-run-01.md)。收尾修订待同一HEAD完整复验；不能宣称B32～B35通过。

## 用户执行

在此前 VMware Ubuntu 24.04.4 LTS、固定 JDK/Maven/Python/MySQL Docker 基线，干净 main 工作树：

```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/order-timezone-matrix/run.py candidate
```

入口先自测、Maven构建及版本检查、资源所有权预检，再启动固定m01；15基础环境×3契约、1551冻结检查点、独立CLI/JDBC/应用读、归档重放、19类实际归档变异。失败保留原始归档和本次资源，不手工清理或改预期。成功只清理本次所有权资源并验证容器/卷/网络不存在，Global恢复SYSTEM。无参数明确拒绝，以免误执行。

提交终端完整输出、local-reports/EXP-10/<run-id>.zip、独立 <run-id>-cleanup.json。失败也提供原始ZIP及cleanup记录。CANDIDATE_PASS只代表工具判定通过，formalAcceptance=false；正式报告RPT-10待独立复核。

仅自测和打印冻结清单（不启动MySQL）：

```bash
python3 tools/order-timezone-matrix/run.py selftest
python3 tools/order-timezone-matrix/run.py manifest
```

在相同被测HEAD干净工作树离线复验（使用解压后的原始归档目录）：

```bash
python3 tools/order-timezone-matrix/run.py verify local-reports/EXP-10/<run-id>
```

不执行Java或MySQL，不修改原档；校验真实原始转录及固定输入，重复19类故障注入。禁止使用生产数据库、外部Docker endpoint或未核对归属的残留资源。
