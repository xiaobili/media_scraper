from __future__ import annotations

from dataclasses import dataclass

from app.domain.values.capabilities import Capabilities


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
