# EXP-10 order timezone matrix

[正式方案](../../docs/experiments/EXP-10-order-time-persistence.md) / [独立预期](../../docs/experiments/EXP-10-order-time-persistence-expectations.md) / [覆盖审查](coverage-review.md)。

用户已确认方案，实验代码、冻结清单和候选执行入口已提交。首轮真实运行 CANDIDATE_PASS，见 [证据审查](candidate-run-01.md)。第二轮收尾运行全部检查点执行，但DATE参数映射断言失败，已修正XML并新增Java测试；见[第二轮审查](candidate-run-02.md)。第三轮真实执行及独立复核已通过，B32～B35 正式验收，见 [RPT-10](../../docs/reports/RPT-10-order-time-persistence.md)。

## 用户执行

在此前 VMware Ubuntu 24.04.4 LTS、固定 JDK/Maven/Python/MySQL Docker 基线，干净 main 工作树：

```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/order-timezone-matrix/run.py candidate
```

入口先自测、Maven构建及版本检查、资源所有权预检，再启动固定m01；15基础环境×3契约、1551冻结检查点、独立CLI/JDBC/应用读、归档重放、19类实际归档变异。失败保留原始归档和本次资源，不手工清理或改预期。成功只清理本次所有权资源并验证容器/卷/网络不存在，Global恢复SYSTEM。无参数明确拒绝，以免误执行。

提交终端完整输出、local-reports/EXP-10/<run-id>.zip、独立 <run-id>-cleanup.json。失败也提供原始ZIP及cleanup记录。CANDIDATE_PASS只代表工具判定通过，formalAcceptance=false；正式验收以RPT-10为准，自动化输出不代替研究报告。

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

## 第二轮失败资源恢复（历史记录，已成功执行；不要再次执行）

先拉取最新代码，再运行以下命令。工具仅删除归档所有权匹配的m01资源，并单独记录恢复清理结果，不改原失败归档。若容器ID/标签或哈希不匹配，停止并回传错误，不手工强制清理。

```bash
git pull --ff-only origin main
python3 tools/order-timezone-matrix/recover_failed.py local-reports/EXP-10/20261213T113838Z-9758fbd2.zip --sha256 93f39dba615312d3f1a4680da2c35173adf99f2b013dfd290462d9685b957558
```

Recovery cleanup OK后，执行完整candidate。
