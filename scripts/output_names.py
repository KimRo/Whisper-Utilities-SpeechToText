"""File and folder names of transcripts: <YYYY-MM-DD_HH-MM-SS>_<name>.

A recording that already carries a timestamp in its file name keeps it, so the transcript is
named after the recording; any other file gets the time of the transcription.
"""

import re
from datetime import datetime
from pathlib import Path

_STAMP = re.compile(r"\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d(?=_|$)")


def stamped(name: str, audio_stem: str = "") -> str:
    """name with exactly one leading timestamp: its own, else that of audio_stem, else now."""
    if _STAMP.match(name):
        return name
    found = _STAMP.match(audio_stem)
    ts = found.group() if found else datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return f"{ts}_{name}"


def unused(folder: Path, base: str, suffix: str = ".txt") -> Path:
    """folder/base.txt, or base_2.txt, base_3.txt, ... so an earlier transcript is kept."""
    path = folder / f"{base}{suffix}"
    number = 2
    while path.exists():
        path = folder / f"{base}_{number}{suffix}"
        number += 1
    return path
