# EXP-12 HTTP API time matrix

[方案](../../docs/experiments/EXP-12-http-time-api.md) / [独立预期](../../docs/experiments/EXP-12-http-time-api-expectations.md) / [探索预演审查](pilot-review.md)

恢复用户最后确认的精简契约：不保存原始字符串；HTTP DTO 为 OffsetDateTime，响应 paidAt 为 UTC Instant；业务日期为 LocalDate，订单时区独立。固定 45 案例、135 正向 HTTP、2 反例。四种等价输入仅用于单元测试。旧 180 案例版预演有效，历史 Git 与本地 ZIP 不变，不是最终契约验收。

在固定 VMware Ubuntu、干净工作树执行：

~~~bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/http-time-api-matrix/pilot_run.py pilot
~~~

工具先重建及运行默认测试和显式 QueryContractChecks，再仅在本地 m01 容器、卷、网络和端口空闲时执行 Asia/Shanghai JVM、Global +08:00、三种存储（3 案例、9 正向 HTTP、2 反例、6 次支付后 CLI 核对）。成功才清理本次拥有的资源，失败保留证据。ZIP 及独立 cleanup JSON 在 local-reports/EXP-12/。新版尚未实测；完整矩阵及离线四维验证仍待实现。PILOT_PASS 不等于 B39/B40 正式验收。
