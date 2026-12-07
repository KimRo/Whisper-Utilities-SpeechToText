"""The transcribed words of an audio file, kept next to its transcript as <name>.words.json.

With them the speaker identification can be run (again) without transcribing again. A file is
only reused for the very same audio (name, size, modification time), model and language.
It is looked up in all transcript folders next to the one being written, because a file from
outside the output folder can get a new folder on every run.
"""

import json
from pathlib import Path

SUFFIX = ".words.json"


def path_for(transcript: Path) -> Path:
    return transcript.with_name(transcript.stem + SUFFIX)


def _identity(audio: Path) -> dict:
    stat = audio.stat()
    return {"audio": audio.name, "size": stat.st_size, "mtime": int(stat.st_mtime)}


def save(path: Path, audio: Path, model: str, language: str, duration: float, words) -> None:
    """words: [(start, end, word), ...] in seconds."""
    data = dict(_identity(audio), model=model, language=language, duration=round(duration, 2),
                words=[[round(float(s), 2), round(float(e), 2), w] for s, e, w in words])
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)                       # never a half-written file


def load(path: Path) -> dict | None:
    """The stored data, or None when the file is missing or unreadable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["words"] = [(float(s), float(e), str(w)) for s, e, w in data["words"]]
        data["duration"] = float(data["duration"])
        return data
    except (OSError, ValueError, KeyError, TypeError):
        return None


def find(folder: Path, audio: Path, model: str, language: str) -> dict | None:
    """The newest saved words for this audio, model and language, in folder or one of the
    folders next to it."""
    wanted = dict(_identity(audio), model=model, language=language)
    found = set(folder.glob("*" + SUFFIX)) | set(folder.parent.glob("*/*" + SUFFIX))
    for path in sorted(found, key=lambda p: p.stat().st_mtime, reverse=True):
        data = load(path)
        if data and all(data.get(k) == v for k, v in wanted.items()):
            return data
    return None
