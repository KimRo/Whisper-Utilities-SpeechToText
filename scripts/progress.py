"""Progress lines the transcribe scripts print (--progress) and the recorder window reads.

One line on stderr per update: "@progress " followed by a JSON object.
"""

import json
import sys

PREFIX = "@progress "


def emit(position: float, total: float, overall: float, note: str = "") -> None:
    """position/total: seconds in the audio; overall: 0..1 over all passes; note: which pass."""
    position = min(max(position, 0.0), total)
    data = {"pos": round(position, 1), "total": round(total, 1),
            "overall": round(min(max(overall, 0.0), 1.0), 4), "note": note}
    print(PREFIX + json.dumps(data), file=sys.stderr, flush=True)


def parse(line: str) -> dict | None:
    """The data of a progress line, or None for any other line."""
    if not line.startswith(PREFIX):
        return None
    try:
        data = json.loads(line[len(PREFIX):])
        return {"pos": float(data["pos"]), "total": float(data["total"]),
                "overall": float(data["overall"]), "note": str(data["note"])}
    except (ValueError, KeyError, TypeError):
        return None


def track(segments, total: float, passno: int = 0, passes: int = 1, note: str = ""):
    """Yield the Whisper segments, emitting the position reached after each one."""
    emit(0.0, total, passno / passes, note)
    for segment in segments:
        yield segment
        end = min(max(segment.end, 0.0), total)
        emit(end, total, (passno + (end / total if total else 0.0)) / passes, note)
    emit(total, total, (passno + 1) / passes, note)      # trailing silence has no segment
