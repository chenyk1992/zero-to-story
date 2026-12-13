"""Build deterministic ``lfo.story.edit.v1`` manifests for historical story films."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from lfo.runtime.client import CanvasClient
from lfo.runtime.settings import CanvasSettings

DEFAULT_MAX_LINE_WIDTH = 10.5
MIN_CUE_DURATION_MS = 600
_IGNORED_SPOKEN_CHARS = set("\n\r\t ，。、！？：；“”—·,.!?:;\"'-")


def sha256_file(path: Path) -> str:
    """Return lowercase SHA-256 hex digest for ``path``."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def count_spoken_chars(text: str) -> int:
    """Count audible characters in a subtitle cue for duration weighting."""
    return max(1, sum(1 for ch in text if ch not in _IGNORED_SPOKEN_CHARS))


def line_display_width(line: str) -> float:
    """Compute weighted display width (ASCII=0.55, full-width=1.0)."""
    return sum(0.55 if ord(ch) < 128 else 1.0 for ch in line)


def _require_accepted_run(
    runs_by_id: Mapping[str, Mapping[str, Any]],
    run_id: str,
    label: str,
) -> tuple[str, str]:
    run = runs_by_id.get(run_id)
    if not isinstance(run, Mapping):
        raise ValueError(f"Canvas run {run_id} ({label}) not found")
    if run.get("status") != "succeeded":
        raise ValueError(f"Canvas run {run_id} ({label}) status is {run.get('status')!r}, expected 'succeeded'")
    review = run.get("review") or {}
    if not isinstance(review, Mapping) or review.get("decision") != "ACCEPT":
        decision = review.get("decision") if isinstance(review, Mapping) else None
        raise ValueError(f"Canvas run {run_id} ({label}) is not ACCEPTed (decision={decision!r})")
    output_path = str(review.get("output_path") or "").strip()
    output_sha256 = str(review.get("output_sha256") or "").strip()
    if not output_path or not output_sha256:
        raise ValueError(f"Canvas run {run_id} ({label}) missing output_path or output_sha256")
    return output_path, output_sha256


def _validate_subtitle_chunks(
    chunks_by_id: Mapping[str, list[str]],
    max_line_width: float,
) -> None:
    for dialogue_id, chunks in chunks_by_id.items():
        if not chunks:
            raise ValueError(f"{dialogue_id} must define at least one subtitle chunk")
        for chunk in chunks:
            lines = chunk.split("\n")
            if not 1 <= len(lines) <= 2:
                raise ValueError(
                    f"{dialogue_id} subtitle chunk must have 1 or 2 lines, got {len(lines)}: {chunk!r}"
                )
            for line in lines:
                width = line_display_width(line)
                if width > max_line_width:
                    raise ValueError(
                        f"{dialogue_id} subtitle line exceeds width {max_line_width:.2f} "
                        f"({width:.2f}): {line!r}"
                    )


def build_manifest_from_spec(
    spec: Mapping[str, Any],
    runs_by_id: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Build and validate a ``lfo.story.edit.v1`` manifest from a project spec."""
    max_line_width = float(spec.get("max_line_width", DEFAULT_MAX_LINE_WIDTH))
    subtitle_chunks = spec.get("subtitle_chunks")
    if not isinstance(subtitle_chunks, Mapping):
        raise ValueError("spec.subtitle_chunks must be a mapping")
    _validate_subtitle_chunks(subtitle_chunks, max_line_width)

    raw_segments = spec.get("segments")
    if not isinstance(raw_segments, list) or not raw_segments:
        raise ValueError("spec.segments must be a non-empty list")

    segments: list[dict[str, Any]] = []
    for item in raw_segments:
        node_id = str(item["node_id"])
        run_id = str(item["run_id"])
        out_path, out_sha = _require_accepted_run(runs_by_id, run_id, node_id)
        segments.append(
            {
                "kind": "video",
                "node_id": node_id,
                "shot_id": str(item["shot_id"]),
                "run_id": run_id,
                "path": out_path,
                "sha256": out_sha,
                "source_in_ms": int(item.get("source_in_ms", 0)),
                "source_out_ms": int(item["source_out_ms"]),
                "timeline_start_ms": int(item["timeline_start_ms"]),
                "transition": str(item.get("transition", "cut")),
                "audio_mode": str(item.get("audio_mode", "keep")),
                "audio_gain_db": float(item.get("audio_gain_db", -18.0)),
            }
        )

    timing_path = Path(spec["timing_json"])
    timing = json.loads(timing_path.read_text(encoding="utf-8"))
    vo_path = Path(spec["voiceover_path"]).resolve()
    vo_sha = sha256_file(vo_path)
    if vo_sha != timing.get("sha256"):
        raise ValueError(f"Voiceover SHA-256 mismatch: {vo_sha} vs {timing.get('sha256')}")

    vo_placements = spec.get("vo_placements")
    if not isinstance(vo_placements, Mapping):
        raise ValueError("spec.vo_placements must be a mapping")

    duck_gain_db = float(spec.get("music_duck_gain_db", -6.0))
    duck_attack_ms = int(spec.get("music_duck_attack_ms", 120))
    duck_release_ms = int(spec.get("music_duck_release_ms", 260))
    vo_source_label = str(spec.get("voiceover_note", "narrator"))

    audio_tracks: list[dict[str, Any]] = []
    music_ducking: list[dict[str, Any]] = []
    subtitles: list[dict[str, Any]] = []

    for panel in timing["panels"]:
        did = str(panel["dialogue_id"])
        src_in = int(panel["source_in_ms"])
        src_out = int(panel["source_out_ms"])
        dur = src_out - src_in
        if dur <= 0:
            raise ValueError(f"{did} invalid voiceover window: {src_in}..{src_out}")
        if did not in vo_placements:
            raise ValueError(f"{did} missing from spec.vo_placements")
        if did not in subtitle_chunks:
            raise ValueError(f"{did} missing from spec.subtitle_chunks")

        tl_start = int(vo_placements[did])
        tl_end = tl_start + dur
        audio_tracks.append(
            {
                "role": "voiceover",
                "source_note": f"{vo_source_label} ({did})",
                "path": str(vo_path),
                "sha256": vo_sha,
                "source_in_ms": src_in,
                "source_out_ms": src_out,
                "timeline_start_ms": tl_start,
                "gain_db": 0.0,
                "fade_in_ms": 30,
                "fade_out_ms": 50,
            }
        )
        music_ducking.append(
            {
                "start_ms": tl_start,
                "end_ms": tl_end,
                "gain_db": duck_gain_db,
                "attack_ms": duck_attack_ms,
                "release_ms": duck_release_ms,
            }
        )

        chunks = subtitle_chunks[did]
        weights = [count_spoken_chars(c) for c in chunks]
        total_w = sum(weights)
        cursor = tl_start
        for idx, (chunk, weight) in enumerate(zip(chunks, weights)):
            if idx == len(chunks) - 1:
                cue_end = tl_end
            else:
                cue_dur = round(dur * (weight / total_w))
                cue_end = cursor + max(MIN_CUE_DURATION_MS, cue_dur)
            if cue_end - cursor < MIN_CUE_DURATION_MS:
                raise ValueError(
                    f"{did} subtitle cue {idx} shorter than {MIN_CUE_DURATION_MS}ms: "
                    f"{cue_end - cursor}ms"
                )
            if not (cursor < cue_end <= tl_end):
                raise ValueError(
                    f"{did} subtitle cue {idx} out of window: {cursor}..{cue_end} > {tl_end}"
                )
            subtitles.append({"start_ms": cursor, "end_ms": cue_end, "text": chunk})
            cursor = cue_end

    for item in spec.get("bgm_slices", []):
        run_id = str(item["run_id"])
        label = str(item.get("label", "bgm"))
        out_path, out_sha = _require_accepted_run(runs_by_id, run_id, label)
        audio_tracks.append(
            {
                "role": "bgm",
                "run_id": run_id,
                "path": out_path,
                "sha256": out_sha,
                "source_in_ms": int(item.get("source_in_ms", 0)),
                "source_out_ms": int(item["source_out_ms"]),
                "timeline_start_ms": int(item["timeline_start_ms"]),
                "gain_db": float(item.get("gain_db", -15.0)),
                "fade_in_ms": int(item.get("fade_in_ms", 1000)),
                "fade_out_ms": int(item.get("fade_out_ms", 1500)),
            }
        )

    return {
        "schema": "lfo.story.edit.v1",
        "width": int(spec.get("width", 1080)),
        "height": int(spec.get("height", 1920)),
        "fps": int(spec.get("fps", 24)),
        "native_audio_strategy": str(spec.get("native_audio_strategy", "mix")),
        "seam_fade_ms": int(spec.get("seam_fade_ms", 40)),
        "loudness": spec.get("loudness", {"enabled": True, "target_i": -16.0}),
        "segments": segments,
        "audio_tracks": audio_tracks,
        "music_ducking": music_ducking,
        "subtitles": subtitles,
    }


def _load_runs(
    *,
    runs_json: Path | None,
    canvas_id: str | None,
    project_root: Path,
) -> dict[str, dict[str, Any]]:
    if runs_json is not None:
        raw = json.loads(runs_json.read_text(encoding="utf-8"))
    elif canvas_id:
        client = CanvasClient(CanvasSettings.resolve(project_root))
        raw = client.request("GET", f"/api/canvases/{canvas_id}/runs")
    else:
        raise ValueError("Either --runs-json or canvas_id must be provided")
    records = raw["runs"] if isinstance(raw, Mapping) else raw
    return {str(record["id"]): record for record in records}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, required=True, help="Path to story edit spec JSON")
    parser.add_argument("--output", type=Path, required=True, help="Output story_edit.json path")
    parser.add_argument("--runs-json", type=Path, default=None, help="Optional offline Canvas runs JSON")
    parser.add_argument("--canvas-id", default=None, help="Optional Canvas ID overriding spec.canvas_id")
    args = parser.parse_args(argv)

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    canvas_id = args.canvas_id or spec.get("canvas_id")
    runs_by_id = _load_runs(
        runs_json=args.runs_json,
        canvas_id=canvas_id,
        project_root=Path.cwd(),
    )
    manifest = build_manifest_from_spec(spec, runs_by_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {args.output} ({len(manifest['segments'])} segments, "
        f"{len(manifest['audio_tracks'])} audio_tracks, {len(manifest['subtitles'])} subtitles)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
