from __future__ import annotations

from typing import Literal

MediaTypeValue = Literal["tv", "anime", "movie"]
SourceType = Literal["local", "openlist"]
AuthMode = Literal["token", "password"]
ProviderKey = Literal["tmdb", "bangumi"]
SeriesState = Literal[
    "unmatched",
    "low_confidence",
    "matched",
    "locked",
    "ignored",
]
TaskType = Literal["scan", "match", "scrape", "plan", "execute", "undo", "cleanup"]
TaskStatus = Literal[
    "pending",
    "running",
    "succeeded",
    "partial",
    "failed",
    "canceled",
    "interrupted",
]
PlanKind = Literal["apply", "undo", "strm"]
PlanMode = Literal[
    "rename_in_place", "archive", "local_mirror", "openlist_mirror"
]
PlanCreateMode = Literal["rename_in_place", "archive"]
PlanStatus = Literal[
    "draft",
    "confirmed",
    "executing",
    "completed",
    "partial",
    "failed",
    "canceled",
    "undoing",
    "undone",
    "partially_undone",
]
PlanAction = Literal["rename", "archive", "undo", "strm"]
PlanItemStatus = Literal["pending", "skipped", "succeeded", "failed", "undone"]
PlanSeriesSidecarKind = Literal["series_nfo", "poster", "fanart", "season_poster"]
PlanSeriesSidecarStatus = Literal["pending", "succeeded", "skipped", "failed"]
