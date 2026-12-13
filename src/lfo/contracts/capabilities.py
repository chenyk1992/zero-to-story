"""Load capability descriptors from project Skills without importing provider code."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def capability_files(skills_root: Path) -> list[Path]:
    """List every capability descriptor below the project Skill root."""
    paths = sorted(skills_root.glob("*/capability.json"))
    paths += sorted(skills_root.glob("*/references/capabilities/*.json"))
    return paths


def _read_descriptor(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_skill_capability(skill_dir: Path) -> dict[str, Any]:
    return _read_descriptor(skill_dir / "capability.json")


def read_capability(path: Path, skills_root: Path) -> tuple[Path, dict[str, Any]] | None:
    """Return the Skill directory and its stamped descriptor, or None for a non-descriptor file."""
    item = _read_descriptor(path)
    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
        return None
    skill_dir = skills_root / path.relative_to(skills_root).parts[0]
    item["_skill_dir"] = str(skill_dir)
    item["skill"] = item.get("skill", skill_dir.name)
    item["installed"] = item.get("execution") in {"script", "agent"}
    item["available"] = item["installed"]
    return skill_dir, item
