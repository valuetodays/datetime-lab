# RPT-10：订单业务生命周期与时间持久化实验报告

状态：2026-12-13 正式验收通过（B32～B35）。OBJ-01-B累计35/49；OBJ-01总体仍未通过。依据[正式方案](../experiments/EXP-10-order-time-persistence.md)、[独立预期](../experiments/EXP-10-order-time-persistence-expectations.md)与[覆盖审查](../../tools/order-timezone-matrix/coverage-review.md)。本报告只接受指定环境、契约及场景，不作最终生产规范。

## 1. 版本与证据

| 轮次 | 实际被测HEAD | 归档 | SHA-256 | 结果 |
|---|---|---|---|---|
| 1 | 69a3e8db0d48e6f5c6743e737b6776d5bb78c342 | 20261213T112302Z-5cca0136.zip | 5458505af58ad405c4b73700a6ad1faf108ab6cf3f6cee3886b905fde1052264 | 候选通过，运行时MAP、DST offset及runId键证据缺项 |
| 2 | bc9e33363df4eee416bc6d10e84ae613ad827b0d | 20261213T113838Z-9758fbd2.zip | 93f39dba615312d3f1a4680da2c35173adf99f2b013dfd290462d9685b957558 | 1055 DATE参数Handler断言失败，资源保留 |
| 3（正式） | 796685184ac8948442d35ee8d01b3b57d6ef1e22 | 20261213T114734Z-76107b20.zip | fdda80ac98e0f9bb8fc9cb7e0b0011c29c34a6b99ed6708618160ec5238f477a | CANDIDATE_PASS，cleanup OK |

前两轮见[首轮审查](../../tools/order-timezone-matrix/candidate-run-01.md)、[第二轮审查](../../tools/order-timezone-matrix/candidate-run-02.md)，不把不同HEAD的结果拼接为最终矩阵。第三轮同一HEAD完整执行，UTC 2026-12-13 11:47:34.001664～11:51:18.755642，约224.75秒（封存前执行，不含后续故障注入及清理）。manifest SHA-256 decf44b07ecc6c51c8ed90f5c85cd66497c62ff8f05f4dfd03221c07d8d440d7，三轮冻结逻辑键不变。

第三轮AI独立重算ZIP与75项封存文件SHA-256，166项输入前后哈希映射相同、受控工作树为空、HEAD一致；外部cleanup JSON与归档内部对象相同，容器/卷/网络均不存在。用户终端明确记录第二轮recover_failed成功；恢复清理独立JSON未另上传，不声称已核验其原始文件。原始ZIP仅本地/对话保留，不提交原始环境日志。第三轮两个Surefire XML合计6方法，0失败/错误/跳过；22 Python自测全部通过。五份verbatim领域/Handler来源记录源和目标哈希一致。未逐个从GitHub下载并重新计算全部166项源文件，也未在AI环境重新执行Maven/MySQL或同源19类注入，注入结论依据用户真实执行生成的记录和四维结果核对。

## 2. 环境及固定契约

VMware Ubuntu 24.04.4 LTS x86_64；Temurin 25.0.2+10-LTS、release21、tzdb2025b；Maven3.9.11、Python3.12.3、Docker29.5.2、Compose v5.1.4；Spring Boot3.5.16、MP3.5.19、MyBatis3.5.19、MyBatis-Spring3.0.6、HikariCP6.3.3、Connector/J26.10.0、protobuf4.36.1；MySQL server/CLI8.4.11，固定镜像 linux/amd64 digest 0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364。驱动 JAR SHA-256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e。真实依赖tree/effective POM、JAR哈希、类来源、DDL、权限和真实连接状态保存在转录。MySQL System UTC，Global +00/+08/-05，JVM UTC/Shanghai/New_York/London/Kolkata；K3驱动UTC、force=true、preserve=true，正常Session UTC，严格SQL Mode、客户端PreparedStatement、微秒精度。管理员实验编排改变Global，应用账号仅schema DML；未将统一Global视为前提。

三候选分别 TS6、明确UTC字段DT6、BIGINT epoch微秒，独立表与显式Mapper/Handler；DATE为业务日期，不是instant。订单ID包含runId及环境场景，可逆映射到冻结逻辑键。

## 3. 独立复算及数量

独立Python脚本直接解析2139条转录（1386 SQL、277 open、277 close、199 command）；65批真实JVM；41451 TRACE、4623 STATE、1551 TX、1515 APP/JDBC/OP各一、315 REJECT。未调用被测Java或仓库同源校验器，依据冻结输入、整数微秒和Python datetime/zoneinfo复算实际APP、JDBC、CLI和过期布尔、DST offset、量化及连接角色身份、事务结论，并核对1055处DATE映射；全部符合。核心23场景阶段等价组各45组合，实际值一致。固定预期于首轮前冻结，非根据实际输出生成。

| 项目 | 实际 |
|---|---:|
| 基础环境 / 契约组合 | 15 / 45 |
| 核心检查点 | 1035 |
| 精度专项 | 225 |
| DST检查点 | 36 |
| 独立seed | 99 |
| NEG检查点（含前置） | 119 |
| 量化 | 36 |
| pool | 1 |
| 合计 | 1551 |
| 独立APP/JDBC常规快照（各） | 1515 |
| 双CLI观察（含预期无行90） | 3102 |
| 实际CLI行 | 3012 |
| 核心过期布尔 | 3105 |

核心495创建、315成功支付、135窗口拒绝、45重复拒绝、45无写判断。1055写SQL（665 INSERT、387 pay、3 badPay），2175 SELECT，3230 MAP。1055 DATE写映射全为LocalDateTypeHandler；第二轮1055 UnknownTypeHandler已完全消除。9处XML显式javaType/Handler及无数据库Mapper测试证明参数映射契约，不以动态分派成功替代明确映射。计数是实际执行/检查点，不是独立测试方法数。

## 4. 业务结果与边界

- B32：固定Clock创建只读取一次；T0=2026-12-31T17:30Z，核心订单的createdAt写入并重载，在正常支付后仍保持原值。故意错误更新NEG09改变createdAt到17:45Z，有效期仅900秒，检测成功。
- B33：合法窗口 [created,expired)，等于创建允许、之前1us拒绝、截止前1us允许、等于截止或之后1us拒绝；重复支付不覆盖原paidAt，拒绝路径没有DML、独立读原行不变。135窗口拒绝及45重复拒绝符合原异常。
- B34：固定真实1800秒有效期；重载后未支付在截止前1ns/等于/之后1ns分别false/true/true，已支付均false。核心3105断言全部正确。
- B35：未支付paidAt及settlement均NULL；UTC 2026-12-31 15:59:59.999999Z支付结算2026-12-31，16:00Z结算2027-01-01。支付所属业务日期取自订单业务ZoneId，而非创建日、JVM或UTC日期。90个合法CLI seed及9个错误日期seed独立读取，错误seed识别为INVALID_SETTLEMENT。

三种存储均按各自契约在指定矩阵保持核心语义正确；TS CLI +08表示变化而epoch保持，DT双CLI保持UTC字段，BIGINT保持微秒整数；不把NULL/0/无行混淆。不能由此判断某一种存储在所有业务或版本下最佳。

## 5. 精度、DST及反例

135次超微秒输入在DML前明确拒绝（45创建、90支付）；90次正常前置创建。36量化值中18次半入跨边界：Q02 17:59:59.999999999Z截断到17:59:59.999999Z，半入18:00Z改变支付有效性；Q03 15:59:59.999999999Z截断仍为上海12-31，半入16:00Z变为01-01。TS/DT为实际驱动与数据库路径，BIGINT显式整数策略，不称数据库自动量化BIGINT。

18纽约订单、36实际DST offset事件：gap 06:45Z(-05)～07:15Z(-04)，07:00Z支付；fold 05:45Z(-04)～06:15Z(-05)，06:00Z支付。两者1800秒，业务结算日期正确，重载对象offset直接取证。未付paid offset NULL。23/25小时统计周期留EXP-11。

NEG01 错误LOCAL/false/true Shanghai/-05：应用读回原T0，独立存储观察+13h；正常保护拒绝写、CLI无行。NEG02 DT错加8h/读减8h同错往返。NEG03～05 JVM/创建日/UTC日误算；NEG06 秒当微秒；NEG07 量化跨边界；NEG08 NULL读0、wasNull=true，原域拒绝epoch0；NEG09 误更新创建；NEG10 45组同错2026-12-31，应用均INVALID_SETTLEMENT。60个非NULL反例检查点命中错误，NEG08另证据。池污染同ID1681，Session -05而C UTC，拒绝写且CLI无行，恢复新ID1683。不是B42多应用验收。

## 6. 四维验收及注入

第三轮机器 coverage/correctness/consistency/evidenceValid 全true，issues空，cleanup OK。19种真实副本注入记录全部passed；8种覆盖故障（MISSING/DUPLICATE/EXTRA/JVM/GLOBAL/SESSION/READER_ID/COMMIT_ORDER）coverage=false，证据有效，后续不判定；SQL_COLUMN/REJECT_MUTATION/MAPPING/DST_OFFSET正确性false、一致性true；SINGLE_RESULT/UNIT/NULL_ZERO/PRECISION/SETTLEMENT正确性与一致性false；ALL_RESULT 45组同步错，正确性false、一致性true；HASH证据无效，后续不判定。机器记录MISSING的issues为空字符串但coverage维度正确，属于诊断信息局限，不是正常路径结果或缺项。自动程序的formalAcceptance=false保持原样，由本报告独立签发研究验收。

## 7. 验收标准逐项结论

| ID | 结果 | 证据 |
|---|---|---|
| AC-EXP10-01 | PASS | 固定版本、镜像、15环境45契约、实际STATE、账号权限 |
| AC-EXP10-02 | PASS | 五份原样来源哈希、单次Clock、旧工程未改 |
| AC-EXP10-03 | PASS | 495核心创建、重载及更新后原值 |
| AC-EXP10-04 | PASS | 315核心支付、180拒绝及无DML、原行 |
| AC-EXP10-05 | PASS | 1800秒与3105核心过期布尔 |
| AC-EXP10-06 | PASS | NULL、跨午夜/年、9错误seed |
| AC-EXP10-07 | PASS | 三DDL、3230 MAP、实际绑定、1055 DATE修复 |
| AC-EXP10-08 | PASS | 135精度拒绝、36量化、36 DST offset |
| AC-EXP10-09 | PASS | 99独立seed、双CLI、独立JDBC/APP、连接与事务、run键 |
| AC-EXP10-10 | PASS | NEG01～10及池污染拒绝恢复 |
| AC-EXP10-11 | PASS | 1551键、45组合、23核心等价组、四维独立 |
| AC-EXP10-12 | PASS | 22 Python/6 Java、19注入、归档重放记录、75哈希、清理OK |
| AC-EXP10-13 | PASS | 不修改已验收历史实验、未验收B36～49或制定规范 |

## 8. 结论及后续

B32～B35正式通过，OBJ-01-B 35/49（71.43%）。限制：指定MySQL System UTC、五JVM、三Global、三契约、固定样本和技术版本；未覆盖其他SQL Mode的主业务矩阵、其他数据库版本、并发支付、统计查询、HTTP、跨环境迁移、多应用或最终自动化综合验收。三种存储在本实验范围内有效，不宣称对所有时间范围、性能或系统均适合。下一阶段EXP-11仅B36～38，先讨论并确认方案及预期后实施。保留历史候选及失败归档。
