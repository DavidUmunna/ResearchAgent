"""Local file reader tool — reads plain text files uploaded by the user.

Configure the upload directory by setting the ``UPLOAD_DIR`` environment
variable before importing, or pass ``upload_dir`` directly to each function.
Falls back to an ``uploads/`` folder next to the package when neither is set.
"""
from __future__ import annotations

import os


_DEFAULT_UPLOAD_DIR = os.environ.get(
    "UPLOAD_DIR",
    os.path.join(os.path.dirname(__file__), "..", "uploads"),
)


def list_uploaded_files(upload_dir: str | None = None) -> list[str]:
    """Return names of all files in the upload directory."""
    directory = upload_dir or _DEFAULT_UPLOAD_DIR
    os.makedirs(directory, exist_ok=True)
    return os.listdir(directory)


def read_file(filename: str, max_chars: int = 12000, upload_dir: str | None = None) -> str:
    """Read and return the content of an uploaded plain-text file."""
    directory = upload_dir or _DEFAULT_UPLOAD_DIR
    safe_name = os.path.basename(filename)  # prevent path traversal
    path = os.path.join(directory, safe_name)
    if not os.path.exists(path):
        return f"[File '{safe_name}' not found. Available: {list_uploaded_files(directory)}]"
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(max_chars)
    except Exception as exc:
        return f"[Error reading file: {exc}]"
