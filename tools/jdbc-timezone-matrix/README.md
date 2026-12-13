# EXP-08 JDBC 原生时间实验自动化

正式方案：[EXP-08](../../docs/experiments/EXP-08-jdbc-native-time.md)，[独立预期](../../docs/experiments/EXP-08-jdbc-native-time-expectations.md)。

在原 VMware Ubuntu 实验机，从仓库根目录执行：

```bash
python3 tools/jdbc-timezone-matrix/run.py
```

必须使用干净工作树、真实 Temurin 25.0.2+10-LTS/tzdb 2025b、Maven 3.9.11、Python 3.12.3 与原固定镜像。先检查版本、运行Python自测并Maven构建/测试，之后才启动MySQL。现有同名容器/卷/网络或远程Docker端点会被拒绝。程序复用EXP-06环境辅助函数，启动m01（主矩阵）及m05、m09、n01、n02（配置专项）；不操作生产库。TCP实验账号仅在新建容器中创建。

固定 7457 JDBC 尝试键（2024写、5433读；含OBSERVE、CONTROL及拒绝），13连接专项、12NEG及13归档故障注入。自动PASS是待AI独立验收的证据，不等于RPT-08。输出 `local-reports/EXP-08/<run-id>.zip`、SHA-256及成功后独立 `<run-id>-cleanup.json`。失败保留资源与证据；不要删除旧归档或用别的提交覆盖复验。

`selftest` 只运行Python测试；`verify <archive-directory>` 在原被测提交的干净工作树中校验原始证据并重复故障注入，不启动DB/Java。原档不修改。

当前：第三次真实执行及独立复核通过，见[RPT-08](../../docs/reports/RPT-08-jdbc-native-time.md)。正式被测提交 `a51ac6d49e165f91fcf99bc32ee36ff69341e966`；同源复验旧归档必须使用该提交的干净工作树。验收文档更新改变部分受控输入哈希。前两次失败归档保留；AI未重新运行同源入口、Maven或MySQL。 
