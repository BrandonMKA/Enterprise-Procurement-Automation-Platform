from __future__ import annotations

import io
import logging
import os
import re
from typing import List, Optional

import fitz
from PIL import Image

print("### DEBUG: LOADED backend/extractor/text_extract.py (TESSERACT ONLY) ###", flush=True)

# Import config safely so missing legacy names do not crash startup
from . import config as _cfg

from .ocr_tesseract import ocr_page_tesseract
from .heuristics import CURRENCY_RE, TABLE_HEADER_RE, HEADER_WEAK_RE, _looks_garbled

# DOCX
try:
    from docx import Document as _DocxDocument  # type: ignore
    DOCX_AVAILABLE = True
except Exception:
    DOCX_AVAILABLE = False

# XLSX
try:
    from openpyxl import load_workbook as _load_workbook  # type: ignore
    XLSX_AVAILABLE = True
except Exception:
    XLSX_AVAILABLE = False


def _cfg_int(name: str, default: int) -> int:
    try:
        return int(getattr(_cfg, name, default))
    except Exception:
        return default


def _cfg_bool(name: str, default: bool) -> bool:
    try:
        value = getattr(_cfg, name, default)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}
    except Exception:
        return default


MAX_PAGES_SCAN = _cfg_int("MAX_PAGES_SCAN", 20)
DIGITAL_TEXT_MINLEN = _cfg_int("DIGITAL_TEXT_MINLEN", 80)
DIGITAL_TEXT_PAGE_MINLEN = _cfg_int("DIGITAL_TEXT_PAGE_MINLEN", 60)
OCR_DPI_LOW = _cfg_int("OCR_DPI_LOW", 170)
OCR_DPI_HIGH = _cfg_int("OCR_DPI_HIGH", 300)
XLSX_MAX_ROWS = _cfg_int("XLSX_MAX_ROWS", 500)
XLSX_MAX_COLS = _cfg_int("XLSX_MAX_COLS", 50)

LATE_SIGNALS_RE = re.compile(
    r"(?i)\b("
    r"incoterms|terms of payment|payment terms|valid to|valid until|"
    r"quote expires|expiration|delivery|lead time|ship(ping)?|freight|"
    r"f\.o\.b|exw|ddp|cif|cip|dap|dpu|"
    r"total price|net price|subtotal|discount|tax"
    r")\b"
)

TERMS_PAGE_RE = re.compile(
    r"(?is)\b("
    r"terms\s*&\s*conditions|terms\s+and\s+conditions|"
    r"general\s+terms|general\s+conditions|conditions\s+of\s+sale|"
    r"legal\s+notice|disclaimer|warranty|limitation\s+of\s+liability|"
    r"return\s+policy|governing\s+law|arbitration|"
    r"privacy\s+policy|cookies"
    r")\b"
)

QUOTE_SIGNAL_RE = re.compile(
    r"(?is)\b("
    r"quote|quotation|proposal|estimate|invoice|"
    r"quote\s+no|quote\s+number|quotation\s+no|reference|"
    r"line\s*item|item\s*no|part\s*no|qty|quantity|unit\s+price|extended|subtotal|total|"
    r"incoterms|payment\s+terms|ship(ping)?|delivery|lead\s+time|valid\s+to|expires"
    r")\b"
)


def convert_doc_to_docx(doc_path: str, log: Optional[logging.Logger] = None) -> Optional[str]:
    log = log or logging.getLogger("extractor")

    if not doc_path.lower().endswith(".doc"):
        return None

    out_dir = os.path.dirname(doc_path) or "."
    base = os.path.splitext(os.path.basename(doc_path))[0]
    out_path = os.path.join(out_dir, base + ".docx")

    if os.path.exists(out_path):
        return out_path

    cmd = ["soffice", "--headless", "--convert-to", "docx", "--outdir", out_dir, doc_path]
    joined = " ".join(f'"{c}"' if (" " in c or c.endswith(".doc")) else c for c in cmd)
    rc = os.system(joined)
    if rc != 0:
        log.warning(f"[{os.path.basename(doc_path)}] LibreOffice conversion failed (rc={rc}).")
        return None

    return out_path if os.path.exists(out_path) else None


def extract_text_docx(docx_path: str, log: Optional[logging.Logger] = None) -> str:
    log = log or logging.getLogger("extractor")

    filename = os.path.basename(docx_path)
    header = f"FILENAME: {filename}\n"

    if not DOCX_AVAILABLE:
        log.error(f"[{filename}] python-docx not installed. pip install python-docx")
        return header

    try:
        doc = _DocxDocument(docx_path)
    except Exception as e:
        log.error(f"[{filename}] Could not open DOCX: {e}")
        return header

    parts: List[str] = []

    for p in doc.paragraphs:
        t = (p.text or "").strip()
        if t:
            parts.append(t)

    for tbl in doc.tables:
        for row in tbl.rows:
            cells: List[str] = []
            for cell in row.cells:
                c = (cell.text or "").strip()
                if c:
                    cells.append(re.sub(r"\s+", " ", c))
            if cells:
                parts.append(" | ".join(cells))

    return header + "\n".join(parts).strip()


def extract_text_xlsx(
    xlsx_path: str,
    log: Optional[logging.Logger] = None,
    max_rows: int = XLSX_MAX_ROWS,
    max_cols: int = XLSX_MAX_COLS,
) -> str:
    log = log or logging.getLogger("extractor")

    filename = os.path.basename(xlsx_path)
    header = f"FILENAME: {filename}\n"

    if not XLSX_AVAILABLE:
        log.error(f"[{filename}] openpyxl not installed. pip install openpyxl")
        return header

    try:
        wb = _load_workbook(xlsx_path, data_only=True)
    except Exception as e:
        log.error(f"[{filename}] Could not open XLSX: {e}")
        return header

    parts: List[str] = []
    for ws in wb.worksheets:
        parts.append(f"--- SHEET: {ws.title} ---")
        for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
            if r_idx > max_rows:
                parts.append(f"(truncated after {max_rows} rows)")
                break
            row_vals: List[str] = []
            for c_idx, v in enumerate(row, start=1):
                if c_idx > max_cols:
                    row_vals.append("(...)")
                    break
                if v is None:
                    continue
                s = str(v).strip()
                if s:
                    row_vals.append(s)
            if row_vals:
                parts.append(" | ".join(row_vals))

    return header + "\n".join(parts).strip()


def extract_text_pdf(pdf_path: str, log: Optional[logging.Logger] = None) -> str:
    log = log or logging.getLogger("extractor")

    filename = os.path.basename(pdf_path)
    header = f"FILENAME: {filename}\n"

    log.warning(f"[DEBUG] extract_text_pdf CALLED for {filename}")

    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        log.error(f"[{filename}] Could not open PDF: {e}")
        return header

    page_count = min(len(doc), MAX_PAGES_SCAN)
    log.warning(f"[{filename}] Pages considered: {page_count}/{len(doc)}")

    page_texts = [""] * page_count
    digital_lengths = [0] * page_count

    for i in range(page_count):
        try:
            t = doc[i].get_text("text") or ""
            t = "\n".join(ln for ln in t.splitlines() if ln.strip())
            page_texts[i] = t
            digital_lengths[i] = len(t)
        except Exception:
            page_texts[i] = ""
            digital_lengths[i] = 0

    digital_all = "\n".join(page_texts)
    has_currency = bool(CURRENCY_RE.search(digital_all))
    digital_is_garbled = _looks_garbled(digital_all)

    if digital_is_garbled:
        log.warning(f"[{filename}] Garbled digital text detected -> forcing OCR path.")
        has_currency = False

    def currency_count(txt: str) -> int:
        return len(CURRENCY_RE.findall(txt or ""))

    def has_table_cues(txt: str) -> bool:
        if not txt:
            return False
        if TABLE_HEADER_RE.search(txt):
            return True
        if HEADER_WEAK_RE.search(txt) and currency_count(txt) > 0:
            return True
        return False

    def is_terms_only_page(txt: str) -> bool:
        if not txt:
            return False

        looks_terms = bool(TERMS_PAGE_RE.search(txt))
        if not looks_terms:
            return False

        has_money = currency_count(txt) >= 1
        has_table = has_table_cues(txt)
        has_quote_signal = bool(QUOTE_SIGNAL_RE.search(txt))

        return (not has_money) and (not has_table) and (not has_quote_signal)

    def _prefer_ocr_for_tables(txt: str) -> bool:
        if not txt:
            return False

        cur = currency_count(txt)
        if cur < 2:
            return False

        if not has_table_cues(txt):
            return False

        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        long_lines = sum(1 for ln in lines if len(ln) >= 140)
        if long_lines >= 3:
            return True

        if cur >= 6:
            return True

        return False

    def _ocr_is_usable(txt: str) -> bool:
        if not txt:
            return False

        txt = txt.strip()
        if len(txt) < 40:
            return False

        if _looks_garbled(txt):
            return False

        has_money = bool(CURRENCY_RE.search(txt))
        has_headers = bool(TABLE_HEADER_RE.search(txt) or HEADER_WEAK_RE.search(txt))
        has_quote_signal = bool(QUOTE_SIGNAL_RE.search(txt))

        return has_money or has_headers or has_quote_signal or len(txt) >= 120

    def _log_preview(label: str, txt: str, max_chars: int = 300) -> None:
        preview = (txt or "").strip().replace("\r", " ")
        if len(preview) > max_chars:
            preview = preview[:max_chars] + " ..."
        log.warning(f"[{filename}] {label} preview: {preview if preview else '[empty]'}")

    collected_pages: List[str] = []

    total_len = sum(digital_lengths)

    looks_weak = (
        total_len < 500
        or not has_table_cues(digital_all)
        or currency_count(digital_all) < 2
    )

    if (total_len >= DIGITAL_TEXT_MINLEN) and has_currency and (not digital_is_garbled) and (not looks_weak):
        cur_counts = [currency_count(t) for t in page_texts]
        table_flags = [has_table_cues(t) for t in page_texts]

        head_n = min(7, page_count)
        head_idx = list(range(head_n))
        head_currency = sum(cur_counts[i] for i in head_idx)
        head_has_table = any(table_flags[i] for i in head_idx)

        is_front_loaded = (head_currency >= 2) and head_has_table
        max_pages_cap = min(page_count, max(head_n + 12, 18))

        if is_front_loaded:
            min_total_chars = 8000
            stop_at = max_pages_cap
            late_signal_seen = False
            total_chars = 0

            for i in range(max_pages_cap):
                t = page_texts[i] or ""
                total_chars += len(t)
                if LATE_SIGNALS_RE.search(t):
                    late_signal_seen = True

                if (i + 1) >= head_n:
                    if late_signal_seen and total_chars >= min_total_chars:
                        stop_at = i + 1
                        break
                    if total_chars >= int(min_total_chars * 1.5):
                        stop_at = i + 1
                        break
        else:
            stop_at = page_count

        log.warning(
            f"[{filename}] Hybrid: {'front-loaded' if is_front_loaded else 'NOT front-loaded'}, using {stop_at} pages."
        )

        for i in range(stop_at):
            txt = page_texts[i]
            if txt and not is_terms_only_page(txt):
                collected_pages.append(txt)
            elif txt:
                log.warning(f"[{filename}] Page {i+1}: skipped terms-only page (hybrid).")

        doc.close()
        return header + ("\n\n<<page_break>>\n\n".join(collected_pages).strip() if collected_pages else "")

    for i in range(page_count):
        try:
            if (not digital_is_garbled) and (
                len(page_texts[i]) >= DIGITAL_TEXT_PAGE_MINLEN
                and (not _looks_garbled(page_texts[i]))
                and (not _prefer_ocr_for_tables(page_texts[i]))
                and (not is_terms_only_page(page_texts[i]))
            ):
                log.warning(f"[{filename}] Page {i+1}: using digital text shortcut.")
                collected_pages.append(page_texts[i])
                continue

            log.warning(f"[{filename}] Page {i+1}: running Tesseract OCR...")

            tesseract_low = ""
            tesseract_high = ""

            try:
                pix_low = doc[i].get_pixmap(dpi=OCR_DPI_LOW, alpha=False)
                pil_low = Image.open(io.BytesIO(pix_low.tobytes("png")))
                tesseract_low = ocr_page_tesseract(pil_low) or ""
                tesseract_low = "\n".join(ln for ln in tesseract_low.splitlines() if ln.strip())
                log.warning(f"[{filename}] Page {i+1}: low-DPI Tesseract chars={len(tesseract_low)}")
                _log_preview(f"Page {i+1}: low-DPI Tesseract", tesseract_low)
            except Exception as e:
                log.warning(f"[{filename}] Page {i+1}: low-DPI Tesseract failed: {e}")

            if len(tesseract_low.strip()) < 60:
                try:
                    pix_high = doc[i].get_pixmap(dpi=OCR_DPI_HIGH, alpha=False)
                    pil_high = Image.open(io.BytesIO(pix_high.tobytes("png")))
                    tesseract_high = ocr_page_tesseract(pil_high) or ""
                    tesseract_high = "\n".join(ln for ln in tesseract_high.splitlines() if ln.strip())
                    log.warning(f"[{filename}] Page {i+1}: high-DPI Tesseract chars={len(tesseract_high)}")
                    _log_preview(f"Page {i+1}: high-DPI Tesseract", tesseract_high)
                except Exception as e:
                    log.warning(f"[{filename}] Page {i+1}: high-DPI Tesseract failed: {e}")

            best_ocr = tesseract_high if len(tesseract_high) > len(tesseract_low) else tesseract_low

            if _ocr_is_usable(best_ocr):
                if not is_terms_only_page(best_ocr):
                    collected_pages.append(best_ocr)
                    log.warning(f"[{filename}] Page {i+1}: accepted Tesseract OCR.")
                else:
                    log.warning(f"[{filename}] Page {i+1}: skipped terms-only page (tesseract).")
            elif (not digital_is_garbled) and page_texts[i] and not is_terms_only_page(page_texts[i]):
                collected_pages.append(page_texts[i])
                log.warning(f"[{filename}] Page {i+1}: using digital fallback.")
            else:
                log.warning(f"[{filename}] Page {i+1}: no usable OCR text.")

        except Exception as e:
            log.warning(f"[{filename}] Page {i+1}: OCR error: {e}")
            if page_texts[i] and not digital_is_garbled and not is_terms_only_page(page_texts[i]):
                collected_pages.append(page_texts[i])

    doc.close()
    return header + ("\n\n<<page_break>>\n\n".join(collected_pages).strip() if collected_pages else "")


def extract_text_any(file_path: str, log: Optional[logging.Logger] = None) -> str:
    log = log or logging.getLogger("extractor")

    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        return extract_text_pdf(file_path, log=log)

    if ext == ".doc":
        converted = convert_doc_to_docx(file_path, log=log)
        if converted:
            return extract_text_docx(converted, log=log)
        return f"FILENAME: {os.path.basename(file_path)}\n"

    if ext == ".docx":
        return extract_text_docx(file_path, log=log)

    if ext == ".xlsx":
        return extract_text_xlsx(file_path, log=log)

    return f"FILENAME: {os.path.basename(file_path)}\n"