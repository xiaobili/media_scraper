from __future__ import annotations

from typing import Any

from pydantic import BaseModel, model_serializer


class OmitNoneModel(BaseModel):
    """Serialize only fields that are present and non-null.

    The frontend treats these objects as JSON maps; omitting unset optional
    fields preserves the API's original compact shape.
    """

    @model_serializer(mode="wrap")
    def _omit_none(self, handler: Any) -> Any:
        data = handler(self)
        if isinstance(data, dict):
            return {key: value for key, value in data.items() if value is not None}
        return data
