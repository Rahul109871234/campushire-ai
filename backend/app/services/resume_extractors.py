"""Document text extractors for PDF, DOCX, and plain-text resumes."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import List, Tuple

import docx
import pypdfium2 as pdfium


SUPPORTED_EXTENSIONS = {"pdf", "docx", "txt", "md"}


def _detect_magic_ext(content: bytes) -> str:
    if content.startswith(b"%PDF"):
        return "pdf"
    if content.startswith(b"PK"):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                if any(n.lower() == "word/document.xml" for n in zf.namelist()):
                    return "docx"
        except Exception:
            pass
    return ""


def _extract_docx_text(content: bytes) -> str:
    document = docx.Document(io.BytesIO(content))
    parts: List[str] = []
    seen: set[str] = set()

    def _add(txt: str) -> None:
        cleaned = (txt or "").strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            parts.append(cleaned)

    for section in document.sections:
        for hf in (section.header, section.footer):
            for p in hf.paragraphs:
                _add(p.text)
            for table in hf.tables:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                    if cells:
                        _add(" | ".join(dict.fromkeys(cells)))

    for p in document.paragraphs:
        _add(p.text)

    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                _add(" | ".join(dict.fromkeys(cells)))

    # Fallback/supplement for Word text boxes (<w:txbxContent>) or grouped shapes
    if len("\n".join(parts)) < 60:
        w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        for elem in document.element.body.iter(f"{w_ns}p"):
            runs = [t.text for t in elem.iter(f"{w_ns}t") if t.text]
            _add("".join(runs))

    return "\n".join(parts).strip()


def extract_text_from_bytes(content: bytes, filename: str) -> Tuple[str, str]:
    """Extract raw text from uploaded PDF, DOCX, or TXT bytes.

    Returns:
        Tuple of (extracted_text, normalized_file_type).
    """
    if not content or not content.strip():
        raise ValueError("Uploaded resume file is empty.")

    ext = Path(filename or "").suffix.lower().lstrip(".")
    if not ext:
        ext = _detect_magic_ext(content) or "txt"
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported resume format '.{ext}'. Supported: PDF, DOCX, TXT.")

    if ext == "pdf":
        doc = pdfium.PdfDocument(content)
        pages_text = []
        try:
            for page_index in range(len(doc)):
                page = doc[page_index]
                textpage = page.get_textpage()
                pages_text.append(textpage.get_text_range())
                textpage.close()
                page.close()
        finally:
            doc.close()
        text = "\n".join(pages_text).strip()
    elif ext == "docx":
        text = _extract_docx_text(content)
    else:
        text = content.decode("utf-8", errors="replace").strip()

    if len(text) < 20:
        raise ValueError("Extracted resume text is too short or unreadable (possibly an image-only PDF).")

    return text, ext
