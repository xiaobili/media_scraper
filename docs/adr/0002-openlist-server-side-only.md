# OpenList 媒体源只做服务端文件操作，不下载视频

**Status**: accepted

OpenList 媒体源上的扫描、重命名、移动、NFO 与图片写入全部通过 OpenList HTTP API 完成，视频文件永不下载到本工具所在主机。这样可以避免大文件传输与重复存储，保持 OpenList 作为唯一数据源，并使本地与网盘两类端点共享同一套“扫描 → 计划 → 执行”模型。

## Considered Options

- **下载视频后用 ffprobe 分析**：可获得内嵌字幕、时长与技术信息，但代价是大流量、临时存储与更复杂的清理逻辑。
- **通过 WebDAV / FUSE 挂载 OpenList**：可复用本地文件操作，但依赖部署环境与驱动支持，且绕过 OpenList 的权限与审计模型。

## Consequences

- 远程视频不读取内容：无法使用内嵌字幕、无法从视频生成缩略图、无法用 ffprobe 校验分辨率；解析与匹配只能依赖文件名、目录名和元数据源。
- 所有写入必须遵守 OpenList 的权限位（`write` + `write_content`）与驱动能力；STRM 等只读驱动只能用于扫描、匹配与预览。
- `raw_url` 等短期签名地址不得持久化；缓存只保存路径与元信息。
