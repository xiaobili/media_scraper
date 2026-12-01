from __future__ import annotations

import re
from urllib.parse import quote

DEFAULT_STRM_URL_TEMPLATE = "{base}/d/{path}"
_PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")


def build_play_url(
    *, base_url: str, url_template: str | None, source_path: str
) -> str:
    base = base_url.rstrip("/")
    if not base.lower().startswith(("http://", "https://")):
        raise ValueError("base_url 必须是 http(s) 地址")
    if not source_path.startswith("/"):
        raise ValueError("source_path 必须是绝对路径")

    template = url_template or DEFAULT_STRM_URL_TEMPLATE
    placeholders = set(_PLACEHOLDER_RE.findall(template))
    unknown = placeholders - {"base", "path"}
    if unknown:
        raise ValueError(f"未知占位符: {sorted(unknown)[0]}")
    if "path" not in placeholders:
        raise ValueError("URL 模板必须包含 {path}")

    encoded_path = "/".join(
        quote(segment, safe="") for segment in source_path.split("/") if segment
    )
    url = template.replace("{base}", base).replace("{path}", encoded_path)
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("URL 模板结果必须是 http(s) 地址")
    return url
