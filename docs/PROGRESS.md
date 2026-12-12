# datetime-lab 研究进度与交接

最后更新：2026-12-12

本文件是新对话恢复上下文的入口。长期协作规则见 [AGENTS.md](../AGENTS.md)，正式证据及研究结论见各实验报告。

## 1. 当前目标

- [OBJ-01：运行环境时区无关性](objectives/OBJ-01-timezone-independence.md)：验证中，整体未通过。
- [OBJ-01-A：Java 应用级时区无关性](objectives/OBJ-01-A-java-application.md)：部分通过，A01～A16 已完成指定时区矩阵验收。
- [OBJ-01-B：MySQL 持久化级时区无关性](objectives/OBJ-01-B-mysql-persistence.md)：待开始，完成 OBJ-01-A 后进入。
- Docker、其他操作系统及语言：后续按目标逐步立项。

核心目标不是强制 JVM 使用 UTC，而是在相同输入、真实时间点及业务规则下，不因环境默认时区改变而得到错误业务结果。

## 2. 实验路线

| 实验 | 覆盖范围 | 工程 | 状态 | 证据 |
|---|---|---|---|---|
| [EXP-01](experiments/EXP-01-java-native-time.md) | A01～A07 | java-lab | 已验收 | [RPT-01](reports/RPT-01-java-native-time.md)：70/70 |
| [EXP-02](experiments/EXP-02-java-business-time.md) | A08～A16 | java-lab | 已验收 | [RPT-02](reports/RPT-02-java-business-time.md)：150/150（含回归），39 个 RESULT 一致 |
| [EXP-03](experiments/EXP-03-spring-boot-time.md) | A17～A22 | spring-boot-lab | UTC 完整复验通过；正式矩阵待验收 | 当前交接记录，第 3 节 |
| EXP-04（拟） | A23～A29 | 待设计 | 待开始 | 跨日、月、年、闰年、DST、非整小时时区 |
| EXP-05（拟） | A30～A34 | 待设计 | 待开始 | 多 JVM 自动化及综合验收 |

OBJ-01-A 已正式验收 16/34 项；A17～A22 尚不能计入已完成。EXP-01 的 70 次测试包含环境校验；EXP-02 的 150 次包含 70 次旧测试回归与 80 次新增测试，不应作为独立测试数相加。

## 3. 当前实验：EXP-03

### 3.1 实现及已确认结果

独立工程 spring-boot-lab 已完成代码交付，覆盖 Jackson 序列化、反序列化、REST 请求与响应、默认及显式 Cron 调度。未修改 java-lab。

- 首次执行 UTC：15 个测试中 13 通过、2 errors；错误发生在 RecordingScheduler 对 Runnable 的类型假设。
- 修复提交：[e75e79b](https://github.com/valuetodays/datetime-lab/commit/e75e79b8410ac7b0bbd91b245c8d80ddd2e4798d)。Spring 6.2 的 OutcomeTrackingRunnable 包装了 ScheduledMethodRunnable；改为严格匹配完整方法标识与 Cron 表达式，不改原业务断言。
- 用户修复后重新执行全部测试，上传日志 a(2).log；15/15 通过，0 failures、0 errors、0 skipped，BUILD SUCCESS，Maven 总耗时 5.020s，结束于 2026-12-12T23:02:33+08:00。
- 日志已显示实际注册的两个任务及 OutcomeTrackingRunnable 类型，默认 UTC 首次计划为 2027-01-01T09:00:00Z，显式上海首次和第二次分别为 2027-01-01T01:00:00Z、2027-01-02T01:00:00Z。
- 正式输出共 45 个 RESULT：A17 6、A18 11、A19 13、A20 8、A21 2、A22 5。
- 修复后的复验日志未附 git rev-parse，代码提交号依据交付顺序关联。原始日志未入库。

实际运行环境：Windows 11、JDK 25.0.2+10-LTS（编译目标 Java 21）、Spring Boot 3.5.16、Spring Framework 6.2.19、Jackson/JSR310 2.21.4、tzdb 2025b、Locale zh_CN。测试 JVM 实际时区 UTC。Maven 进程的 Finished at 仍显示 +08:00，不代表独立测试 JVM 的时区没有生效。

### 3.2 矩阵进度

| JVM 默认时区 | 当前结果 |
|---|---|
| UTC | 修复后预运行 15/15 通过；纳入正式矩阵重新执行 |
| Asia/Shanghai | 待运行 |
| America/New_York | 待运行 |
| Europe/London | 待运行 |
| Asia/Kolkata | 待运行 |

尚无正式五组矩阵及 RPT-03；UTC 预运行不能替代整体验收。

### 3.3 已知问题及初步发现

- A21/A22 的注册捕获错误已在 UTC 完整复验中解决；任务标识识别依赖固定 Spring 版本，升级需复验。
- 首次日志存在 Guice Unsafe 弃用、Mockito 动态 agent 等警告；未影响已通过断言。新工程 lab.timezone 与 JVM user.timezone 分离，首次及复验未见旧工程的重复配置警告。
- Jackson 默认 mapper 时区在 UTC 样本中为 UTC；默认及显式设置 UTC 的 mapper 对 OffsetDateTime/ZonedDateTime 的序列化表现存在区别，不能仅凭时区 ID 相同判断行为相同。
- 原生 Timestamp 可保留纳秒，本次 Jackson 传输样本只保留毫秒。默认 ZonedDateTime JSON 不保留地区 ID；默认反序列化可能调整到上下文时区。明确保留特性的契约测试已在 UTC 通过。
- 这些是 UTC 单环境观测，尚未完成跨 JVM 时区验证。计划执行时间实验不代表真实任务线程的执行延迟、补偿行为或 DST 切换已得到验证。

## 4. 下一步（用户负责执行）

当前不需要继续修改代码。若拉取本次交接文档提交，实验源代码仍与 e75e79b 一致；正式记录实际 HEAD 与工作树状态。建议在 Git Bash 中，从 spring-boot-lab 目录执行以下命令：

```bash
mkdir -p ../local-reports/EXP-03
set -o pipefail

git rev-parse HEAD > ../local-reports/EXP-03/commit.txt
git status --short > ../local-reports/EXP-03/git-status.txt
mvn -version > ../local-reports/EXP-03/maven-version.txt 2>&1

for zone in UTC Asia/Shanghai America/New_York Europe/London Asia/Kolkata
do
    name="${zone//\//-}"
    echo "Testing timezone: $zone"
    mvn clean test "-Dlab.timezone=$zone" 2>&1 \
        | tee "../local-reports/EXP-03/${name}.log" || break
    mkdir -p "../local-reports/EXP-03/${name}-surefire"
    cp -r target/surefire-reports/. "../local-reports/EXP-03/${name}-surefire/"
done
```

提交五份 .log 和三个 .txt 给 AI；Surefire 原始报告先在本地保留，如有失败可按需提供。若某组失败，停止后提交失败日志，不需要自行修改代码。空的 git-status.txt 表示运行前工作树无 git status --short 输出。若重复运行，应清理或另选归档目录，避免混入旧证据。

## 5. 用户执行之后（AI 负责）

1. 检查实际被测提交、工作树、环境、五组 JVM 时区及各测试类执行结果。
2. 预期每组 15/15，合计 75/75，无失败、错误或跳过。
3. 逐行提取并排序比较每组 45 个 RESULT，验证独立预期；CONTROL 按实验设计核对，不要求相等。
4. 若异常，分析根因并修复，通知用户重新运行；不提前验收。
5. 若全部满足 EXP-03 验收标准，创建 docs/reports/RPT-03-spring-boot-time.md，记录首次失败、修复、复验及正式矩阵，并更新方案、索引、工程说明、目标状态和本文件。
6. 再进入 EXP-04 方案设计。此时才讨论下一阶段具体实现。

## 6. 重要历史代码及报告提交

| 提交 | 用途 |
|---|---|
| [179d51f](https://github.com/valuetodays/datetime-lab/commit/179d51f0c7a03a32f1c4f5ef784a905147fcc3f9) | EXP-01 被测代码 |
| [927f8a8](https://github.com/valuetodays/datetime-lab/commit/927f8a876b027831f53484053fdff4fcf333930a) | RPT-01 |
| [35e6abd](https://github.com/valuetodays/datetime-lab/commit/35e6abd1b57ca78b1491ab99a2c59bf89bfc362d) | EXP-02 被测代码 |
| [4aa7aa6](https://github.com/valuetodays/datetime-lab/commit/4aa7aa68d466e4ffaef9c61ac79997cd30c4a062) | RPT-02 |
| [7f894d7](https://github.com/valuetodays/datetime-lab/commit/7f894d7662f7e192cdc96ef2052a5158eccfdd07) | EXP-03 方案 |
| [1b33c4d](https://github.com/valuetodays/datetime-lab/commit/1b33c4d612ed6c48880892bcc3348d6a7cfce2a2) | EXP-03 首次运行对应代码 |
| [e75e79b](https://github.com/valuetodays/datetime-lab/commit/e75e79b8410ac7b0bbd91b245c8d80ddd2e4798d) | EXP-03 修复后最新实验代码 |

最新仓库 HEAD 以 Git 为准；后续纯文档提交不等于实验代码发生变化。

## 7. 新对话启动方式

在新对话发送：

> 继续 https://github.com/valuetodays/datetime-lab 的研究。请先读取 README.md、AGENTS.md、docs/PROGRESS.md、当前实验方案及相关报告，按记录的协作方式接续。我会提供待验收的实际实验日志。

如旧对话原始日志不可访问，重新上传所需文件即可。不依赖聊天记忆恢复实验结果。
