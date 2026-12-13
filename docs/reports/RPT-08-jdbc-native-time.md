# RPT-08：JDBC 驱动原生时间机制及时间类型映射

## 1. 验收结论与证据定位

- 实验：[EXP-08](../experiments/EXP-08-jdbc-native-time.md)、[独立预期](../experiments/EXP-08-jdbc-native-time-expectations.md)。
- 正式被测提交 [a51ac6d49e165f91fcf99bc32ee36ff69341e966](https://github.com/valuetodays/datetime-lab/commit/a51ac6d49e165f91fcf99bc32ee36ff69341e966)。
- 正式归档 `20261213T062236Z-ec6edea8.zip`，SHA-256 `f5eeb10f673c00739ee2911bdbd769323aa1bc9cd3a34cbd1c8efcd3f1a6ddd1`。执行2026-12-13 06:22:36.808401Z～06:24:41.584749Z（北京时间14:22～14:24，约125秒，不含后续复验/清理）。
- 自动化 PASS；四维均通过、0校验错误。独立复核支持 B16～B24 指定范围验收，[OBJ-01-B](../objectives/OBJ-01-B-mysql-persistence.md) 累计 B01～B24（24/49），整体目标未通过。AC-B03/B04 在本次原生JDBC范围通过，完整业务15组验收仍未进行。
- 用户终端 Cleanup: OK；独立 cleanup JSON 未随ZIP提供，不宣称已核对该文件。沿用RPT-07接受终端清理证据的限制；保留原始ZIP、目录及本地cleanup记录。
- 复核者独立重算ZIP及461项原始证据SHA-256、检查48项受控输入前后映射及HEAD/controlledStatus一致、对6项核心文件从GitHub固定被测提交重算SHA-256并匹配（Probe、ConfigProbe、model、engine、run、test_model）；其余42项未逐文件对远端重算，用户同源复验已检查全输入。独立解析1394条原始事件及7457个CASE，220个JDBC批连接ID唯一、逐键核对实际JVM/Global/SQL Mode/协议配置、5433读取的正式值/类型与预期、5068 CLI观察覆盖及4740项正式值（含种子）。独立另行复算G07全部810写及4248读、520精度写入及8个双候选观察。未在AI环境重新运行同源入口、MySQL或13次故障注入；用户本地同源重放和注入通过，AI核对其各维度结果。证据和限制分开记录。

## 2. 环境

VMware Ubuntu 24.04.4 LTS / x86_64；Temurin 25.0.2+10-LTS、tzdb 2025b、编译目标21；Maven 3.9.11、Python 3.12.3；MySQL server/CLI 8.4.11，固定镜像 linux/amd64 `mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364`。驱动 mysql-connector-j-26.10.0，实测 revision fac9201148ebe3f84a5754cb86ebbacaf1cdce7f。运行jar SHA-256：

| jar | SHA-256 |
|---|---|
| mysql-connector-j-26.10.0.jar | cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e |
| protobuf-java-4.36.1.jar | 26434a93561a1a44bf7157b2630fa73a5b4d8df20e94df167bc03fcd14abd7e4 |

主矩阵 m01，System UTC，Global动态切换 +00/+08/-05；五个真实JVM启动时区 UTC/Shanghai/New_York/London/Kolkata。m05/m09/n01/n02用于补充连接配置。普通TCP账号仅SELECT/INSERT，CLI独立会话保留既有最小授权。每批记录真实Session/Global/System、账号/UUID、JVM与驱动偏移、SQL Mode及缓存、实际协议。不是14份Compose逐实例全部验证，也不是完整业务层验收。

## 3. 覆盖统计

| 组 | 写入尝试 | 读取尝试 |
|---|---:|---:|
| G01/02 | 180 | 180 |
| G03/G04 | 55 | 60 |
| G05 Calendar | 40 | 40 |
| G05其他API、文本、Long、NULL、传统Date/Time、二进制映射 | 103 | 69 |
| G06精度 | 504 | 512 |
| G06关闭小数秒 | 16 | 0 |
| G06 TIME、Duration、BIGINT | 24 | 92 |
| G06范围、DST | 236 | 188 |
| G06附加属性、TIME精度、零日期 | 56 | 44 |
| G07核心及跨契约 | 810 | 4068 |
| G07 ODT/ZDT补充 | 0 | 180 |
| 合计 | 2024 | 5433 |

7457/7457 唯一键执行；7350次正常返回、107次SQL_ERROR，其中54次正式预期拒绝（32写、22读），53次探索性SQL_ERROR。355个OBSERVE中302成功、53拒绝，均仅计执行与观察，不宣称全部映射可用。其余7102个正式/控制键均符合其独立预期（含NULL、拒绝和错配反面对照）。1958个成功写入各由UTC与+08:00 CLI读取，共3916；576个独立CLI种子各读取两次，共1152。5068观察中4740个正式值核对通过（其余328为164成功探索写的两次观察）。不将SQL_ERROR数量当验收错误数。220批、13连接专项、12/12 NEG、13/13归档注入、27/27 Python、7/7 Java（0 failure/error/skip）。

## 4. JDBC 连接与 Session（B16～B20）

C01原始属性null（证据<UNSET>），实际转换采用LOCAL；C02显式LOCAL，不能混称原始属性相同。15配置组在指定3种对照环境与冬夏样本符合独立公式。Force只影响相应新连接，独立既有Session和Global保持；SERVER下force无实际改变。Preserve关闭时普通Timestamp使用JVM表达，不能单靠连接区/Session一致保证instant。显式Calendar覆盖相应Timestamp转换时区。

固定T1=2026-12-31T17:30:00Z、epoch1798738200，J=Shanghai、G=-05:00 的对照：

| 配置 | UTC CLI 实测 | 相对T1 |
|---|---|---|
| C01 默认 LOCAL/false/true | 2027-01-01 06:30 | +13h |
| C04 SERVER/false/true | 2026-12-31 17:30 | 0 |
| C06 UTC/false/true | 2026-12-31 22:30 | +5h |
| C07 UTC/true/true | 2026-12-31 17:30 | 0 |
| C11 UTC/true/false | 2027-01-01 01:30 | +8h |

NEG_ROUNDTRIP实测：JDBC同连接读回1798738200，但CLI直接UNIX_TIMESTAMP(ts)=1798785000（+13h）。因此同一错误配置的往返相等不能证明存储正确。Calendar Kolkata且Session-05时实测UTC 2027-01-01 04:00，偏+10.5h。不能把Calendar视为业务区或服务器区的自动同步机制。

配置专项13/13：别名单独及同值等价；冲突本次观察有效UTC（不承诺所有版本优先规则）；非法Lab/Invalid_Zone连接被拒，08001的cause为ZoneRulesException且明确ID；无时区表时命名Shanghai force失败（HY000/1298），固定+05:30可用；有表可force命名区。SERVER识别SYSTEM时上海/纽约容器返回CST/EST，本次保留缩写及识别结果为观察，不推导整个夏令时语义。

SESSION_CHANGE：连接初始化UTC、实际Session+00:00；手工SET SESSION=-05:00后驱动缓存仍UTC。JDBC读回原T1而CLI存1798756200（+5h）。独立Session不变。随后新连接ID254（原252）按相同配置重新初始化为+00:00。此为无连接池的物理重连实测，不能提前验收HikariCP。

## 5. 类型、API及语义（B21～B23）

固定UTC的11×5基础写/读普查均执行，另5个无类型读取、二进制正式/拒绝补充。Java输入对象、JDBC绑定类型、字段实际类型、读取目标分别验证。非典型O格原始成功/拒绝并不升级为规范支持。

- Timestamp、Instant、util.Date、OffsetDateTime、ZonedDateTime的普通默认写入可按已测TIMESTAMP路径保持时间点；对DATETIME保存转换后的当地字段，不自动获得时间点语义。
- LocalDateTime默认绑定DATETIME；写入DATETIME保持字段，写TIMESTAMP由Session解释（T1上海当地字段在UTC解释产生+8h）。Timestamp显式绑定DATETIME与TIMESTAMP转换可不同；setTimestamp的绑定语义不等于表字段类型。
- getObject(Instant.class) 对5基础字段均按预期拒绝；使用getTimestamp().toInstant()的核心路径成功。默认DT→LocalDateTime、TS→Timestamp、DATE→java.sql.Date、TIME→java.sql.Time、BIGINT→Long。treatMysqlDatetimeAsTimestamp专项改变默认DT返回类型，typed LocalDateTime保持字段。
- OffsetDateTime/ZonedDateTime读取保留Reader所采用的offset/zone，不代表恢复Writer原始时区身份；180个跨JVM typed补充覆盖普通核心样本。
- LocalDate日期、LocalTime当地时刻与Long约定毫秒的核心字段语义稳定。TIME中的负值和≥24h不属于LocalTime值域，6次正式读取拒绝；Duration专项按有符号时长；BIGINT上下界、秒/毫秒/微秒不混用。NULL getLong 0并wasNull=true与非空0区别明确。
- 传统Date/Time Calendar写字段正式验证，读取遗留内部epoch与投影列OBSERVE。零日期由独立非严格SQL种子生成，EXCEPTION拒绝、CONVERT_TO_NULL与ROUND现代类型字段预期通过；legacy ROUND epoch探索。
- 客户端/实际服务端PreparedStatement按实现类及状态计数验证；没有原始协议抓包，不宣称已证明线级字节。

## 6. 精度与边界

| 组 | ROUND | TRUNCATE |
|---|---:|---:|
| G06_PREC写 | 252 | 252 |
| G06_PREC独立读 | 260 | 252 |
| G06_NOFRAC写 | 8 | 8 |

6批实际TRUNCATE、214批ROUND，所有用例对应的实际Session及驱动缓存SQL Mode一致。AI独立按整数纳秒量化核对520次写入（包括关闭小数秒16），均符合预先数学模型；正式可判定值通过。8个.123499500→毫秒的双候选探索写（Timestamp/LocalDateTime、DT3/TS3、两协议）均实际.124，而直接半入为.123；观察与先到微秒.123500再到毫秒.124的模型相符，不宣称已逐字节定位所有量化路径。fsp0/3/6、截断、跨年/月、微秒读取及sendFractionalSeconds=false对照通过。未将观察后所得值写回原独立预期。

TS秒级epoch1及2038上限、越界拒绝、DT合法范围和探索性超宽年份；TIME时长和BIGINT范围均执行。纽约/伦敦DST gap/fold双环境与两协议执行，CLI显式offset种子的两个fold epoch相差3600秒，命名Session读的LocalDateTime相同。UTC路径无歧义的Timestamp保持两真实时间点，命名Session无offset歧义与其他instant类型中间转换风险单列OBSERVE。不能据普通样本宣称所有DST路径保真。

## 7. 核心跨环境（B24）

5 JVM ×3 Global、每环境3契约、9路径、冬夏2样本=810写；每行同契约5个独立JVM读=4050，另18跨契约与180 ODT/ZDT typed读，合计4248。AI独立依据固定T1/T2、上海业务时区和整数epoch重新计算所有810写/4248读（typed读取独立验证instant，offset/zone按归档预期另核），符合。K1 SERVER/false/true、K2 LOCAL/true/true、K3 UTC/true/true的普通样本全部正确且一致。应用不需统一JVM/Global为UTC；这里不选定最终工程方案，不扩展至框架/业务查询、DST所有路径或跨实例迁移。

## 8. 反面对照与证据故障

12/12业务NEG通过：默认错配、UTC错配、同错往返、LocalDateTime/DT解释错误、preserve=false、Calendar不一致、小数秒损失、fold同显示不同instant、单位错配、LocalTime非法时长、NULL/0区别。

| 故障注入 | 执行完整性 | 正确性 | 一致性 | 证据完整性 |
|---|---|---|---|---|
| MISSING/DUPLICATE/EXTRA | FAIL | 未判定 | 未判定 | PASS |
| JVM/SESSION/PROTOCOL/CONNECTION | FAIL | 未判定 | 未判定 | PASS |
| SINGLE_RESULT | PASS | FAIL | FAIL | PASS |
| ALL_RESULT | PASS | FAIL | PASS | PASS |
| CONTROL | PASS | FAIL | PASS | PASS |
| UNIT | PASS | FAIL | FAIL | PASS |
| MICRO | PASS | FAIL | PASS | PASS |
| HASH | 未判定 | 未判定 | 未判定 | FAIL |

13种归档变异各自通过预期失败检查，ALL_RESULT特别证明同错一致不足以替代独立正确性。归档原始文件461项匹配，派生validation/report/fault-injection及哈希文件本身不计入受控证据哈希；同源运行验证在用户机器完成，AI不声称重新运行这些变异。

## 9. 历史失败与修订

| 轮次 | 被测提交 | 归档 | 结论 |
|---|---|---|---|
| 1 | a8f5d161338876816a978f300c8cdbea290a3f36 | 20261213T060720Z-ec3772e4 | 默认属性null使ENV采集NPE，未进入正式CASE |
| 2 | 0665d1c93929548c4bbe6fd28974797a5598c99a | 20261213T061353Z-c8cd77fc | 全执行，329校验错误，正确性FAIL |
| 3 | a51ac6d49e165f91fcf99bc32ee36ff69341e966 | 20261213T062236Z-ec6edea8 | PASS |

首次SHA-256 799bdc1566ea226fb7c9ffc731fcfb1c24debd32b3fa75354a3b69e82a34f634；第二次SHA-256 29197b2feadd7c1e6e058098e33e6e226ca8e64b5e3b996c9531e3c883d2715b。第二次324条精度错误对应108写键，根因未传mode；4条跨契约Instant预期被typed值覆盖，1条非法时区缺cause。修订原计划参数、预期变量隔离、异常因果采集及回归自测，不删除用例、不根据实测改数学真值、不放宽诊断。两次失败历史保留。

## 10. 验收矩阵与下一阶段

| 标准 | 结论 |
|---|---|
| AC-EXP08-01 | PASS 固定环境、依赖、镜像、实际JVM/SQL |
| AC-EXP08-02 | PASS B16/17默认、显式、SERVER与别名 |
| AC-EXP08-03 | PASS B18 Force/Session/Global隔离 |
| AC-EXP08-04 | PASS B19 Preserve指定绑定与读目标 |
| AC-EXP08-05 | PASS B20 错配及独立原生读 |
| AC-EXP08-06 | PASS B21 55写及核心/专项 |
| AC-EXP08-07 | PASS B22 55 typed读及默认类 |
| AC-EXP08-08 | PASS B23 类型、精度、语义损失分类 |
| AC-EXP08-09 | PASS Calendar/显式绑定/实际双协议 |
| AC-EXP08-10 | PASS 边界/精度/DST/特殊值；探索单列 |
| AC-EXP08-11 | PASS B24 810写、4050读、18跨契约、180typed |
| AC-EXP08-12 | PASS 正确性及一致性 |
| AC-EXP08-13 | PASS 12 NEG、13故障注入、27 Python、7 Java |
| AC-EXP08-14 | PASS 四维、原始哈希、用户同源复验；独立复核范围见§1 |
| AC-EXP08-15 | PASS（清理终端证据限制见§1）；旧实验保留，失败与探索不混入正式结论 |

指定范围15项标准验收通过（清理独立JSON未提供的限制按RPT-07做法记录），B16～B24通过。研究发现不等于最终工程规范。下一阶段拟 EXP-09：B25～B31 持久化框架行为（MyBatis/MyBatis-Plus/TypeHandler、应用/数据库生成时间、HikariCP初始化及重连），先共同确认分组与版本，不立即实现，不重复已验收实验。完整业务B32～B42及最终自动化B43～B49待验证。

历史复验使用原被测提交 a51ac6d49e165f91fcf99bc32ee36ff69341e966 的干净工作树；本次验收文档更新改变部分受控输入哈希，不要用新HEAD直接复验旧归档。
