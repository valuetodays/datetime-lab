# EXP-12 无数据库准备审查（2026-12-14）

结论 PREPARE_PASS；不验收 B39/B40，OBJ-01-B 仍 38/49。

- 被测 HEAD c92223f64473ff05c272fc9e8ef0b4173409026c；初始工作树干净。
- 用户提供完整终端、JSON 与 log，交叉核对 8 项命令退出码 0、3 次 Maven BUILD SUCCESS、11 Python 自测、15 Java 方法（6 EXP-10，9 EXP-12），零失败、错误、跳过。
- manifest SHA-256 301d26b0c279707883056e82808a1b84e749b18257950cac67e7d79020ba9a96；180 案例、540 计划请求。
- Connector/J 26.10.0 报告哈希与 RPT-10 一致：cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e。
- Java 25.0.2+10、Maven 3.9.11、Python 3.12.3、Boot 3.5.16、Spring MVC 6.2.19、Tomcat 10.1.55、Jackson databind/core/jsr310 2.21.4、annotations 2.21。
- AI 读取上传原始文件并解码 Base64：四种 DTO String 均得到 P0，结算 2027-01-01，传递到 Mock Mapper 的原始文本未改写。
- 上传 JSON SHA-256 3e8a71846753edb95a2940b03277035beb435d53035addcd515a6f8d653e27ba；log SHA-256 4b633b4734ed3a80363d4058a752d702a6444290b11fbbc75e0e2f568160bebb。
- 限制：未上传 JAR、完整依赖树或 Surefire XML，不能声称独立重算 JAR 哈希或检查全部依赖收敛。默认 Maven test 未运行 EXP-11 QueryContractChecks（非默认测试命名）；必须显式执行作为预演前回归。Java DML 来自 mock，无真实 SQL/事务证据。
- 非阻塞警告：Maven Guice Unsafe、Mockito 动态 agent、ContentCachingRequestWrapper 单参数构造器弃用。可在预演前修正后者；不修改历史代码或固定依赖版本。
- 文档原先残留旧 45 案例及不保留原始文本描述，与已经冻结的 manifest/实现不一致。本次同步为现行候选契约，不改冻结输入或根据实际结果生成预期，也不预判生产是否必须采用原始字段。
