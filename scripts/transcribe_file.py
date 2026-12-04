#!/usr/bin/env python3
"""
Whisper File Transcriber — transcribe an audio file from the command line

Usage (command-line):
    python scripts/transcribe_file.py audio.mp3
    python scripts/transcribe_file.py audio.mp3 -l en
    python scripts/transcribe_file.py audio.mp3 -o transcript.txt
    python scripts/transcribe_file.py audio.mp3 --model large-v2

Usage (interactive — omit the audio file to be prompted for all options):
    python scripts/transcribe_file.py

Options:
    -l, --language   Language code, e.g. en, nl, fr, de (28 supported; default: nl)
    -o, --output     Output base name (default: input stem). Always saved to the
                     transcripts folder as <YYYY-MM-DD_HH-MM-SS>_<name>.txt
    --model          Whisper model size: tiny/base/small/medium/large-v2/large-v3 (default: small)
    --cpu            Force CPU even if CUDA is available
    --progress       Print the position reached to stderr (used by the recorder window)
"""

import argparse
import os
import sys
from pathlib import Path

def _prepare_cuda_dlls() -> None:
    """Windows: expose the CUDA DLLs bundled with torch (cublas, cudnn) to ctranslate2.

    Without this, GPU transcription can fail with 'cublas64_12.dll is not found' unless
    torch happens to be imported first. Only the folder is added; torch is not loaded.
    """
    if sys.platform != "win32":
        return
    import importlib.util
    spec = importlib.util.find_spec("torch")
    if spec is None or not spec.submodule_search_locations:
        return
    lib = Path(list(spec.submodule_search_locations)[0]) / "lib"
    if lib.is_dir():
        os.environ["PATH"] = str(lib) + os.pathsep + os.environ.get("PATH", "")
        os.add_dll_directory(str(lib))


_prepare_cuda_dlls()

import meeting_settings  # noqa: E402
import output_names  # noqa: E402
import progress  # noqa: E402
import requirements_check  # noqa: E402
requirements_check.require("transcribe", tool="transcribe_file.py")  # clear message, no traceback

from faster_whisper import WhisperModel  # noqa: E402 (after the checks above)
from stereo_check import same_signal  # noqa: E402

# Repo-root "transcripts" folder (same location for all scripts)
OUTPUT_ROOT = meeting_settings.output_root()   # one subfolder per transcription in it

# ── Colours ─────────────────────────────────────────────────────────────────────
if sys.platform == "win32":
    import ctypes
    _k32 = ctypes.windll.kernel32
    _k32.SetConsoleMode(_k32.GetStdHandle(-11), 7)

_R   = "\033[0m"
_DIM = "\033[2m"
_B   = "\033[1m"
_CY  = "\033[96m"  # bright cyan
_GR  = "\033[92m"  # bright green
_OR  = "\033[33m"  # amber
_RD  = "\033[91m"  # bright red
_WH  = "\033[97m"  # bright white

# ── Data ────────────────────────────────────────────────────────────────────────
MODELS = ["tiny", "base", "small", "medium", "large-v2", "large-v3"]

LANG_ALIASES = {
    "en": "en", "english": "en",
    "nl": "nl", "du": "nl", "dutch": "nl", "nederlands": "nl",
    "ar": "ar", "zh": "zh", "cs": "cs", "da": "da", "fi": "fi",
    "fr": "fr", "de": "de", "el": "el", "he": "he", "hi": "hi",
    "hu": "hu", "id": "id", "it": "it", "ja": "ja", "ko": "ko",
    "no": "no", "pl": "pl", "pt": "pt", "ro": "ro", "ru": "ru",
    "es": "es", "sv": "sv", "th": "th", "tr": "tr", "uk": "uk",
    "vi": "vi",
}

OTHER_LANGUAGES = [
    ("Arabic",     "ar"), ("Chinese",    "zh"), ("Czech",      "cs"),
    ("Danish",     "da"), ("Finnish",    "fi"), ("French",     "fr"),
    ("German",     "de"), ("Greek",      "el"), ("Hebrew",     "he"),
    ("Hindi",      "hi"), ("Hungarian",  "hu"), ("Indonesian", "id"),
    ("Italian",    "it"), ("Japanese",   "ja"), ("Korean",     "ko"),
    ("Norwegian",  "no"), ("Polish",     "pl"), ("Portuguese", "pt"),
    ("Romanian",   "ro"), ("Russian",    "ru"), ("Spanish",    "es"),
    ("Swedish",    "sv"), ("Thai",       "th"), ("Turkish",    "tr"),
    ("Ukrainian",  "uk"), ("Vietnamese", "vi"),
]

# ── Interactive prompts ──────────────────────────────────────────────────────────
def prompt_audio() -> Path:
    while True:
        raw = input(f"{_CY}Audio file:{_R} ").strip().strip('"')
        if not raw:
            print(f"{_OR}Enter a file path.{_R}")
            continue
        path = Path(raw).resolve()
        if path.exists():
            return path
        print(f"{_OR}File not found: {path}{_R}")


def _select_other_language() -> str:
    print(f"\n{_CY}Available languages:{_R}")
    for i, (name, code) in enumerate(OTHER_LANGUAGES):
        print(f"  {_DIM}[{i:2}]{_R} {name} {_DIM}({code}){_R}")
    print()
    while True:
        raw = input(f"{_CY}Select language{_R} [0-{len(OTHER_LANGUAGES) - 1}]: ").strip()
        try:
            choice = int(raw)
            if 0 <= choice < len(OTHER_LANGUAGES):
                return OTHER_LANGUAGES[choice][1]
        except ValueError:
            pass
        print(f"{_OR}Enter a number from the list.{_R}")


def prompt_language() -> str:
    while True:
        ch = input(f"{_CY}Language?{_R} [E]nglish / [D]utch / [O]ther (Enter = Dutch): ").strip().lower()
        if ch in ("", "d", "nl", "dutch", "nederlands"):
            return "nl"
        if ch in ("e", "en", "english"):
            return "en"
        if ch in ("o", "other"):
            return _select_other_language()
        print(f"{_OR}Enter E, D, or O.{_R}")


def prompt_model() -> str:
    print(f"{_CY}Whisper model{_R} (fastest → most accurate):")
    for i, m in enumerate(MODELS):
        marker = f"  {_DIM}* (default){_R}" if m == "small" else ""
        print(f"  {_DIM}[{i}]{_R} {m}{marker}")
    print()
    while True:
        raw = input(f"{_CY}Select model{_R} [0-{len(MODELS) - 1}] (Enter = small): ").strip()
        if raw == "":
            return "small"
        try:
            choice = int(raw)
            if 0 <= choice < len(MODELS):
                return MODELS[choice]
        except ValueError:
            pass
        print(f"{_OR}Enter a number from the list.{_R}")


def prompt_output(audio_path: Path) -> Path:
    default = build_output_path(audio_path, None)
    raw = input(f"{_CY}Output name{_R} (Enter = {_DIM}{default.name}{_R}): ").strip().strip('"')
    return build_output_path(audio_path, Path(raw) if raw else None)


def build_output_path(audio_path: Path, requested: Path | None,
                      output_dir: Path | None = None) -> Path:
    """Write '<timestamp>_<name>.txt' into output_dir, or by default into its own subfolder
    <output folder>/<timestamp>_<name>. The timestamp is the recording's own when its file name
    has one (see output_names); an existing transcript is never overwritten."""
    stem = requested.stem if requested else audio_path.stem
    base = output_names.stamped(stem, audio_path.stem)
    folder = output_dir or OUTPUT_ROOT / base
    folder.mkdir(parents=True, exist_ok=True)
    return output_names.unused(folder, base)


# ── Core ────────────────────────────────────────────────────────────────────────
def load_model(model_size: str, force_cpu: bool) -> WhisperModel:
    print(f"{_CY}Loading Whisper '{model_size}' model...{_R}", file=sys.stderr)
    if not force_cpu:
        try:
            model = WhisperModel(model_size, device="cuda", compute_type="float16")
            print(f"{_GR}Loaded on GPU (CUDA).{_R}", file=sys.stderr)
            return model
        except Exception:
            pass
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    print(f"{_OR}Loaded on CPU.{_R}", file=sys.stderr)
    return model


def transcribe(audio_path: Path, model: WhisperModel, lang: str,
               show_progress: bool = False) -> str:
    print(f"{_CY}Transcribing {_WH}{audio_path.name}{_CY} ...{_R}", file=sys.stderr)
    segments, info = model.transcribe(str(audio_path), language=lang)
    detected = info.language if lang is None else lang
    print(f"{_DIM}Language : {detected}  |  Duration: {info.duration:.1f}s{_R}", file=sys.stderr)
    if show_progress:
        segments = progress.track(segments, info.duration)
    return " ".join(s.text.strip() for s in segments).strip()


# ── Separate-channel recordings (record_meeting.py --separate-channels) ───────────
SAMPLE_RATE = 16000
MIN_CHANNEL_RMS = 0.005   # a channel quieter than this (about -46 dBFS) is treated as silent


def is_stereo(audio_path: Path) -> bool:
    try:
        import av
        with av.open(str(audio_path)) as container:
            return container.streams.audio[0].channels == 2
    except Exception:
        return False


def load_stereo(audio_path: Path):
    """Decode to 16 kHz float32 with shape (2, n): row 0 = microphone, row 1 = system audio."""
    import av
    import numpy as np
    chunks = []
    with av.open(str(audio_path)) as container:
        resampler = av.AudioResampler(format="fltp", layout="stereo", rate=SAMPLE_RATE)
        for frame in container.decode(audio=0):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray())
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray())
    if not chunks:
        return None
    return np.concatenate(chunks, axis=1).astype("float32")


def stamp(seconds: float) -> str:
    s = int(seconds)
    return f"[{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}]"


def transcribe_channels(audio_path: Path, audio, model: WhisperModel, lang: str,
                        me: str, others: str, show_progress: bool = False) -> str:
    """Transcribe mic (left) and system audio (right) separately; merge by time, labelled.

    audio: the decoded file, see load_stereo.
    """
    import numpy as np
    print(f"{_CY}Transcribing {_WH}{audio_path.name}{_CY} per channel ({me} / {others}) ...{_R}",
          file=sys.stderr)
    entries = []   # (start, label, text)
    channels = []  # the (samples, label) pairs that hold sound
    for samples, label in ((audio[0], me), (audio[1], others)):
        rms = float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0
        if rms < MIN_CHANNEL_RMS:
            print(f"{_DIM}{label}: channel is silent, skipped.{_R}", file=sys.stderr)
            continue
        channels.append((samples, label))
    for number, (samples, label) in enumerate(channels):
        note = f"{label} (channel {number + 1} of {len(channels)})"
        total = samples.size / SAMPLE_RATE
        if show_progress:   # before transcribe(): the silence filtering takes a while
            progress.emit(0.0, total, number / len(channels), note)
        # vad_filter: skip the silence in this channel, so a channel that only has audio later
        # on does not get its text stamped at the start (Whisper's timestamps drift over silence)
        segments, _info = model.transcribe(samples, language=lang, vad_filter=True)
        if show_progress:
            segments = progress.track(segments, total, number, len(channels), note)
        for s in segments:
            text = s.text.strip()
            if text:
                entries.append((s.start, label, text))
    entries.sort(key=lambda e: e[0])
    lines: list[list] = []   # merge consecutive segments of the same label
    for start, label, text in entries:
        if lines and lines[-1][1] == label:
            lines[-1][2] += " " + text
        else:
            lines.append([start, label, text])
    return "\n".join(f"{stamp(start)} {label}: {text}" for start, label, text in lines)


# ── Entry ────────────────────────────────────────────────────────────────────────
def main() -> None:
    parser = argparse.ArgumentParser(description="Transcribe an audio file with Whisper.")
    parser.add_argument("audio", type=Path, nargs="?", default=None,
                        help="Audio file to transcribe (omit to be prompted interactively)")
    parser.add_argument("-l", "--language", default=None,
                        help="Language code, e.g. en or nl (default: nl)")
    parser.add_argument("-o", "--output", type=Path, default=None,
                        help="Output base name (default: audio stem). The file is always saved in "
                             "the transcripts folder as <timestamp>_<name>.txt")
    parser.add_argument("--model", default=None,
                        help="Whisper model size (default: small)")
    parser.add_argument("--output-dir", type=Path, default=None,
                        help="Folder to save the transcript in (default: a new subfolder of the output folder)")
    parser.add_argument("--cpu", action="store_true",
                        help="Force CPU inference")
    parser.add_argument("--progress", action="store_true",
                        help="Print the position reached to stderr (used by the recorder window)")
    parser.add_argument("--dual-channel", choices=["auto", "on", "off"], default="auto",
                        help="auto (default): a 2-channel file with different sound per channel is "
                             "a --separate-channels recording (left = microphone, right = system "
                             "audio); each channel is transcribed separately and labelled. "
                             "on = do this for any 2-channel file. off = mix to one unlabeled text")
    parser.add_argument("--me", default="You", help="Label for the microphone channel (default: You)")
    parser.add_argument("--others", default="External",
                        help="Label for the system-audio channel (default: External)")
    args = parser.parse_args()

    if args.audio is None:
        # ── Interactive mode ──────────────────────────────────────────────────
        print(f"\n{_B}{_CY}=== Whisper File Transcriber ==={_R}\n")
        audio_path = prompt_audio()
        print()
        lang_code  = prompt_language()
        print()
        model_name = prompt_model()
        print()
        output_path = prompt_output(audio_path)
        print()
        force_cpu = False
        args.dual_channel = "auto"
    else:
        # ── Command-line mode ─────────────────────────────────────────────────
        audio_path = args.audio.resolve()
        if not audio_path.exists():
            print(f"{_RD}Error: file not found: {audio_path}{_R}", file=sys.stderr)
            sys.exit(1)

        lang_input = args.language or "nl"
        lang_code = LANG_ALIASES.get(lang_input.lower())
        if lang_code is None:
            print(f"{_RD}Error: unknown language '{lang_input}'.{_R}", file=sys.stderr)
            sys.exit(1)

        model_name  = args.model or "small"
        output_path = build_output_path(audio_path, args.output, args.output_dir)
        force_cpu   = args.cpu

    model = load_model(model_name, force_cpu)
    audio = None
    if args.dual_channel != "off" and is_stereo(audio_path):
        audio = load_stereo(audio_path)
        if audio is not None and args.dual_channel == "auto" and same_signal(audio[0], audio[1]):
            print(f"{_DIM}Stereo file with the same sound on both channels: transcribed as one.{_R}",
                  file=sys.stderr)
            audio = None
    if audio is not None:
        text = transcribe_channels(audio_path, audio, model, lang_code, args.me, args.others,
                                   args.progress)
    else:
        text = transcribe(audio_path, model, lang_code, args.progress)

    if not text:
        print(f"{_OR}No speech detected.{_R}", file=sys.stderr)
        sys.exit(0)

    output_path.write_text(text + "\n", encoding="utf-8")
    print(f"{_GR}Saved : {_WH}{output_path}{_R}", file=sys.stderr)
    print(text)


if __name__ == "__main__":
    main()
