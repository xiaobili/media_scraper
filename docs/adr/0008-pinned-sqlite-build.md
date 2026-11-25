# 镜像内固定 SQLite 3.54.0，而不是使用发行版自带版本

**Status**: accepted

运行时镜像在构建阶段编译并固定 SQLite 3.54.0，启动时断言版本不低于 3.51.3。SQLite 3.7.0–3.51.2 存在 WAL reset 损坏缺陷，而 Debian trixie 自带的 3.46.1 未修复；本工具承诺零数据丢失并启用 WAL，不能依赖未修复的发行版库。

## Considered Options

- **使用 Debian 自带 3.46.1 + 严格单写者 + WAL**：不增加构建步骤，但保留未修复缺陷的残余风险。
- **使用 Debian 自带 3.46.1 + 回滚日志**：规避 WAL 缺陷，但读写并发变差，且需要 `synchronous=FULL` 保证持久性。
- **镜像内编译固定版本**：构建更复杂，但版本可验证、可复现，并可使用 WAL。

## Consequences

- Dockerfile 增加 SQLite amalgamation 下载、SHA256 校验与编译阶段；镜像构建时间增加。
- 启动与 `/healthz` 检查 SQLite 版本；不满足时拒绝启动，而不是降级运行。
- 升级 SQLite 需要更新固定版本、SHA256 与回归测试；供应链风险由版本固定与校验控制。
