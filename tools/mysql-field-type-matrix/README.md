# EXP-07 MySQL 字段类型自动化

方案与独立预期见 docs/experiments/EXP-07-mysql-field-types*.md。从 Linux VMware 仓库根目录运行 python3 tools/mysql-field-type-matrix/run.py；无需 pip 或手工启动。selftest 仅执行 Python 单元测试；verify <archive-directory> 从原始转录离线复验，需原被测提交的干净工作树。复用 EXP-06 的 CLI transport、环境检查、启动及清理辅助函数，旧代码不修改。启动检查也检查 N01/N02 资源冲突，但不启动它们。失败保留容器及 ZIP，成功归档后仅清理本轮拥有的容器与卷，并生成独立 cleanup JSON。当前尚未在真实 MySQL 执行；AI 沙箱 GitHub DNS 不可用，Python 自测尚需实际运行确认。
