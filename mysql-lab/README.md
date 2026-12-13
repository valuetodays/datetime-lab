# mysql-lab

MySQL 原生时间机制实验的独立部署环境。关联 [EXP-06](../docs/experiments/EXP-06-mysql-native-time.md)。

EXP-06（B01～B08）已于 2026-12-13 完成真实运行及正式验收，12/12 基础组、384/384 正式记录、25/25 工具自测、4/4 故障注入及 12/12 验收标准通过，详见 [RPT-06](../docs/reports/RPT-06-mysql-native-time.md)。VMware Ubuntu 实验环境、MySQL 服务端及 CLI 8.4.11、固定镜像 digest、linux/amd64、实际时区规则及配置均已在该次运行的范围内核验。详见 [environment-baseline.json](environment-baseline.json)。所有配置沿用用户提供的字符集 utf8mb4、排序规则 utf8mb4_0900_ai_ci，并明确固定 SQL mode 等控制项。不会修改用户原先的 MySQL 容器或导入其密码。全部配置为一次性本地实验使用：镜像、容器名、端口、数据卷及公开的测试凭证固定，不使用 .env 或 Compose 参数覆盖。测试密码不是生产秘密，禁止复用于真实环境。

## 环境清单

每个目录有完整独立的 docker-compose.yml，不依赖公共 Compose 文件；容器、Compose project、数据卷、宿主机端口均不同。只启动需要的实例，不需要同时启动全部 14 个。

| 编号 | System (TZ) | 启动 Global | 宿主机端口 | 时区表 | 配置 |
|---|---|---|---:|---|---|
| M01 | UTC | SYSTEM | 19001 | 加载 | [docker-compose.yml](environments/m01/docker-compose.yml) |
| M02 | UTC | +00:00 | 19002 | 加载 | [docker-compose.yml](environments/m02/docker-compose.yml) |
| M03 | UTC | +08:00 | 19003 | 加载 | [docker-compose.yml](environments/m03/docker-compose.yml) |
| M04 | UTC | -05:00 | 19004 | 加载 | [docker-compose.yml](environments/m04/docker-compose.yml) |
| M05 | Asia/Shanghai | SYSTEM | 19005 | 加载 | [docker-compose.yml](environments/m05/docker-compose.yml) |
| M06 | Asia/Shanghai | +00:00 | 19006 | 加载 | [docker-compose.yml](environments/m06/docker-compose.yml) |
| M07 | Asia/Shanghai | +08:00 | 19007 | 加载 | [docker-compose.yml](environments/m07/docker-compose.yml) |
| M08 | Asia/Shanghai | -05:00 | 19008 | 加载 | [docker-compose.yml](environments/m08/docker-compose.yml) |
| M09 | America/New_York | SYSTEM | 19009 | 加载 | [docker-compose.yml](environments/m09/docker-compose.yml) |
| M10 | America/New_York | +00:00 | 19010 | 加载 | [docker-compose.yml](environments/m10/docker-compose.yml) |
| M11 | America/New_York | +08:00 | 19011 | 加载 | [docker-compose.yml](environments/m11/docker-compose.yml) |
| M12 | America/New_York | -05:00 | 19012 | 加载 | [docker-compose.yml](environments/m12/docker-compose.yml) |
| N01 | UTC | SYSTEM | 19013 | 不加载 | [docker-compose.yml](environments/n01/docker-compose.yml) |
| N02 | UTC | SYSTEM | 19014 | 加载 | [docker-compose.yml](environments/n02/docker-compose.yml) |

N01/N02 是命名时区专项，不计入 12 组基础矩阵。官方镜像在首次初始化时默认加载时区数据，N01 显式设置 MYSQL_INITDB_SKIP_TZINFO=1，N02 和 M01～M12 显式为空字符串。必须用各自新数据卷启动并通过 SQL 确认实际时区表状态；仅修改环境变量或重启已有数据卷不会重新初始化。

每份配置启动时的 Global 值由 --default-time-zone 指定；TZ 控制容器进程环境，两者独立。正式自动化仍按 EXP-06 使用管理员动态设置 Global、读回确认、创建真实新连接。M01/M05/M09 的 SYSTEM 启动基线用于 B02 重启和 B04 继承专项；可在三实例内串行覆盖 12 组。其余九份配置提供单独启动固定 Global 的便利，不以跨实例切换替代同实例的动态实验，也不改变原定验收数量。

## 已记录的实验宿主环境

| 项目 | EXP-06 预检及正式运行环境 |
|---|---|
| VMware 虚拟机 | Ubuntu 24.04.4 LTS / x86_64 |
| Docker | 29.5.2 (79eb04c) |
| Docker Compose | v5.1.4 |
| Python | 3.12.3 |
| Git | 2.43.0 |
| 镜像平台 | linux/amd64 |
| RepoDigest / image ID | `sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364` |

预检信息由用户于 2026-12-13 提供，随后正式运行已核对该环境；实际证据及验证边界以 RPT-06 为准。EXP-06 原生 SQL 与 Docker 编排均在虚拟机内执行，Windows 物理机不需要远程访问容器。宿主机工具版本在正式执行时重新采集并核对，差异应记录；镜像及平台须符合固定基线。

## 自动化执行

从仓库根目录执行 `python3 tools/mysql-timezone-matrix/run.py`。工具先自测、检查 Git 与 Docker，再启动 M01/M05/M09、N01/N02；不复用已有实例或卷。成功生成 ZIP 并复验后清理本轮实验资源，失败保留环境与归档。详见 [自动化工具](../tools/mysql-timezone-matrix/README.md)。正式运行前无需手工启动实例。

## 本地启动（仅手动预检）

在仓库根目录选择一个实验目录，例如 M07（上海 System，+08:00 Global）：

```bash
cd mysql-lab/environments/m07
docker compose up -d
docker compose ps
docker compose logs --tail 50 mysql
```

每份配置可直接启动，不需要准备 .env、设置环境变量或指定 -f 参数。所有实例统一固定：

- 镜像：`mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364`，固定平台 `linux/amd64`。
- 数据库：datetime_lab。
- root 实验密码：lab-root-test-only（公开的一次性测试凭证，禁止生产复用）。
- 端口：127.0.0.1:19001～19014，容器内部均为 3306。
- root 仅允许容器内本地连接；实验普通账号由自动化工具执行 mysql-lab/sql/init.sql 创建，不使用镜像默认的数据库级 ALL 授权。

若端口或容器名称已被占用，检查并处理冲突，不自动停止既有服务。不同环境选择不同目录；无需同时启动 14 个实例。

待初始化完成后，进入 MySQL（交互输入上述实验密码）：

```bash
docker compose exec mysql mysql -uroot -p
```

查询环境，不作为正式验收：

```sql
SELECT VERSION(), @@system_time_zone, @@global.time_zone, @@session.time_zone;
SELECT @@sql_mode, @@explicit_defaults_for_timestamp, @@init_connect;
SELECT COUNT(*) FROM mysql.time_zone_name;
SELECT NOW(), UTC_TIMESTAMP();
```

实际 system_time_zone 可能显示缩写，不应仅据此推断地区时区。EXP-06 已实测 M01/M05/M09、N02 时区名称表各有 1795 条，目标名称可用；N01 为 0 条且命名时区设置被拒绝。其余九份固定 Global 配置未独立启动；12 组基础矩阵由三个实例动态切换 Global 完成。新运行仍须重新核验实际状态。

核对本地镜像：

```bash
docker image inspect mysql:8.4.11 --format '{{json .RepoDigests}}'
docker image inspect mysql:8.4.11 --format '{{.Id}} {{.Os}}/{{.Architecture}}'
```

当前 14 份 Compose 已固定镜像引用和平台；EXP-06 已在实际启动的五个实例中核对容器镜像、服务端及客户端版本。每次新运行仍须执行前置检查，不需要另设变量或手工选择镜像。

## 停止和销毁

在对应实验目录中执行：

```bash
docker compose down
```

保留数据卷，用于需要保留数据的重启实验。实验全部结束、确认不再需要本环境数据且证据已归档后：

```bash
docker compose down -v
```

此命令删除当前实验容器及其命名数据卷，下一次 up -d 从头初始化。不得对现有业务数据库执行该操作。若曾运行旧版配置且密码不同，旧卷不会自动更新初始化密码；确认旧数据可丢弃后再 down -v。不要删除其他环境的数据卷。

## 资料

- [MySQL 8.4 Server Time Zone Support](https://dev.mysql.com/doc/refman/8.4/en/time-zone-support.html)
- [Docker Official Image: mysql](https://hub.docker.com/_/mysql)

EXP-06 已验收，OBJ-01-B 当前完成 B01～B08（8/49），其余研究范围待验证。正式被测提交为 [a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd](https://github.com/valuetodays/datetime-lab/commit/a4b44a68721a7ef7b53cec6c4dd1b46ebd25f4dd)；本 README 与环境基线的验收后状态同步不改变历史证据。复验原始归档必须使用该被测提交的干净工作树，而非当前 main。
