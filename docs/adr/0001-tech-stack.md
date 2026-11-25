# 技术栈：Python FastAPI + Vue 3 + SQLite

**Status**: accepted

本项目以 I/O 为主（遍历目录、调用 TMDB / Bangumi、上传 NFO 与图片），单管理员自托管，部署目标为 Docker；因此选择 Python FastAPI + SQLAlchemy + SQLite 作为后端、Vue 3 + TypeScript + Vite 作为前端，由同一个容器提供 API 与静态资源。相比 Go 单二进制方案，Python 在解析、异步 HTTP、NFO 生成与迭代速度上更合适；本机也未安装 Go 工具链。

## Considered Options

- **Go + Vue 单二进制**：部署最简、扫描并发性能好，但开发反馈更慢，且当前环境需额外安装工具链。
- **Node/TypeScript 全栈**：单一语言，但后台任务、文件系统与刮削生态不如 Python 直接。

## Consequences

- 交付物是容器镜像而非单个静态二进制；镜像需包含 Python 运行时与前端构建产物。
- SQLite 单写者模型限制并发写入，任务执行需在单进程内串行化写事务；规模超出预期时再评估 PostgreSQL。
- 前后端类型通过 OpenAPI 生成的客户端保持同步，避免手写重复类型。
