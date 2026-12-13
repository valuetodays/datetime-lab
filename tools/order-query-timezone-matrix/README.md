# EXP-11 order query timezone matrix

状态：无数据库准备及全语料单环境预演通过，独立预期清单已冻结；开放正式候选矩阵阶段，尚未正式验收。见[准备审查](preparation-review.md)、[预演审查与冻结](pilot-review.md)及[覆盖审查](coverage-review.md)。

## 当前下一步：完整候选矩阵

在固定VMware Ubuntu、干净main受控工作树、仓库文件系统可用空间至少20 GiB：

```bash
python3 tools/order-query-timezone-matrix/run.py candidate
```

冻结manifest SHA-256 `2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a`。入口重新执行32 Python自测、Maven/12 Java测试、固定依赖检查，核对清单哈希，再启动实际MySQL；15环境×3存储，五业务区，全部专项与实际错误查询，实际执行及离线重放、清理。成功输出POSITIVE_PASS（完整矩阵阶段通过，formalAcceptance=false），非最终验收。发送完整终端、ZIP及外置cleanup JSON。保留原目录及被测HEAD，待AI独立审查后才运行28项fault-suite；失败保留归档和资源，不擅自清理。预计约7.8 GB原始转录、~280 MB ZIP，45–65分钟执行加离线重放，均为预演推算而非保证。

## 实现组成

- model.py/freeze.py：确定性正向种子、范围、成员/COUNT、完整桶、DST锚点、APP/PREC/NEG预期、28种故障注入目标；按JVM/Global逐组枚举语义键并记录数量与SHA-256（不是SQL/Trace事件数）。已冻结经prepare和pilot独立审查的canonical manifest。
- orderquery：隔离Spring Boot/MP查询入口、显式映射、真实APP写入/支付及全行、严格精度/连接保护、Java完整报表组装、实际ResultSet读证据核对。
- matrix.py/grouping.py/specials.py/negatives.py：15环境、45契约、225业务区主路径及独立数据库分组，实际错误路径/同数错成员；组失败保留数据；离线对完整归档的语义变异继续遍历全矩阵。
- mutate.py：对真实完整通过归档逐个生成28种变异副本，语义变异重新封存，HASH不重封；只读离线复验并核对预定四维，原归档保持不变。ALL_RESULT对同一A查询的45个实际成员输出同时替换，其他路径/读证据保持原值，用于检测同错一致。Consistency当前比较实际规范查询成员/COUNT、B分桶及精度结果，不将仅变更绑定、种子读证据等同于业务结果差异。单独审查这些证据的Correctness。
- run.py：无数据库准备、预审哈希门槛、流式哈希/逐事件重放、归档及安全清理；单环境Java stdout仍可能较大，变异副本重放可能耗时且占磁盘，预演容量已审查，完整矩阵和故障注入分开执行。
- recover_failed.py：只针对封存失败ZIP的所有权恢复；必须验证ZIP哈希、文件全集和逐文件哈希、runId、容器ID及Compose所有权；外置恢复记录，不改变原ZIP。

## 其他命令（当前不要求执行）

```bash
python3 tools/order-query-timezone-matrix/run.py selftest
python3 tools/order-query-timezone-matrix/run.py manifest --matrix
python3 tools/order-query-timezone-matrix/run.py manifest --matrix --full-json
```

positive-matrix/positive-slice --sha256 <共同预审的对应清单哈希> 为直接调试模式，不替代冻结candidate；verify-matrix/verify-slice <原归档解压目录> 只能在同一被测HEAD复验。fault-suite <原完整成功矩阵归档解压目录> 需在独立审查后运行，外置报告不改原归档。recover_failed.py <失败ZIP> --sha256 <原ZIP哈希> 仅适用明确保留且拥有m01的失败运行，不手工清理其他资源。


准备入口 `prepare`、单环境入口 `pilot --sha256 <预审哈希>` 仍可用于历史诊断；不要重复已通过的预演。28种真实归档故障注入尚未执行，完整矩阵及全部AC尚未验收。
