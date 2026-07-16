# -*- coding: utf-8 -*-
"""
translate_json.py
Translate selected string fields in a JSON object to English while preserving structure.

Used by main2.py:
  - json_contains_non_english(data)
  - collect_translatables(data)
  - set_by_path(data, path, value)
  - Translator (NLLB or Marian)
"""

from __future__ import annotations
import re
from typing import Any, List, Tuple, Optional

# ----------------------------
# NLLB source-language guessing
# ----------------------------

def _guess_nllb_src_lang(text: str) -> str:
    # Chinese (CJK)
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zho_Hans"
    # Devanagari (Hindi, etc.)
    if re.search(r"[\u0900-\u097F]", text):
        return "hin_Deva"
    # Japanese
    if re.search(r"[\u3040-\u30FF]", text):
        return "jpn_Jpan"
    # Korean
    if re.search(r"[\uAC00-\uD7AF]", text):
        return "kor_Hang"
    # Safe default for your docs
    return "zho_Hans"

# ----------------------------
# Detection helpers
# ----------------------------

_EMAIL_RE = re.compile(r"[\w\.-]+@[\w\.-]+\.[A-Za-z]{2,}")
# Strings that are basically IDs / codes / numbers / punctuation
_IDISH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/.,#(): ]{0,80}$")
_NUMISH_RE = re.compile(r"^[\d\s.,:/\-()]+$")


def _has_non_ascii(s: str) -> bool:
    # catches CJK, Devanagari, etc.
    return any(ord(ch) > 127 for ch in s)


def json_contains_non_english(obj: Any) -> bool:
    """Return True if ANY string value contains non-ASCII chars."""
    def walk(x: Any) -> bool:
        if isinstance(x, str):
            return _has_non_ascii(x)
        if isinstance(x, list):
            return any(walk(i) for i in x)
        if isinstance(x, dict):
            return any(walk(v) for v in x.values())
        return False

    return walk(obj)


# ----------------------------
# Path set helper
# ----------------------------

def set_by_path(obj: Any, path: List[Any], value: Any) -> None:
    """
    Set obj[path[0]][path[1]]...[path[-1]] = value.
    path can contain dict keys (str) and list indexes (int).
    """
    cur = obj
    for p in path[:-1]:
        cur = cur[p]
    cur[path[-1]] = value


# ----------------------------
# Collect strings to translate
# ----------------------------

def _should_skip_translation(key: Optional[str], s: str) -> bool:
    if not s or not isinstance(s, str):
        return True
    t = s.strip()
    if not t:
        return True

    # never translate emails
    if _EMAIL_RE.fullmatch(t):
        return True

    # never translate pure numbers / punctuation dates
    if _NUMISH_RE.fullmatch(t):
        return True

    # never translate obvious IDs / codes in key fields
    if key in {"PO Number", "Quote Number", "Requester"}:
        return True

    # don't translate Incoterms code
    if key == "Code":
        return True

    # if it's ASCII-only, nothing to do
    if not _has_non_ascii(t):
        return True

    # if it's mostly an ID-ish string even with a stray symbol, skip
    # (but NOT line item descriptions; those we *do* want translated)
    if key not in {"Item", "Supplier", "Customer", "Supplier Sales Rep", "Site"}:
        if _IDISH_RE.fullmatch(t):
            return True

    return False


def collect_translatables(obj: Any) -> List[Tuple[List[Any], str, Optional[str]]]:
    """
    Returns list of tuples: (path, text, key_name)
      - path: list of keys/indexes leading to the string
      - text: original string
      - key_name: dict key name (if applicable), else None
    """
    out: List[Tuple[List[Any], str, Optional[str]]] = []

    def walk(x: Any, path: List[Any], parent_key: Optional[str] = None) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, path + [k], k)
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, path + [i], parent_key)
        elif isinstance(x, str):
            if not _should_skip_translation(parent_key, x):
                out.append((path, x, parent_key))

    walk(obj, [])
    return out


# ----------------------------
# Translator wrapper
# ----------------------------

class Translator:
    """
    Offline translation helper.
    For NLLB, we avoid pipeline('translation') because some versions require src/tgt
    in a way that can still error. We use model.generate() directly.
    """

    def __init__(
        self,
        engine: str = "nllb",
        model_name: str = "facebook/nllb-200-distilled-600M",
        target_lang: str = "eng_Latn",
        device: str | None = None,
    ):
        self.engine = engine
        self.model_name = model_name
        self.target_lang = target_lang
        self.device = device
        self._tok = None
        self._model = None

    def _init(self):
        if self._tok is not None and self._model is not None:
            return

        import torch
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

        self._tok = AutoTokenizer.from_pretrained(self.model_name)
        self._model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)

        if self.device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"

        self._model.to(self.device)
        self._model.eval()

        # Precompute forced BOS for English
        self._forced_bos_id = self._tok.convert_tokens_to_ids(self.target_lang)

    def translate_texts(self, texts, source_lang=None, batch_size=8):
        self._init()
        if not texts:
            return []

        import torch

        out_texts = []

        for i in range(0, len(texts), batch_size):
            chunk = texts[i:i + batch_size]

            # NLLB needs a src_lang; we guess if not provided
            src = source_lang or _guess_nllb_src_lang(" ".join(chunk))
            self._tok.src_lang = src

            # Tokenize
            enc = self._tok(
                chunk,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512,
            ).to(self.device)

            with torch.no_grad():
                gen = self._model.generate(
                    **enc,
                    forced_bos_token_id=self._forced_bos_id,
                    max_new_tokens=256,
                    do_sample=False,
                )

            decoded = self._tok.batch_decode(gen, skip_special_tokens=True)
            out_texts.extend([d.strip() for d in decoded])

        return out_texts

def translate_json_object_to_english(
    data: Any,
    engine: str = "nllb",
    model_name: str = "facebook/nllb-200-distilled-600M",
    target_lang: str = "eng_Latn",
    device: str | None = None,
    batch_size: int = 8,
) -> Any:
    """
    Translate selected string fields in a JSON-like object to English IN PLACE.
    Returns the same object for convenience.

    This translates the OUTPUT JSON (not the PDF text).
    """
    if data is None:
        return data

    # Fast exit
    if not json_contains_non_english(data):
        return data

    pairs = collect_translatables(data)
    if not pairs:
        return data

    texts = [t for (_path, t, _key) in pairs]

    tr = Translator(
        engine=engine,
        model_name=model_name,
        target_lang=target_lang,
        device=device,
    )

    # We intentionally let Translator guess src_lang per batch (it already does)
    translated = tr.translate_texts(texts, source_lang=None, batch_size=batch_size)

    # Write back
    for (path, _orig, _key), new_text in zip(pairs, translated):
        # Safety: if translation fails / empty, keep original
        if isinstance(new_text, str) and new_text.strip():
            set_by_path(data, path, new_text.strip())

    return data