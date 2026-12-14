# EXP-12 精简版单环境回归预演审查

实际 HEAD：81a082f765c4bc64e99680cf5c1bea84a06403aa。归档 pilot-20261214T124423Z-8782f602.zip，SHA-256 2804fd8e40352085538668e3c6e7a1f21109dd148d078bd48e1ad954b804b527。

- PILOT_PASS，3订单、9正向HTTP、2反例、6支付后双CLI；12 SQL/MAP/EXEC、33 BIND、54 READ、10 STATE、9 COMMIT、1 ROLLBACK。11条客户端HTTP与服务端HTTP逐条一致。三类GET业务值一致。
- Surefire五份XML共22 Java测试，失败/错误/跳过均0；11 Python自测通过。ZIP内14文件SHA-256重算一致，独立cleanup JSON与归档一致；本次容器、卷、网络已移除。
- JVM Asia/Shanghai、Global +08:00、Session +00:00、MySQL System UTC；实际DTO为 OffsetDateTime，支付时间 2027-01-01T01:45:00.654321+08:00 转 Instant 2026-12-31T17:45:00.654321Z；业务结算日期 2027-01-01。
- TS6 UTC/+08显示不同；UTC DT6及BIGINT微秒不变。GET paidAt统一为 UTC ISO字符串，未返回原始文本或paidAtInstant额外字段。
- 缺offset请求HTTP400 INVALID_REQUEST，无业务事务；亚微秒请求HTTP400 INVALID_ARGUMENT，事务回滚。两者无业务SQL且物理行不变。
- 冻结manifest schemaVersion=2，SHA-256 82ca16da27f3db3cf27706d61adab781f6a63b597df14ccbd5065e31dabce868，不变。
- 审查范围仅一个环境，不能验收B39/B40；完整45组合及独立离线复核为下一步。原始证据保存在用户本地，未提交原始日志。未独立重算运行环境JAR文件自身哈希（仅核对归档记录）。
