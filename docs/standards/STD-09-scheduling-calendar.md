# STD-09：定时任务与业务日历

版本：V1.0 · 2026-12-15 · [规范索引](README.md)

## 1. 定时任务与日历规则

| 编号 | 等级 | 规则 | 依据 |
|---|---|---|---|
| RULE-CAL-001 | MUST | 区分固定间隔、地区日历计划及实际执行耗时。 | F-A04/06/09 |
| RULE-CAL-002 | MUST | 地区日历Cron任务显式配置业务ZoneId。 | RPT-03 |
| RULE-CAL-003 | MUST | 当地预约解析时明确gap/overlap处理策略，禁止无意识接受默认调整。 | F-A05 |
| RULE-CAL-004 | SHOULD | 无明确允许调整/消歧的业务规则时，严格拒绝gap和overlap。 | RPT-04已验证策略 |
| RULE-CAL-005 | MUST | 明确月末、节假日、延迟执行、重复执行、补偿等适用策略；涉及实际触发须单独验收。 | F-A04/05/09，工程要求 |

## 2. 正确示例

~~~java
@Scheduled(cron = "0 0 9 * * *", zone = "Asia/Shanghai")
public void execute() {
    // 业务实现应有实际执行、幂等、补偿契约。
}
~~~

Cron当地9点不等于每24小时。固定频率和固定延迟的业务含义也不同，应分别设计。任务计划时间、实际开始、结束、经过时间分别记录；不要用计划时间假定实际已执行。

严格预约消歧示例：

~~~java
static Instant resolveStrict(LocalDateTime local, ZoneId zone) {
    List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);
    if (offsets.size() != 1) {
        throw new IllegalArgumentException(
            "Nonexistent or ambiguous local date-time");
    }
    return local.toInstant(offsets.get(0));
}
~~~

若业务接受overlap时用户提供的明确偏移，先检查该偏移属于getValidOffsets(local)，再还原instant；若允许gap调整或指定早/晚偏移，须明确规则并保留必要输入。对未来当地意图，需明确规则库变更时是否保持原当地预约或原已确定instant；不假定两者永远同时不变。

## 3. 反例

~~~java
@Scheduled(cron = "0 0 9 * * *") // 缺少业务zone
public void execute() {}

Instant appointment = local.atZone(zone).toInstant();
// 直接接受gap/overlap的默认处理，未定义业务策略
~~~

自然月续期不能以固定30天代替；若1月31日加一月，默认月末调整是否正确由业务明确。实际节假日需独立业务日历数据；本研究未证明所有节假日和补偿规则。

## 4. 验收与依据

- [ ] 明确Cron业务ZoneId，验证五JVM下实际注册与计划时间。
- [ ] gap拒绝、overlap拒绝/显式偏移消歧、非整小时区、月末与闰年。
- [ ] 实际任务触发、DST当天重复/缺失、停机恢复、并发/幂等、补偿按项目实际验证。
- [ ] 区分计划时刻、真实事件及单调耗时。

证据：[RPT-02](../reports/RPT-02-java-business-time.md)、[RPT-03](../reports/RPT-03-spring-boot-time.md)、[RPT-04](../reports/RPT-04-java-time-boundaries.md)、[RPT-05](../reports/RPT-05-java-timezone-automation.md)。原研究只验证了调度注册与计划时间，不宣称真实调度线程、分布式调度或DST触发已验收。
