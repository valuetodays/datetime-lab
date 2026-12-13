# persistence-lab

EXP-09 持久化框架时间处理实验。正式设计见 [EXP-09](../docs/experiments/EXP-09-persistence-framework-time.md) 和[独立预期](../docs/experiments/EXP-09-persistence-framework-time-expectations.md)。

三个模块：原生 MyBatis、Spring Boot + MyBatis-Plus、HikariCP。固定版本沿用正式方案，旧实验工程不变。

已交付真实环境执行候选版：[执行说明](../tools/persistence-timezone-matrix/README.md)、[覆盖审查](../tools/persistence-timezone-matrix/coverage-review.md)。候选版覆盖 G01～G10 主路径，保留明确未完整覆盖项；尚无实际构建/执行结果，CANDIDATE_PASS 不等于 B25～31 验收。
