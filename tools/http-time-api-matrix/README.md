# EXP-12 HTTP API time matrix

[方案](../../docs/experiments/EXP-12-http-time-api.md) / [独立预期](../../docs/experiments/EXP-12-http-time-api-expectations.md) / [探索预演审查](pilot-review.md)

恢复用户最后确认的精简契约：不保存原始字符串；HTTP DTO 为 OffsetDateTime，响应 paidAt 为 UTC Instant；业务日期为 LocalDate，订单时区独立。固定 45 案例、135 正向 HTTP、2 反例。四种等价输入仅用于单元测试。旧 180 案例版预演有效，历史 Git 与本地 ZIP 不变，不是最终契约验收。

在固定 VMware Ubuntu、干净工作树执行：

~~~bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/http-time-api-matrix/pilot_run.py pilot
~~~

工具先重建及运行默认测试和显式 QueryContractChecks，再仅在本地 m01 容器、卷、网络和端口空闲时执行 Asia/Shanghai JVM、Global +08:00、三种存储（3 案例、9 正向 HTTP、2 反例、6 次支付后 CLI 核对）。成功才清理本次拥有的资源，失败保留证据。ZIP 及独立 cleanup JSON 在 local-reports/EXP-12/。精简版回归预演已通过，见 [审查记录](pilot-review-02.md)。PILOT_PASS 不等于 B39/B40 正式验收。

## 完整矩阵

精简版预演通过后，执行：

~~~bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/http-time-api-matrix/matrix_run.py matrix
~~~

复用一次新建且独占的 m01 容器。五种 JVM 默认时区×三种 MySQL Global＝15 个顺序启动并停止的独立 Java 进程，每个环境运行三种存储，共45订单、135正向 HTTP、2反例、90次支付后 CLI；另45次不存在检查及3次反例前后检查。每次切换 Global 前先停止上一个 JVM，核对 Global 后启动下一进程。保留每进程日志、生命周期、客户端HTTP、CLI原始输出、命令日志、输入前后哈希、测试XML和归档哈希。成功清理后自动调用 verify.py 进行离线四维验证与5种逻辑归档副本故障注入；原归档不改。MATRIX_PASS 与 VERIFY_PASS 均不是正式验收，需 AI 独立核验。正式矩阵在4eaae01e3888a2ff466f7e9b8f924764ffb90ae4实际执行并经独立审查通过，详见 [RPT-12](../../docs/reports/RPT-12-http-time-api.md)。复验历史归档使用该被测提交。

离线重放（无需数据库）：python3 tools/http-time-api-matrix/verify.py <ZIP路径> --sha256 <ZIP的SHA-256>。报告写入同目录 .verify.json。

失败保留证据及资源归属，禁止手动清理不属于本次的资源；将完整输出、ZIP及cleanup JSON发给AI审查。成功另提供verify JSON。
