"""Project-scoped settings, HTTP client and server discovery shared by every layer."""

from __future__ import annotations

from lfo.runtime.client import CanvasClient, edit_receipt
from lfo.runtime.settings import CanvasSettings

__all__ = ["CanvasClient", "CanvasSettings", "edit_receipt"]
