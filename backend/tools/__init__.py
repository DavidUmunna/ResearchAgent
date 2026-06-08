"""research_tools — a portable set of agent tools.

Drop this package into any project. Configure the upload directory by
setting the ``UPLOAD_DIR`` environment variable (or pass ``upload_dir``
kwarg per-call). The web search tools have no configuration requirements.
"""
from .file_reader import list_uploaded_files, read_file
from .pdf_parser import extract_pdf_text
from .web_search import fetch_page, search_web

__all__ = [
    "search_web",
    "fetch_page",
    "list_uploaded_files",
    "read_file",
    "extract_pdf_text",
]
