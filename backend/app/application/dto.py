from __future__ import annotations

from dataclasses import dataclass

from app.domain.values.capabilities import Capabilities
from app.domain.values.metadata import Candidate


@dataclass(frozen=True, slots=True)
class ConnectionTestResult:
    ok: bool
    message: str
    capabilities: Capabilities


@dataclass(frozen=True, slots=True)
class PreflightResult:
    writable: bool
    message: str
    capabilities: Capabilities


@dataclass(frozen=True, slots=True)
class StrmUrlTestResult:
    url: str
    reachable: bool
    status_code: int | None
    error: str | None


@dataclass(frozen=True, slots=True)
class ScoredCandidate:
    candidate: Candidate
    confidence: float


@dataclass(frozen=True, slots=True)
class MatchSummary:
    matched: int
    low_confidence: int
    unmatched: int


@dataclass(frozen=True, slots=True)
class ScrapeSummary:
    provider: str
    subject_id: str
    seasons: int
    episodes: int


@dataclass(frozen=True, slots=True)
class ExecutionSummary:
    plan_id: int
    status: str
    succeeded: int
    skipped: int
    failed: int


@dataclass(frozen=True, slots=True)
class TemplatePreviewResult:
    rendered: str
    valid: bool
    error: str | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ExclusionSample:
    path: str
    relative_path: str
    allowed: bool
    reason: str | None


@dataclass(frozen=True, slots=True)
class ExclusionsPreviewResult:
    scanned: int
    allowed: int
    excluded: int
    truncated: bool
    samples: tuple[ExclusionSample, ...]
