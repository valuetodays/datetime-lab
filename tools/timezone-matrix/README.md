# EXP-05 时区实验执行与验收工具

Python 3.11+ 标准库；无需 pip 安装。两个现有 Maven 工程不变。正式基线 Windows 11 / JDK 25.0.2+10-LTS / Maven 3.9.11 / tzdb 2025b / zh_CN，框架版本见固定清单。命令从仓库根目录运行。

```bash
python -B -m unittest discover -s tools/timezone-matrix/tests -v
python tools/timezone-matrix/run.py
```

第二条命令自动运行工具自测、两工程五时区矩阵、双来源校验、独立预期与跨时区比较、归档副本故障注入以及报告生成；失败即停止后续 Maven 调用，保留证据。预期 38 个独立 Python 自测（含子测试），Java 300 次执行、130 XML、990 个 RESULT。返回 0=PASS、1=验收失败、2=执行/报告错误。运行前确认工作树干净；不要修改固定清单迎合实际输出。

归档位于 local-reports/EXP-05/<run-id>/。执行器自动创建唯一目录；旧 target/surefire-reports 先移动到该组的 preexisting-surefire，仅当前运行新生成的 surefire-reports 参与验收。原始日志/XML 不提交仓库，分享前检查敏感本地路径与属性。工具默认不打印完整日志，失败时查各组 console.log 与 validation.json。

离线复验（不改原始归档）：

```bash
python tools/timezone-matrix/run.py verify local-reports/EXP-05/<run-id>
```

将 <run-id> 替换为实际目录名。复验重新校验归档哈希、固定清单、环境、覆盖及实际输出；不信任首次日志为正确基准。故障注入只操作临时副本并自动清理，记录在 fault-tests.json。

[实验方案](../../docs/experiments/EXP-05-java-timezone-automation.md)。首次用户运行 34/34 自测、240/240 Java 测试通过，但 Spring UTC 因 A21 注册诊断字段漏列而被工具拒绝。已修复清单及次数验证并新增四个自测。保留首次归档，修复版 38 个自测及十组矩阵待用户重新执行。

## 正式验收记录

修复提交 bf72c8d8de7a9af2e9ae799de201e98fb5e7e951 在用户 Windows 环境完成十组矩阵，300/300 Java、38/38 Python、990 RESULT 一致，五项真实归档故障注入通过；AI 离线复验同源 core.py 与 verify() 逻辑 PASS，证据未改变。见 [RPT-05](../../docs/reports/RPT-05-java-timezone-automation.md)。原首次失败与修复记录保留为历史。
