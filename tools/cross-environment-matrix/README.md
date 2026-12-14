# EXP-13 cross-environment matrix

[方案](../../docs/experiments/EXP-13-cross-environment.md) / [独立预期](../../docs/experiments/EXP-13-cross-environment-expectations.md)

当前：无数据库Prepare已通过独立审查，[审查与冻结记录](prepare-review.md)。[Pilot原始证据审查](pilot-review.md)已通过，完整矩阵已正式验收，B41/B42通过，详见 [RPT-13](../../docs/reports/RPT-13-cross-environment.md)。manifest.json 为正式冻结清单：652有序动作（G01 45启动/180正向HTTP/225业务SQL/225 CLI，G02 2启动/30正向HTTP/3拒绝/36业务SQL/36 CLI，NEG01另计）。动作含进程、状态控制，不等于业务检查点。

## 第一阶段：无数据库准备（已完成，历史入口）

在固定VMware Ubuntu、干净main工作树：
```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/cross-environment-matrix/run.py prepare
```
prepare仅执行8项模型自测、7项验证器自测、Maven编译/历史及新guard回归、依赖/版本及输入哈希检查，不启动MySQL。提交完整输出、prepare ZIP、cleanup JSON。AI审查实际HEAD、manifest SHA及依赖/测试后，才共同确认冻结并开始预演。

## 第二阶段：真实环境预演（已完成，历史入口）

```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/cross-environment-matrix/run.py pilot --sha256 682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89
```

Pilot已通过审查。

## 第三阶段：完整正式矩阵（已完成，历史入口）

```bash
git pull --ff-only origin main
git rev-parse HEAD
python3 tools/cross-environment-matrix/run.py matrix --sha256 682fec689d7f5d2533df1fcfaa8638310ba64fe49b3f3921bcdf38644f54ae89
```

预期652动作、49 JVM、215 HTTP、264 CLI、263业务SQL、23控制HTTP。回传完整终端、matrix ZIP、cleanup JSON及.verify.json（若存在）。

## 其他入口

- pilot --sha256 <共同预审的manifest SHA>：X02单路径（三存储）+完整G02+NEG01。
- matrix --sha256 <同一冻结manifest SHA>：15路径+G02+NEG01。
- python3 tools/cross-environment-matrix/verify.py <ZIP> --sha256 <ZIP SHA>：同一被测HEAD干净工作树离线四维复验与6个实际归档副本故障注入。

运行入口只使用本地独占m01，拒绝外部Docker、残留资源和未审阅manifest。原始日志/HTTP/CLI/控制/进程/哈希保存在local-reports/EXP-13。语义预复验通过才清理本次资源，再自动封存及执行正式离线复验。失败保留原始证据和必要资源，禁止手工删除其他资源。任何工具PASS均不是正式验收。
