# EXP-10 实现覆盖审查（运行前）

状态：静态实现审查完成，候选执行入口已实现；尚无真实运行证据，不签发 RPT-10，不提升 B 项。D01～D06 与正式方案（5df113f6b2eac646707f24f160f28f7c3312a18c）获用户确认后实施。正式预期未按任何实际输出修订。实际编译/版本收敛/真实 MySQL/归档变异均待用户 VM。AI 环境仅 Java21，无 Maven，GitHub 域名无法解析；未在 AI 容器执行同源 Python、Java、Docker 或 MySQL。以下“实现”仅表示可定位路径，不表示实测通过。

## 冻结清单

- [manifest.json](manifest.json) 为提交前生成的机器可读清单，Git blob `860ebf86723d6c801921f6cc022b48f92d912f0a`，SHA-256 `decf44b07ecc6c51c8ed90f5c85cd66497c62ff8f05f4dfd03221c07d8d440d7`（对实际读取的 ASCII 文件计算；标准 abc 摘要自检通过）。运行时复制原文件并校验 SHA-256，前后 Git HEAD 与输入哈希入档。
- 1551个唯一检查点，G02～05/G08 核心1035（45×23），Q精度225（135拒绝+90创建），DST36（18订单×2），SEED99（90合法+9错日期），NEG119（包含前置创建、控制和45个同错写），QUANT36，POOL1。G06量化同时承担NEG07，避免重复计数。
- 阶段 C/F/R/S/X 为710/661/45/99/36。核心495创建、315成功支付、180拒绝（135窗口、45重复）、45无写检查、3105过期断言、2070双CLI、1035独立JDBC、1035应用读取。实际读行计数另统计，无行不当作NULL行。
- 17类归档变异目标已冻结于 [fault-targets.json](fault-targets.json)，单项指向具体检查点，ALL_RESULT 固定45个 O01-F；运行时必须命中完整目标集合。
- 每一检查点明确环境、契约、物理键、阶段、操作、输入、业务区及结果类别。独立 Python 模型固定整数微秒、日期和预期差异；由清单确定 W/A/J、双CLI、OP/TX/REJECT、SQL调用及字段/布尔断言。批次按 Global→JVM→阶段展开，BAD 与POOL单独进程；独立种子及初始无行、量化模式、固定DDL/预检/清理作为确定性编排步骤。验证器逐键、逐角色和SQL列/参数/结果检查，不信任汇总字段。
- 静态独立核对 GitHub 实际文件：1551键无重复，类别、阶段数量如上，四个旧领域类和Handlers五个目标blob与原源blob完全一致。两证据类明确改造，运行时核算原文件及目标文件SHA-256。

## 13 AC 实现映射

| AC | 实现路径 | 待实测风险/证据 |
|---|---|---|
| 01 | run.build、Engine.start_lab/statecheck、Evidence.state、OrderMain.environment | 实际Maven依赖/驱动缓存、连接属性、Ubuntu/Docker、15环境45契约 |
| 02 | source-provenance、verbatim Order/OrderTimeService、CountingClock、Java单测 | 真实Java编译、Clock调用计数 |
| 03 | OrderMapper XML、CREATE、各C/F/R快照、双CLI | 实际列、事务、独立值 |
| 04 | PAY及WINDOW/DUPLICATE、实际无DML、REJECT、rollback、快照 | 拒绝路径实际异常、无写证据 |
| 05 | expiry、主矩阵3105断言、地区样本 | 真实应用重载及边界 |
| 06 | LocalDate映射、O09/O10、未付NULL、SEED_BAD | 日期与NULL实际绑定/读取、拒绝错误种子 |
| 07 | 三套明确DDL/Mapper、Handlers、Trace、整数模型 | JDBC真实调用、NULL绑定、类型及微秒 |
| 08 | Q01～03、QUANT_TRUNC/ROUND、DST_GAP/FOLD | 135拒绝、36量化（TS/DT实际驱动处理；BIGINT显式）、18 DST订单 |
| 09 | Engine.prepare_rows/observe、OrderMain.raw、W/A/J物理身份、TX/Trace | 真正独立读、CLI状态、真实提交顺序及种子 |
| 10 | BAD/SHIFT/PAY_JVM/PAY_CREATED/PAY_UTC/UNIT/BAD_NULL/BAD_UPDATE/NEG10、量化与污染保护 | 60个实际错误行+NULL读取+量化；独立CLI拒绝前后保护 |
| 11 | manifest、batch/role/SQL检查、expected/normalize、跨组等价集合 | 全部真实执行、四维判定、同错一致对照 |
| 12 | run.py selftest/manifest/candidate/verify、17类真实归档变异、源/原始哈希、独立cleanup JSON | 实际工具自测、Maven/Surefire、重放、注入和清理 |
| 13 | 新order-lab、新工具、原代码历史只读复用、正式B进度不变 | 提交差异及运行后输入哈希，RPT-10另行复核 |

## 已识别限制与处理

1. 使用 Spring Boot + MyBatis-Plus starter 的显式 XML Mapper，不再重复 EXP-09 BaseMapper/Wrapper 机制实验；EXP-11 会研究查询绑定。三契约使用共同领域模型、独立表和固定K3，不是最终生产选型。
2. 主矩阵按阶段分批执行，批次之间独立进程；每阶段所有订单提交后、下一阶段开始前执行双CLI。每单的应用Reader在Writer保持借出时重开物理连接，另开裸JDBC。CLI按键批量读取，不要求每笔另起CLI进程；每行独立匹配。不验收B41/B42。
3. 独立Python模型和实际执行清单已实现，但未在AI容器跑同源单测、Maven或MySQL；可能存在运行期兼容、代理事务/绑定日志、MySQL DDL/驱动量化或环境差异。首次执行显式 candidate；若任一证据失败，保留原归档，依据实际原始证据定位，不降低标准。运行结果不是正式验收。
4. 原始证据与派生报告分开，cleanup JSON 独立提供并复制进最终ZIP重新封存；失败不清理本次资源，清理异常记FAIL。verify不重跑DB/Java，要求原被测HEAD，复算原始输入/证据，真实归档变异不修改原档。验证成功仍需AI独立复核与RPT-10。
5. 复用旧工具的Docker所有权和CLI transport/replay等基础设施，不重新运行旧研究矩阵。应用账号仅实验库最小权限，不修改Global；管理员仅实验编排控制变量。

验收状态：AC-EXP10-01～13 全部待真实执行与复核；正式进度31/49。


## 首轮运行后的证据收尾

见 [candidate-run-01.md](candidate-run-01.md)。首轮业务结果通过但直接映射/offset/物理runId证据不齐。收尾候选补齐3230 MAP、36 DST和run级物理键，19类注入，原1551逻辑检查点不变；待真实复验。旧版归档应在旧被测HEAD复验。

第二次真实执行及修复详见 [candidate-run-02.md](candidate-run-02.md)：3230 MAP/36 DST/run前缀齐全，1055 DATE参数映射为UnknownTypeHandler，按既定断言修复XML及新增无DB Java映射测试；不改变1551逻辑键及19注入。待真实复验。


第三轮正式被测 796685184ac8948442d35ee8d01b3b57d6ef1e22，修复后完整候选通过，13 AC 已验收，详见 [RPT-10](../../docs/reports/RPT-10-order-time-persistence.md)。前两轮审查保留为历史记录，不作为当前阻塞项。
