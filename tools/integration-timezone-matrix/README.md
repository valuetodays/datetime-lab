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

## 第四阶段：原始证据复验候选

verify.py 接受外部可信完整 manifest 字节、历史索引字节、被测 HEAD、原始 ZIP SHA；拒绝仅以 ZIP 内预期为可信源。支持原始 HTTP 客户端/服务端、CLI、JVM base64、SQL/MAP/BIND/EXEC/READ、实际连接状态、进程、事务、成员、COUNT、报表分区、同存储和跨存储实际值比较；四维诊断独立，缺覆盖不提升完整正确性/一致性为 PASS。原始归档检查拒绝重复/非法路径，当前内存读取上限 1 GiB 解压大小，Pilot 后核查是否需流式实现。机器结果仅 REPLAY_CANDIDATE_PASS，不签发正式验收。

fault_suite.py 实现十类原始归档副本变异；FI04/05 同时改变客户端、编排事件及服务端响应原文以保留证据关联；领域/JDBC 与 HTTP 值矛盾归 Correctness。FI06/07 改 Reader 原始 MEMBER/COUNT，SQL READ 独立观察仍保留。FI01/02 故意制造客户端覆盖及关联缺陷；FI03 改实际 JVM ENV；FI08 改实际 STATE；FI09 改历史引用；FI10 不重封。每类输出独立 ZIP、SHA、命中数、实际四维与具体诊断；原档不变。test_verify.py 新增9项自测，仅候选，未运行；其中为局部构造数据，不冒充真实成功归档。完整十类预期仍须真实 Pilot 复验。

待接入：run.json 的 manifestSha256、manifest.json、historical-evidence.json 的外部可信审查输入（历史索引 schema：reports 数组，每条 reportId/testedHead 等），可信历史索引内容及 Git/归档引用审查；在线完整复验、清理、离线复验、FI、报告与审查授权。仍禁止解锁 pilot/matrix。当前 verifier 尚需固定 VM 验证实际 MAP/READ/事务等协议及细化原始证据和历史连续性检查；不能将代码存在等同 D07/D08 全部满足。

## 第五阶段：历史证据索引

已核实九报告、十二正式 ZIP 引用、十被测 HEAD；[审查记录](history-review.md)。historical-evidence.json 是待最终冻结的可信候选索引；history.py 校验 Git blob/提交/报告引用和 EXP-05 57项源码连续性，Prepare 接入，4项新增自测未实际运行。AC-B01 未验收，历史原始ZIP未重验。仍锁定真实运行入口，下一步完整报告/计时/审查授权。

## 第六阶段：完整入口候选

[集成说明](integration-review.md)。五入口已接通，实际运行须外部审核授权；目前仅可进入无DB Prepare，尚无真实测试结果。未签发 Pilot/Matrix 授权。

## 2026-12-15 Pilot-01 failure diagnostic

Prepare passed at 1cc438308c89667414a3c109749c789dfbd7f84f. Pilot-01 business execution completed; runtime verifier failed because Counter(mapping) used tuple/dict values as counts rather than counting keys. Corrected iterable-key counting and added regression test. Original ZIP SHA dc6f22d69e4f6b34975209d04ecd201b7ab750ea6f920065b04d7323fe602086; all 40 sealed file hashes matched. Independent raw evidence inspection found matching 69 HTTP, 123 CLI, 1172 Reader actions and one negative writer, including 1168 queries' members/counts. Not a full four-dimensional verifier pass. diagnose_failure.py verifies sealed original archive and external input hashes then runs diagnostic replay excluding cleanup; never grants Pilot/Matrix approval, does not modify archive, does not access DB. Retain resources pending diagnosis; no new manifest or history index. New commit must be prepared and separately authorized for any new Pilot.

## 2026-12-15 正式矩阵已验收

正式被测 363712770fbd4d165d4af7870b10d84f47fd0d7e；Prepare-02、Pilot-02与Matrix同HEAD，完整端到端276.880s，15环境/45契约、20143动作、10/10注入、四维通过、cleanup OK。详见 [RPT-14](../../docs/reports/RPT-14-integrated-timezone-acceptance.md)。本README前面候选阶段说明保留历史，不再代表当前状态。B43～49已验收；各级目标综合AC另行签发。不要重跑已验收矩阵。
