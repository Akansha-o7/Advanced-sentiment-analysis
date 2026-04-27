"""
File Extraction Service  (v2.0)
================================
Extracts review text from uploaded files:
  - TXT  : plain text, one review per line
  - CSV  : auto-detect review column
  - PDF  : extract text using pdfplumber (fallback: PyMuPDF)
  - DOCX : extract paragraphs using python-docx
"""

import io
import csv
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


# ── TXT ────────────────────────────────────────────────────────────────────────

def extract_txt(content: bytes) -> list[str]:
    """Extract non-empty lines as reviews from a plain text file."""
    try:
        text = content.decode("utf-8", errors="replace")
        return [line.strip() for line in text.splitlines() if len(line.strip()) > 8]
    except Exception as exc:
        logger.error("TXT extract failed: %s", exc)
        return []


# ── CSV ────────────────────────────────────────────────────────────────────────

def extract_csv(content: bytes) -> list[str]:
    """
    Parse CSV content.
    Looks for a column named 'review', 'text', 'comment', or 'feedback'.
    Falls back to reading the first column.
    """
    texts: list[str] = []
    try:
        decoded = content.decode("utf-8", errors="replace")
        reader  = csv.DictReader(io.StringIO(decoded))

        target_col = None
        if reader.fieldnames:
            priority = ["review", "text", "comment", "feedback", "description", "content"]
            for p in priority:
                for col in reader.fieldnames:
                    if col and col.strip().lower() == p:
                        target_col = col
                        break
                if target_col:
                    break

        if target_col:
            for row in reader:
                val = str(row.get(target_col, "")).strip()
                if len(val) > 3:
                    texts.append(val)
        else:
            # Re-read, grab all cells with enough text
            decoded_again = content.decode("utf-8", errors="replace")
            for row in csv.reader(io.StringIO(decoded_again)):
                for cell in row:
                    cell = cell.strip()
                    if len(cell) > 15 and not cell.lower() in (
                        "review", "text", "comment", "feedback", "description"
                    ):
                        texts.append(cell)

    except Exception as exc:
        logger.error("CSV extract failed: %s", exc)
        # Last resort: treat as TXT
        texts = extract_txt(content)

    logger.info("CSV extracted %d texts", len(texts))
    return texts


# ── PDF ────────────────────────────────────────────────────────────────────────

def extract_pdf(content: bytes) -> list[str]:
    """
    Extract text from PDF bytes.
    Tries pdfplumber first, then PyMuPDF (fitz).
    """
    texts: list[str] = []

    # Method 1: pdfplumber
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    for line in page_text.splitlines():
                        line = line.strip()
                        if len(line) > 15:
                            texts.append(line)
        if texts:
            logger.info("PDF (pdfplumber): %d lines extracted", len(texts))
            return _merge_short_lines(texts)
    except ImportError:
        logger.debug("pdfplumber not installed.")
    except Exception as exc:
        logger.warning("pdfplumber failed: %s", exc)

    # Method 2: PyMuPDF (fitz)
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(stream=content, filetype="pdf")
        for page in doc:
            page_text = page.get_text()
            for line in page_text.splitlines():
                line = line.strip()
                if len(line) > 15:
                    texts.append(line)
        doc.close()
        logger.info("PDF (PyMuPDF): %d lines extracted", len(texts))
        return _merge_short_lines(texts)
    except ImportError:
        logger.debug("PyMuPDF not installed.")
    except Exception as exc:
        logger.warning("PyMuPDF failed: %s", exc)

    logger.warning("PDF extraction failed – no compatible library.")
    return []


# ── DOCX ───────────────────────────────────────────────────────────────────────

def extract_docx(content: bytes) -> list[str]:
    """Extract paragraphs from a DOCX file using python-docx."""
    texts: list[str] = []
    try:
        import docx
        doc = docx.Document(io.BytesIO(content))
        for para in doc.paragraphs:
            text = para.text.strip()
            if len(text) > 8:
                texts.append(text)
        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    text = cell.text.strip()
                    if len(text) > 8:
                        texts.append(text)
        logger.info("DOCX extracted %d texts", len(texts))
    except ImportError:
        logger.warning("python-docx not installed.")
    except Exception as exc:
        logger.error("DOCX extract failed: %s", exc)
    return texts


# ── Helper: merge short lines into coherent sentences ─────────────────────────

def _merge_short_lines(lines: list[str], min_len: int = 30) -> list[str]:
    """
    Merge consecutive short lines that together form a complete sentence.
    Lines ending with punctuation are kept as-is.
    """
    merged: list[str] = []
    buffer = ""
    for line in lines:
        if len(line) < min_len and not line.endswith((".", "!", "?", "।")):
            buffer = (buffer + " " + line).strip()
        else:
            if buffer:
                merged.append((buffer + " " + line).strip())
                buffer = ""
            else:
                merged.append(line)
    if buffer:
        merged.append(buffer)
    return [m for m in merged if len(m) > 15]


# ── Dispatcher ────────────────────────────────────────────────────────────────

def extract_file(content: bytes, filename: str) -> list[str]:
    """
    Auto-detect file type from extension and extract review texts.
    Returns a flat list of review strings.
    """
    ext = Path(filename).suffix.lower().lstrip(".")
    logger.info("Extracting file '%s' (ext=%s, size=%d bytes)", filename, ext, len(content))

    if ext == "txt":
        return extract_txt(content)
    elif ext == "csv":
        return extract_csv(content)
    elif ext == "pdf":
        return extract_pdf(content)
    elif ext in ("docx", "doc"):
        return extract_docx(content)
    else:
        # Try CSV first, then plain text
        csv_result = extract_csv(content)
        if csv_result:
            return csv_result
        return extract_txt(content)
