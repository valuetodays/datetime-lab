# EXP-13：Pilot 原始证据审查

状态：2026-12-14 Pilot 独立审查通过，允许执行完整矩阵。不是 B41/B42 正式验收，OBJ-01-B 仍为40/49。

## 1. 原始证据及审查范围

- 被测 HEAD：776df26b160cd1f1cb74d8d4ca2a42921a595d20；Run ID：20261214T140209Z-9a76e8e7。
- ZIP：pilot-20261214T140209Z-9a76e8e7.zip；SHA-256 c8c801420e5c3ef70bfb6cff1b330630755dcf9c0e62f2248dc7284dfffe9660。
- 同名 .verify.json 与 -cleanup.json 已提供；归档27个唯一文件，26项内部文件哈希独立重算一致，70个受控输入前后清单及哈希一致。
- 冻结 manifest SHA-256 682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89，独立重算一致；652唯一动作键，实际pilot 148动作的key/op有序序列与冻结子集一致。
- 独立脚本读取原始 ZIP，逐条核对47个业务/拒绝/NEG HTTP与服务端原始HTTP日志、54条CLI完整物理值（以独立整数微秒与偏移计算）、53条业务SQL操作序列、44次实际提交与3次guard拒绝、7 JVM PID及有序活跃进程集合、23控制请求的物理连接角色、46条实际业务STATE。不是仅依据工具PASS。
- 6份JUnit XML：26/26，无失败、错误、跳过；Python模型/验证器自测15/15。Driver SHA-256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e。
- 真实服务8.4.11，System UTC，server UUID fb4de71d-f7c6-11f1-8e46-ce98de371b17贯穿本次观测。容器所有权、PID、启动时间、重启计数前后一致，restartCount=0；Global恢复SYSTEM，外部cleanup与归档一致，实际清除本次容器、卷和网络，保留其他资源。命令日志中4次MySQL启动期就绪探测exit=1（3次socket不可用、1次临时认证失败），随后成功，无业务阶段失败。
- 清理前验证四维均PASS；清理后外部VERIFY_PASS，计数及四维一致。六项实际归档注入的结果依据用户上传verify原始报告核对，未在AI环境重新运行仓库完整验证器及变异流程。

| 实际指标 | 数量 |
|---|---:|
| 有序动作 | 148 |
| JVM启动/退出 | 7/7 |
| HTTP（不含控制） | 47 |
| CLI订单查询 | 54 |
| 业务SQL/EXEC | 53/53 |
| JDBC BIND/READ事件 | 121/305 |
| 业务事务COMMIT | 44 |
| 控制HTTP | 23 |
| 真实guard拒绝 | 3 |
| 正常业务订单 | 9 |
| NEG01错误写入控制订单 | 1 |

## 2. G01 X02 真实接力

| 角色 | JVM | Global | PID | CONNECTION_ID | Session |
|---|---|---|---:|---:|---|
| A | UTC | +08:00 | 17925 | 15 | UTC |
| B | America/New_York | -05:00 | 18251 | 27 | UTC |
| A′ | UTC | +08:00 | 18486 | 36 | UTC |

ts/dt/us各一笔真实订单，A提交并退出，B实际读取未支付订单、支付并退出，A′全新进程读取已支付订单；同一实例未重启，物理值、HTTP UTC及NULL状态、上海结算日期2027-01-01、微秒精度均与独立预期一致。X02仅代表15路径中的一条，不提前验收全矩阵。

## 3. G02 五阶段实际连接证据

A JVM PID18563（Shanghai），B JVM PID18610（New_York）同时存活；同账号lab_exp10@%、同UUID、独立连接。以下均为实际记录，Driver缓存转换区始终UTC。

| 阶段 | Global | A物理ID / Session | B物理ID / Session |
|---|---|---|---|
| 初始 | +08:00 | 39 / UTC | 41 / UTC |
| 污染B | +08:00 | 39 / UTC | 41 / +05:30 |
| 改Global | -05:00 | 39 / UTC | 41 / +05:30 |
| 重建A | -05:00 | 65 / UTC | 41 / +05:30 |
| 重建B | -05:00 | 65 / UTC | 76 / UTC |

- 30正常业务HTTP、3拒绝；6正式订单、3拒绝键无行。三存储污染请求均HTTP409/EXP13_SESSION_CONTRACT，原始guard事件与实际连接41对应，业务SQL/BIND/MAP/EXEC/DML均未发生。
- 普通新连接ID64实际Global/Session均-05:00；旧A/B保持各自Session。A正常支付/读取不受影响。
- 通过PROCESSLIST观察旧ID39、41均为0；新ID65、76各异。重建A不影响B；重建B不影响A。两个JVM不重启，正常业务恢复。
- 该结论限于独立物理连接、固定K3及本次环境，不外推为共享同一物理连接或所有生产部署的保证。

## 4. NEG-01：错误写入、正确读取

Writer PID19788 / ID86：Driver UTC，实际Session -05:00，真实绑定原T0/E0并提交；正常K3 Reader PID19944 / ID92真实SELECT同一行。独立CLI UTC实际 created=2026-12-31 22:30:00.123456、expired=2026-12-31 23:00:00.123456，epoch微秒1798756200123456/1798758000123456；+08 CLI为2027-01-01 06:30:00.123456/07:00:00.123456，epoch不变。读者返回22:30:00.123456Z和23:00:00.123456Z，paidAt/settlementDate=null。比原业务时间均多5小时且有效期仍30分钟。正确读取配置无法自动恢复已被错误写入的时间。

## 5. 六项归档注入（实际verify报告）

| 注入 | 命中 | Coverage | Correctness | Consistency | Evidence Valid |
|---|---:|---|---|---|---|
| FI-01 缺少读取 | 1 | FAIL | PASS | FAIL | FAIL |
| FI-02 单个错误时间 | 1 | PASS | FAIL | FAIL | PASS |
| FI-03 全部同样错误 | 12 | PASS | FAIL | PASS | PASS |
| FI-04 共享物理ID假证 | 32 | PASS | PASS | PASS | FAIL |
| FI-05 重建ID假证 | 19 | PASS | PASS | PASS | FAIL |
| FI-06 哈希篡改 | 1 | PASS | PASS | PASS | FAIL |

实际与冻结预期完全相同，6/6。FI-03表明同样的错误值仍可能通过一致性，必须与独立正确性分开。

## 6. 正式矩阵放行

无需修改Java、Python、DDL、POM或冻结manifest。仅更新审查文档与进度，正式矩阵以新的实际HEAD记录，历史Pilot继续绑定776df26b160cd1f1cb74d8d4ca2a42921a595d20。完整矩阵计划652动作、49 JVM、215业务/拒绝/NEG HTTP、264 CLI、263业务SQL、23控制HTTP；51正常订单，3拒绝键，1 NEG01错误订单。执行：

```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/cross-environment-matrix/run.py matrix --sha256 682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89
```

回传完整终端、matrix ZIP、cleanup JSON及verify JSON。若失败保留原始证据与必要资源，不手动清理。AI独立审查正式矩阵后签发RPT-13及更新B41/B42；当前不得将Pilot视为正式验收。
