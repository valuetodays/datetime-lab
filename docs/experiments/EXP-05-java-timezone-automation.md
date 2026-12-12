# EXP-05：Java 多 JVM 时区自动化及综合验收

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 实验编号 | EXP-05 |
| 关联目标 | [OBJ-01-A：Java 应用级时区无关性](../objectives/OBJ-01-A-java-application.md) |
| 覆盖范围 | A30～A34；综合回归 A01～A29 |
| 前置报告 | [RPT-01](../reports/RPT-01-java-native-time.md)、[RPT-02](../reports/RPT-02-java-business-time.md)、[RPT-03](../reports/RPT-03-spring-boot-time.md)、[RPT-04](../reports/RPT-04-java-time-boundaries.md) |
| 设计基线 | 8b5ab0ef86e61763302c5a3ab3ddd36b2121a6e3 |
| 状态 | 已验收（正式十组矩阵 PASS） |
| 正式报告 | [RPT-05](../reports/RPT-05-java-timezone-automation.md) |

本方案中的数量和结论条件为预期，不是 EXP-05 已运行的结果。

## 2. 研究目的与范围

前三类业务验证及时间边界实验已完成 A01～A29 的指定矩阵验收。过去需要人工循环执行 Maven、归档、解析控制台和 XML、比较业务输出、检查反面对照并编写报告。本次将这些工作固化为可重复工具，并验证工具本身能够拒绝错误或不完整证据。

最终目标：在相同业务规则、输入和真实时间点下，改变 JVM 默认时区后，正确且一致的业务结果能够通过自动验证，异常结果能够被明确定位；一条命令生成完整、可复核的证据与机器可读结论。

必须区分三项独立条件：

- 测试执行完整且断言通过。
- 每组实际结果满足独立固定预期（正确性）。
- 五组确定性业务结果相同（环境无关性）。

不将任一组的实际输出自动当作正确基线；不把 BUILD SUCCESS 等同于验收通过。历史实验结果、自动生成报告和 AI 正式研究报告分别管理。

范围限于 Java 两个现有独立 Maven 工程、五个指定 JVM 时区、此前已定义的业务样本和契约。保持现有生产代码、测试断言、POM 和版本，优先新增独立工具与工具自测。Spring Cron DST 专项、无显式时区完整实验、JDK 21 运行时、跨操作系统、Docker、MySQL/JDBC 仍非本次正式矩阵的范围；不因本实验通过而宣称这些已验证。若实际发现旧测试或证据格式缺陷，应记录原因并最小修复，重新运行正式矩阵，不能降低标准。

## 3. 技术方案与执行模型

建议用 Python 3.11+ 标准库（argparse、subprocess、pathlib、json、xml.etree.ElementTree、collections、hashlib、unittest 等）实现独立命令行工具。理由：需要跨两个 Maven 工程协调外部 JVM、解析 XML 与日志、输出 JSON/Markdown，不需要引入新的 Java 依赖，也不需要强制共享父 POM。Python 不是应用运行时依赖。正式平台先沿用用户 Windows 11 环境；支持 Git Bash 或 PowerShell 启动，其他系统兼容性设计不等于实测通过。

建议目录（实现时允许等价调整）：

```text
tools/timezone-matrix/
  README.md
  run.py
  matrix.py
  evidence.py
  validator.py
  report.py
  expectations/
    manifest.json
    README.md
  tests/
    test_runner.py
    test_validation.py
    test_report.py
```

主命令接口（待实现）：

```bash
# 仓库根目录，自动选择独立归档目录
python tools/timezone-matrix/run.py
# 已有归档离线复验，不启动 JVM，不修改归档
python tools/timezone-matrix/run.py verify <run-directory>
# 工具自身测试
python -m unittest discover -s tools/timezone-matrix/tests -v
```

Windows 如 python 未指向 Python 3.11+，可改用 py -3。工具须检测 Python、Git、Maven、JDK 可用性，明确错误并非静默跳过。Maven 在 Windows 可能是 mvn.cmd；使用受控的固定命令和参数处理，不拼接用户提供的 shell 命令。真实运行目录与归档路径统一使用绝对路径解析；支持空格、中文路径。完整输出建议写原始字节，解析时明确编码（至少覆盖用户当前 UTF-8 环境），出现无法解码的证据时失败并保留原始数据，不以丢弃字符掩盖问题。

### 3.1 执行矩阵

固定顺序 UTC、Asia/Shanghai、America/New_York、Europe/London、Asia/Kolkata；每组对每个工程独立执行 clean test，Surefire forkCount=1、reuseForks=true 沿用各自 POM。总计十次独立 Maven 调用及对应测试 JVM。串行执行，不在同一 JVM 通过 TimeZone.setDefault 模拟环境变化。每次运行立即归档当前报告，再进入下一次 clean。

| 工程 | 覆盖 | 参数 | 每组方法 | 每组 XML | 每组正式 RESULT |
|---|---|---|---:|---:|---:|
| java-lab | A01～A16、A23～A29 | -Duser.timezone=<zone> | 45 | 19 | 153（A08～A16 39，A23～A29 114） |
| spring-boot-lab | A17～A22 | -Dlab.timezone=<zone> | 15 | 7 | 45 |
| 每个时区合计 | A01～A29 | — | 60 | 26 | 198 |
| 五组合计 | 综合回归 | — | 300 次执行 | 130 | 990 |

A01～A07 沿用历史探索性输出格式和断言，不混入 198 个正式 RESULT 数量。两个工程都有 LabEnvironmentTest，以完整限定类名及工程区分。60 个独立方法包含两个环境校验方法；工具自身测试及故障注入不计入 300 次 Java 测试执行。EXP-05 不要求修改现有工程的 Maven 参数，不为去除警告提前改变受控变量。

### 3.2 证据、固定环境及归档

正式运行沿用 Windows 11、JDK 25.0.2+10-LTS、Maven 3.9.11、tzdb 2025b、Locale zh_CN、编译目标 Java 21；Spring Boot 3.5.16、Spring 6.2.19、Jackson/JSR310 2.21.4。以实际运行值为准，版本偏离已验收基线时标记不符合正式基线，不能自动升级预期或直接发出正式 PASS。记录两个工程的 Maven/JDK 实际版本、XML 中 Java/OS/Locale/时区属性和测试输出中的 tzdb/框架版本。对 java-lab 校验旧环境诊断及 EXP-04 四业务地区 tzdb；对 Spring 校验实际 mapper zone、版本、实际/预期 JVM zone。记录 TZ、与 JVM/Maven 参数相关的环境配置是否设置；避免将秘密写入自动报告。

记录 Git HEAD、执行前后完整 git status、源文件/POM/预期清单和工具的 SHA-256。正式运行要求已跟踪文件无修改，不能有未跟踪文件进入源码、测试、资源、构建配置或工具目录；仅允许明确排除的本地实验归档等无关文件。若无法确定未跟踪文件不影响实验，则拒绝正式运行。可通过 Git status 的全量 untracked 记录而非只显示目录解决此问题。执行前后必须相同；这仍是快照证据，不宣称独立证明运行全过程不可篡改。

每轮创建新目录 local-reports/EXP-05/<run-id>/，不得覆盖、删除既有归档。建议结构：

```text
local-reports/EXP-05/<run-id>/
  run.json
  environment/
    git-before.txt
    git-after.txt
    maven-version.txt
    java-version.txt
    python-version.txt
    input-hashes.json
  java-lab/
    UTC/
      console.log
      execution.json
      surefire-reports/
    ...其他四组
  spring-boot-lab/
    UTC/...
    ...其他四组
  evidence-hashes.json
  validation.json
  report.md
```

run.json 记录 schema 版本、运行标识、开始结束 UTC 时间、提交、矩阵及期望基线版本；execution.json 保存工作目录、实际命令、返回码、开始结束时间、是否完成、报告归档状态。每组成功或失败均尽量保留日志及原始 Surefire XML、文本摘要、dump/dumpstream；不得以遗留 target 文件当作本次报告。检查 clean 实际成功、报告与本轮命令关联，归档失败不得判通过。异常退出时已完成组与未执行组应明确区分。哈希清单覆盖原始证据、元数据及独立预期快照，避免自引用；输出报告不是原始证据。离线复验校验哈希、结构与对应预期版本，不覆盖原始报告；可输出新复验报告到单独路径。原始证据不入库，尤其 XML 属性可能含本地路径和环境信息，分享前检查敏感信息。

## 4. A30：多 JVM 自动化执行

步骤：前置检查 -> 创建新归档 -> 按矩阵启动 Maven -> 立即归档 -> 解析当前组 -> 汇总 -> 生成报告。默认失败即停止后续 Maven 调用，仍生成可用的失败摘要；未运行的组标记 NOT_RUN，不能算 0 个失败后通过。可用离线复验重新判定完整已有归档，但不能将不完整归档补写为成功。

预期：
- 正常路径十个独立进程调用成功，项目参数正确，五个时区均实际生效。以每份 XML 的 user.timezone / lab.expectedTimeZone 与各工程实际环境测试为证据，不只验证命令字符串。
- 两工程完整测试方法清单逐一匹配；校验 XML 数量、tests/failures/errors/skipped 属性、实际 testcase 节点、类和方法唯一性及控制台 Maven 汇总，不以 XML 文件数量替代方法统计。
- 两工程的独立性保持，旧测试保留；新工具不需要启动 MySQL、网络服务或真实任务线程。
- 无论 Maven 非零、启动失败、缺失 XML、错误时区、归档失败，工具不得返回通过。

## 5. A31：正面实验自动验证

### 5.1 独立预期清单

实现阶段从已审阅的 A01～A29 方案、独立预期断言、RPT-01～04 和代码建立版本化 manifest.json，不由本次日志自动生成或更新。每个条目注明实验编号、工程、预期测试类及方法、输出标记、键、预期出现次数、类型/比较策略、独立预期和来源文档。若历史报告仅汇总而未列出全部键/值，必须回到方案与源代码核对；无法确定时明确阻塞，不猜测实际值。清单与代码共同评审后才用于正式运行。自动验收时只读已提交清单。

A08～A29 的 198 个正式 RESULT/时区全部采用固定值，不能以 UTC 日志为真值；须核对 39、45、114 行各自键和值。正面用例包括：

| 实验 | 固定预期示例 |
|---|---|
| A08/A09 | createdAt=2026-12-31T17:30:00Z；expiredAt=2026-12-31T18:00:00Z |
| A11/A13 | date=2027-01-01；start=2026-12-31T16:00:00Z；endExclusive=2027-01-01T16:00:00Z |
| A17/A18 | 保留纳秒 Instant；正式 ZonedDateTime 契约保留地区 ID |
| A19/A20 | 合法事件真实时间点、非法无偏移输入 400:INVALID_TIME_INPUT |
| A22 | first=2027-01-01T01:00:00Z |
| A27/A28 | dayDuration=PT23H/PT25H；validity=PT30M |
| A29 | kolkataDate=2026-12-31；kathmanduDate=2027-01-01 |

A01～A07 不要求历史输出全部相等。保留 observe 形式；按原方案对固定值、明确随环境变化的值和实时观察分别建清单。至少核验 A01 JVM/实际偏移、A02 固定 Instant 与毫秒、A03～A06 类型语义/固定转换/精度关键输出、A07 显式与隐式业务日期/Instant/秒差。完整旧 JUnit 方法及断言通过仍是必要条件。对真实时钟输出按字段存在、合理类型/原有范围断言检查，不要求跨运行相等，也不把历史报告未覆盖的行为冒称为已验证。

### 5.2 输出提取与双来源核对

按行解析严格标记，分离 Axx RESULT、Axx CONTROL、历史 A01～A07 observe、ENV 和框架普通日志。优先从 XML 的 testcase/system-out 提取，并核对控制台；按多重集合保留重复，不能将重复覆盖进 Map 后比较。对包含等号、空格、方括号、负数、纳秒、JSON 文本的值保留原始语义，不误分割或泛化归一化；只移除 ANSI 色码、明确的行首尾空白和换行编码差异。历史允许重复键时按清单指定次数和值的多重集合验证。未知、缺失、重复（超过清单）或无法解析的正式字段必须失败。不得忽略不符合格式的业务记录而静默减少期望数量。

## 6. A32：反面实验及验收器自证

分为真实业务反面对照和验收工具故障注入两个层次。前者保留正常 JUnit 构建成功；后者使用独立合成证据或完整真实归档的隔离副本，预期验证失败，但工具自测应成功（成功捕获预期故障）。禁止更改原始证据、正式源码或留下故意失败的正常 Maven 测试。

### 6.1 真实业务反面对照

必须逐项按独立预期验证全部已有 CONTROL；不得只排除它们或仅检查存在。至少覆盖：

| 实验 | 预期行为 |
|---|---|
| A07 | 隐式 Instant 偏差秒：UTC 28800、上海 0、纽约 46800、伦敦 28800、印度 9000；显式结果固定 |
| A08/A11/A16 | 错误实现仅部分 JVM 碰巧正确，按 RPT-02 的五时区表分别校验 |
| A20 | defaultLocalEvent 随 JVM 变化，且不符合事件时间契约 |
| A21 | schedulerDefaultZone、defaultNext、registeredDefaultNext 随调度 Clock zone 变化；显式 UTC 对照固定 |
| A23/A29 | defaultDate 与 defaultDateMatchesBusiness 仅上海碰巧正确 |
| A25 | utcYear=2026 在全部五组一致但错误，正式业务年份=2027 |
| A27/A28 | 固定 24 小时结束偏差、预约默认策略及当地耗时误算；真实有效期固定 |
| A29 | 整小时截断使尼泊尔业务日期错误 |

其他固定 CONTROL 按各方案与清单核对；真实耗时等动态输出仅检查其独立约束（如非负、实际类型），不按固定数值比较。必须覆盖环境相关变化、有意改变业务配置、确定性错误和动态观察这四类，而非认为所有 CONTROL 都必须变化。

### 6.2 验收工具自身的故障注入

工具自测至少有一组完整最小正面 fixture 与以下独立故障案例。实际实现时记录每例精确输入、预期错误代码与断言；错误类别命名允许调整，但不得减少检测范围。

| 编号 | 注入故障 | 预期 |
|---|---|---|
| N01 | Maven 非零返回或无法启动 | FAIL，错误归因进程 |
| N02 | 少一个时区/工程或重复组 | FAIL，矩阵不完整/重复 |
| N03 | JVM 实际时区不符，命令正确 | FAIL，环境 |
| N04 | 少测试方法、同方法重复、XML 计数与节点不符 | FAIL，覆盖 |
| N05 | failure/error/skip 非零或 XML 无法解析/缺失 | FAIL，测试证据 |
| N06 | 缺少 RESULT 键、额外键、超出预期重复键 | FAIL，输出结构 |
| N07 | 单一 JVM 的正式 RESULT 被篡改 | FAIL，正确性及一致性 |
| N08 | 五组同一 RESULT 被同步改成同一个错误值 | FAIL，正确性；一致性可通过 |
| N09 | CONTROL 缺失、错误值、应变化的对照被抹平 | FAIL，反面对照 |
| N10 | 合法实时耗时变化且仍符合约束 | PASS，不误报 |
| N11 | 控制台与 XML 输出不一致 | FAIL，证据一致性 |
| N12 | 提交变化、工作树污染、版本不符 | FAIL，正式基线 |
| N13 | 证据文件改动且哈希不符、缺少元数据或无法归档 | FAIL，证据完整性 |
| N14 | 仅改变输出顺序 | PASS，多重集合不应依赖顺序 |
| N15 | 中断导致未完成矩阵、报告生成失败 | FAIL，非零退出，已有证据保留 |

每行包含多个子条件时需要分别测试，不能只验证其中之一。单元测试覆盖 parser/validator/report，执行器采用替身进程或注入执行函数验证失败与归档行为；另对本次真实完整归档做离线 verify，并在隔离副本上至少验证 N07/N08/N09/N11/N13 的错误路径（为验证业务校验本身，N07～N09/N11 可重新计算副本哈希并明确记录这是故障 fixture，不得将此机制暴露为自动接受新基线）。所有故障测试输出、实际状态与预期状态需可追溯。仅测模拟 fixture 不替代真实矩阵。验证工具可以发现已定义的错误，不宣称防御恶意伪造全部证据及清单。

## 7. A33：不同环境业务结果比较

对每个工程分别按实验 ID、键和值排序或使用 Counter 完整多重集合比较，并核对预期数量；输出缺失、额外及差异明细，包含工程、时区、实验、字段、预期/实际值及来源路径。不把两个工程相同的字段名称混为一个键。正式 RESULT 五组应完全一致，CONTROL 按各自策略验证，旧 observe 按原格式策略验证。

判定逻辑分开记录 executionComplete、environmentValid、testCoverageValid、expectedValuesValid、crossZoneConsistent、controlsValid、evidenceValid、toolTestsValid、reportGenerated 等检查；所有必需检查为真才可最终 PASS。N08 必须显示 expectedValuesValid=false 且 crossZoneConsistent=true，而不是简单地因为业务错误导致所有检查一律 false。无法计算的检查标记 NOT_EVALUATED，不得算作通过。

## 8. A34：自动化报告生成

生成 validation.json 与 report.md。JSON 为机器可读的结构化验收结论，Markdown 为人阅读的同源摘要。至少包含：

- schema/工具/预期清单版本，实际 Git 提交、执行起止、环境及每组实际 JVM 时区。
- 全部十组执行状态、返回码、测试数量/独立方法数/失败、错误、跳过、未运行项；60 个独立方法与 300 次执行分开。
- 每组及每实验正式 RESULT/CONTROL/旧 observe 数量、对照预期及差异，全部确定性结果或可追溯的结构化实际值文件。
- 各检查状态、失败原因与证据定位；已知警告与新增警告的摘要（Guice、重复 user.timezone、Manifest-JAR、Mockito agent 等），警告不自动当作失败或自动忽略异常。
- 原始证据 SHA-256、固定预期清单快照及关联报告，实验范围、未验证条件与正式验收建议。
- 工具自身测试与故障注入结果，包括预期 FAIL 实际被正确识别的证据；正面矩阵与故障 fixture 分开统计。

退出码建议 0=PASS，1=验证不通过，2=运行/证据/报告等执行错误；失败报告应尽可能生成，报告写入失败必须非零退出，不伪造成功报告。离线复验应使用同一预期清单及原始证据校验逻辑，结果语义一致（复验时间等元数据允许不同）。报告不得直接将仓库状态更新为通过；由 AI 复核原始证据及验收条件、编写正式 RPT-05 并更新 Git。

## 9. 验收标准

| 编号 | 条件 |
|---|---|
| AC-EXP05-01 | 一条命令执行真实十组矩阵；正确参数、独立 JVM、版本及实际时区均验证 |
| AC-EXP05-02 | 每组完整方法清单一致；300/300 执行通过、0 failure/error/skip，130 份预期 XML；A01～A29 完整回归 |
| AC-EXP05-03 | 独立固定预期清单可追溯并提前确定；198 个正式 RESULT/时区全部正确，旧 observe 及动态字段按原契约核验 |
| AC-EXP05-04 | 990 行正式 RESULT 按多重集合跨组一致，XML/控制台相互吻合 |
| AC-EXP05-05 | 已有 CONTROL 按独立策略验证，反面对照能揭示错误且正常 Java 构建通过 |
| AC-EXP05-06 | 工具自测覆盖 N01～N15 各子条件，独立真实归档副本故障注入及正面复验通过；N08 明确拒绝相同错误结果 |
| AC-EXP05-07 | 完整原始证据、提交前后状态、固定环境、命令、哈希及失败归档可追溯，未覆盖历史证据 |
| AC-EXP05-08 | 自动 JSON/Markdown 报告与退出码正确，失败及未执行组不能误报 PASS |
| AC-EXP05-09 | 原始归档离线复验成功且不修改原始证据，验证结论一致 |
| AC-EXP05-10 | 无未经确认的业务契约变化、依赖变更、删减测试；限制清楚；正式报告映射 OBJ-01-A 的 AC-A01～AC-A11 |

任何必要验收条件未满足均不得标记 EXP-05 或 OBJ-01-A 通过。报告明确实际测试方法/执行数量、证据不足及未验证边界。故障注入成功是工具自证成功，不是业务矩阵出现真实故障。

## 10. 交付与协作

1. AI 编写本方案；用户确认技术选型及范围。
2. AI 实现工具、清单、自测，静态核对并在可用环境运行工具自测，记录实际结果及未能运行的部分；补齐具体命令、完整方法与字段清单、故障测试清单，更新 PROGRESS 和工具 README，提交 GitHub。
3. 用户拉取同一提交，在本地运行正式矩阵及工具自测/故障注入命令，提供完整归档。若工具不符合验收则保留失败证据，AI 修复后使用新目录复验。
4. AI 独立复核日志、XML、独立预期及自动报告，编写 RPT-05；逐项映射 OBJ-01-A 的 AC-A01～AC-A11，再决定能否标记 Java 应用级目标通过。阶段性工程结论整理为跨实验研究发现；最终规范按后续研究及共同确认形成。
5. OBJ-01-A 正式通过后进入 OBJ-01-B，不提前启动 MySQL 持久化实验。

当前验收进度仍为 29/34。本次是方案提交，不是代码实现或实验结果。

## 11. 代码交付记录

实际实现位于 tools/timezone-matrix：run.py（执行、归档、故障副本、报告及复验入口）、core.py（解析、独立预期与验收）、expectations/manifest.json（固定清单）、tests/test_matrix.py（工具自测）。未改 Java 工程或 POM。清单包含 19+7 类、45+15 个测试方法，153+45 个 RESULT、58+133 个 CONTROL、77 个旧 OBSERVE。每组证据必须与固定值、逐区值或动态形状约束一致；原 JUnit 断言仍必须通过。

工具自测共 34 个独立方法（包括 failure/error/skip 子测试）；N01～N15 的具体用例名称及注入方式见 tests/test_matrix.py。真实归档副本 N07/N08/N09/N11/N13 自动执行，使用独立临时目录，仅保存判定记录。已有归档可 verify，不改原始文件。用户运行方式见工具 README。

当前仅完成实现与静态数量核对。AI 容器无法直接拉取 GitHub 且没有 Maven，尚未执行 Python 自测、Java 正式矩阵及真实归档故障注入；不将本次交付标记为已通过。正式运行基线仍为 29/34 已验收，待 A30～A34 证据。

## 12. 首次执行及修复记录

首次执行归档 20261212T160438Z-b512bafc（被测提交 dead3bb10215f5670472cdfb151db0c881027f71）：34/34 Python 自测，240/240 Java 测试、102 份 XML、810 行 RESULT；java-lab 五组及 Spring UTC Maven 构建成功。验收器遗漏 A21 四个 registration CONTROL 键（各六次），将合法输出判为 FIELD_COUNT。检查 RecordingScheduler.schedule、CronRegistration.capture、DefaultCronTest（2 次 capture）、ExplicitCronTest（4 次 capture）、RPT-03 第 6 节；确认每次 capture 注册两个任务，各输出类型及表达式两行，因此每 JVM 固定 24 行。原始控制台及 XML 的这 24 行多重集合一致。归档 ZIP SHA-256 88ef22593dd48135c927ffb8f751219f16acbe7bb92d85b5c0ceaf07fe5ca1b5，444 项归档文件哈希均与清单匹配，前后 Git 状态一致。剩余四组未执行，整体验收 FAIL，未执行真实归档故障注入。修复：manifest 增加四条 count=6 固定值规则，其他字段仍默认一次；校验全部出现次数及每次值，新增四个正/负自测；失败终端输出详细检查原因。未修改 Java 代码、POM、旧测试或原有预期值。待用户使用修复提交重新运行完整十组矩阵及 38 个 Python 自测。

修复后的数量：java-lab 58 CONTROL，spring-boot-lab 157 CONTROL，每 JVM 共 215 CONTROL（五组 1075 行）。原 198 RESULT、77 OBSERVE、60 Java 方法及 300 次执行预期不变。第 11 节保留首次交付的原始计数与状态，非修复后清单。
## 13. 正式运行及验收记录

修复提交 bf72c8d8de7a9af2e9ae799de201e98fb5e7e951 完整十组矩阵于 2026-12-12 UTC 运行通过。归档 20261212T160901Z-bf0d8092，300/300 Java 测试、130 XML、990 RESULT、1075 CONTROL、385 OBSERVE；38/38 Python 自测及五项真实证据副本故障注入通过。573 项原始证据 SHA-256 一致。AI 独立解析原始证据并使用同源 core.py 与 verify() 入口离线复验 PASS，返回码 0，归档不变。全部 AC-EXP05-01～10 通过，OBJ-01-A A01～A34 及 AC-A01～11 全部验收（指定范围）。详见 [RPT-05](../reports/RPT-05-java-timezone-automation.md)。前面方案及失败/交付记录为历史，不代表当前状态。下一步待用户确认后设计 OBJ-01-B 的 B01～B08。
