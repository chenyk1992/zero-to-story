"""Export compact Google Flow batch prompt plans from a Story Canvas JSON dump."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

_SECTION_RE = re.compile(
    r"^(subject_definitions|summary|retention_analysis|detailed_description|overall_soundscape|non_diegetic_music)\s*:\s*$",
    re.MULTILINE,
)
_PICTURE_TAG_RE = re.compile(r"\s*(?:from|in)\s*<Picture\s+\d+>", re.IGNORECASE)
_EXCLUDING_RE = re.compile(r"\s*\(excluding[^)]*\)", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")

_FLOW_GUARD = (
    "Mature 2D cel-shaded suspense anime, 7.5-head proportions, crisp dark ink lines, "
    "two-tone cel shadows. Use only character/scene identity from refs—never copy "
    "turnaround grids, grey backdrops, or add text/letters/subtitles/UI."
)


def parse_h3_sections(prompt: str) -> dict[str, str]:
    """Split an H3 structured video prompt into named sections."""
    matches = list(_SECTION_RE.finditer(prompt))
    if not matches:
        return {"raw": prompt.strip()}
    sections: dict[str, str] = {}
    for idx, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(prompt)
        sections[name] = prompt[start:end].strip()
    return sections


def extract_subject_labels(subject_defs: str) -> dict[str, str]:
    """Build concise replacement labels for ``<Subject N>`` tokens."""
    labels: dict[str, str] = {}
    for line in subject_defs.splitlines():
        match = re.match(r"^\s*(<Subject\s+\d+>)\s+is\s+(.+)$", line.strip())
        if not match:
            continue
        token, desc = match.group(1), match.group(2)
        cleaned = _PICTURE_TAG_RE.sub("", desc)
        cleaned = _EXCLUDING_RE.sub("", cleaned)
        short = re.split(r",|;|\.", cleaned, maxsplit=1)[0].strip()
        short = re.sub(r"^the\s+", "", short, flags=re.IGNORECASE)
        if not short:
            short = token.strip("<>")
        labels[token] = short
    return labels


def _compact_sentence(text: str) -> str:
    text = re.sub(r"\[Shot\s+(\d+)\]", r"Shot \1:", text)
    text = _PICTURE_TAG_RE.sub("", text)
    text = _EXCLUDING_RE.sub("", text)
    text = text.replace("00:0", "0").replace(".500", ".5s").replace(".000", "s")
    text = re.sub(r"(\d+(?:\.\d+)?)s\s+seconds?", r"\1s", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def convert_h3_to_flow_prompt(prompt: str, *, max_chars: int = 1350) -> str:
    """Convert a structured H3 prompt into a compact Flow-ready English prompt."""
    sections = parse_h3_sections(prompt)
    if "raw" in sections:
        text = _WHITESPACE_RE.sub(" ", sections["raw"]).strip()
        return text[:max_chars].rstrip()

    labels = extract_subject_labels(sections.get("subject_definitions", ""))
    detail = sections.get("detailed_description", "")
    # Drop verbose first style sentence (handling decimals like "7.5-head") when prepending unified Flow guard.
    detail = re.sub(
        r"The target video uses .*?(?:palette|style)\.\s*(?:No text.*?\.\s*)?",
        "",
        detail,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    for token, label in labels.items():
        detail = detail.replace(token, label)
    detail_clean = _compact_sentence(detail)

    sound = sections.get("overall_soundscape", "").strip()
    sound_part = ""
    if sound and sound.upper() != "N/A":
        sound_clean = _WHITESPACE_RE.sub(" ", sound).strip()
        sound_part = f" Sound: {sound_clean}"

    combined = f"{_FLOW_GUARD} {detail_clean}{sound_part}".strip()
    if len(combined) <= max_chars:
        return combined

    budget_detail = max(200, max_chars - len(_FLOW_GUARD) - len(sound_part) - 4)
    if len(detail_clean) > budget_detail:
        cut = detail_clean[:budget_detail].rsplit(" ", 1)[0].rstrip(",;:")
        detail_clean = f"{cut}."
    combined = f"{_FLOW_GUARD} {detail_clean}{sound_part}".strip()
    if len(combined) > max_chars:
        combined = combined[:max_chars].rsplit(" ", 1)[0].rstrip(",;:") + "."
    return combined


def _load_canvas_payload(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    stripped = raw.lstrip()
    if not stripped.startswith("{") and "{" in raw:
        raw = raw[raw.index("{") :]
    data = json.loads(raw)
    return data["graph"] if "graph" in data and isinstance(data["graph"], dict) else data


def export_flow_prompts(
    canvas_json: Path,
    out_dir: Path,
    *,
    panel_prefix: str = "vid_P",
    max_chars: int = 1350,
) -> dict[str, Any]:
    """Export ordered Flow batch prompts and reference mappings from a canvas JSON."""
    graph = _load_canvas_payload(canvas_json)
    nodes = {n["id"]: n for n in graph.get("nodes", [])}
    edges = graph.get("edges", [])

    video_nodes = sorted(
        (
            n
            for n in graph.get("nodes", [])
            if n.get("type") == "video" and str(n.get("id", "")).startswith(panel_prefix)
        ),
        key=lambda n: n["id"],
    )

    panels: list[dict[str, Any]] = []
    for node in video_nodes:
        nid = node["id"]
        data = node.get("data") or {}
        ref_edges = [
            e
            for e in edges
            if e.get("target") == nid and e.get("targetHandle") == "reference_image"
        ]
        ref_nodes = [
            {
                "node_id": e["source"],
                "label": ((nodes.get(e["source"]) or {}).get("data") or {}).get("label", e["source"]),
            }
            for e in ref_edges
        ]
        flow_prompt = convert_h3_to_flow_prompt(data.get("prompt") or "", max_chars=max_chars)
        panels.append(
            {
                "node_id": nid,
                "panel_id": nid.removeprefix("vid_"),
                "title": data.get("label") or data.get("title") or nid,
                "duration": data.get("duration"),
                "aspect_ratio": data.get("aspect_ratio") or "9:16",
                "reference_nodes": ref_nodes,
                "prompt": flow_prompt,
                "char_count": len(flow_prompt),
            }
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    plan = {"panel_count": len(panels), "max_chars": max_chars, "panels": panels}
    json_path = out_dir / "flow_batch_plan.json"
    json_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = ["# Google Flow 批产提示词清单", ""]
    for item in panels:
        refs_str = ", ".join(r["node_id"] for r in item["reference_nodes"]) or "无"
        md_lines.extend(
            [
                f"## {item['panel_id']}｜{item['title']}",
                f"- 规格：`{item['aspect_ratio']}` · `{item['duration']}s` · `x1` · 字符数 `{item['char_count']}`",
                f"- 挂载参考图（按顺序）：`{refs_str}`",
                "",
                "```text",
                item["prompt"],
                "```",
                "",
            ]
        )
    md_path = out_dir / "flow_batch_prompts.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    return {"json_path": str(json_path), "md_path": str(md_path), "plan": plan}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--canvas-json", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--panel-prefix", default="vid_P")
    parser.add_argument("--max-chars", type=int, default=1350)
    args = parser.parse_args(argv)
    result = export_flow_prompts(
        args.canvas_json,
        args.out_dir,
        panel_prefix=args.panel_prefix,
        max_chars=args.max_chars,
    )
    print(f"Exported {result['plan']['panel_count']} panels -> {result['json_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
