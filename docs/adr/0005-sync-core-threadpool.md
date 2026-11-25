# 同步核心 + 有界线程池，而不是全异步

**Status**: accepted

后端采用同步 SQLAlchemy + 同步 httpx，FastAPI 路由以 `def` 运行在有界线程池中，后台任务使用独立的线程池；只有 SSE 端点保持 async。SQLAlchemy 官方 SQLite 方言指出 aiosqlite 并非真正非阻塞 I/O，定位偏向测试与原型；本应用是单管理员、低并发的 I/O 密集型服务，同步事务边界更清晰，配合进程级写锁可稳定规避 `database is locked`。

## Considered Options

- **异步 SQLAlchemy + aiosqlite + 异步 httpx**：代码路径统一 async，但依赖官方定位为测试/原型的 SQLite 异步驱动，事务与连接管理更复杂。
- **异步 HTTP + 同步 DB 丢线程池**：性能好，但异步用例中混用同步调用，边界脏、易阻塞事件循环。

## Consequences

- 领域层与用例层不出现 `async/await`；SSE 与未来可能的流式接口单独处理。
- 解析这类 CPU 密集工作放入进程池，避免 GIL 与线程池争用。
- 未来若迁移 PostgreSQL 并需要高并发，可在适配器与用例边界替换为异步实现，领域模型不变。
