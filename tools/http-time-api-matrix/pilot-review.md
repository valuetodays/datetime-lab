# EXP-12 探索版单环境预演审查

被测 HEAD 47ccec1bc11f03c6abbc0ffb1ff70fcbd2c376cc；归档 pilot-20261214T123224Z-99a1c020.zip，SHA-256 879b291ac333b949188f8259f4efaf21e27b1182cf3b3988df7c7a227821ec72。结论 PILOT_PASS（仅原始字符串探索版，不验收 B39/B40）。

- 实际 12 订单、36 正向、2 反例、24 支付后独立 CLI 观察；38 HTTP 客户端与服务端记录逐条匹配。
- 48 SQL/MAP/EXEC、156 BIND、240 READ、38 STATE、36 COMMIT、2 ROLLBACK；2 反例 HTTP 400 且无业务 SQL。
- 11 Python，21 Java（含6 EXP-11显式回归），Surefire 全零失败/错误/跳过；14 原始文件 SHA-256 重算一致；独立 cleanup JSON 与归档一致，容器、卷、网络删除，其他资源保留。
- 实际 JVM Asia/Shanghai、MySQL System UTC、Global +08:00、Session +00:00、K3。三种存储真实支付 Instant 均为 2026-12-31T17:45:00.654321Z；结算日期 2027-01-01。TIMESTAMP 双 CLI 显示随 Session 改变；DATETIME UTC 和 BIGINT 不变。
- 原 schemaVersion=1 manifest SHA-256 301d26b0c279707883056e82808a1b84e749b18257950cac67e7d79020ba9a96。原始归档由用户保留，不入库。
- 上一失败版 dfb9a47a40952604b19751703f3b2a5061c3da38 为 ResultSet 代理局部变量先使用后声明，修复后重新运行通过。
- 限制：只有一个 JVM/Global 组合；未执行完整矩阵或离线故障注入。历史报告保留。此前 AI 误恢复已取消的 paid_at_original 与四倍案例，现按用户最后确认设计恢复 45 案例、UTC 响应及无原始列。此变化是修正范围，而不是根据实际输出降低预期；原探索证据不作最终契约验收，精简版必须回归。
