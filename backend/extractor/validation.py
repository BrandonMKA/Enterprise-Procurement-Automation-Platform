# extractor/validation.py
import re
from typing import List as _List

from pydantic import BaseModel, Field, StrictStr

from .config import PO_FORCE_EMPTY
from .heuristics import EMAIL_RE

SCALAR_FIELDS = [
    "PO Number", "Quote Number", "Date", "Supplier", "Supplier Sales Rep",
    "Customer", "Requester", "BU", "Site", "Cost", "Ship Date"
]

ALLOWED_INCOTERMS = {"FCA", "EXW", "DAP", "DDP", "DDU", "CIF", "FOB", "CFR"}


def _is_quote_valid_local(q: str) -> bool:
    """
    Accept broad quote-number formats across many vendors.

    Valid examples:
    - 4771
    - 13524898
    - Q-12345
    - ABC-98765
    - 2025/4471
    """
    if not q:
        return False

    q = q.strip()
    if not q:
        return False

    # Strong accept: short/medium numeric quote ids
    if re.fullmatch(r"\d{4,12}", q):
        return True

    # General accept: 4+ chars, has at least one digit, and is composed of common quote chars
    if len(q) >= 4 and any(ch.isdigit() for ch in q):
        if re.fullmatch(r"[A-Za-z0-9\-_\/]+", q):
            if q.lower() not in {"valid", "validity", "quotation", "quote", "price", "total"}:
                return True

    return False


def force_po_empty(data: dict) -> dict:
    if PO_FORCE_EMPTY:
        data["PO Number"] = ""
    return data


def enforce_substrings(data: dict, src_text: str, filename: str) -> dict:
    exceptions = {"Cost", "Date", "BU", "PO Number"}
    fn_norm = re.sub(r"\s+", " ", (filename or "")).lower().strip()
    src_norm = re.sub(r"\s+", " ", (src_text or "")).lower().strip()

    def _norm_loose(s: str) -> str:
        # Lowercase, collapse whitespace, and drop punctuation that OCR often mangles
        s = re.sub(r"\s+", " ", (s or "")).lower().strip()
        s = re.sub(r"[^a-z0-9\/\-_ ]+", "", s)  # keep common quote chars like / - _
        s = re.sub(r"\s+", " ", s).strip()
        return s

    src_loose = _norm_loose(src_text or "")
    fn_loose = _norm_loose(filename or "")

    def present(verbatim: str) -> bool:
        """
        Accept if:
        - full (whitespace-normalized) substring match succeeds, OR
        - punctuation-insensitive substring match succeeds, OR
        - for multi-token values, most tokens appear somewhere (robust to OCR line breaks)
        """
        if not verbatim:
            return False

        v_norm = re.sub(r"\s+", " ", verbatim).lower().strip()
        if v_norm and ((v_norm in src_norm) or (v_norm in fn_norm)):
            return True

        v_loose = _norm_loose(verbatim)
        if v_loose and ((v_loose in src_loose) or (v_loose in fn_loose)):
            return True

        # Token-based fallback (for names/companies/sites)
        toks = [t for t in v_loose.split(" ") if len(t) >= 3]
        if not toks:
            return False

        hay = src_loose + " " + fn_loose
        hits = sum(1 for t in toks if t in hay)

        # Require strong evidence: all tokens if short, or >=80% if long
        if len(toks) <= 3:
            return hits == len(toks)
        return hits / len(toks) >= 0.8

    for k in SCALAR_FIELDS:
        if k in exceptions:
            continue

        v = str(data.get(k, "") or "").strip()
        if not v:
            continue

        if k == "Quote Number":
            # Keep broad numeric / mixed quote ids; only clear obvious junk.
            if not _is_quote_valid_local(v):
                if not re.search(r"\d", v):
                    data[k] = ""
            continue

        if k == "Supplier":
            # must be present in text/filename
            if not present(v):
                data[k] = ""
                continue

            # If Supplier looks like a pure address/city+zip line, drop it
            if re.search(r"\b\d{5}(?:-\d{4})?\b", v) and re.search(r",\s*[A-Za-z .]{2,}", v):
                data[k] = ""
            continue

        if k == "Supplier Sales Rep":
            # Guard: prevent date-like strings being mis-filed as Sales Rep
            if re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", v) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                data[k] = ""
                continue
            if str(data.get("Date", "") or "").strip() and v == str(data.get("Date", "") or "").strip():
                data[k] = ""
                continue

            # must appear AND must not be sentence-like
            if (not present(v)) or re.search(r"[.!?]", v) or len(v) > 40:
                data[k] = ""
            continue

        if k == "Requester":
            if not EMAIL_RE.fullmatch(v) or not present(v):
                data[k] = ""
            continue

        if not present(v):
            data[k] = ""

    inc = (data.get("Incoterms") or {}) if isinstance(data.get("Incoterms"), dict) else {}
    code = str(inc.get("Code", "") or "").upper().strip()
    if code and code not in ALLOWED_INCOTERMS:
        code = ""
    data["Incoterms"] = {"Code": code} if code else {"Code": ""}

    st = data.get("Ship Together")
    data["Ship Together"] = bool(st) if st is not None else True

    li = data.get("Line Items")
    if not isinstance(li, list):
        li = []

    # Generic "this is not a line item" filters (vendor-agnostic)
    money_only_re = re.compile(r"(?i)^(?:usd|eur|gbp|cad)?\s*[$€£¥]?\s*[\d,]+(?:\.\d{2})?\s*$")
    has_email_re = re.compile(r"(?i)\b[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}\b")

    # Strong part/SKU signal (keep these even if other filters match)
    # - separator codes: AAU-360-110, 3DSPNT...-LIC-ONA
    # - alnum codes: MX400321
    # - numeric dash codes: 811-710-750
    partish_re = re.compile(
        r"(?i)\b("
        r"[A-Z0-9]{2,}(?:[-_/\.][A-Z0-9]{1,})+"
        r"|[A-Z]{1,6}\d{2,12}"
        r"|\d{2,}(?:-\d{2,}){1,6}"
        r")\b"
    )

    header_like_re = re.compile(
        r"(?i)\b("
        r"prepared\s+by|document\s+created|quote\s+number|bill\s+to|ship\s+to|sold\s+to|"
        r"sales\s+price|unit\s+price|extended|subtotal|total|grand\s+total|tax|"
        r"payment\s+terms|incoterms|terms\s*&\s*conditions"
        r")\b"
    )

    address_token_re = re.compile(
        r"(?i)\b("
        r"st|street|rd|road|ave|avenue|blvd|boulevard|dr|drive|ln|lane|"
        r"cir|circle|ct|court|pkwy|parkway|suite|ste|floor|fl|"
        r"united\s+states|usa"
        r")\b"
    )
    zip_re = re.compile(r"\b\d{5}(?:-\d{4})?\b")

    cleaned = []
    for row in li:
        if not isinstance(row, dict):
            continue
        item = str(row.get("Item", "") or "").strip()
        qty = str(row.get("Quantity", "") or "").strip()
        low_item = item.lower()

        if "page_break" in low_item or "pagebreak" in low_item:
            continue

        if "cost center" in low_item or "internal oder" in low_item or "internal order" in low_item:
            continue

        if money_only_re.fullmatch(item):
            continue
        if has_email_re.search(item):
            continue

        looks_partish = bool(partish_re.search(item))
        if not looks_partish:
            if header_like_re.search(item):
                continue
            if zip_re.search(item) or address_token_re.search(item):
                continue

        cleaned.append({"Item": item, "Quantity": qty})

    data["Line Items"] = cleaned

    return data


class IncotermsModel(BaseModel):
    Code: StrictStr = Field(default="")


class LineItemModel(BaseModel):
    Item: StrictStr = Field(default="")
    Quantity: StrictStr = Field(default="")


class DocModel(BaseModel):
    PO_Number: StrictStr = Field(default="", alias="PO Number")
    Quote_Number: StrictStr = Field(default="", alias="Quote Number")
    Date: StrictStr = Field(default="")
    Supplier: StrictStr = Field(default="")
    Supplier_Sales_Rep: StrictStr = Field(default="", alias="Supplier Sales Rep")
    Customer: StrictStr = Field(default="")
    Requester: StrictStr = Field(default="")
    BU: StrictStr = Field(default="")
    Site: StrictStr = Field(default="")
    Cost: StrictStr = Field(default="")
    Ship_Date: StrictStr = Field(default="", alias="Ship Date")
    Line_Items: _List[LineItemModel] = Field(default_factory=list, alias="Line Items")
    Incoterms: IncotermsModel = Field(default_factory=IncotermsModel)
    Ship_Together: bool = Field(default=True, alias="Ship Together")

    class Config:
        populate_by_name = True


def validate_doc_or_raise(data: dict, src_text: str = "", filename: str = "", log=None) -> dict:
    """
    Backwards-compat: pipeline may call validate_doc_or_raise(data, src_text, filename, log)
    """
    try:
        data = force_po_empty(data)
    except Exception:
        pass

    # Force-empty fields per project requirements
    data["Cost"] = ""
    data["Requester"] = ""

    try:
        data = enforce_substrings(data, src_text or "", filename or "")
    except Exception as e:
        if log:
            log.exception(f"[validation] enforce_substrings failed: {e}")

    obj = DocModel.model_validate(data)
    return obj.model_dump(by_alias=True)