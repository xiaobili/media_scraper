from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Capabilities:
    can_list: bool = False
    can_write: bool = False
    can_upload: bool = False
    driver: str = ""
    checked_at_ms: int | None = None
    reason: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "can_list": self.can_list,
            "can_write": self.can_write,
            "can_upload": self.can_upload,
            "driver": self.driver,
            "checked_at_ms": self.checked_at_ms,
            "reason": self.reason,
        }

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> Capabilities:
        checked = value.get("checked_at_ms")
        reason = value.get("reason")
        return cls(
            can_list=bool(value.get("can_list", False)),
            can_write=bool(value.get("can_write", False)),
            can_upload=bool(value.get("can_upload", False)),
            driver=str(value.get("driver", "")),
            checked_at_ms=checked if isinstance(checked, int) else None,
            reason=str(reason) if reason is not None else None,
        )
