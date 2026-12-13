# EXP-06 MySQL 原生时间自动化

在 VMware Ubuntu 虚拟机的 datetime-lab 根目录执行：

```bash
git pull --ff-only
python3 tools/mysql-timezone-matrix/run.py
```

无需 pip、.env 或手工启动 MySQL。工具首先运行 Python 自测，再检查本地 Docker 镜像、平台、已有容器/卷、实际配置，依次启动 M01、M05、M09 和 N01、N02，按方案运行 12 组动态矩阵及专项。通过 mysql CLI 保持真实连接，禁用自动重连；批处理允许继续执行是为了捕获预期 SQL 错误，所有步骤均单独校验错误码及连接 ID。固定时间函数与真实时钟分开，普通账号若不能注入时间则使用管理员固定时间连接，不改变普通账号权限。SQL 由 scenario.py 编排，初始化 DDL/账号由 mysql-lab/sql/init.sql 提供。

成功/失败均保留 local-reports/EXP-06/<run-id>/ 和 ZIP（工具在异常退出前尽量归档）。输出包含逐条 SQL 原始返回文本及完成标记、连接身份、真实时钟前后区间、命令输出、固定预期和环境基线、Git 输入哈希、自测日志、自动报告。密码不写入证据，固定测试凭证在转录中脱敏。成功时重新从原始转录执行同源离线验证、在独立临时副本注入四类真实证据故障，再生成 ZIP，最后销毁本轮自建的五个实例及卷，清理结果记录于同级 cleanup JSON。失败保留资源，先分享 ZIP，不要擅自删除证据。若已有实验容器/卷，工具拒绝启动而不是删除既有资源。

手动自测：`python3 tools/mysql-timezone-matrix/run.py selftest`。离线复验（同一 Git 提交、完整归档目录）：`python3 tools/mysql-timezone-matrix/run.py verify local-reports/EXP-06/<run-id>`。复验不启动 Docker、不修改原始归档。若 HEAD 后续改变，使用原始提交的干净独立工作树复验。自动报告不等于 RPT-06；真实输出、完整性及方案验收由 AI 核对。

首版尚未在真实 MySQL 上运行；工具自测结果与实验日志以实际执行为准，不声称已通过。当前仅支持 Linux VM，镜像固定 linux/amd64；真实时钟独立 DST 规则覆盖 2026–2027。失败请提供本轮完整 ZIP。 
