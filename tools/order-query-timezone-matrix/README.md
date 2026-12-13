# EXP-11 order query timezone matrix

状态：第四阶段实施收尾，进入无数据库审查准备；**不是正式候选版**。依据[方案](../../docs/experiments/EXP-11-order-time-query-statistics.md)和[独立预期](../../docs/experiments/EXP-11-order-time-query-statistics-expectations.md)。当前缺项见[覆盖审查](coverage-review.md)。

## 当前下一步（仅准备，不运行MySQL）

在固定VMware Ubuntu、干净main工作树执行：

```bash
python3 tools/order-query-timezone-matrix/run.py prepare
```

该入口执行Python自测、独立清单生成及历史源文件差异审查、固定Java/Maven依赖检查、原EXP-10回归测试、EXP-11 Java测试和编译，不启动Docker/MySQL、不写数据库。输出local-reports/EXP-11/prepare-*.zip、ZIP SHA-256、manifest SHA-256、语义键计数及REVIEW_READY或FAIL。即使失败也保留审查归档。请将完整终端输出与ZIP交AI复核，不要自行运行positive-matrix或修改预期。REVIEW_READY仅表示无数据库准备通过，不是冻结授权、实际查询通过或正式验收。

## 实现组成

- model.py/freeze.py：确定性正向种子、范围、成员/COUNT、完整桶、DST锚点、APP/PREC/NEG预期、28种故障注入目标；按JVM/Global逐组枚举语义键并记录数量与SHA-256（不是SQL/Trace事件数）。未实际生成最终冻结文件；待prepare归档和独立审查。
- orderquery：隔离Spring Boot/MP查询入口、显式映射、真实APP写入/支付及全行、严格精度/连接保护、Java完整报表组装、实际ResultSet读证据核对。
- matrix.py/grouping.py/specials.py/negatives.py：15环境、45契约、225业务区主路径及独立数据库分组，实际错误路径/同数错成员；组失败保留数据；离线对完整归档的语义变异继续遍历全矩阵。
- mutate.py：对真实完整通过归档逐个生成28种变异副本，语义变异重新封存，HASH不重封；只读离线复验并核对预定四维，原归档保持不变。ALL_RESULT对同一A查询的45个实际成员输出同时替换，其他路径/读证据保持原值，用于检测同错一致。Consistency当前比较实际规范查询成员/COUNT、B分桶及精度结果，不将仅变更绑定、种子读证据等同于业务结果差异。单独审查这些证据的Correctness。
- run.py：无数据库准备、预审哈希门槛、流式哈希/逐事件重放、归档及安全清理；单环境Java stdout仍可能较大，变异副本重放可能耗时且占磁盘，正式执行前需容量评估。
- recover_failed.py：只针对封存失败ZIP的所有权恢复；必须验证ZIP哈希、文件全集和逐文件哈希、runId、容器ID及Compose所有权；外置恢复记录，不改变原ZIP。

## 其他命令（当前不要求执行）

```bash
python3 tools/order-query-timezone-matrix/run.py selftest
python3 tools/order-query-timezone-matrix/run.py manifest --matrix
python3 tools/order-query-timezone-matrix/run.py manifest --matrix --full-json
```

positive-matrix/positive-slice --sha256 <共同预审的对应清单哈希> 仍为非正式模式；verify-matrix/verify-slice <原归档解压目录> 只能在同一被测HEAD复验。fault-suite <原完整成功矩阵归档解压目录> 需在独立审查后运行，外置报告不改原归档。recover_failed.py <失败ZIP> --sha256 <原ZIP哈希> 仅适用明确保留且拥有m01的失败运行，不手工清理其他资源。

正式candidate入口尚未开放；必须先通过prepare并独立审查清单、修复可能的构建/模型缺陷、确认容量及证据覆盖、冻结具体哈希。AI沙箱Java21、无Maven、GitHub直接DNS失败，未实跑仓库Python/Java/MySQL或28种真实归档变异，不能以编写代码代替实测。


### 2026-12-13 preparation review and pilot gate

Preparation passed at ec9a9e0; independent evidence review: [preparation-review](preparation-review.md). Full review manifest SHA-256 `2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a`. Next action: run `python3 tools/order-query-timezone-matrix/run.py pilot --sha256 2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a` in the fixed VM. This is a real database pilot (one environment, all logical corpus, 3 storage contracts); `PILOT_PASS` is not formal acceptance. Send ZIP, cleanup JSON and terminal output. Do not run full matrix/fault-suite until pilot evidence/capacity reviewed. No final freeze or acceptance yet. Current B01–35 only.
