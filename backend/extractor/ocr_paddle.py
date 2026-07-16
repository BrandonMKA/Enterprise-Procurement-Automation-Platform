# extractor/ocr_paddle.py
from __future__ import annotations

import os
import pickle
import hashlib
import pathlib
import threading
import logging
from typing import Optional, Any

import numpy as np
from PIL import Image

from .config import CACHE_DIR

try:
    from paddleocr import PaddleOCR  # type: ignore
    PADDLE_AVAILABLE = True
except Exception:
    PaddleOCR = None
    PADDLE_AVAILABLE = False

log = logging.getLogger("extractor")

_PADDLE_OCR: Optional[Any] = None


def get_paddle_ocr():
    global _PADDLE_OCR

    if _PADDLE_OCR is not None:
        return _PADDLE_OCR

    if not PADDLE_AVAILABLE:
        log.warning("[OCR] PaddleOCR import unavailable. Falling back to Tesseract path.")
        return None

    try:
        _PADDLE_OCR = PaddleOCR(use_angle_cls=True, lang="en")
        log.info("[OCR] PaddleOCR initialized successfully.")
        return _PADDLE_OCR
    except Exception as e:
        log.warning(f"[OCR] PaddleOCR failed to initialize: {e}")
        return None


def page_cache_key(file_path: str, page_idx: int, dpi: int) -> pathlib.Path:
    h = hashlib.sha1(f"{os.path.abspath(file_path)}::{page_idx}::{dpi}".encode()).hexdigest()
    return CACHE_DIR / f"{h}.pkl"


def ocr_page_with_timeout_paddle(img: Image.Image, timeout_s: float) -> str:
    ocr_engine = get_paddle_ocr()
    if ocr_engine is None:
        return "__NO_PADDLE__"

    result = {"text": ""}

    def runner():
        try:
            arr = np.array(img.convert("RGB"))
            out = ocr_engine.ocr(arr, cls=True)
            lines = []

            det = out[0] if isinstance(out, list) and len(out) == 1 and isinstance(out[0], list) else out
            for row in det or []:
                if isinstance(row, (list, tuple)) and len(row) >= 2:
                    tc = row[1]
                    if isinstance(tc, (list, tuple)) and len(tc) >= 1:
                        txt = tc[0]
                        if isinstance(txt, str) and txt.strip():
                            lines.append(txt.strip())

            result["text"] = "\n".join(lines)
        except Exception as e:
            log.warning(f"[OCR] Paddle page OCR failed: {e}")
            result["text"] = ""

    th = threading.Thread(target=runner, daemon=True)
    th.start()
    th.join(timeout_s)

    if th.is_alive():
        log.warning(f"[OCR] Paddle page OCR timed out after {timeout_s}s")
        return ""

    return result["text"] or ""


def ocr_cached(pdf_path: str, page_idx: int, dpi: int, timeout: float, doc) -> str:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = page_cache_key(pdf_path, page_idx, dpi)

    if key.exists():
        try:
            cached = pickle.loads(key.read_bytes())
            if isinstance(cached, str):
                log.info(
                    f"[OCR] Cache hit for {os.path.basename(pdf_path)} page={page_idx+1} dpi={dpi} chars={len(cached.strip())}"
                )
                return cached
        except Exception:
            pass

    pix = doc[page_idx].get_pixmap(dpi=dpi, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

    text = ocr_page_with_timeout_paddle(img, timeout)
    char_count = len((text or "").strip())

    log.info(
        f"[OCR] Paddle OCR result for {os.path.basename(pdf_path)} page={page_idx+1} dpi={dpi} chars={char_count}"
    )

    # Only cache non-empty OCR so we don't permanently memoize failures
    if char_count > 0:
        try:
            key.write_bytes(pickle.dumps(text))
        except Exception:
            pass

    return text