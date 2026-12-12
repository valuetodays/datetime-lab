# 固定预期清单

manifest.json 是依据 EXP-01～04、RPT-01～04、现有 JUnit 测试及固定样本整理的独立预期。不是从 EXP-05 的实际日志生成。按完整类名记录全部 60 个测试方法；字段键为 Axx RESULT/CONTROL/OBSERVE + 原始字段名，未声明 count 的字段每组恰好出现一次；声明 count 的字段必须精确匹配次数且每次均符合预期。

- RESULT：java-lab 153、spring-boot-lab 45，每组精确固定值。
- CONTROL：java-lab 58（含 EXP-04 的 51）、spring-boot-lab 157；固定值、逐 JVM 值或非负动态值约束。Spring A21 的两个任务各有 expression 与 runnableType，四个字段各固定 6 次（共 24 行）；次数源自 DefaultCronTest 的两次、ExplicitCronTest 的四次 capture，值源自固定 Cron 表达式和 RPT-03 已验收的 Spring 6.2.19 包装类型。
- OBSERVE：java-lab 77 个原生观察字段；固定/环境相关值依据 RPT-01，实时值按形状检查并依赖原有 JUnit 的范围断言。
- ENV：在验收器中独立检查各工程真实环境诊断及 XML 属性。

各 Axx 的来源是对应实验方案及报告（A01～07 EXP/RPT-01，A08～16 EXP/RPT-02，A17～22 EXP/RPT-03，A23～29 EXP/RPT-04）；Jackson CONTROL 的完整键根据 JacksonSerializationTest/JacksonDeserializationTest 的组合及 RPT-03 中固定配置、实际行为展开。未提交的历史控制台原始记录不能当作已再次验证；若正式运行有差异，先核查样本、配置及原因，保留失败证据并修订方案（如必要），不可自动接受输出。清单不支持自动学习或刷新基线。

该清单与代码一起通过 Git 版本管理；每次运行归档其快照，离线复验要求与当前可信清单一致。哈希用于发现意外修改，不是抗恶意伪造机制。
