# EXP-12 HTTP API time matrix

[方案](../../docs/experiments/EXP-12-http-time-api.md) / [独立预期](../../docs/experiments/EXP-12-http-time-api-expectations.md)。

本目录是 EXP-12 的独立 Python 预期模型和第一阶段无数据库准备工具。它不调用 Java DTO、Jackson、MyBatis Handler 或数据库生成业务预期。

## 已实现

- 独立整数 epoch 微秒模型及 180 案例冻结 manifest。
- 四种等价支付时间原始字符串：6 位/9 位小数、Z、+00:00、+08:00。
- HTTP JSON 回包核验：paidAt 必须与输入及数据库原始字段逐字符相同；paidAtInstant 独立表示规范化 Instant。
- 三种存储契约的物理值独立预期。
- 原始字符串变化、缺失 offset、非零亚微秒输入等自测。
- prepare 无数据库准备流程：Python 自测、JDK/Maven/Python 版本、Maven clean test、依赖树/classpath、Connector/J 和 Jackson JAR SHA-256。

## 用户执行：第一阶段

在仓库根目录、已拉取最新代码的 VMware Ubuntu 基线环境中：

~~~bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/http-time-api-matrix/run.py selftest
python3 tools/http-time-api-matrix/run.py prepare
~~~

prepare 只运行构建和单元测试，不启动 MySQL、不修改 MySQL Global、不创建或清理 Docker 资源，也不发送 HTTP 请求。它要求工作树干净，并核对 RPT-10 的 Temurin 25.0.2、Maven 3.9.11、Python 3.12.3、Connector/J 26.10.0 基线。

原始日志及 JSON 结果写入 local-reports/EXP-12/prepare/，不会提交到 Git。若版本、依赖、JAR 哈希或测试不符合预期，工具以 PREPARE_FAIL 退出，不继续任何数据库操作。

## 当前未实现/未执行

- 尚未实现 15 个 JVM/Global 组合的正式启动编排。
- 单环境 m01 建表、Global 切换和 HTTP/CLI 预演入口已提交；完整矩阵执行器尚待实现。
- 无数据库准备已通过，见 preparation-review.md；尚未执行真实 HTTP/MySQL。
- PREPARE_PASS 仅代表无数据库准备通过，不代表 B39/B40 验收。

## 单环境预演（prepare 已通过）

在固定 VMware Ubuntu 中执行 `python3 tools/http-time-api-matrix/pilot_run.py pilot`。它先重建并执行默认 Java 测试及显式 EXP-11 QueryContractChecks，随后仅在本地固定 m01 镜像、容器/卷/网络及端口都未被占用时启动数据库，选 Asia/Shanghai JVM、Global +08:00，执行 12 案例（36 正向 HTTP、2 反例及 24 次支付后 CLI 物理观察）。保存实际 HTTP、CLI、应用 trace、构建和 JAR 证据及 ZIP；成功才清理本次创建的资源，失败保留归属信息和日志，不要自行强制清理。PILOT_PASS 不是 B39/B40 正式验收；完整矩阵及四维离线重放仍待实现。
