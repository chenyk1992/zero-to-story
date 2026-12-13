from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

HOME = Path(__file__).resolve().parents[2] / ".agents/skills/news-explainer-video"


def test_distributed_styles_match_upstream_manifest() -> None:
    manifest = json.loads((HOME / "references/upstream-manifest.json").read_bytes())
    styles = sorted((HOME / "references/styles").glob("*/style.yaml"))
    assert styles
    assert {p.relative_to(HOME).as_posix() for p in styles} == manifest["files_sha256"].keys()
    for path in styles:
        data = path.read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == manifest["files_sha256"][path.relative_to(HOME).as_posix()], path
        assert yaml.safe_load(data)["id"] == path.parent.name
