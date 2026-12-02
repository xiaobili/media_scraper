# 路径选择器 · 设计说明

## 意图

把前端所有真实目录路径输入框从纯文本输入升级为可浏览的目录选择器，减少手输路径的错误。排除目录与通配符是模式而非目录，不纳入选择器。

## 后端

新增两个只读接口，均返回 `{name, path, is_dir}`，默认 `dirs_only=true`：

- `GET /api/v1/sources/{source_id}/entries?path=&dirs_only=`
  - local 端点：沙箱限制在 `base_path` 内；
  - OpenList 端点：限制在该实例的远端目录树内；
  - 路径缺省时 local 使用 `base_path`，OpenList 使用 `/`。
- `GET /api/v1/fs/entries?path=&dirs_only=`
  - 仅用于媒体源端点的「基础目录」字段（该字段没有既有端点可绑定）；
  - 受 `MS_BROWSE_ROOTS` 限制，默认 `/`（容器内）；
  - 不提供文件内容、写入、移动、删除。

实现要点：

- `StorageBackend` 增加 `list_dir(path)`，只列直接子项，跳过符号链接；
- `LocalStorage` 复用 `_safe` 沙箱；`OpenListStorage` 复用 `/api/fs/list` 并分页；
- `FilesystemService` 负责服务端目录与服务端根限制；
- 路径统一经 `normalize_path` 校验，拒绝相对路径、`..`、反斜杠与 NUL。

## 前端

- `PathPickerDialog`：模态对话框，面包屑、上一级、路径直达输入、目录列表、选择当前目录；外部点击与 Esc 关闭。
- `PathInput`：在 `AppInput` 尾部增加「浏览」按钮，保留手动输入；未选择媒体源端点或未保存端点时按钮禁用。
- 接入 6 个字段：

| 字段 | 取数 | 起始/上界 |
| --- | --- | --- |
| 媒体库根路径 | source | 所选端点 `base_path`（OpenList 为 `/`） |
| 扫描子目录 | source | 媒体库 `root_path` |
| 预检路径 | source | 端点 `base_path`（OpenList 为 `/`） |
| 端点基础目录 | fs | `/`（受 `MS_BROWSE_ROOTS` 限制） |
| STRM 测试路径 | source | `/`；仅编辑模式可用 |
| 镜像根路径 | source | 所选镜像端点的 `base_path`（OpenList 为 `/`） |

## 非目标

- 不提供新建目录、删除、重命名、文件选择或任意文件内容读取；
- 不改变现有路径的校验规则与后端写入路径；
- 排除目录 / 通配符仍为文本 chip 输入。

## 测试

- 后端：`tests/api/test_browse_entries.py` 覆盖直接子目录、`dirs_only=false`、沙箱越界、缺失路径、OpenList 分页结构、`MS_BROWSE_ROOTS`。
- 前端：`tests/component/path-picker-dialog.spec.ts`、`path-input.spec.ts` 覆盖列表、进入/上一级、选择、root 限制、source 模式与禁用态。
