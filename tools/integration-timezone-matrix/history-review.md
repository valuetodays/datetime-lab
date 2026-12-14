# EXP-14 历史证据索引审查（第五阶段）

审查基线 bc12a42971bb830df64d9ed36af1a397104acac2。本次直接读取 RPT-05～13 正式报告、OBJ-01-B 的16项 AC、GitHub 对应报告 blob 和十个正式被测提交；递归 Git 树均未截断。九报告、十二正式 ZIP 引用、十被测 HEAD。原始 ZIP 未再次取得/重算；不重复历史实验。

| 报告 | 既有子项 | 主正式被测 HEAD | 正式 ZIP 数 |
|---|---|---|---:|
| [RPT-05](../../docs/reports/RPT-05-java-timezone-automation.md) | A01～A34 | `bf72c8d8de7a9af2e9ae799de201e98fb5e7e951` | 1 |
| [RPT-06](../../docs/reports/RPT-06-mysql-native-time.md) | B01～B08 | `a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd` | 1 |
| [RPT-07](../../docs/reports/RPT-07-mysql-field-types.md) | B09～B15 | `d2797d272581f7426909682b3e6dad79bc6ccdbf` | 1 |
| [RPT-08](../../docs/reports/RPT-08-jdbc-native-time.md) | B16～B24 | `a51ac6d49e165f91fcf99bc32ee36ff69341e966` | 1 |
| [RPT-09](../../docs/reports/RPT-09-persistence-framework-time.md) | B25～B31 | `c8a9f359a96baf54bbff532709222d1c8110fc4b` | 3 |
| [RPT-10](../../docs/reports/RPT-10-order-time-persistence.md) | B32～B35 | `796685184ac8948442d35ee8d01b3b57d6ef1e22` | 1 |
| [RPT-11](../../docs/reports/RPT-11-order-time-query-statistics.md) | B36～B38 | `d82986edaad87822c1a068686f0af3143457f918` | 2 |
| [RPT-12](../../docs/reports/RPT-12-http-time-api.md) | B39～B40 | `4eaae01e3888a2ff466f7e9b8f924764ffb90ae4` | 1 |
| [RPT-13](../../docs/reports/RPT-13-cross-environment.md) | B41～B42 | `07c2342a18ba1000d632af089b914b81da8c6706` | 1 |

详细 SHA-256、附属证据、报告 blob、范围及 AC 映射见 historical-evidence.json。RPT-06～09 正式报告未单列 manifest SHA-256，明确记录缺项，不把其他 hash 当作 manifest。RPT-11 主矩阵与收尾使用两个正式 HEAD，RPT-09 三归档同 HEAD；历史失败/prepare/pilot 不计正式 ZIP。索引中的 FORMALLY_ACCEPTED 是历史结论；REFERENCE_VERIFIED 是本次引用检查；NOT_REVERIFIED_THIS_ROUND 是本次未复验原始归档。全部 AC-B 映射仍待综合审查。

## AC-B01 连续性

对 bf72c8d8de7a9af2e9ae799de201e98fb5e7e951 与 bc12a42971bb830df64d9ed36af1a397104acac2 的 java-lab、spring-boot-lab、tools/timezone-matrix 完整 blob 树比较：57→57，56相同，唯一差异 tools/timezone-matrix/README.md。两 Java 工程目录 tree 完全一致（含 POM、源码、测试）；根目录无 POM/共享构建入口，.gitignore 只增加 /local-reports/；README/AGENTS 为文档变化。源及构建输入连续，不等同当前执行条件连续：EXP-05 正式历史环境是 Windows 11/Python3.12.7，本轮 EXP-14 固定 Ubuntu/Python3.12.3；不将平台不同误写为同环境复测。AC-B01 暂不验收；最终根据历史结论适用性与实际依赖/执行条件审查，如证据不足共同决定定向补充，不擅自重跑全历史。

history.py 在本地只执行 Git 读取，校验历史索引、报告 blob、正式提交和引用、三目录57项基线、根构建配置及 ignore 变化；生成独立 source continuity 报告。Prepare 接入历史审查及4项新增自测，待后续完整入口及固定 VM 实测。历史索引在本次提交后仍是待综合冻结的可信输入候选；最终审查须记录其外部 SHA，不允许原始 ZIP 自带索引自证。未签发新正式验收。
