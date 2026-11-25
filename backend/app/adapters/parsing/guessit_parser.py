from __future__ import annotations

import re
import unicodedata
from typing import Any

import guessit

from app.domain.values.media_type import MediaType
from app.domain.values.parse_result import ParseResult

_SPECIAL_DIR_NAMES = {"specials", "special", "特别篇", "sp", "ova"}
_SPECIAL_WORD_RE = re.compile(
    r"(?:^|[.\s_\-\[\]()])(?:特别篇|ova)", re.IGNORECASE
)
_SUBTITLE_TAGS = {
    "CHS": "zh-Hans",
    "GB": "zh-Hans",
    "SC": "zh-Hans",
    "简体": "zh-Hans",
    "简": "zh-Hans",
    "CHT": "zh-Hant",
    "BIG5": "zh-Hant",
    "TC": "zh-Hant",
    "繁体": "zh-Hant",
    "繁": "zh-Hant",
    "简繁": "zh-Hans/zh-Hant",
    "CHS&CHT": "zh-Hans/zh-Hant",
    "CHS+CHT": "zh-Hans/zh-Hant",
}
_TECH_WORD_RE = re.compile(
    r"(?i)(?:^|[.\s_\-\[\]()])(?:"
    r"2160p|4k|1080p|720p|480p|blu-?ray|web-?dl|webrip|hdtv|dvdrip|"
    r"x264|x265|h\.?264|hevc|av1|aac|ddp|dts|flac"
    r")(?:$|[.\s_\-\[\]()])"
)
_YEAR_IN_TITLE_RE = re.compile(r"[\(\[]\s*(?:19|20)\d{2}\s*[\)\]]")
_SEASON_DIR_RE = re.compile(r"(?i)^season[ ._-]*(\d{1,2})$")
_SHORT_SEASON_DIR_RE = re.compile(r"(?i)^s(\d{1,2})$")
_CN_SEASON_DIR_RE = re.compile(r"^第\s*(\d{1,2}|[一二三四五六七八九十]+)\s*季$")
_CN_RANGE_RE = re.compile(r"第\s*0*(\d{1,4})\s*[-~至]\s*0*(\d{1,4})\s*[集话話]")
_EP_RANGE_RE = re.compile(r"(?<!\d)0*(\d{2,3})\s*[-~]\s*0*(\d{2,3})\s*[集话話]")
_SP_RE = re.compile(
    r"(?i)(^|[.\s_\-\[\]()])(?:sp|special)\s*0*(\d{1,4})(?=$|[.\s_\-\[\]()])"
)
_CN_SPECIAL_RE = re.compile(r"特别篇\s*0*(\d{1,4})")
_SPECIAL_WORD_ONLY_RE = re.compile(r"(?i)(?:^|[.\s_\-\[\]()])(?:特别篇|ova|sp)(?=$|[.\s_\-\[\]()])")
_BRACKET_GROUP_RE = re.compile(r"^\[([^\]]+)\]")


class GuessitParser:
    def parse(self, relative_path: str, media_type: MediaType) -> ParseResult:
        original = unicodedata.normalize("NFKC", relative_path.replace("\\", "/")).strip("/")
        if not original:
            return ParseResult(reason="空路径")

        normalized, special = self._normalize_path(original)
        season_hint = self._season_hint(original)
        if season_hint == 0:
            special = True
        folder_title = self._folder_title(original)

        try:
            raw = dict(
                guessit.guessit(
                    normalized,
                    options={"type": "episode" if media_type != MediaType.MOVIE else "movie"},
                )
            )
        except Exception as exc:  # pragma: no cover - guessit is defensive
            return ParseResult(reason=f"guessit 解析失败: {exc}")

        raw_season = self._as_int(raw.get("season"))
        raw_episode = raw.get("episode")
        if raw_season == 0:
            special = True
        if "Original Animated Video" in str(raw.get("other", "")):
            special = True

        title = self._resolve_title(raw.get("title"), folder_title)
        year = self._as_int(raw.get("year"))
        if year is not None and not 1800 <= year <= 2200:
            year = None

        if media_type == MediaType.MOVIE:
            if raw_episode is not None or raw_season is not None:
                return ParseResult(title=title, year=year, reason="电影库中的文件包含季集信息")
            if title is None:
                return ParseResult(year=year, reason="无法确定电影标题")
            return ParseResult(
                title=title,
                year=year,
                quality=self._as_text(raw.get("screen_size")),
                source=self._as_text(raw.get("source")),
                video_codec=self._as_text(raw.get("video_codec")),
                audio_codec=self._as_text(raw.get("audio_codec")),
                release_group=self._resolve_group(raw.get("release_group"), original),
                subtitle_language=self._subtitle_language(original),
                version=self._as_int(raw.get("version")),
                recognized=True,
                confidence=1.0 if year is not None else 0.8,
            )

        if title is None:
            return ParseResult(reason="无法确定剧名")

        try:
            episode_range = self._episode_range(raw_episode)
        except ValueError as exc:
            return ParseResult(title=title, season=raw_season, reason=str(exc))

        if episode_range is None:
            return ParseResult(title=title, season=raw_season, reason="缺少集号")
        episode_start, episode_end = episode_range

        if special:
            season = 0
        elif raw_season is not None:
            season = raw_season
        else:
            season = season_hint if season_hint is not None else 1

        confidence = 0.7
        if raw_season is not None:
            confidence = 1.0 if self._as_text(raw.get("title")) else 0.9
        elif season_hint is not None:
            confidence = 0.9

        return ParseResult(
            title=title,
            year=year,
            season=season,
            episode_start=episode_start,
            episode_end=episode_end,
            episode_title=self._episode_title(raw.get("episode_title")),
            quality=self._as_text(raw.get("screen_size")),
            source=self._as_text(raw.get("source")),
            video_codec=self._as_text(raw.get("video_codec")),
            audio_codec=self._as_text(raw.get("audio_codec")),
            release_group=self._resolve_group(raw.get("release_group"), original),
            subtitle_language=self._subtitle_language(original),
            version=self._as_int(raw.get("version")),
            is_special=special,
            recognized=True,
            confidence=confidence,
        )

    def _normalize_path(self, path: str) -> tuple[str, bool]:
        path = path.replace("【", "[").replace("】", "]")
        segments = path.split("/")
        special = False

        kept: list[str] = []
        for segment in segments[:-1]:
            if segment.casefold() in _SPECIAL_DIR_NAMES:
                special = True
                continue
            kept.append(segment)

        filename = segments[-1]
        if _SPECIAL_WORD_RE.search(filename):
            special = True
        if _SP_RE.search(filename):
            special = True
        if _CN_SPECIAL_RE.search(filename):
            special = True

        filename = _SP_RE.sub(
            lambda m: m.group(1) + f"S00E{int(m.group(2)):02d}", filename
        )
        filename = _CN_SPECIAL_RE.sub(lambda m: f"S00E{int(m.group(1)):02d}", filename)
        filename = _CN_RANGE_RE.sub(
            lambda m: f"E{int(m.group(1)):02d}-E{int(m.group(2)):02d}", filename
        )
        filename = _EP_RANGE_RE.sub(
            lambda m: f"E{int(m.group(1)):02d}-E{int(m.group(2)):02d}", filename
        )
        filename = _SPECIAL_WORD_ONLY_RE.sub(" ", filename)
        filename = re.sub(r"\s+", " ", filename).strip()

        kept.append(filename)
        return "/".join(kept), special

    def _season_hint(self, original: str) -> int | None:
        segments = original.split("/")
        for segment in reversed(segments[:-1]):
            hint = self._season_from_segment(segment)
            if hint is not None:
                return hint
        for segment in segments:
            hint = self._season_from_segment(segment)
            if hint is not None:
                return hint
        return None

    def _season_from_segment(self, segment: str) -> int | None:
        for pattern in (_SEASON_DIR_RE, _SHORT_SEASON_DIR_RE):
            match = pattern.match(segment)
            if match:
                return int(match.group(1))
        match = _CN_SEASON_DIR_RE.match(segment)
        if match:
            return self._chinese_number(match.group(1))
        return None

    def _folder_title(self, original: str) -> str | None:
        segments = original.split("/")[:-1]
        while segments:
            last = segments[-1]
            if last.casefold() in _SPECIAL_DIR_NAMES or self._season_from_segment(last) is not None:
                segments.pop()
                continue
            break
        if not segments:
            return None
        return self._clean_title(segments[-1])

    def _resolve_title(self, raw_title: Any, folder_title: str | None) -> str | None:
        title = self._clean_title(self._as_text(raw_title))
        if title is None or title.casefold() in _SPECIAL_DIR_NAMES:
            return folder_title
        return title

    def _clean_title(self, text: str | None) -> str | None:
        if not text:
            return None
        value = unicodedata.normalize("NFKC", text)
        value = _BRACKET_GROUP_RE.sub("", value)
        value = _YEAR_IN_TITLE_RE.sub(" ", value)
        value = _TECH_WORD_RE.sub(" ", value)
        value = _SPECIAL_WORD_ONLY_RE.sub(" ", value)
        value = value.replace(".", " ").replace("_", " ")
        value = re.sub(r"\s+", " ", value).strip(" -._")
        return value or None

    def _episode_range(self, raw_episode: Any) -> tuple[int, int] | None:
        if raw_episode is None:
            return None
        if isinstance(raw_episode, int):
            return raw_episode, raw_episode
        if isinstance(raw_episode, (list, tuple)):
            values = sorted({int(value) for value in raw_episode})
            if not values:
                return None
            if values != list(range(values[0], values[-1] + 1)):
                raise ValueError("非连续集号")
            return values[0], values[-1]
        return None

    def _episode_title(self, raw: Any) -> str | None:
        text = self._as_text(raw)
        if text is None:
            return None
        if text.upper() in _SUBTITLE_TAGS:
            return None
        if "第" in text and ("集" in text or "话" in text or "話" in text):
            return None
        return text

    def _subtitle_language(self, original: str) -> str | None:
        tokens = re.findall(r"[\[\(（【]([^\]\)）】]+)[\]\)）】]", original)
        for token in tokens:
            normalized = token.strip().upper()
            if normalized in _SUBTITLE_TAGS:
                return _SUBTITLE_TAGS[normalized]
        upper = original.upper()
        for tag in ("CHS", "CHT", "BIG5"):
            if re.search(rf"(?<![A-Z0-9]){tag}(?![A-Z0-9])", upper):
                return _SUBTITLE_TAGS[tag]
        return None

    def _resolve_group(self, raw_group: Any, original: str) -> str | None:
        group = self._as_text(raw_group)
        if group is not None and group.upper() in _SUBTITLE_TAGS:
            group = None
        if group is None:
            basename = original.split("/")[-1]
            match = _BRACKET_GROUP_RE.match(basename)
            if match:
                candidate = match.group(1).strip()
                if (
                    candidate.upper() not in _SUBTITLE_TAGS
                    and not _TECH_WORD_RE.search(candidate)
                ):
                    group = candidate
        return group

    @staticmethod
    def _as_text(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @staticmethod
    def _as_int(value: Any) -> int | None:
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _chinese_number(value: str) -> int | None:
        if value.isdigit():
            return int(value)
        digits = {
            "一": 1,
            "二": 2,
            "三": 3,
            "四": 4,
            "五": 5,
            "六": 6,
            "七": 7,
            "八": 8,
            "九": 9,
        }
        if value == "十":
            return 10
        if "十" in value:
            left, _, right = value.partition("十")
            tens = digits.get(left, 1) if left else 1
            ones = digits.get(right, 0) if right else 0
            return tens * 10 + ones
        return digits.get(value)
