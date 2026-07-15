"""Helper functions for TA CMI UVR."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def flatten_json(data: Any, prefix: str = "") -> dict[str, Any]:
    """Flatten JSON-like data into underscore-separated keys."""
    out: dict[str, Any] = {}

    if isinstance(data, dict):
        for key, value in data.items():
            next_prefix = f"{prefix}_{key}" if prefix else str(key)
            out.update(flatten_json(value, next_prefix))
        return out

    if isinstance(data, list):
        for idx, value in enumerate(data):
            next_prefix = f"{prefix}_{idx}" if prefix else str(idx)
            out.update(flatten_json(value, next_prefix))
        return out

    out[prefix] = data
    return out


def parse_mapping_text(mapping: str | None) -> dict[int, str]:
    """Parse map text in the form '1:Temp_A 2:Temp_B'."""
    if not mapping:
        return {}

    entries = [token for token in mapping.split() if token.strip()]
    parsed: dict[int, str] = {}

    for token in entries:
        if ":" not in token:
            continue
        raw_index, raw_name = token.split(":", 1)
        raw_index = raw_index.strip()
        raw_name = raw_name.strip()
        if not raw_index or not raw_name:
            continue
        try:
            index = int(raw_index)
        except ValueError:
            continue
        parsed[index] = sanitize_reading_name(raw_name)

    return parsed


def sanitize_reading_name(name: str) -> str:
    """Convert arbitrary reading names to HA-safe names."""
    cleaned = []
    for ch in name.strip():
        if ch.isalnum() or ch in ("_", "-"):
            cleaned.append(ch)
        else:
            cleaned.append("_")

    normalized = "".join(cleaned).strip("_")
    while "__" in normalized:
        normalized = normalized.replace("__", "_")

    return normalized.lower() if normalized else "reading"


def parse_set_commands(command_text: str | None) -> dict[str, tuple[str, int | None, str | None]]:
    """Parse shortcut commands.

    Supported lines:
    - command fixwertAnalog 3 64.0
    - command fixwertImpuls 2
    - command:noArg fixwertDigital 1 1
    """
    if not command_text:
        return {}

    commands: dict[str, tuple[str, int | None, str | None]] = {}
    for line in command_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        parts = line.split()
        if len(parts) < 2:
            continue

        cmd_name = parts[0].split(":", 1)[0].strip().lower()
        set_kind = parts[1].strip()

        index: int | None = None
        value: str | None = None

        if len(parts) >= 3:
            try:
                index = int(parts[2])
            except ValueError:
                index = None

        if len(parts) >= 4:
            value = parts[3]

        if cmd_name:
            commands[cmd_name] = (set_kind, index, value)

    return commands


def parse_query_params(query_params: str) -> set[str]:
    """Normalize query params like 'I,O,D,La,Ld' to a set."""
    normalized = query_params.replace("<", "").replace(">", "")
    raw_parts = [part.strip() for part in normalized.replace(";", ",").split(",")]
    values = {part for part in raw_parts if part}

    # Also support concatenated forms like "IOD".
    if len(values) == 1 and next(iter(values)) not in {"I", "O", "D", "La", "Ld"}:
        values = set()

    if not values and normalized.strip():
        compact = normalized.replace(" ", "")
        for token in ("La", "Ld"):
            if token in compact:
                values.add(token)
                compact = compact.replace(token, "")
        for ch in compact:
            values.add(ch)

    return values


def coerce_int(value: Any) -> int | None:
    """Try to coerce a value to int."""
    if value is None:
        return None
    try:
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)):
            return int(value)
        text = str(value).strip()
        if text == "":
            return None
        return int(float(text))
    except (TypeError, ValueError):
        return None


def first_existing_key(source: dict[str, Any], keys: Iterable[str]) -> Any:
    """Get first value from source where key exists."""
    for key in keys:
        if key in source:
            return source[key]
    return None
