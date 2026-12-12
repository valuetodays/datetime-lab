# mysql-lab

MySQL 原生时间机制实验的独立部署环境。关联 [EXP-06](../docs/experiments/EXP-06-mysql-native-time.md)。

本阶段先提供部署配置，SQL 实验、普通账号初始化、自动化编排和正式验收尚未实现。用户已安装 MySQL 8.4.11，故预部署镜像选定 mysql:8.4.11；正式运行前仍须核对并固定 digest、平台及实际 MySQL/客户端版本。所有配置沿用用户提供的字符集 utf8mb4、排序规则 utf8mb4_0900_ai_ci，并明确固定 SQL mode 等控制项。不会修改用户原先的 MySQL 容器或导入其密码。

## 环境清单

每个目录有完整独立的 docker-compose.yml，不依赖公共 Compose 文件；容器、Compose project、数据卷、宿主机端口均不同。只启动需要的实例，不需要同时启动全部 14 个。

| 编号 | System (TZ) | 启动 Global | 宿主机端口 | 时区表 | 配置 |
|---|---|---|---:|---|---|
| M01 | UTC | SYSTEM | 13301 | 加载 | [docker-compose.yml](environments/m01/docker-compose.yml) |
| M02 | UTC | +00:00 | 13302 | 加载 | [docker-compose.yml](environments/m02/docker-compose.yml) |
| M03 | UTC | +08:00 | 13303 | 加载 | [docker-compose.yml](environments/m03/docker-compose.yml) |
| M04 | UTC | -05:00 | 13304 | 加载 | [docker-compose.yml](environments/m04/docker-compose.yml) |
| M05 | Asia/Shanghai | SYSTEM | 13305 | 加载 | [docker-compose.yml](environments/m05/docker-compose.yml) |
| M06 | Asia/Shanghai | +00:00 | 13306 | 加载 | [docker-compose.yml](environments/m06/docker-compose.yml) |
| M07 | Asia/Shanghai | +08:00 | 13307 | 加载 | [docker-compose.yml](environments/m07/docker-compose.yml) |
| M08 | Asia/Shanghai | -05:00 | 13308 | 加载 | [docker-compose.yml](environments/m08/docker-compose.yml) |
| M09 | America/New_York | SYSTEM | 13309 | 加载 | [docker-compose.yml](environments/m09/docker-compose.yml) |
| M10 | America/New_York | +00:00 | 13310 | 加载 | [docker-compose.yml](environments/m10/docker-compose.yml) |
| M11 | America/New_York | +08:00 | 13311 | 加载 | [docker-compose.yml](environments/m11/docker-compose.yml) |
| M12 | America/New_York | -05:00 | 13312 | 加载 | [docker-compose.yml](environments/m12/docker-compose.yml) |
| N01 | UTC | SYSTEM | 13313 | 不加载 | [docker-compose.yml](environments/n01/docker-compose.yml) |
| N02 | UTC | SYSTEM | 13314 | 加载 | [docker-compose.yml](environments/n02/docker-compose.yml) |

N01/N02 是命名时区专项，不计入 12 组基础矩阵。官方镜像在首次初始化时默认加载时区数据，N01 显式设置 MYSQL_INITDB_SKIP_TZINFO=1，N02 和 M01～M12 显式为空字符串。必须用各自新数据卷启动并通过 SQL 确认实际时区表状态；仅修改环境变量或重启已有数据卷不会重新初始化。

每份配置启动时的 Global 值由 --default-time-zone 指定；TZ 控制容器进程环境，两者独立。正式自动化仍按 EXP-06 使用管理员动态设置 Global、读回确认、创建真实新连接。M01/M05/M09 的 SYSTEM 启动基线用于 B02 重启和 B04 继承专项；可在三实例内串行覆盖 12 组。其余九份配置提供单独启动固定 Global 的便利，不以跨实例切换替代同实例的动态实验，也不改变原定验收数量。

## 本地启动

在仓库根目录进入 mysql-lab：

```bash
cd mysql-lab
cp .env.example .env
```

编辑 .env，填写专用的 MYSQL_LAB_ROOT_PASSWORD。不要使用现有数据库或生产密码；.env 不提交 Git。若 PowerShell，使用 Copy-Item .env.example .env。所有示例从 mysql-lab 目录执行。

例如启动 M07（上海 System，+08:00 Global）：

```bash
docker compose --env-file .env -f environments/m07/docker-compose.yml up -d
docker compose --env-file .env -f environments/m07/docker-compose.yml ps
docker compose --env-file .env -f environments/m07/docker-compose.yml logs --tail 50 mysql
```

其他环境替换目录编号即可。宿主机端口默认仅绑定 127.0.0.1，不与常用 3306 端口冲突；如已有服务占用 13301～13314，先检查并解决，不自动停止既有服务。root 仅配置本地连接；当前不创建 MYSQL_USER（镜像默认给该用户数据库级 ALL 权限，不符合 EXP-06 普通应用账号的最小权限设计）。后续 SQL 初始化将创建 lab_app_a、lab_app_b。远程/跨容器访问不属于本次配置交付。

待初始化完成后，通过容器内 CLI 连接（密码交互输入）：

```bash
docker compose --env-file .env -f environments/m07/docker-compose.yml exec mysql mysql -uroot -p
```

查询环境，不作为正式验收：

```sql
SELECT VERSION(), @@system_time_zone, @@global.time_zone, @@session.time_zone;
SELECT @@sql_mode, @@explicit_defaults_for_timestamp, @@init_connect;
SELECT COUNT(*) FROM mysql.time_zone_name;
SELECT NOW(), UTC_TIMESTAMP();
```

实际 system_time_zone 可能显示缩写，不应仅据此推断地区时区。M01～M12、N02 预期时区表非空且目标名称可用；N01 预期为空且命名时区设置被拒绝。需要真实执行验证。

核对本地镜像（若使用默认 tag）：

```bash
docker image inspect mysql:8.4.11 --format '{{json .RepoDigests}}'
docker image inspect mysql:8.4.11 --format '{{.Id}} {{.Os}}/{{.Architecture}}'
```

将实际 digest 和平台提供给 AI；正式运行前在 .env 或后续固定清单中使用经核实的 mysql@sha256:... 引用，不能仅凭 tag 认定镜像内容一致。

## 停止及隔离

```bash
docker compose --env-file .env -f environments/m07/docker-compose.yml down
```

down 保留该环境的命名数据卷；重新启动会复用该数据。首次初始化变量、密码、时区表不会因此重新应用。正式执行前由后续工具检查初始状态并使用新建/受控数据目录。不要对用户现有数据库执行清理；若确需重建某个实验环境数据卷，先确认该卷只包含可丢弃的实验数据，再单独操作（不默认删除数据）。

## 资料

- [MySQL 8.4 Server Time Zone Support](https://dev.mysql.com/doc/refman/8.4/en/time-zone-support.html)
- [Docker Official Image: mysql](https://hub.docker.com/_/mysql)

当前配置未在用户环境实际启动验收，不能视为 B01～B08 通过。
