# spring-boot-lab

独立 Spring Boot 框架实验工程，关联 [EXP-03](../docs/experiments/EXP-03-spring-boot-time.md)（A17～A22）。

Spring Boot 3.5.16 / Jackson 2 / Java release 21。无需安装 java-lab 或连接外部中间件。实际运行版本由 ENV 输出记录。

## 执行实验

在本目录运行：

```bash
mvn clean test "-Dlab.timezone=UTC"
```

注意本工程使用 lab.timezone，而非 java-lab 的 user.timezone 命令行属性。Surefire 在独立 JVM 启动参数中设置 user.timezone。未传 lab.timezone 时不主动覆盖 JVM 默认时区。

先验证 UTC，成功后按 EXP-03 方案运行其余四种时区。首次执行会下载依赖。每轮保存完整日志、Surefire 报告、Git 提交号及 Maven 版本。

## 实验结构

| 编号 | 测试类 |
|---|---|
| A17 | JacksonSerializationTest |
| A18 | JacksonDeserializationTest |
| A19 | RestTimeRequestTest |
| A20 | RestTimeResponseTest |
| A21 | DefaultCronTest |
| A22 | ExplicitCronTest |

默认 Jackson 实验用独立 Boot JacksonAutoConfiguration context；正式契约及 HTTP 使用实际 Spring Boot 应用 context。HTTP 使用 MockMvc，不监听真实网络端口。负面对照 Controller 仅存在于测试配置。调度使用真实 @EnableScheduling / @Scheduled 注册及记录型 TaskScheduler，不运行真实任务。正常应用调度默认关闭，可通过 lab.scheduling.enabled=true 显式开启。

RESULT 为确定性契约输出，CONTROL 为默认/反面/变体观测，不比较其相等性。ENV 记录实际版本及环境。正式五种 JVM 时区矩阵已通过（75/75），每组 45 个 RESULT 完全一致。详见 [RPT-03](../docs/reports/RPT-03-spring-boot-time.md)。详见 [当前研究进度](../docs/PROGRESS.md)。
