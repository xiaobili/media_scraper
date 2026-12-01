# 审核工作台 STRM 计划按钮 · 设计说明

## 意图

在审核工作台的“已选剧集操作”栏，为当前选中且可进入计划的剧集直接生成 STRM 计划，复用已有的 STRM 计划预览、确认、执行与撤销流程。

## 设计

- `ReviewSelectionStrip` 新增「为符合条件的剧集生成STRM计划」按钮，与现有「为符合条件的剧集生成计划」并排；两者共用 `planEligibleCount`。
- 点击后 emit `generateStrmPlan`。
- `ReviewPage` 只使用**下方多选框当前选中的条目**：`selectedSeriesById`（复选框选中）→ 过滤 `matched`/`locked` → `selectedPlanSeriesIds`；**不使用库内全部剧集**，也不使用未勾选的条目。
- 调用 `createStrmPlan(libraryId, selectedPlanSeriesIds)`，成功后使用现有 `usePlanGeneration.start(task.id)` 进入计划详情，并失效任务/计划查询。
- 禁用条件：没有可进入计划的选中剧集、媒体库未配置 STRM 镜像、或媒体库为电影类型；禁用时用 tooltip 说明原因。
- 不弹模式选择框：STRM 模式由媒体库镜像配置决定。
- 不弹确认框：计划生成本身只读，真正写入仍在计划详情的“确认 → 执行”闸门。

## 非目标

- 不修改后端 API、数据库或 STRM 计划模型。
- 不改变现有执行计划按钮的行为。

## 测试

- `ReviewSelectionStrip`：点击 emit `generateStrmPlan`；无符合条件剧集 / 未配置 / 电影库时禁用。
- `ReviewPage`：使用选中且可进入计划的 series IDs 调用 `createStrmPlan`。
