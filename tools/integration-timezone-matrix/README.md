# EXP-14 综合验收自动化工具（第二阶段候选）

已获正式方案确认。当前仅独立模型、候选清单生成及 11 项模型自测；尚无完整 prepare/pilot/matrix/verify/report 编排器，不提供正式执行入口，不要求用户运行命令。

- model.py：Python datetime/zoneinfo、固定整数微秒、独立订单集合与成员/COUNT/日期桶计算；不导入 Java、不访问数据库。HTTP 原始输入、API 预期、SQL 角色、物理显示、CLI 及 Reader wire 分离。
- candidate-spec.json：紧凑设计计数契约；不是展开后的机器 manifest，不能用它的 SHA 作为正式输入。
- generate_manifest.py：展开有序事件、唯一键、预期、环境/角色、反例及故障配置，canonical JSON（UTF-8、排序键、固定分隔符、尾换行）；只允许新文件。正式 freeze 前须审查实际 trace/事务协议、证据关联、FI 具体原始位置和历史索引。
- test_model.py：11 项独立模型自测，包含固定锚点、边界、NULL、成员、物理值、报表分区、反例、wire、覆盖、确定性和故障目标。未实际运行。

## 候选动作规模（不等于实际执行）

45 正面组：每组 23 HTTP、40 CLI（初始 6、创建后双会话 12、支付/拒绝后双会话 10、最终双会话 12）、384 Reader 动作（1 snapshot、11 range、28 total、344 bucket）。另 1 隔离负面写入、3 CLI、24 负面 Reader 动作（5 默认时区、4 错写读/查、9 UTC 日报、6 BETWEEN）。合计 20,143 候选业务/观察动作，其中 1,035 HTTP、1,803 CLI、17,304 Reader、1 writer；环境启动/切换、就绪、资源、trace、故障复验不在这个动作数量中。正面 HTTP 预期业务 SQL 1,215，Reader SELECT 设计 34,567（实际须通过原始 trace 验证）。270 正面订单、180 成功支付、90 最终未付。拟 15 HTTP JVM、15 Reader JVM 和 1 负面 Writer；Pilot 单环境三存储另计。具体进程控制和所有原始证据键仍须在后续实现审查冻结。

模型在本轮设计阶段依据用户已确认的独立预期计算，O06 源码对应 HTTP 400/INVALID_ARGUMENT 及精确拒绝原因；这不是执行结果。候选 manifest 不允许从首次运行输出修订预期。FI 的 hits 为逻辑目标数，物理原始变异记录数量和错误分类须随验证器确定并预审。历史索引尚待建立；不宣称历史 ZIP 本轮重验。

当前 AI 环境不能直接从 GitHub 克隆代码（DNS 不通），本轮 Python 模型未实际运行；完整工具实现后由固定 VM prepare 执行并独立审查。不能把静态审查写成模型测试 PASS。
