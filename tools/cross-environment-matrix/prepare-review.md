# EXP-13：Prepare 审查与 manifest 冻结

状态：2026-12-14 无数据库 Prepare 独立审查通过，manifest 正式冻结，允许进入 pilot。B41/B42 仍待真实验证，不是正式实验验收。

## 1. 实际证据

- 被测 HEAD：9b2f76a873c7b30a5dd307eb55bcf03f2c0b2fc1
- Run ID：20261214T135200Z-fc232f12
- 原始归档：prepare-20261214T135200Z-fc232f12.zip
- ZIP SHA-256：14f43d802c9d2fc6e1f70d190542b0046b46f824a4cbd3b93172c784468aeec9（独立重算一致）
- 归档15个唯一文件，内部哈希清单覆盖其余14个文件且逐项重算一致；69个受控输入的前后哈希及清单相等。
- 原始 commands.log 各命令退出0，HEAD前后一致，工作树状态为空，未执行 Docker 命令；外置和归档内 cleanup 一致：NO_DATABASE_STARTED。
- Python模型8/8、验证器7/7；Java clean test 20/20，显式QueryContractChecks 6/6，合计26/26（历史22+新Guard4），6份原始JUnit XML均无失败、错误或跳过。实际编译40主源文件、6测试源文件。
- Temurin25.0.2+10-LTS、Maven3.9.11、Linux UTC、Boot3.5.16、MyBatis/MP3.5.19、MyBatis-Spring3.0.6、HikariCP6.3.3、Connector/J26.10.0、protobuf4.36.1、Jackson Databind2.21.4。Driver JAR SHA-256 cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e 与既有基线一致。Unsafe及Mockito agent为非阻断警告。
- 此次只验证无数据库编译/自测/依赖/输入；未证明Spring应用真实启动、MySQL实际版本/镜像、Session行为、业务SQL、归档变异或四维通过。

## 2. 冻结清单

文件 manifest.json；schemaVersion=1；Git blob 1e11b3636d0b2fb86167c122611927d7cbf91c70。
SHA-256：
```text
682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89
```
独立核查与GitHub此前计算一致。652个有序动作、652唯一键。15路径A/B各覆盖15环境，A′恢复A环境，15种不同JVM有向对、6种Global有向切换；G01三存储45订单；G02双JVM五阶段三存储；NEG01独立。冻结内容不得根据实际结果调整；若发现方案/独立预期错误，保留失败证据并共同审查后另作修订，不静默改manifest。

| 范围 | 动作 | JVM启动 | 业务/拒绝/NEG HTTP（不含控制） | CLI订单查询 | 业务SQL（计划） |
|---|---:|---:|---:|---:|---:|
| G01全部 | 540 | 45 | 180 | 225 | 225 |
| G02 | 101 | 2 | 33 | 36 | 36 |
| NEG01 | 11 | 2 | 2 | 3 | 2 |
| 全矩阵 | 652 | 49 | 215 | 264 | 263 |
| pilot=X02+G02+NEG01 | 148 | 7 | 47 | 54 | 53 |

G02另23控制HTTP、2旧ID关闭查询动作、1普通连接继承动作。pilot有9正常订单（X02三+G02六）、3被拒绝请求、1错误写入控制订单；正向与反例分类：42正常业务HTTP（X02 12+G02 30）、3拒绝、2 NEG01。上述是计划，不是观测。

## 3. 下一阶段

只执行pilot，不执行matrix。运行前仍执行prepare自测及基线检查，使用同一冻结SHA。文档提交后HEAD将改变，prepare归档仍以原被测HEAD追溯；新pilot以实际新HEAD归档，无代码、DDL、POM或manifest改动。
```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/cross-environment-matrix/run.py pilot --sha256 682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89
```
提交完整终端输出、pilot ZIP、cleanup JSON及生成的.verify.json（若存在）；失败保留资源和证据，不手工清理。AI独立审查真实原始证据、四维、六种注入后决定是否进入完整矩阵。OBJ-01-B仍40/49。
