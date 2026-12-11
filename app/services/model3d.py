"""3D preview (GLB) of an approved design, made from its image.

Uses TripoSR (MIT licence) installed in its own folder, outside this project:
JEWELAI_3D_DIR is that folder, JEWELAI_3D_PYTHON its Python (if it has its own venv).
It uses an NVIDIA GPU when there is one, otherwise the CPU (much slower).
The back of the piece is guessed, so this is a preview, not a manufacturing file.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from ..db import data_dir

TIMEOUT = 900
_lock = threading.Lock()  # one conversion at a time: it needs a lot of memory


class ModelError(Exception):
    """3D generation failed. The message is safe to show to the user."""


class NotConfigured(ModelError):
    pass


def model_path(record_id: str) -> Path:
    return data_dir() / "models" / f"{record_id}.glb"


def make_model(image_path: str, record_id: str) -> Path:
    """Create the GLB for a record, or return the one made earlier."""
    target = model_path(record_id)
    with _lock:
        if target.exists():
            return target
        folder = os.environ.get("JEWELAI_3D_DIR", "")
        if not folder or not (Path(folder) / "run.py").is_file():
            raise NotConfigured("3D is not set up on this computer. See README.")
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as work:
            command = [os.environ.get("JEWELAI_3D_PYTHON", sys.executable), "run.py",
                       str(Path(image_path).resolve()), "--output-dir", work,
                       "--model-save-format", "glb"]
            try:
                subprocess.run(command, cwd=folder, check=True, timeout=TIMEOUT,
                               capture_output=True)
            except subprocess.TimeoutExpired:
                raise ModelError("3D generation took too long.")
            except (OSError, subprocess.CalledProcessError) as exc:
                print("3D generation failed:", getattr(exc, "stderr", None) or exc, file=sys.stderr)
                raise ModelError("3D generation failed. Check the API terminal for details.")
            made = Path(work) / "0" / "mesh.glb"
            if not made.is_file():
                raise ModelError("3D generation made no model file.")
            partial = target.with_suffix(".part")
            shutil.move(made, partial)
            partial.replace(target)
    return target
