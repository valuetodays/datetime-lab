# EXP-11 第四阶段静态覆盖审查与准备门槛

状态：实施收尾代码已编写，下一步为固定VMware无数据库prepare。未运行实际MySQL、未冻结最终清单，16项AC均未验收。设计基准47ff3115ddde08e912395d3ab9cf41f63a07b2bb，历史EXP-10受控源文件以验收提交f92ebf0e6b543297369b1e49faa834b1cd570c71差异审查。

| AC | 当前实现及剩余工作 |
|---|---|
| 01 | 15环境/45契约/225业务区编排与实际C/S、污染保护；需真实VM验证 |
| 02 | 隔离新增源码/复用原领域及Handler；prepare历史差异与回归构建待执行 |
| 03 | CLI种子、APP创建/支付提交、独立全行及双CLI前后证据；未实跑 |
| 04 | 三事件列/DATE实际范围与COUNT、完整正向编排；待编译和VM |
| 05 | 半开/微秒/NULL/同时间/空区间、实际反例；待验证 |
| 06 | 六类拒绝、六类ceil含跨午夜、三类错误量化、溢出纯测试；正式前独立审查适用边界 |
| 07 | 五业务区C01/C02、MIX/APP、显式zoneFilter；待真实执行 |
| 08 | NY/London锚点、实际偏移、MySQL转换及折叠反例；待真实执行 |
| 09 | 日/月/年正向及固定周期错误查询；待真实执行 |
| 10 | 四角色实际桶关系、Java完整桶与零桶、B稀疏/补零；待实际结果 |
| 11 | CLI/JDBC/Mapper及B独立查询，命名区规则预检；待实际验证 |
| 12 | MAP/SQL/BIND/EXEC及实际ResultSet读取、APP/事务/保护；新增读值与成员/COUNT核对，完整证据审查尚待真实归档 |
| 13 | 45路规范查询成员/COUNT、B桶、精度结果比较；离线语义变异可完整重放，不因首组失败停止；待实测 |
| 14 | 实际错误路径、坏DATE回滚、45组同数错成员，freeze生成逐JVM/存储适用NEG预期；待清单审核及真实证据 |
| 15 | freeze语义键及SHA、28种预定变异、真实归档副本工具、流式哈希/重放、安全恢复、prepare审查包；32 Python/6新增Java测试方法已编写，待VM执行。单环境stdout峰值及28轮重放磁盘/耗时需评估 |
| 16 | 当前仍35/49，无RPT-11；不签发正式验收，不提前制定最终规范 |

freeze.py中的语义键是确定性业务检查点，不是SQL数、原始事件数或已通过数。完整清单压缩为共享逻辑模板与15组显式键摘要；APP/PREC/NEG及变异目标纳入。必须收到prepare真实生成的清单和哈希才能进行独立冻结审查。28种变异是已编写设计，不是实测成功；真实完整矩阵归档尚不存在。ALL_RESULT同一A查询45组同样的错误成员，验证该业务输出维度一致但不正确；绑定、种子读取等仅证据变异不自动判定查询结果不一致。需要进一步审查四维适用边界及故障变异精确判定。

无数据库prepare只运行Python/Maven及源差异核对，不启动容器/数据库，失败同样保留ZIP。当前正式candidate入口仍关闭。AI沙箱Java21、无Maven、GitHub直接DNS失败，未执行仓库测试及MySQL，避免盲目继续累积未编译代码；由用户VM运行prepare后修复和最终冻结。禁止把REVIEW_READY或POSITIVE_PASS当正式验收。


### 2026-12-13 preparation review and pilot gate

Preparation passed at ec9a9e0; independent evidence review: [preparation-review](preparation-review.md). Full review manifest SHA-256 `2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a`. Next action: run `python3 tools/order-query-timezone-matrix/run.py pilot --sha256 2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a` in the fixed VM. This is a real database pilot (one environment, all logical corpus, 3 storage contracts); `PILOT_PASS` is not formal acceptance. Send ZIP, cleanup JSON and terminal output. Do not run full matrix/fault-suite until pilot evidence/capacity reviewed. No final freeze or acceptance yet. Current B01–35 only.
