# EXP-14 综合验收自动化工具（第三阶段候选）

已获正式方案确认。当前独立模型、候选清单生成及真实编排/计时候选已新增。pilot/matrix 入口明确锁定，prepare 尚未交付给用户；缺完整独立验证、FI、历史索引、审查授权及最终报告，不要求用户运行命令。

- model.py：Python datetime/zoneinfo、固定整数微秒、独立订单集合与成员/COUNT/日期桶计算；不导入 Java、不访问数据库。HTTP 原始输入、API 预期、SQL 角色、物理显示、CLI 及 Reader wire 分离。
- candidate-spec.json：紧凑设计计数契约；不是展开后的机器 manifest，不能用它的 SHA 作为正式输入。
- generate_manifest.py：展开有序事件、唯一键、预期、环境/角色、反例及故障配置，canonical JSON（UTF-8、排序键、固定分隔符、尾换行）；只允许新文件。正式 freeze 前须审查实际 trace/事务协议、证据关联、FI 具体原始位置和历史索引。
- test_model.py：11 项独立模型自测，包含固定锚点、边界、NULL、成员、物理值、报表分区、反例、wire、覆盖、确定性和故障目标。未实际运行。

## 候选动作规模（不等于实际执行）

45 正面组：每组 23 HTTP、40 CLI（初始 6、创建后双会话 12、支付/拒绝后双会话 10、最终双会话 12）、384 Reader 动作（1 snapshot、11 range、28 total、344 bucket）。另 1 隔离负面写入、3 CLI、24 负面 Reader 动作（5 默认时区、4 错写读/查、9 UTC 日报、6 BETWEEN）。合计 20,143 候选业务/观察动作，其中 1,035 HTTP、1,803 CLI、17,304 Reader、1 writer；环境启动/切换、就绪、资源、trace、故障复验不在这个动作数量中。正面 HTTP 预期业务 SQL 1,215，Reader SELECT 设计 34,567（实际须通过原始 trace 验证）。270 正面订单、180 成功支付、90 最终未付。拟 15 HTTP JVM、15 Reader JVM 和 1 负面 Writer；Pilot 单环境三存储另计。具体进程控制和所有原始证据键仍须在后续实现审查冻结。

模型在本轮设计阶段依据用户已确认的独立预期计算，O06 源码对应 HTTP 400/INVALID_ARGUMENT 及精确拒绝原因；这不是执行结果。候选 manifest 不允许从首次运行输出修订预期。FI 的 hits 为逻辑目标数，物理原始变异记录数量和错误分类须随验证器确定并预审。历史索引尚待建立；不宣称历史 ZIP 本轮重验。

当前 AI 环境不能直接从 GitHub 克隆代码（DNS 不通），本轮 Python 模型未实际运行；完整工具实现后由固定 VM prepare 执行并独立审查。不能把静态审查写成模型测试 PASS。


## 第三阶段编排候选

- run.py：固定 VM 版本/HEAD/受保护 Git 文件及输入前后 SHA，独占 m01 容器/卷/网络/端口/镜像检查，Global 设置与 UUID，真实 HTTP 及独立 MySQL CLI，按环境批量 Reader 及隔离 NEG Writer，进程生命周期、实际 ACTION_DONE 顺序、资源归属和清理入口。
- timing.py：UTC 墙时及 monotonic_ns 总/阶段计时，阶段 journal、5 秒长任务心跳、命令计时；封存前核心 timing 与 ZIP 外 execution 分离，文件 SHA-256。
- test_runtime.py：6 项新增契约自测（历史保护、Git tree、CLI 形状与实际值、计时、运行锁）。
- 目前仅编排候选，尚未执行 Python 自测或 Maven/Docker；prepare 尚未纳入全部自测及历史索引/最终验收工具，不向用户交付命令。execute/setup/cleanup 已编写但没有接入可执行正式路径。禁止手动解锁。下一阶段需完成 verifier、FI 和候选 hash/审查记录校验，接入全流程后再实际 prepare。
- Reader 以环境单批 TSV 驱动，完成键来自真实 JVM 日志，不预填 expected；HTTP/CLI 保留客户端原始内容，Reader/Writer 保留 JVM raw log。当前在线 HTTP/CLI 值检查只用于早期异常发现，不替代离线四维复验。失败保留原始记录，禁止自动删除未知资源。
- 尚需接入每存储 Reader 阶段计时（现按环境/写入组/Reader批次）、归档长任务心跳和完整外部复验、FI、报告端到端耗时；本轮执行器不宣称 D08 全部实现。
