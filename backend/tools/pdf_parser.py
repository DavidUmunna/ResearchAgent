"""PDF parser tool — extracts text from uploaded PDF files.

Configure the upload directory by setting the ``UPLOAD_DIR`` environment
variable before importing, or pass ``upload_dir`` directly to the function.
Falls back to an ``uploads/`` folder next to the package when neither is set.
"""
from __future__ import annotations

import os
import pdfplumber

_DEFAULT_UPLOAD_DIR = os.environ.get(
    "UPLOAD_DIR",
    os.path.join(os.path.dirname(__file__), "..", "uploads"),
)


def extract_pdf_text(filename: str, max_chars: int = 12000, upload_dir: str | None = None) -> str:
    """Extract and return plain text from an uploaded PDF."""
    directory = upload_dir or _DEFAULT_UPLOAD_DIR
    safe_name = os.path.basename(filename)  # prevent path traversal
    path = os.path.join(directory, safe_name)
    if not os.path.exists(path):
        return f"[PDF '{safe_name}' not found in '{directory}'.]"
    try:
        pages_text: list[str] = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                pages_text.append(text)
                if sum(len(t) for t in pages_text) >= max_chars:
                    break
        full = "\n\n".join(pages_text)
        return full[:max_chars]
    except Exception as exc:
        return f"[Error reading PDF: {exc}]"
