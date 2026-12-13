"""Compatibility re-export; the implementation lives in lfo.io.ffmpeg."""

from __future__ import annotations

from lfo.io.ffmpeg import MediaCommandError, atomic_replace, probe, probe_audio, run_command

__all__ = ["MediaCommandError", "atomic_replace", "probe", "probe_audio", "run_command"]
