from __future__ import annotations

import os


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except Exception:
        return default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except Exception:
        return default


def _env_str(name: str, default: str) -> str:
    value = os.getenv(name)
    if value is None:
        return default
    return str(value)


# ---------------------------------------------------------
# Environment mode
# ---------------------------------------------------------
APP_ENV = _env_str("APP_ENV", "dev").strip().lower()
IS_PROD = APP_ENV in {"prod", "production"}
IS_DEV = not IS_PROD

# ---------------------------------------------------------
# Paths / cache
# ---------------------------------------------------------
EXTRACTOR_DIR = os.path.dirname(__file__)
BACKEND_DIR = os.path.dirname(EXTRACTOR_DIR)
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)

CACHE_DIR = _env_str("CACHE_DIR", os.path.join(BACKEND_DIR, ".cache"))
os.makedirs(CACHE_DIR, exist_ok=True)

# ---------------------------------------------------------
# OCR / scanning
# ---------------------------------------------------------
OCR_DPI = _env_int("OCR_DPI", 200 if IS_DEV else 250)
OCR_DPI_LOW = _env_int("OCR_DPI_LOW", 150 if IS_DEV else 170)
OCR_DPI_HIGH = _env_int("OCR_DPI_HIGH", 220 if IS_DEV else 300)

MAX_PAGES_SCAN = _env_int("MAX_PAGES_SCAN", 8 if IS_DEV else 20)
OCR_MAX_PAGES = _env_int("OCR_MAX_PAGES", MAX_PAGES_SCAN)

OCR_USE_PADDLE = _env_bool("OCR_USE_PADDLE", False)
OCR_USE_TESSERACT = _env_bool("OCR_USE_TESSERACT", True)
OCR_PREFER_DIGITAL_TEXT = _env_bool("OCR_PREFER_DIGITAL_TEXT", True)

PADDLE_OCR_ENABLED = _env_bool("PADDLE_OCR_ENABLED", OCR_USE_PADDLE)
TESSERACT_OCR_ENABLED = _env_bool("TESSERACT_OCR_ENABLED", OCR_USE_TESSERACT)

OCR_TIMEOUT_SEC = _env_int("OCR_TIMEOUT_SEC", 30 if IS_DEV else 90)
OCR_PAGE_TIMEOUT = _env_int("OCR_PAGE_TIMEOUT", OCR_TIMEOUT_SEC)

# legacy aliases older files may still import
USE_PADDLE = OCR_USE_PADDLE
USE_TESSERACT = OCR_USE_TESSERACT
PREFER_DIGITAL_TEXT = OCR_PREFER_DIGITAL_TEXT

DIGITAL_TEXT_MINLEN = _env_int("DIGITAL_TEXT_MINLEN", 80)
DIGITAL_TEXT_PAGE_MINLEN = _env_int("DIGITAL_TEXT_PAGE_MINLEN", 60)
MIN_TEXT_LENGTH_FOR_EXTRACTION = _env_int(
    "MIN_TEXT_LENGTH_FOR_EXTRACTION",
    DIGITAL_TEXT_MINLEN,
)

# ---------------------------------------------------------
# XLSX / tabular limits
# ---------------------------------------------------------
XLSX_MAX_ROWS = _env_int("XLSX_MAX_ROWS", 500)
XLSX_MAX_COLS = _env_int("XLSX_MAX_COLS", 50)

# ---------------------------------------------------------
# LLM / LLaMA
# ---------------------------------------------------------
USE_LLM = _env_bool("USE_LLM", False if IS_DEV else True)
FORCE_LLM = _env_bool("FORCE_LLM", False)
LLAMA_MAX_TIME_SEC = _env_int("LLAMA_MAX_TIME_SEC", 30 if IS_DEV else 300)

# preferred / newer names
LLM_MODEL_NAME = _env_str("LLM_MODEL_NAME", "")
LLM_MAX_INPUT_CHARS = _env_int("LLM_MAX_INPUT_CHARS", 18000 if IS_DEV else 50000)
LLM_MAX_PAGES = _env_int("LLM_MAX_PAGES", 4 if IS_DEV else 12)
LLM_TEMPERATURE = _env_float("LLM_TEMPERATURE", 0.0)
LLM_TOP_P = _env_float("LLM_TOP_P", 1.0)
LLM_SEED = _env_int("LLM_SEED", 42)

SKIP_LLM_ON_STRONG_RULES = _env_bool("SKIP_LLM_ON_STRONG_RULES", True)
LLM_MIN_CORE_FIELDS_TO_SKIP = _env_int("LLM_MIN_CORE_FIELDS_TO_SKIP", 4)
LLM_MIN_LINE_SCORE_TO_SKIP = _env_float("LLM_MIN_LINE_SCORE_TO_SKIP", 0.75)

# legacy names expected by existing llama_snapper.py
PRIMARY_MODEL_ID = _env_str("PRIMARY_MODEL_ID", "meta-llama/Llama-3.1-8B")
FALLBACK_MODEL_ID = _env_str("FALLBACK_MODEL_ID", "meta-llama/Llama-3.2-3B-Instruct")
MAX_NEW_TOKENS = _env_int("MAX_NEW_TOKENS", 1200 if IS_DEV else 2000)
HARD_CHAR_CAP = _env_int("HARD_CHAR_CAP", 18000 if IS_DEV else 50000)

# more legacy aliases
USE_LLAMA = USE_LLM
LLAMA_MODEL = PRIMARY_MODEL_ID
LLAMA_TIMEOUT_SEC = LLAMA_MAX_TIME_SEC
MAX_INPUT_CHARS = LLM_MAX_INPUT_CHARS

# ---------------------------------------------------------
# Extraction / validation thresholds
# ---------------------------------------------------------
LINEITEMS_GOOD_THRESHOLD = _env_float("LINEITEMS_GOOD_THRESHOLD", 0.72)

# validation.py legacy import
PO_FORCE_EMPTY = _env_bool("PO_FORCE_EMPTY", True)

# ---------------------------------------------------------
# Logging
# ---------------------------------------------------------
LOG_LEVEL = _env_str("LOG_LEVEL", "INFO").upper()

# ---------------------------------------------------------
# Translation / misc
# ---------------------------------------------------------
ENABLE_TRANSLATION = _env_bool("ENABLE_TRANSLATION", True)
DEBUG_EXTRACTION = _env_bool("DEBUG_EXTRACTION", True if IS_DEV else False)
SAVE_INTERMEDIATE_DEBUG = _env_bool("SAVE_INTERMEDIATE_DEBUG", True if IS_DEV else False)
SEED = _env_int("SEED", 42)

# ---------------------------------------------------------
# Runtime info
# ---------------------------------------------------------
EXTRACTOR_RUNTIME_INFO = {
    "APP_ENV": APP_ENV,
    "IS_DEV": IS_DEV,
    "IS_PROD": IS_PROD,
    "CACHE_DIR": CACHE_DIR,
    "USE_LLM": USE_LLM,
    "FORCE_LLM": FORCE_LLM,
    "LLAMA_MAX_TIME_SEC": LLAMA_MAX_TIME_SEC,
    "PRIMARY_MODEL_ID": PRIMARY_MODEL_ID,
    "FALLBACK_MODEL_ID": FALLBACK_MODEL_ID,
    "MAX_NEW_TOKENS": MAX_NEW_TOKENS,
    "HARD_CHAR_CAP": HARD_CHAR_CAP,
    "PO_FORCE_EMPTY": PO_FORCE_EMPTY,
    "OCR_DPI": OCR_DPI,
    "OCR_DPI_LOW": OCR_DPI_LOW,
    "OCR_DPI_HIGH": OCR_DPI_HIGH,
    "MAX_PAGES_SCAN": MAX_PAGES_SCAN,
    "OCR_MAX_PAGES": OCR_MAX_PAGES,
    "OCR_USE_PADDLE": OCR_USE_PADDLE,
    "OCR_USE_TESSERACT": OCR_USE_TESSERACT,
    "DIGITAL_TEXT_MINLEN": DIGITAL_TEXT_MINLEN,
    "DIGITAL_TEXT_PAGE_MINLEN": DIGITAL_TEXT_PAGE_MINLEN,
    "XLSX_MAX_ROWS": XLSX_MAX_ROWS,
    "XLSX_MAX_COLS": XLSX_MAX_COLS,
    "LINEITEMS_GOOD_THRESHOLD": LINEITEMS_GOOD_THRESHOLD,
}
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


DEBUG_SAVE_OUTPUT = True
DEBUG_OUTPUT_DIR = os.path.join(BASE_DIR, "debug_outputs")