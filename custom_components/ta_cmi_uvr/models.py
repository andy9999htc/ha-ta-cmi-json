"""Data models for TA CMI UVR."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class MappedReading:
    """A mapped reading extracted from CMI JSON."""

    category: str
    index: int
    name: str
    value: Any = None
    unit: str | None = None
    ras: int | None = None
    ras_pretty: str | None = None


@dataclass(slots=True)
class IntegrationData:
    """Combined integration state used by entities."""

    status: str = "unknown"
    model: str | None = None
    api_version: str | None = None
    readings: dict[str, MappedReading] = field(default_factory=dict)
    output_states: dict[str, int] = field(default_factory=dict)
    raw_output_states: list[str] = field(default_factory=list)
    error: str | None = None
