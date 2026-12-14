# EXP-13 cross-environment matrix

[方案](../../docs/experiments/EXP-13-cross-environment.md) / [独立预期](../../docs/experiments/EXP-13-cross-environment-expectations.md)

当前：实施中的独立预期与有序动作清单。manifest.json 为候选冻结清单，包含15跨环境路径、G02五阶段、NEG01；首次真实运行前审阅并固定SHA-256。G01 45启动、180正向HTTP、225业务SQL、225 CLI；G02 2启动、30正向HTTP、3拒绝、36业务SQL、36 CLI；NEG01另计。动作含控制/生命周期，不等于业务检查点。pilot仅X02、完整G02、NEG01。

仅独立模型自测（不需要Java/MySQL）：
```bash
python3 tools/cross-environment-matrix/test_model.py
```
目前不要求用户运行；编排器、离线证据验证与归档注入完成后再进入预演。旧实验原样保留。
