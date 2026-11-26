# 夸克系 OpenList 驱动直接上传最终文件名

**Status**: accepted

OpenList 的 `POST /api/fs/rename` 通过父目录列表解析源对象；夸克系驱动（`QuarkOpen`、`QuarkUC` 等）在 `upload_finish` 成功后，其 `/open/v1/file/list` 仍会滞后数秒到数分钟。于是"临时名上传 + 重命名"在夸克上会得到 `object not found`：元数据文件以 `*.tmp-<uuid>` 留在目录里，计划条目失败，整次执行失败。2026-11-26 在真实实例上复现：上传后 0 秒可见，1 秒后目录列表回退为不存在，60 秒内 rename 始终失败；而直接 PUT 最终文件名连续 3 次均在 +0 秒可见并稳定 18 秒以上，`Overwrite: false` 也能正确返回 `file exists`。

因此上传前用 `POST /api/fs/get` 读取父目录的 `provider`（每目录缓存）：夸克系（provider 以 `quark` 开头）直接 PUT 最终文件名，跳过临时名与 rename；其他驱动保持临时名 + rename。若未知驱动的 rename 返回 not-found，则回退为直接 PUT 最终文件名，并尽力删除临时文件。

## Considered Options

- **重试 rename 直到列表追上**：夸克列表滞后可达分钟级，每个文件都阻塞不可接受。
- **始终直接上传最终名**：本地挂载类 OpenList 驱动会边写边暴露半成品文件，违背 FR-W03。
- **按驱动能力探测（上传探针 + rename 探针）**：每次执行都要写探针文件，本身就会产生临时文件与竞态。
- **按 provider 前缀切换 + 未知驱动回退（本决策）**：夸克上不产生临时文件，其他驱动保留原子重命名，未知滞后驱动仍能完成上传。

## Consequences

- 夸克系驱动的"原子性"由驱动在 `upload_finish` 提交时保证：媒体服务器只会看到完整文件，FR-W03 的目的仍满足。
- provider 查询按父目录缓存在存储实例内；同一季目录的多次上传只多一次 `fs/get`。
- 夸克列表滞后仍会影响 `exists()` 预检：`Overwrite: false` 的服务端检查同样基于该列表，极端竞态下可能覆盖同名文件。产物均为本工具生成，影响有限；计划级覆盖开关仍不在范围内。
- 未知驱动的 rename not-found 回退会保留一个尽力删除的临时文件；夸克路径不再产生。
- 已产生的历史 `*.tmp-<uuid>` 文件不会被自动清理，需要时由用户或后续清理命令删除。
