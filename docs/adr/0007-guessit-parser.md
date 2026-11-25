# 使用 guessit 作为主解析器，并叠加归一化包装层

**Status**: accepted

文件名解析以 guessit 4.5.5 为主引擎，外层增加前置归一化与后处理：中文多集区间、`SP/OVA/特别篇`、全角括号、字幕语言标签、目录补全与 release group 纠错。guessit 对中英文季集、`SxxExx`、`1x03`、多集、纯集号与目录上下文有良好支持，但这些边界必须由本工具补齐。

## Considered Options

- **纯自研正则解析器**：完全可控，但要覆盖中英文、动漫、发布组与目录上下文，测试与维护成本高。
- **其他文件名解析库**：guessit 的规则覆盖与社区使用度最成熟，且许可证允许自托管分发。

## Consequences

- guessit 升级可能改变解析结果：`tests/unit/parsing/golden` 固定行为，升级必须全量审阅差异。
- guessit 为 LGPL-3.0-or-later：镜像附带许可证与源码获取说明，不修改其源码。
- guessit 是 CPU 密集型（约 7–8 ms/文件），放入 `min(4, CPU)` 的解析进程池；5 万文件约 2 分钟（4 核基准）。
- 解析器通过 `FilenameParser` 端口隔离；未来替换实现不影响领域与用例。
