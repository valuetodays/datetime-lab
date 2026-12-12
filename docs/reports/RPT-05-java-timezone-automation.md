# RPT-05：Java 多 JVM 时区自动化及综合验收报告

## 1. 基本信息

| 属性 | 内容 |
|---|---|
| 报告编号 | RPT-05 |
| 关联实验 | [EXP-05](../experiments/EXP-05-java-timezone-automation.md) |
| 关联目标 | [OBJ-01-A](../objectives/OBJ-01-A-java-application.md) |
| 覆盖范围 | A30～A34；A01～A29 综合回归 |
| 前置报告 | [RPT-01](RPT-01-java-native-time.md)、[RPT-02](RPT-02-java-business-time.md)、[RPT-03](RPT-03-spring-boot-time.md)、[RPT-04](RPT-04-java-time-boundaries.md) |
| 实验日期（UTC） | 2026-12-12 |
| 正式被测提交 | [bf72c8d8de7a9af2e9ae799de201e98fb5e7e951](https://github.com/valuetodays/datetime-lab/commit/bf72c8d8de7a9af2e9ae799de201e98fb5e7e951) |
| 正式运行标识 | 20261212T160901Z-bf0d8092 |
| 验收结果 | PASS；A30～A34 通过；OBJ-01-A 34/34 项通过（指定范围） |

## 2. 实验环境及证据

实际环境：Windows 11 amd64、Eclipse Adoptium Temurin 25.0.2+10-LTS、Maven 3.9.11（3e54c93a704957b63ee3494413a2b544fd3d825b）、Python 3.12.7、Locale zh_CN、UTF-8、Java 编译目标 21；tzdb 2025b；Spring Boot 3.5.16、Spring Framework 6.2.19、Jackson/JSR310 2.21.4；契约 ObjectMapper 时区 UTC。版本与固定清单一致，实际 JVM 时区由两工程的环境测试及全部 XML 属性核对。

证据来自用户提供的 20261212T160901Z-bf0d8092.zip。ZIP SHA-256：

`9bad1bf209757bd1123fb1c3b8e8dbeed03a4fac286eb8723e358292fe8d4a59`

归档清单 573 项原始证据哈希全部匹配；10 份控制台日志及 130 份本轮 Surefire XML（不含 preexisting-surefire）、前后环境/Git 状态、执行元数据、自测日志、故障注入结果、固定预期快照与自动报告均在归档。原始证据由用户本地保留，不提交仓库。归档自检清单、validation.json、report.md 为派生文件，不纳入原始证据哈希清单自引用；本次离线复验额外验证三者前后哈希也不变。

前后 Git HEAD 均为正式被测提交；before.json 与 after.json 相同，57 项输入文件 SHA-256 一致，过滤后的工作树状态为空，仅允许 local-reports 等既有实验归档的未跟踪记录。前后状态是快照，不等于独立证明运行全过程未被改变。固定清单归档快照的 CRLF 归一为 LF 后，Git blob SHA-1 为 `655045b5956cf405b5e0d951314331c7da3a9e25`，与该提交的 manifest.json Git 对象一致；SHA-256 为 `8d5d827e9ad4df1caa2ddd211dfcd9676b7c0a3244e13ece4c4f0d7a1dab7e38`，与执行前后记录的对应输入哈希一致。

| 工程 / 时区 | console.log SHA-256 |
|---|---|
| java-lab / UTC | 98f286971efbb7640745c8f7643ed8180eff4015d0f6eb3d2da0aa226861aebf |
| java-lab / Asia/Shanghai | 72368d24ac3773685ab243ead15b5584846b71271f6ba592e6b77275dc34470b |
| java-lab / America/New_York | ad6f1171e3e002d71aeb28b4f19d903a5651657c9d5a1db1ce948ccc542a0875 |
| java-lab / Europe/London | 334a83434e43943b944caa3f75b39e283aba24b62a4d96b84505d76fdb71b55d |
| java-lab / Asia/Kolkata | b0e10d480c07a2847fe244659438ac4fd5047e4c8990a50313930b60aba9533b |
| spring-boot-lab / UTC | af2a5edba63de024f76bee79ef85a834963be9850e9cd201d7ca11e9ad8ba27c |
| spring-boot-lab / Asia/Shanghai | 74f31b201ced87d5784824b961f48a370ec3222012f28f1428620af78a9b3c8e |
| spring-boot-lab / America/New_York | 43ae6bb86ac8f58de4cce42f3b21d267ea60efc6ec5e88b3ed2129f309545e26 |
| spring-boot-lab / Europe/London | 4577d029b42fe5b0e7dbbfd2cae86b391a4a50fbfff6130f4a9f94a7ff3f2ca9 |
| spring-boot-lab / Asia/Kolkata | 17850ce471454f6e25444a1914f5f0578ba6336f75103f27757227bbcc8b9f50 |

## 3. 首次失败及修复

首次提交 dead3bb10215f5670472cdfb151db0c881027f71，归档 20261212T160438Z-b512bafc。34/34 Python 自测通过，java-lab 五组及 Spring UTC 共 240/240 Java 测试通过、102 份 XML、810 行 RESULT；工具拒绝 Spring UTC，剩余四组未执行。具体原因是 A21 四个 registration CONTROL 字段各合法出现六次，但首次固定清单遗漏这 24 行。根据 DefaultCronTest 的两次 capture、ExplicitCronTest 的四次 capture，以及每次捕获两个任务的表达式和 Runnable 类型独立推导次数，依据 RPT-03 确定表达式与包装类型，而不是自动学习实际输出。

修复版为上述正式被测提交：四条规则增加 count=6，所有其他规则默认一次；校验每次出现的值，新增恰好六次、少一次、多一次及单值错误四项自测。没有修改 Java 源码、POM、旧测试或原有正确性预期。首次失败保留在 EXP-05 第 12 节，未计入正式矩阵。首次 ZIP SHA-256 为 `88ef22593dd48135c927ffb8f751219f16acbe7bb92d85b5c0ceaf07fe5ca1b5`，444 项原始证据哈希均匹配。修复后从头执行全部十组，未拼接新旧提交的证据。

## 4. A30：真实多 JVM 执行

从仓库根目录执行：

```bash
python tools/timezone-matrix/run.py
```

java-lab 每组独立 Maven clean test，使用 -Duser.timezone；spring-boot-lab 每组使用 -Dlab.timezone，POM 将其传入独立测试 JVM。依次执行十组。run.json 记录开始 2026-12-12T16:09:01.090677Z，结束 2026-12-12T16:10:05.637885Z，约 64.55 秒，含工具自测及矩阵执行阶段，不将此用作性能基准，也不宣称包括之后所有报告/故障注入时间。十组执行元数据均 COMPLETED、Maven 返回 0、报告已归档；控制台均有 clean 与 BUILD SUCCESS。

| JVM 默认时区 | java-lab | spring-boot-lab | 合计 |
|---|---:|---:|---:|
| UTC | 45/45 | 15/15 | 60/60 |
| Asia/Shanghai | 45/45 | 15/15 | 60/60 |
| America/New_York | 45/45 | 15/15 | 60/60 |
| Europe/London | 45/45 | 15/15 | 60/60 |
| Asia/Kolkata | 45/45 | 15/15 | 60/60 |
| 合计 | 225/225 | 75/75 | 300/300 |

0 failure、0 error、0 skip；每组类及方法清单逐一与固定清单一致（java-lab 19 类 45 方法，Spring 7 类 15 方法），60 个独立方法、300 次执行，包含两个环境校验方法。130 份 XML（95+35）与控制台的实验输出及 ENV 多重集合吻合。旧报告累计执行次数不再加到本次独立方法或正式矩阵数量。

## 5. A31、A33：正面正确性及跨环境一致性

| 工程 / 每时区 | RESULT | CONTROL | OBSERVE |
|---|---:|---:|---:|
| java-lab | 153 | 58 | 77 |
| spring-boot-lab | 45 | 157 | 0 |
| 合计 | 198 | 215 | 77 |
| 五时区合计 | 990 | 1075 | 385 |

全部输出键、出现次数及值/规则均符合固定清单。198 个正式 RESULT 分别来自 A08～A16（39）、A17～A22（45）、A23～A29（114）；每个工程按完整键值对多重集合比较，五组无差异。A01～A07 保留原 OBSERVE 格式；固定观察值、环境相关值及动态值按独立预期或形状规则验证，不将所有观察强行要求相等。动态观察的语义约束另由原 JUnit 断言承担。A21 四个注册诊断字段每组各六次，均符合独立预期；重复项未去重。

AI 额外独立解析原始控制台与 XML，核对所有 300 个 testcase、990 行 RESULT、1075 行 CONTROL、385 行 OBSERVE、环境诊断以及证据哈希，未发现差异。固定清单来自已提交的方案、测试代码和历史报告，不以本次第一组结果定义真值。

## 6. A32：反面对照与工具自证

正常业务矩阵中的反面对照保持正常构建通过，但独立断言明确识别隐式时区依赖、错误的固定时长、丢失偏移、错误业务日期等，见 RPT-01～04 及固定清单。38 个 Python 自测均通过（selftest.log：Ran 38 tests in 10.559s，OK），覆盖 EXP-05 N01～N15 的执行、矩阵完整性、时区、覆盖、XML、字段数量/值、相同错误、CONTROL、动态值、双来源、版本/工作树、证据哈希、顺序、报告失败/中断等路径，含新增四个多次出现字段测试。自测日志中故意触发的 FAIL JSON 是负面 fixture 预期输出，不是正式矩阵失败。

另在本次真实归档的临时隔离副本中执行五种故障注入，全部命中预期错误；原始归档未改动：

| 编号 | 注入及预期 | 实际关键检查 | 自证结果 |
|---|---|---|---|
| N07 | 单组 RESULT 错误，副本重新封存 | expectedValuesValid=false，crossZoneConsistent=false；FIELD_VALUE/CROSS_ZONE | 通过 |
| N08 | 五组同一个 RESULT 改成相同错误值，副本重新封存 | expectedValuesValid=false，crossZoneConsistent=true；FIELD_VALUE | 通过 |
| N09 | CONTROL 错误，副本重新封存 | controlsValid=false；FIELD_VALUE | 通过 |
| N11 | XML/控制台不同，副本重新封存 | evidenceValid=false；DUAL_SOURCE（另有 FIELD_VALUE/CROSS_ZONE） | 通过 |
| N13 | 证据文件修改，不重新封存 | evidenceValid=false；HASH | 通过 |

五个副本的 actualStatus 均为 FAIL、passed 均为 true，辅助检查为 null 是隔离故障验证不递归执行自身的约定。N08 是关键实验：一致性为真但正确性为假时，总体必须失败。不把故障注入当成真实业务运行发生的五次错误，也不把它们计入 300 次 Java 测试。哈希与负面测试能发现定义的异常，不构成防恶意伪造全部证据和清单的保证。

## 7. A34：自动报告与离线复验

正式归档中的 validation.json、report.md 均为 PASS；九项检查全部 true，issues 为空，报告数量与原始证据一致。失败归档则保留错误及未运行组，初次工具误拒绝未返回 PASS。

AI 在隔离容器解压归档，不重新执行 Maven；通过 GitHub 读取正式提交 core.py，重建后以 Git blob SHA-1 `943056a1712c4f04d2a0e8ce882ff32e83dcf120` 核对逐字节一致。将已核实的固定清单作为可信基线，直接调用从同一提交 run.py 原样取出的 verify() 函数（独立入口包装，非用户 Windows 上再次运行完整 CLI）。实际结果：PASS，返回码 0，九项检查全 true，tests=300、xml=130、independentMethods=60、result=990，issues=[]。复验前后原始证据哈希及 validation.json、report.md、evidence-hashes.json 的哈希完全相同。故离线复验的同源核心及验收入口逻辑在真实证据上通过，未修改归档。用户本地完整 CLI verify 可选复验，不是重新运行 Java 矩阵的必要条件。

## 8. EXP-05 验收

| 验收编号 | 结果 | 依据 |
|---|---|---|
| AC-EXP05-01 | 通过 | 十组真实独立 Maven/JVM、参数与实际时区 |
| AC-EXP05-02 | 通过 | 300/300、130 XML、60 方法完整、零失败错误跳过 |
| AC-EXP05-03 | 通过 | 独立固定清单与被测 Git 对象一致；198 正式字段/时区正确，旧观察遵循规则 |
| AC-EXP05-04 | 通过 | 990 RESULT 跨组一致、双来源吻合 |
| AC-EXP05-05 | 通过 | 1075 CONTROL 符合策略；正常构建仍成功 |
| AC-EXP05-06 | 通过 | 38 自测与五种真实证据故障注入；N08 正确性失败而一致性成功 |
| AC-EXP05-07 | 通过 | 573 原始证据哈希、57 输入文件前后哈希、提交/命令/环境与首次失败归档 |
| AC-EXP05-08 | 通过 | 两次运行正/负报告与退出状态、未执行组不计通过 |
| AC-EXP05-09 | 通过 | 同源 core.py 与 verify() 离线复验，返回 0，证据不变 |
| AC-EXP05-10 | 通过 | 未修改 Java 代码、断言、依赖；范围限制与目标验收映射如下 |

A30～A34 正式通过。此前 A01～A29 的指定样本及环境回归均通过。

## 9. OBJ-01-A 综合验收

| 验收编号 | 结果 | 依据 |
|---|---|---|
| AC-A01 | 通过 | RPT-01：Java 原生类型、API、时区及精度 |
| AC-A02 | 通过 | RPT-02：订单、报表、预约及耗时 |
| AC-A03 | 通过 | RPT-03：Spring Boot/Jackson 契约及默认行为 |
| AC-A04 | 通过 | RPT-03：MockMvc API 请求响应链及错误输入 |
| AC-A05 | 通过 | RPT-03：Cron 计划时间和真实注册链，不是实际线程触发 |
| AC-A06 | 通过 | RPT-04：日/月/年、闰年、DST、非整小时偏移 |
| AC-A07 | 通过 | RPT-05：五 JVM 的全部 198 正式字段一致 |
| AC-A08 | 通过 | RPT-01～05：独立固定预期、原断言及结构校验 |
| AC-A09 | 通过 | RPT-01～05：反面对照及 N08 等故障注入 |
| AC-A10 | 通过 | RPT-05：一键自动化真实矩阵、离线复验 |
| AC-A11 | 通过 | RPT-01～05：提交、环境、日志、XML、清单、故障及哈希 |

OBJ-01-A 已正式完成 34/34 项，11 项目标验收标准均通过（已定义环境、版本、样本和契约范围）。总体 OBJ-01 仍在验证中；数据库持久化尚未验证。跨实验阶段性研究结论见 [FND-01](../findings/FND-01-java-timezone-independence.md)。

## 10. 警告与限制

Guice Unsafe 弃用、java-lab 的 Surefire 重复 user.timezone、Windows Manifest-JAR 路径及 Spring Mockito/Byte Buddy 动态 agent 等警告均留在原始归档；本次没有导致测试、输出、证据校验失败。不因此宣称未来版本不受影响。当前实际 Java 运行时为 25 而非编译目标 21。真实正面运行只覆盖 Windows 11、当前指定版本、五个 JVM 默认时区、已定义业务时区与样本；隔离容器只执行离线 Python 验证，不代表 Linux Maven 矩阵通过。未验证数据库/JDBC/MyBatis、Docker、全部历史或未来时区规则、系统时钟回拨、闰秒、Spring Cron DST 实际线程触发或真实 HTTP 网络。工具对证据和工作树的检测是已定义约束，不保证抵抗恶意篡改。自动报告文件本身不作为可信独立输入；正式判断另核对原始证据。其 CLI 退出码的全部异常路径仍以测试范围为限。

## 11. 下一步

保留正式成功和首次失败的全部本地证据。Java 应用级研究阶段结束，无需再次运行已验收矩阵。下一阶段在用户确认后按 [OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md) 设计 MySQL 原生时间机制实验（B01～B08），再逐步引入字段类型、JDBC、持久化框架及完整 15 种基础组合。尚未开始 MySQL 实验；不提前把阶段性 Java 发现推广成数据库规范。
