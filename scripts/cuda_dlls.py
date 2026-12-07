"""Windows: expose the CUDA DLLs bundled with torch (cublas, cudnn) to ctranslate2."""

import os
import sys
from pathlib import Path


def prepare() -> None:
    """Without this, GPU transcription can fail with 'cublas64_12.dll is not found' unless torch
    happens to be imported first. Only the folder is added; torch is not loaded."""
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
