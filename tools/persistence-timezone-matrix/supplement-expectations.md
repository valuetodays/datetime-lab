# EXP-09 补充实验：冻结预期、执行及复核边界

依据正式方案、独立预期及 [第一次真实运行审查](candidate-run-01.md)。用户已确认继续实施；候选版 aa924933325764bccb479374750febb77e65dca8 已真实 CANDIDATE_PASS，原归档不覆盖。补充代码与候选核心分离，不重做 EXP-01～08，不扩大 B25～31 目标。下表为运行前确定的预期，不是实测结论。

## 补充组与规则

| 组 | 条件/操作 | 独立预期与证据 |
|---|---|---|
| S01/G01 | OnlyBigint 注解 includeNullJdbcType=false、Both=true、两种注册顺序；独立配置 | only 的 null/TIMESTAMP 仍 InstantTypeHandler，BIGINT OnlyBigint；both 均 Both；only→both 均 Both；both→only 的 null/TIMESTAMP 仍 Both，BIGINT OnlyBigint。独立 DATE seed 2027-01-01，在 UTC 下自动 Date 读取 getDate、显式 ResultMap getTimestamp；均返回 java.util.Date、2027-01-01T00:00:00Z。验证真实方法，而非仅类名。 |
| S02/G02 | A/B/C，K1/K2/K3，MyBatis W01 与手写 JDBC，TS6/DT6，T1/T2 | 3×3×2×2×2=72 写行及72读回；C/S 匹配，TS UTC epoch=E；DT=L(E,C)，两个 CLI Session 字段不变；同配置读回 E。原 UTC 独立种子读及双协议仍由候选矩阵覆盖。 |
| S03/G03 | A/B/C 独立 MP 工厂，在 ConfigurationCustomizer 全局注册 Instant→EpochMillis，无实体字段 Handler 注解 | insert 实际 setLong 1798738200000，getLong 还原 T1；另 CLI 独立种子 1798738260000 读 U1。实际注册类及 ParameterMapping、读写调用、CLI 原始整数。 |
| S04/G04 | J=Shanghai，G=UTC，C=UTC，H02显式 UTC Calendar；S=UTC/Shanghai/New_York/London/Kolkata/-05:00，T1/T2 | 写/读 Calendar 均 UTC。TS epoch=I(L(E,UTC),S)，回读 E（错配抵消）；12写行/12读回，CLI 独立观察夏冬偏移。T1 Shanghai 1798709400、NY 1798756200、Kolkata 1798718400；T2 NY 1782941400、London 1782923400。候选精度、NULL、负epoch、Long边界、fold、TS 上下界继续回归；未新增全部命名区 DST gap 非典型组合，不将该范围推广。 |
| S05/G05/G06 | A/B/C；同一表 TS6、DT6 nullable，DEFAULT CURRENT_TIMESTAMP(6)；DB固定 U1、应用固定 T1 | 省略列 TS=U1，DT=2026-12-31 17:31:00；自动填充 TS=T1，DT=2027-01-01 01:30:00（Shanghai）；显式NULL两列均NULL。实际SQL列、fill前后、独立CLI。 |
| S06/G07/G08 | A/B/C × P01～08及P02_FALSE × trace/plain × T1/T2 | 108写行，真实 SqlSession commit/close 与第二逻辑 Session 读回，pool size1 同物理ID；实际 C/S、marker 保持；独立非池化 UTC JDBC Reader 和双CLI按 E+W-S 判定，trace/plain 必须一致。含 P07 等有意错配，不把错误存储当正确业务。 |
| S07/G08 | A/B/C 两独立池，A UTC force=true，B -05:00 force=true；A Session污染+08再恢复 | 双池物理ID不同，B 的 C/S 不变；恢复后两池真实存储均 E。原候选 check-only/错误策略对照、KILL、主动淘汰等保持。 |
| S08/G08 | 自然 maxLifetime=30000ms/minIdle=1 与 idleTimeout=10000ms/minIdle=0，独立池 | 每秒最多45次轮询；记录实际参数、单调耗时、池状态、初末ID及旧 ID 可见性。观察到自然退役则新ID不同，真实读写正确；未观察到明确记录 false，不伪造重建。分类 OBSERVE，不以超时自动失败。 |
| S09/G10 | 归档副本新增5类变异 | MISSING_REGISTRY/POOL_PHYSICAL→coverage FAIL；WRONG_GLOBAL_HANDLER/SAME_TABLE_NULL→correctness FAIL；HASH→evidenceValid FAIL。除 HASH 重算副本原始哈希；原档不改；不接受任意失败。原20注入仍由候选回归覆盖。 |

## 冻结规模

18 个独立 JVM 批次；215 个数据库行键（含3个独立 BIGINT 种子）；430条双 Session CLI 观察（另 DATE 种子预检不计入该数）；108 次独立 UTC JDBC Reader；6个注册/自动映射结果、2个自然回收观察；新增6个 Python 模型测试，原23 Python/13 Java 单测保留。机器清单由 supplement_model.py 在 DB 启动前生成、与证据一同哈希。自然回收观察不计入静态值一致组。

## 执行与正式验收

先在原 VM 执行 supplement_run.py；SUPPLEMENT_PASS 只是补充实现的自动化判定。之后同一 HEAD 运行原 run.py 完整回归，保留两个独立 ZIP/cleanup JSON，不拼接日志或跨提交冒充一次通过。候选核心代码与旧实验未修改，新增 mapper 及类会被真实构建/启动检验。正式验收仍需核对18项AC与原始证据，不提前编写 RPT-09。当前 AI 未运行 Java/Maven/MySQL 或补充 Python 自测；真实执行可能暴露实现问题。未覆盖的全部非典型 DST gap/边界组合、代理生命周期的全路径对照等不得外推，是否满足既定正式范围由最终复核确认。
