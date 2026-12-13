# EXP-11 完整候选矩阵与28项故障注入独立审查

## 证据身份

- 被测HEAD：d82986edaad87822c1a068686f0af3143457f918；原清单SHA-256：2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a。
- 原ZIP：20261213T135508Z-937df9b0.zip；SHA-256：cf065301a84598c29bb2c7101dec88c72143337bb5fcf2e773405e413f86ce56。
- 28项故障报告：20261213T135508Z-937df9b0-fault-suite.json；SHA-256：92418d451c8c01ef8b182468015a190b54f94ee27899e235d76f8476f9c45da6。
- 2026-12-13/14用户VM真实执行，POSITIVE_PASS、cleanup OK、28 Mutation PASS。原始ZIP和外置cleanup及故障JSON已提供。机器formalAcceptance=false。

## 完整矩阵独立审查

41个封存文件SHA-256及文件集合正确；197个受控输入前后一致、被测HEAD一致；32 Python及12 Java测试通过；外置和内部cleanup相同，容器/卷/网络不存在。15环境45存储组合225业务区覆盖。冻结5,169,846语义键并非实际SQL/事件条数。

此前逐环境独立解析实际原始SQL/Java转录，核查1,016,820个A/J完整行、2,033,640双CLI物理行观察、688,410 A/J查询及688,410 CLI查询（各独立成员/COUNT）、6,810,480 A/J成员返回、25,920 B分组及成员/总数、25,920 Java报表/344,385桶、270拒绝、420精度/TS错配专项、45组真实同错集合。未发现偏差。执行约45分33秒，原始转录约7.8GB，ZIP约263MiB。

本轮额外独立流式解析全部15个OrderQueryMain原始输出，不调用仓库验证器：688,410 MAP、688,410 SQL、688,410 EXEC、688,410 RAW_SQL、2,144,430 BIND及2,144,430 RAW_BIND，共7,042,500条；核对每个逻辑键覆盖、实际SQL/Mapper ID、全部参数Handler、绑定位置、Java类、MySQL参数类型、独立时间值、作用域、ClientPreparedStatement无warning，15实际ENV/30 STATE。0差异。此计数仅主查询，不将专项写入/保护Trace重复计入；专项以此前实际结果审查和工具校验为证据。未在AI沙箱运行同源数据库或历史仓库验证器。

NEG11已有真实等价路径：独立审查的原始正向created与paid SQL共享相同数据集、范围及zone（若将前者当支付报告即为错误）。Shanghai CAL 2027-01-01日11/14、2027-01月195/290、2027年437/653（paid/created）；APP上海1月1日均2但各有1个独有成员。这些是已核对实际查询结果对应的独立预期，并非新增真实执行；原NEG11 RANGE反例亦已真实执行。无需重跑CAL/APP。

## 故障报告独立审查

从原ZIP直接读取冻结manifest，28项报告的预期集合完全相等，实际四维逐项等于冻结预期，hits合计72（ALL_RESULT=45，其他各1）。1 HASH evidence=false；11 coverage=false；10 correctness=false、consistency=true；6 correctness=false、consistency=false。所有故障均命中具体诊断。ALL_RESULT保持45组同错结果一致，不将Consistency误当Correctness。报告未保存各临时变异原始副本，依据实际用户终端、报告及历史故障工具审查，不宣称AI独立重放28个副本。

## 最终AC差异及收尾范围

AC01～13已有完整矩阵、独立复核及运行证据，待最终RPT-11统一确认。对照已确认原独立预期§7、§8仍有明确证据缺口：NEG05/09/10原实际错误SQL已命中错误集合，但没有独立NEG命名空间中差集起点及末端前1us的全部专门样本；NEG12真实COUNT DISTINCT从2变1，未直接输出固定保留ID；NEG03原闭区间多ID4，增加相邻两桶实际重复ID直接证据；原冻结28项包含ZERO_FILL_WRONG、GROUP_LABEL及SPARSE_MISSING_NONZERO，但没有明确的SINGLE_BUCKET单组规范子桶输出变异目标，不能把不同维度的故障冒充此项。NEG11由已验证原始查询证据补足。AC14、15待独立收尾，AC16/正式报告待全部审查。不是原业务结果失败，不重跑完整矩阵，不降低原标准，不增加B39以后目标。

收尾独立预期以[closure-manifest.json](closure-manifest.json)的固定Git Blob 5a515d8da02bf04989950f39e37f2fbf7124b06b为门槛。3代表环境UTC/+08、Shanghai/-05、NY/+00；9存储组合；36逻辑种子/324物理行；42范围对照、18fold保留ID对照、9相邻桶重复对照、3真实TS驱动污染/拒绝/绕过/恢复对照。每个时间样本固定合法30min订单、业务区、paid instant、正确/错误边界和成员。原EXP-11源码、冻结清单及28项历史报告不变。新增QueryClosureMain复用已验证K3、原查询Mapper与真实Trace。新增closure_run.py执行、原始取证、同源离线重放、cleanup；若失败保留本次资源。新增closure_fault.py只对原归档的独立副本将j0g0 ts SPARSE-Shanghai 2027-01-03 paid日子桶A的COUNT从1改2（原月报子查询，成员保持），重新封存，在临时干净历史worktree以原被测HEAD实际离线重放，预期coverage/evidenceValid=true、correctness/consistency=false，命中1；复核原归档/ZIP/28项报告不变，不运行MySQL。收尾工具尚未实际运行，新增代码需用户VM编译和真实执行。

## 下一步

保持原完整归档目录及ZIP、cleanup、28项JSON。拉取新增收尾代码，在同一固定VM执行：

```bash
python3 tools/order-query-timezone-matrix/closure_run.py
python3 tools/order-query-timezone-matrix/closure_fault.py local-reports/EXP-11/20261213T135508Z-937df9b0
```

先确认CLOSURE_PASS/cleanup OK，再执行SINGLE_BUCKET离线补充（不再跑28项）。提供两个命令完整终端、收尾ZIP与cleanup JSON、原归档名-closure-fault.json。后续独立复核并统一签发RPT-11；目前仍35/49。
