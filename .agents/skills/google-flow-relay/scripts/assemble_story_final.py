"""Reusable story finishing script: cut-only concat, Canvas TTS mix, and clean subtitles."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from lfo.media.subtitles import SubtitleCue, cues_to_srt


def _run(cmd: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True)


def probe_media(path: Path) -> dict[str, Any]:
    """Return FFprobe format and stream metadata as a dictionary."""
    res = _run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration,sample_rate,channels",
            "-of",
            "json",
            str(path),
        ]
    )
    return json.loads(res.stdout)


def fmt_ass_time(sec: float) -> str:
    cs_total = max(0, round(sec * 100))
    hours, rem = divmod(cs_total, 360000)
    minutes, rem = divmod(rem, 6000)
    seconds, cs = divmod(rem, 100)
    return f"{hours}:{minutes:02d}:{seconds:02d}.{cs:02d}"


def wrap_subtitle(text: str, max_line_chars: int = 18) -> str:
    """Wrap long Chinese subtitles into at most two balanced lines for 9:16 framing."""
    clean = text.strip()
    if len(clean) <= max_line_chars:
        return clean
    for sep in ("——", "……", "。", "，"):
        idx = clean.find(sep)
        if 6 <= idx <= len(clean) - 5:
            cut = idx + len(sep)
            return clean[:cut] + r"\N" + clean[cut:]
    mid = len(clean) // 2
    return clean[:mid] + r"\N" + clean[mid:]


def compute_placements(
    voiceovers: list[dict[str, Any]],
    durations: dict[str, float],
) -> list[dict[str, Any]]:
    """Place each voiceover cleanly within its protected Setup window."""
    placements: list[dict[str, Any]] = []
    for item in voiceovers:
        vid = str(item["id"])
        raw_dur = float(durations[vid])
        win_start = float(item["window_start"])
        win_end = float(item["window_end"])
        pref_start = float(item.get("preferred_start", win_start))
        max_avail = max(0.2, (win_end - win_start) - 0.05)

        atempo = 1.0
        eff_dur = raw_dur
        if raw_dur > max_avail:
            atempo = min(1.15, raw_dur / max_avail)
            eff_dur = raw_dur / atempo

        start = min(pref_start, win_end - eff_dur)
        start = max(win_start, start)
        placements.append(
            {
                "id": vid,
                "path": Path(item["path"]),
                "text": str(item["text"]),
                "raw_dur": raw_dur,
                "atempo": atempo,
                "eff_dur": eff_dur,
                "start": start,
                "end": start + eff_dur,
                "gain_db": float(item.get("gain_db", 0.0)),
            }
        )
    return placements


def _rect_draw(x1: int, y1: int, x2: int, y2: int) -> str:
    return f"m {x1} {y1} l {x2} {y1} {x2} {y2} {x1} {y2}"


def build_ass(
    width: int,
    height: int,
    placements: list[dict[str, Any]],
    overlays: list[dict[str, Any]] | None = None,
) -> str:
    """Build ASS script; defaults to clean burnt-in subtitles only when ``overlays`` is empty."""
    font_size = max(24, round(height * 31 / 1280))
    margin_v = max(72, round(height * 124 / 1280))
    margin_h = max(32, round(width * 42 / 720))

    lines = [
        "[Script Info]",
        "Title: Zero-to-Story Finishing",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Sub,Microsoft YaHei,{font_size},&H00FCFAF5,&H000000FF,&H001A1008,&H80080C12,-1,0,0,0,100,100,0.5,0,1,2.6,1.5,2,{margin_h},{margin_h},{margin_v},1",
    ]
    if overlays:
        lines.extend(
            [
                "Style: HudBg,Microsoft YaHei,20,&H381A1008,&H000000FF,&H005A4DFF,&H00000000,0,0,0,0,100,100,0,0,1,2,0,7,0,0,0,1",
                "Style: HudText,Microsoft YaHei,20,&H00F5F8FC,&H000000FF,&H0012080A,&H00000000,-1,0,0,0,100,100,0.4,0,1,1.5,0,7,0,0,0,1",
            ]
        )
    lines.extend(
        [
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    )

    for ov in overlays or []:
        st = fmt_ass_time(float(ov["start"]))
        en = fmt_ass_time(float(ov["end"]))
        x1, y1, x2, y2 = int(ov["x1"]), int(ov["y1"]), int(ov["x2"]), int(ov["y2"])
        color_bgr = str(ov.get("color_bgr", "5A4DFF"))
        lines.append(
            f"Dialogue: 1,{st},{en},HudBg,,0,0,0,,{{\\pos(0,0)\\1c&H341A1008&\\3c&H{color_bgr}&\\fad(180,220)\\p1}}{_rect_draw(x1, y1, x2, y2)}{{\\p0}}"
        )
        lines.append(
            f"Dialogue: 2,{st},{en},HudText,,0,0,0,,{{\\pos({x1 + 18},{y1 + 16})\\fad(180,220)}}{ov['text']}"
        )

    for item in placements:
        st = fmt_ass_time(float(item["start"]))
        en = fmt_ass_time(float(item["end"]))
        lines.append(f"Dialogue: 5,{st},{en},Sub,,0,0,0,,{wrap_subtitle(str(item['text']))}")

    return "\n".join(lines) + "\n"


def _render_review_sheet(video_path: Path, out_jpg: Path, times: list[float], temp_dir: Path) -> None:
    temp_dir.mkdir(parents=True, exist_ok=True)
    frames: list[Path] = []
    for idx, t in enumerate(times):
        fp = temp_dir / f"rev_{idx}.png"
        _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video_path), "-frames:v", "1", str(fp)])
        frames.append(fp)

    inputs: list[str] = []
    filters: list[str] = []
    tags: list[str] = []
    for idx, fp in enumerate(frames):
        inputs.extend(["-i", str(fp)])
        filters.append(f"[{idx}:v]scale=360:-1[s{idx}]")
        tags.append(f"[s{idx}]")

    if len(frames) == 8:
        grid = ";".join(filters) + ";[s0][s1][s2][s3]hstack=inputs=4[top];[s4][s5][s6][s7]hstack=inputs=4[bot];[top][bot]vstack=inputs=2[out]"
    else:
        grid = ";".join(filters) + f";{''.join(tags)}hstack=inputs={len(frames)}[out]"

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", grid, "-map", "[out]", str(out_jpg)])


def assemble_final(manifest_path: Path) -> dict[str, Any]:
    """Execute full cut-only assembly, optional TTS sidechain mix, subtitle burn-in, and QC."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    clips = [Path(p) for p in manifest["clips"]]
    if not clips:
        raise ValueError("manifest.clips must be non-empty")

    output_mp4 = Path(manifest["output_mp4"])
    output_srt = Path(manifest["output_srt"]) if manifest.get("output_srt") else output_mp4.with_suffix(".srt")
    output_ass = Path(manifest["output_ass"]) if manifest.get("output_ass") else output_mp4.with_suffix(".ass")
    fps = int(manifest.get("fps", 24))
    clip_fade_s = float(manifest.get("clip_fade_s", 0.04))
    ambient_headroom_db = float(manifest.get("ambient_headroom_db", -3.0))
    overlays = list(manifest.get("overlays") or [])

    first_info = probe_media(clips[0])
    v_stream = next(s for s in first_info["streams"] if s["codec_type"] == "video")
    width, height = int(v_stream["width"]), int(v_stream["height"])

    inputs: list[str] = []
    filter_parts: list[str] = []
    concat_tags: list[str] = []
    total_video_s = 0.0
    for idx, clip in enumerate(clips):
        c_info = probe_media(clip)
        c_v = next(s for s in c_info["streams"] if s["codec_type"] == "video")
        v_dur = float(c_v.get("duration") or c_info["format"]["duration"])
        total_video_s += v_dur
        fade_out_st = max(0.0, v_dur - clip_fade_s)
        inputs.extend(["-i", str(clip)])
        filter_parts.append(
            f"[{idx}:v]fps={fps},format=yuv420p,setsar=1[v{idx}];"
            f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"atrim=0:{v_dur:.6f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={clip_fade_s},afade=t=out:st={fade_out_st:.6f}:d={clip_fade_s}[a{idx}]"
        )
        concat_tags.append(f"[v{idx}][a{idx}]")

    n_clips = len(clips)
    filter_parts.append(f"{''.join(concat_tags)}concat=n={n_clips}:v=1:a=1[vcat][acat]")
    filter_parts.append(f"[acat]volume={ambient_headroom_db}dB[amb]")

    voiceovers = list(manifest.get("voiceovers") or [])
    durations = {str(vo["id"]): float(probe_media(Path(vo["path"]))["format"]["duration"]) for vo in voiceovers}
    placements = compute_placements(voiceovers, durations)

    if placements:
        vo_tags: list[str] = []
        for offset, item in enumerate(placements, start=n_clips):
            inputs.extend(["-i", str(item["path"])])
            tempo_f = f"atempo={item['atempo']:.4f}," if abs(item["atempo"] - 1.0) > 1e-4 else ""
            gain_f = f"volume={item['gain_db']}dB," if abs(item["gain_db"]) > 1e-4 else ""
            delay_ms = round(item["start"] * 1000)
            filter_parts.append(
                f"[{offset}:a]aresample=48000,aformat=channel_layouts=stereo,highpass=f=80,"
                f"{tempo_f}loudnorm=I=-16:TP=-2:LRA=7,{gain_f}"
                f"adelay={delay_ms}|{delay_ms},apad[vo{offset}]"
            )
            vo_tags.append(f"[vo{offset}]")
        filter_parts.append(f"{''.join(vo_tags)}amix=inputs={len(placements)}:duration=longest:normalize=0,asplit=2[vo_sc][vo_main]")
        filter_parts.append("[amb][vo_sc]sidechaincompress=threshold=0.02:ratio=4:attack=40:release=350[amb_ducked]")
        filter_parts.append(
            f"[amb_ducked][vo_main]amix=inputs=2:duration=first:normalize=0,"
            f"alimiter=limit=0.89,atrim=0:{total_video_s:.6f},asetpts=PTS-STARTPTS[aout]"
        )
    else:
        filter_parts.append(f"[amb]alimiter=limit=0.89,atrim=0:{total_video_s:.6f},asetpts=PTS-STARTPTS[aout]")

    # Write SRT and ASS
    if placements:
        srt_cues = [
            SubtitleCue(round(p["start"] * 1000), round(p["end"] * 1000), p["text"])
            for p in placements
        ]
        output_srt.parent.mkdir(parents=True, exist_ok=True)
        output_srt.write_text(cues_to_srt(srt_cues), encoding="utf-8")

    output_ass.parent.mkdir(parents=True, exist_ok=True)
    output_ass.write_text(build_ass(width, height, placements, overlays), encoding="utf-8")

    if placements or overlays:
        filter_parts.append(f"[vcat]ass={output_ass.name}[vout]")
        v_map = "[vout]"
    else:
        v_map = "[vcat]"

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            v_map,
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(output_mp4.resolve()),
        ],
        cwd=output_ass.parent,
    )

    vol = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(output_mp4), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    dec_err = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(output_mp4), "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    sha256 = hashlib.sha256(output_mp4.read_bytes()).hexdigest()
    final_info = probe_media(output_mp4)
    vol_lines = [ln.strip() for ln in vol.stderr.splitlines() if "max_volume" in ln or "mean_volume" in ln]

    review_sheet = Path(manifest["review_sheet"]) if manifest.get("review_sheet") else None
    if review_sheet is not None:
        times = [float(t) for t in manifest.get("check_times") or []]
        if not times:
            times = [round((p["start"] + p["end"]) / 2, 2) for p in placements[:8]]
            while len(times) < 4:
                times.append(round(2.0 + len(times) * 5.0, 2))
        temp_dir = output_ass.parent / "_tmp_review_frames"
        _render_review_sheet(output_mp4, review_sheet, times, temp_dir)
        for fp in temp_dir.glob("*.png"):
            fp.unlink(missing_ok=True)
        temp_dir.rmdir()

    return {
        "output_mp4": str(output_mp4),
        "output_srt": str(output_srt) if placements else None,
        "output_ass": str(output_ass),
        "review_sheet": str(review_sheet) if review_sheet else None,
        "sha256": sha256,
        "decode_errors": dec_err.stderr,
        "volume": vol_lines,
        "final_info": final_info,
        "placements": [
            {k: (str(v) if isinstance(v, Path) else v) for k, v in p.items()}
            for p in placements
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(argv)
    report = assemble_final(args.manifest)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
