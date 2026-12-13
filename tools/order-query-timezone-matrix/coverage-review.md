# EXP-11 第一阶段静态覆盖审查

状态：部分实现，未运行，所有AC尚未验收。设计基准47ff3115ddde08e912395d3ab9cf41f63a07b2bb。新增独立目录、XML路径、表及显式JUnit类名，旧EXP-10源码/工具/manifest不改；历史归档仍在历史HEAD复验。

| AC | 当前实现与剩余证据 |
|---|---|
| 01 | 切片版本/镜像/真实C/S校验，UTC/+00×3；45/225未执行，需完整入口 |
| 02 | 新增隔离源码，复用原BusinessCalendar/TimeRange/Handlers/Evidence/Trace；待回归编译及来源核对 |
| 03 | 模型合法种子、CLI真实INSERT/COMMIT、双CLI全表前后校验；APP真实写入及JDBC/Mapper全行独立读缺项 |
| 04 | 24个XML查询映射，三事件列和DATE的真实成员及COUNT；切片引擎已编写，未实测 |
| 05 | RANGE明确6边界、相同时间、NULL、空范围及无行；未实测 |
| 06 | QueryBounds严格微秒校验/ceil与JUnit/Python模型；实际拒绝无SQL及ceil数据库专项缺项 |
| 07 | C01/C02、MIX/SAMECOUNT正向查询和显式zoneFilter；完整矩阵待实施 |
| 08 | 独立NY/London固定边界与DST事件模型、部分查询进入切片；实际offset取证、完整矩阵待实施 |
| 09 | 独立日/月/年模型、闰年等CAL种子；全周期实际执行缺项 |
| 10 | 完整桶与成员并集在预期模型检查，SPARSE切片逐桶SQL；实际总数/桶关系及方案B稀疏补零待实施 |
| 11 | 双CLI、独立JDBC、Mapper主路径切片；MySQL CONVERT_TZ/GROUP BY比较及完整角色证据缺项 |
| 12 | 实际MAP/SQL/BIND/EXEC和独立JDBC绑定、连接状态、前后物理快照；完整读/拒绝/事务证据审查待完成 |
| 13 | 切片仅跨三存储比较实际结果；45环境及225业务区覆盖缺项 |
| 14 | SAMECOUNT两个真实业务范围的独立预期，尚无正式NEG错误路径及45组同错验证 |
| 15 | 切片自测、哈希、原始转录、离线重放与安全清理代码；完整冻结manifest、归档变异及真实证据缺项 |
| 16 | 尚无真实证据、未签发RPT-11，B36～38仍待验收 |

本轮未生成或审查完整机器清单，manifest输出仅设计级确定性预览；不以首次实际返回生成预期。正式候选入口必须在上述缺项补齐、完整清单冻结及独立审查后开放。AI沙箱缺Maven及固定JDK、GitHub DNS失败，未声称执行仓库自测、编译、MySQL或回放。代码静态审查不能替代实测。
