"""Tests for audio mixer."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from lfo.media.audio import AudioMixer, AudioMixRequest, AudioTrack, DuckingWindow


class TestAudioMixer:
    def test_uses_configured_ffmpeg_executable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LFO_FFMPEG", "C:/Media Tools/ffmpeg.exe")
        command = AudioMixer().build_command(AudioMixRequest(tracks=[AudioTrack("song.flac", "music")]), "input.mp4", "output.mp4")
        assert command[0] == "C:/Media Tools/ffmpeg.exe"

    def test_preserve_native_only(self) -> None:
        mixer = AudioMixer()
        req = AudioMixRequest(native_audio_present=True, native_audio_strategy="preserve")
        result = mixer.mix(req)
        assert result.success
        assert result.has_audio
        assert "native" in result.applied_tracks

    def test_mute_native(self) -> None:
        mixer = AudioMixer()
        req = AudioMixRequest(native_audio_present=True, native_audio_strategy="mute")
        result = mixer.mix(req)
        assert not result.has_audio

    def test_external_tracks(self) -> None:
        mixer = AudioMixer()
        req = AudioMixRequest(
            native_audio_present=False,
            tracks=[
                AudioTrack(asset_key="dialogue.mp3", role="dialogue"),
                AudioTrack(asset_key="bgm.mp3", role="music", duck_group="background"),
            ],
        )
        result = mixer.mix(req)
        assert result.success
        assert result.has_audio
        assert "dialogue.mp3" in result.applied_tracks

    def test_invalid_strategy(self) -> None:
        mixer = AudioMixer()
        req = AudioMixRequest(native_audio_strategy="invalid")
        result = mixer.mix(req)
        assert not result.success

    def test_duck_computation(self) -> None:
        mixer = AudioMixer()
        track = AudioTrack(asset_key="bgm.mp3", role="music", duck_group="background")
        assert mixer.compute_duck(track, foreground_present=True) == -12.0
        assert mixer.compute_duck(track, foreground_present=False) == 0.0

    def test_loudness_master_keeps_requested_rate_and_peak_headroom(self) -> None:
        command = AudioMixer().build_command(
            AudioMixRequest(
                native_audio_present=True,
                target_loudness_db=-16.0,
                target_sample_rate=48000,
            ),
            "input.mp4",
            "output.mp4",
        )
        filter_complex = command[command.index("-filter_complex") + 1]
        assert "loudnorm=I=-16.0:TP=-1.5:LRA=11" in filter_complex
        assert "alimiter=limit=0.841395:level=false" in filter_complex
        assert filter_complex.endswith(",aresample=48000[outa]")

    def test_declared_duration_pads_short_tracks_and_removes_shortest(self) -> None:
        command = AudioMixer().build_command(
            AudioMixRequest(
                native_audio_present=False,
                tracks=[AudioTrack(asset_key="short.wav", role="music")],
                clip_duration_ms=5_000,
            ),
            "input.mp4",
            "output.mp4",
        )
        filter_complex = command[command.index("-filter_complex") + 1]
        assert "atrim=duration=5.000" in filter_complex
        assert "apad=whole_dur=5.000" in filter_complex
        assert "-shortest" not in command
        assert command[command.index("-t") + 1] == "5.000"

    def test_track_fades_run_before_adelay_and_ducking_after(self) -> None:
        command = AudioMixer().build_command(
            AudioMixRequest(
                native_audio_present=False,
                tracks=[
                    AudioTrack(
                        asset_key="offset.wav",
                        role="music",
                        offset_ms=2_000,
                        duration_ms=1_000,
                        gain_db=-6.0,
                        fade_in_ms=50,
                        fade_out_ms=50,
                        ducking_windows=[DuckingWindow(start_ms=2_100, end_ms=2_800)],
                    )
                ],
                clip_duration_ms=4_000,
            ),
            "input.mp4",
            "output.mp4",
        )
        filter_complex = command[command.index("-filter_complex") + 1]
        fade_in_pos = filter_complex.index("afade=t=in:st=0:d=0.050")
        fade_out_pos = filter_complex.index("afade=t=out:st=0.950:d=0.050")
        delay_pos = filter_complex.index("adelay=2000:all=1")
        duck_pos = filter_complex.index("volume='pow(10,")
        assert fade_in_pos < fade_out_pos < delay_pos < duck_pos

    def test_offset_track_with_fades_produces_audible_signal(self, tmp_path: Path) -> None:
        ffmpeg = os.environ.get("LFO_FFMPEG") or "ffmpeg"
        if shutil.which(ffmpeg) is None and not Path(ffmpeg).is_file():
            pytest.skip("ffmpeg not available")
        video = tmp_path / "silent.mp4"
        tone = tmp_path / "tone.wav"
        output = tmp_path / "mixed.mp4"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=64x64:r=24:d=3",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(video),
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=48000:duration=1",
                str(tone),
            ],
            check=True,
            capture_output=True,
        )
        result = AudioMixer().mix(
            AudioMixRequest(
                native_audio_present=False,
                tracks=[
                    AudioTrack(
                        asset_key=str(tone),
                        role="voiceover",
                        offset_ms=1_500,
                        duration_ms=1_000,
                        fade_in_ms=50,
                        fade_out_ms=50,
                    )
                ],
                clip_duration_ms=3_000,
                source_video_path=str(video),
                output_path=str(output),
            )
        )
        assert result.success, result.error
        probe_res = subprocess.run(
            [
                ffmpeg,
                "-ss",
                "1.6",
                "-t",
                "0.8",
                "-i",
                str(output),
                "-af",
                "volumedetect",
                "-f",
                "null",
                "-",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        match = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", probe_res.stderr)
        assert match is not None
        assert float(match.group(1)) > -30.0
