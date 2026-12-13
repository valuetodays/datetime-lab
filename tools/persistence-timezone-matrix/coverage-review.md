# EXP-09 执行候选版覆盖审查

本文件记录候选版覆盖边界，不是 RPT-09。2026-12-13 首次候选版已真实 CANDIDATE_PASS，详见[运行证据审查](candidate-run-01.md)。下表的“待验证”等为交付时状态；候选范围的真实验证结果见运行审查，未完成的正式覆盖项仍有效。正式方案和独立预期仍为验收依据。

| AC | 候选实现及证据 | 状态/限制 |
|---|---|---|
| 01 | 固定 Maven 依赖、实际 POM/tree、JAR 哈希、镜像/版本 | 待真实解析和执行 |
| 02 | RegistryTest、默认/精确覆盖、注解注册、映射构建、NULL、Unknown | 部分：尚缺完整 includeNullJdbcType=false 组合与独立 Date 自动映射实测 |
| 03 | 9×5 MyBatis/手写 JDBC 双向、独立 CLI seeds、双协议、拒绝及 NULL | 已编写，待验证；原始 JDBC 能力普查为 UTC/UTC |
| 04 | MP BaseMapper、entity/wrapper update、eq/apply/set、真实 XML、H03/H04、autoResultMap true/false | 已编写，待验证；MP 独立全局注册路径待补 |
| 05 | H01～06 核心矩阵、精度、负epoch、Long边界、NULL、fold、越界 | 部分：未完成全部命名 Session 的 Calendar 错配和所有边界组合 |
| 06 | 固定/动态 Clock、strictFill、覆盖、XML、逐步独立 CLI | 已编写，待验证 |
| 07 | DB NOW/UTC_TIMESTAMP/DEFAULT/ON UPDATE/NULL、Session 对照、逐步 CLI | 已编写，待验证；应用 fill 与 DB DEFAULT 同表直接对照待补 |
| 08 | 八配置、preserve=false、marker/plain、真实 S/C/连接ID | 已编写，待验证；逐配置直接 MyBatis 池化写读对照待补 |
| 09 | 单池同 ID 污染/拒绝/恢复 | 已编写，待验证 |
| 10 | 同错抵消与 CLI 存储 | 已编写，待验证 |
| 11 | Global 变化、主动淘汰、连接失效、旧/新物理连接及 CLI | 已编写，待验证；自然 maxLifetime/idleTimeout 观察待补 |
| 12 | P02/P03/P05 正确策略重建，P04 错误策略 | 已编写，待验证 |
| 13 | 双池隔离、非法 init | 已编写，待验证；第二池故意使用 P07 错配以保留反例，双池正确契约补充待做 |
| 14 | 核心及补充 4842 键、15环境 | 已编写，待验证 |
| 15 | 独立种子、双 CLI、实际绑定/读取、部分无代理对照、ODT/ZDT Reader 表示 | 已编写，待验证；无代理对照尚未覆盖全部连接池机制 |
| 16 | NEG01～17，NEG07 五 JVM 分项 | 已编写，待验证 |
| 17 | 同源离线重放、20类故障注入、输入/证据哈希 | 已编写，待真实执行及注入验证 |
| 18 | 历史代码不修改、失败归档、所有权清理 | 已编写，待真实执行 |

## 预期规模

- 核心 G04/G09：4842 框架写读键，936 写/3906 读。
- G02/G04 专项：1178 键（586 写、582 读、10 raw typed Instant 拒绝），264 OBSERVE、34 REJECT（计数自测在真实环境执行）；成功写的 CLI 行数由实际结果决定。
- G05/G06：32批，649 框架/拒绝键；463 逐步独立 CLI 行、305 最终 CLI 行。
- G07：54配置，228 CLI行；G08 Global变更/失效重建：75场景，450 CLI行；另15池复用淘汰、双 CLI已包含在1932核心行中。
- G03 MP专项：60条映射/SQL操作，18最终CLI行。
- G10：17类业务反例（NEG07五环境分项，共21证据键），20类归档注入。
- Java 13 单测、Python 23 单测，尚未实际运行；依赖/测试计数以实际归档为准。

机器清单由本提交确定性 model.py、matrix_model.py、audit_model.py 在连接 DB 之前展开并归档，verify 同提交重建比较；候选清单不是全部正式验收清单。无参数入口运行候选版。CANDIDATE_PASS 仅表示候选实现的自动化验证成功，不能代替正式 AC18 项验收。未完成项不删除、不降格为已通过。初次真实执行可先暴露构建、依赖及实现问题，保留 FAIL。

## 补充执行版本

[补充预期](supplement-expectations.md) 与独立 supplement_run.py 已实现 S01～S09，针对表内 AC02/03/04/05/07/08/11/13/15/17 的主要缺口。18批、215行、430 CLI、108 UTC 独立 JDBC Reader、5类补充归档变异；自然回收为观察。当前尚未真实构建或执行，不能把代码覆盖等同正式 AC PASS。最终仍核对非典型组合的范围限制及同一 HEAD 回归证据。

## 真实补充与回归审查

2026-12-13 同提交 f2c2038 的两个归档均真实通过，新增缺口覆盖已有实际证据，详见 [candidate-run-02.md](candidate-run-02.md)。该文件逐项审查14项满足、4项明确证据缺口，不以原交付表的待实测状态替代最新实测。下一步仅 AC02/04/09/15 定向补证。B25～31 尚未正式验收。

AC02/04/09/15 收尾探针已编写，见 [冻结预期](closure-expectations.md)，尚未真实执行；原候选与补充证据保留。最终使用同HEAD的三个独立执行归档，复核全部AC后才验收。

## 最终正式验收

2026-12-13，同一最终被测提交 c8a9f359a96baf54bbff532709222d1c8110fc4b 的三个归档均真实通过。AC02/04/09/15 收尾证据核查通过；全部18项AC正式满足，B25～B31通过。最终结论及独立复核限制以 [RPT-09](../../docs/reports/RPT-09-persistence-framework-time.md) 为准。本文件此前各阶段缺项记录保留为历史。
