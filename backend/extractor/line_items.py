# extractor/line_items.py
"""
Robust line-item extraction (rule-based, no LLM hallucinations).

Design goals:
- Work on both digital-text PDFs and OCR text output.
- Prefer table-like regions when headers are detected.
- Fall back to row-assembler parsing when tables are not cleanly represented.
- Never fabricate items; only harvest from observed text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, Iterable, Any

from pymupdf import extra

from .heuristics import (
    CURRENCY_RE,
    TABLE_HEADER_RE,
    BACKMATTER_BLACKLIST_RE,
    SUMMARY_TOTAL_RE,
    DISCOUNT_LIKE_RE,
    TERMSY_RE,
    QTY_INLINE_RE,
    ZERO_VALUE_SERVICE_RE,
)
from .utils import clean_text

# -----------------------------
# Regex & helpers
# -----------------------------

LINE_ITEM_JUNK_RE = re.compile(
    r"(?i)\b("
    r"quotation list|product|product name|model and spec|model and specification|"
    r"unit price|single price|total amount|quantity|number of people|"
    r"remark|trade term|payment method|delivery date|offers above|"
    r"page\s*\d+|pages?\s+in\s+total|<<\s*page_break\s*>>|filename:|"
    r"terms\b|conditions\b|bank\b|swift\b|iban\b|lead\s*time\b|"
    r"shipping\b|delivery\b|incoterm|incoterms|warranty\b|validity\b"
    r")\b"
)

CURRENCY_ANY_RE = re.compile(r"[$€£¥]\s*\d|\bUSD\b|\bEUR\b|\bRMB\b|\bCNY\b", re.I)

UOM_RE = re.compile(r"(?i)\b(ea|each|pcs?|piece|set|lot|pair|kg|g|lb|m|mm|cm|in|ft|"
                    r"hr|hrs|hour|hours|day|days|week|weeks|month|months)\b")

# Common "new row starts with" patterns (OCR-friendly)
ROW_START_RE = re.compile(
    r"""(?ix)
    ^\s*
    (
        \d{1,4}(?:[.)]\s+|\s{1,4})                          # 1.  2)  3
      | [A-Z]{1,6}\d{2,12}(?:[.)]\s+|\s{1,4})               # MX400321, ABC1234567
      | [A-Z0-9]{2,}(?:[-/][A-Z0-9]{2,}){1,6}\s{1,4}        # 811-710-750, A12-BC34, X/Y-123
      | (?:pn|p/n|part\s*no\.?|item)\s*[:#]?\s*[A-Z0-9][A-Z0-9\-/]{3,}
    )
    """
)

TOTALISH_RE = re.compile(r"(?i)\b(total|subtotal|grand\s*total|amount\s*due|sum)\b|合计|总计")

STACKED_ITEM_QTY_RE = re.compile(r"(?i)\bitem\b.*\b(qty|quantity)\b|\b(qty|quantity)\b.*\bitem\b")
STACKED_DESC_RE = re.compile(r"(?i)\bdescription\b")
STACKED_TOTAL_RE = re.compile(r"(?i)\btotal\b")
PRICE_LINE_RE = re.compile(r"^\s*[$€£¥]\s*\d")

_ROW_START = re.compile(r"^\s*(\d{1,3})\s+(\d+(?:\.\d+)?)\s+(.*)$")
_HAS_TOTAL = re.compile(r"(\bIncluded\b|\$\s*\d[\d,]*\.\d{2})\s*$")

def harvest_line_items_itemqty_blocks(text: str):
    """
    Parse tables formatted like:
      Item / Qty
      <n>
      <qty>
      <maybe partcode or Misc. or description...>
      <more desc...>
      $1,234.00   OR  Included

    Returns list of {"desc": "...", "qty": "..."} and total=None.
    """
    if not text:
        return [], None

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # only trigger if it really looks like an Item/Qty/Description/Total table
    joined = " ".join(lines[:200]).lower()
    if ("item" not in joined) or ("qty" not in joined) or ("description" not in joined):
        return [], None

    out = []
    i = 0

    money_or_included = re.compile(r"^\$?\(?\d[\d,]*\.\d{2}\)?$|^Included$", re.IGNORECASE)
    item_no = re.compile(r"^\d{1,3}$")
    qty_re = re.compile(r"^\d{1,6}$")

    while i < len(lines) - 2:
        # find an item number
        if not item_no.match(lines[i]):
            i += 1
            continue

        n = lines[i]
        qty = lines[i + 1] if (i + 1) < len(lines) else ""

        if not qty_re.match(qty):
            i += 1
            continue

        # collect description until we hit total/included OR the next item number
        j = i + 2
        desc_lines = []
        while j < len(lines):
            if item_no.match(lines[j]) and (j + 1) < len(lines) and qty_re.match(lines[j + 1]):
                break
            if money_or_included.match(lines[j]):
                break
            desc_lines.append(lines[j])
            j += 1

        desc = " ".join(desc_lines).strip()
        if desc:
            out.append({"desc": desc, "qty": qty, "_src": "itemqty"})

        i = j + 1

    return out, None

def harvest_line_items_itemqty_table(text: str):
    """
    Parses tables that look like:
      Item / Qty Description Total
      1 1 EAC-12-84 ... $3,364.00
      2 1 B-PVC-BU-C ... Included
    Returns items like: [{"desc": "...", "qty": "..."}]
    """
    if not text:
        return [], None

    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    items = []

    in_table = False
    cur = None  # dict with item_no, qty, buf

    for ln in lines:
        # detect header
        if re.search(r"(?i)\bItem\s*/\s*Qty\b.*\bDescription\b.*\bTotal\b", ln):
            in_table = True
            cur = None
            continue
        if not in_table:
            continue

        # stop if we clearly left the table area
        if re.search(r"(?i)\bTotal for item\b|\bQuotation Total\b|\bTerms\b", ln):
            # flush any pending row
            if cur and _HAS_TOTAL.search(cur["buf"]):
                items.append({"desc": _finalize_desc(cur["buf"]), "qty": cur["qty"]})
            cur = None
            # don't necessarily end forever; but usually table ends here
            # keep scanning anyway
            continue

        m = _ROW_START.match(ln)
        if m:
            # flush previous row if it had a total marker
            if cur and _HAS_TOTAL.search(cur["buf"]):
                items.append({"desc": _finalize_desc(cur["buf"]), "qty": cur["qty"]})

            item_no, qty, rest = m.group(1), m.group(2), m.group(3)
            cur = {"item_no": item_no, "qty": qty.strip(), "buf": rest.strip()}
            continue

        # continuation line
        if cur:
            cur["buf"] = (cur["buf"] + " " + ln.strip()).strip()

    # flush last
    if cur and _HAS_TOTAL.search(cur["buf"]):
        items.append({"desc": _finalize_desc(cur["buf"]), "qty": cur["qty"]})

    return items, None


def _finalize_desc(row_buf: str) -> str:
    # remove trailing total column (price or Included)
    row_buf = re.sub(r"(\bIncluded\b|\$\s*\d[\d,]*\.\d{2})\s*$", "", row_buf).strip()

    # keep it short: prefer leading part code + first sentence fragment
    # Example: "EAC-12-84 Extruded aluminum incline cleated belt modular conveyor."
    # cut at " - " bullet or "Note:" if present
    row_buf = row_buf.split(" - ")[0].strip()
    row_buf = row_buf.split(" Note:")[0].strip()

    # collapse whitespace
    row_buf = re.sub(r"\s{2,}", " ", row_buf).strip()
    return row_buf

def _parse_stacked_header_items(lines: List[str]) -> List[Dict[str, str]]:
    """
    Handles tables where headers are stacked:
      Item / Qty
      Description
      Total

    Rows appear like:
      <item number>
      <qty>
      <code>
      <multi-line description>
      <$price>
    """
    items: List[Dict[str, str]] = []
    i = 0
    n = len(lines)

    def is_header_at(idx: int) -> bool:
        if idx >= n:
            return False

        window_lines = lines[idx: min(n, idx + 8)]
        window = "\n".join(window_lines)

        # Must contain "Item" + ("Qty" or "Quantity") near each other in some line
        has_item_qty = any(STACKED_ITEM_QTY_RE.search(ln) for ln in window_lines)

        # And within the next few lines we must see both Description and Total headers
        has_desc = STACKED_DESC_RE.search(window) is not None
        has_total = STACKED_TOTAL_RE.search(window) is not None

        return bool(has_item_qty and has_desc and has_total)

    while i < n:
        if not is_header_at(i):
            i += 1
            continue

        # Skip header lines
        i += 1
        while i < n and (
            STACKED_DESC_RE.search(lines[i]) or
            STACKED_TOTAL_RE.search(lines[i])
        ):
            i += 1

        # Parse rows
        while i < n:
            line = lines[i].strip()
            if not line:
                i += 1
                continue

            low = line.lower()

            if "<<page_break>>" in low:
                i += 1
                continue
            if low.startswith("total for item") or "total quotation" in low:
                break

            # Expect numeric item number
            if not re.fullmatch(r"\d{1,4}", line):
                i += 1
                continue

            i += 1

            # Quantity line
            qty = ""
            while i < n and not lines[i].strip():
                i += 1
            if i < n and re.fullmatch(r"\d{1,6}(?:\.\d+)?", lines[i].strip()):
                qty = lines[i].strip()
                i += 1

            # Optional short code
            while i < n and not lines[i].strip():
                i += 1

            code = ""
            if i < n:
                cand = lines[i].strip()
                if len(cand) <= 40 and not PRICE_LINE_RE.search(cand):
                    code = cand
                    i += 1

            # Description lines until price
            desc_parts = []
            while i < n:
                t = lines[i].strip()
                if not t:
                    i += 1
                    continue
                if PRICE_LINE_RE.search(t):
                    i += 1
                    break
                if re.fullmatch(r"\d{1,4}", t):
                    break
                if t.lower().startswith("total for item"):
                    break
                desc_parts.append(t)
                i += 1

            desc = " ".join(desc_parts).strip()
            if code and code not in desc:
                desc = f"{code} {desc}".strip()

            if desc:
                items.append({"desc": desc, "qty": qty})

        i += 1

    # Deduplicate
    seen = set()
    unique = []
    for it in items:
        key = (it["desc"][:120].lower(), it["qty"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(it)

    return unique

def _parse_multiheader_table_items(lines: List[str]) -> List[Dict[str, str]]:
    """
    Handles tables where headers are split across multiple lines, e.g.:
      Qty
      Unit Price
      Item Description
      Item
      Ext Price

    Then rows often appear as stacked tokens, sometimes with markers like '*'
    and a line number.
    """
    if not lines:
        return []

    # Detect presence of table header components within a small window
    def is_multiheader_at(idx: int) -> bool:
        window = "\n".join(lines[idx: min(len(lines), idx + 12)]).lower()
        need = ["qty", "unit price", "item", "description"]
        hits = sum(1 for k in need if k in window)
        return hits >= 3  # require most signals

    items: List[Dict[str, str]] = []
    n = len(lines)
    i = 0

    while i < n:
        if not is_multiheader_at(i):
            i += 1
            continue

        # Move i forward past the header block
        j = i
        header_end = min(n, i + 30)
        while j < header_end:
            low = (lines[j] or "").strip().lower()
            if not low:
                j += 1
                continue
            # Heuristic: once we start seeing row markers / numbers / part-like codes, stop skipping
            if low == "*" or re.fullmatch(r"\d{1,4}", low) or _part_re.search(lines[j] or ""):
                break
            j += 1
        i = j

        # Parse rows until we hit totals/terms/backmatter
        while i < n:
            low = (lines[i] or "").strip().lower()
            if not low:
                i += 1
                continue
            if "<<page_break>>" in low:
                i += 1
                continue
            if BACKMATTER_BLACKLIST_RE.search(low) or TOTALISH_RE.search(low):
                break

            # Many PDFs use '*' as a bullet starting a new row
            if low == "*":
                i += 1
                # optional row number
                if i < n and re.fullmatch(r"\d{1,4}", (lines[i] or "").strip()):
                    i += 1

            # Part/code is often next
            code = ""
            if i < n and _part_re.search((lines[i] or "").strip()):
                code = (lines[i] or "").strip()
                i += 1

            # Description line(s) until we hit qty (a small number) or price-ish columns
            desc_parts: List[str] = []
            while i < n:
                t = (lines[i] or "").strip()
                if not t:
                    i += 1
                    continue
                if re.fullmatch(r"\d{1,6}(?:\.\d+)?", t):  # qty
                    break
                if _money_re.search(t):  # price-ish
                    break
                if t.strip().lower() == "*":
                    break
                if BACKMATTER_BLACKLIST_RE.search(t.lower()) or TOTALISH_RE.search(t):
                    break
                desc_parts.append(t)
                i += 1

            # qty if present
            qty = ""
            if i < n and re.fullmatch(r"\d{1,6}(?:\.\d+)?", (lines[i] or "").strip()):
                qty = (lines[i] or "").strip()
                i += 1

            desc = " ".join(desc_parts).strip()
            if code and code not in desc:
                desc = f"{code} {desc}".strip()

            if desc and not _is_obvious_junk_desc(desc):
                items.append({"desc": desc, "qty": qty})

            # Advance past unit/ext price / uom / hs code lines quickly
            skip_guard = 0
            while i < n and skip_guard < 10:
                t = (lines[i] or "").strip()
                if not t:
                    i += 1
                    skip_guard += 1
                    continue
                if (lines[i] or "").strip().lower() == "*":
                    break
                if re.fullmatch(r"\d{1,6}(?:\.\d+)?", t) or _money_re.search(t) or UOM_RE.search(t) or "hs code" in t.lower():
                    i += 1
                    skip_guard += 1
                    continue
                break

        # Continue scanning after this block
        i += 1

    # Dedup
    seen = set()
    uniq = []
    for it in items:
        key = (it["desc"].lower()[:120], it.get("qty", ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)

    return uniq

def _parse_vertical_column_table(lines: List[str]) -> List[Dict[str, str]]:
    """
    Handles PDFs where the table is extracted as vertical columns, e.g.:

      Qty
      Unit Price
      Item Description
      Item
      Ext Price
      ...
      *
      1
      GC-1000
      Safety Controller
      1
      600.00
      600.00
      Standard Type
      pcs
      HS Code: ...

    Returns items: [{"desc": "GC-1000 Safety Controller Standard Type", "qty": "1"}, ...]
    Generic (not vendor-specific): triggers only when stacked header signals appear.
    """
    if not lines:
        return []

    # Trigger only if we see a strong header signature in the first chunk
    head = "\n".join(lines[:250]).lower()
    need = ["product", "description", "price", "quantity"]
    if sum(1 for k in need if k in head) < 3:
        return []

    stop_markers = re.compile(r"(?i)^(misc\.\s*charges|shipping\s*&\s*handling|tax\b|total\b|sub\s*total|terms\b|quote\s+expires)")
    uom_or_hscode = re.compile(r"(?i)^(pcs|ea|each)\b|^hs\s*code\b")
    money = re.compile(r"^\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})\s*$")
    qty_re = re.compile(r"^\s*\d{1,6}(?:\.\d+)?\s*$")
    line_no_re = re.compile(r"^\s*\d{1,3}\s*$")
    part_re = re.compile(r"(?i)^[A-Z0-9]{2,}(?:[-._/][A-Z0-9]{1,})+\s*$")

    def nxt_nonempty(i: int) -> int:
        n = len(lines)
        while i < n and not (lines[i] or "").strip():
            i += 1
        return i

    items: List[Dict[str, str]] = []
    i = 0
    n = len(lines)

    while i < n:
        i = nxt_nonempty(i)
        if i >= n:
            break

        ln = (lines[i] or "").strip()

        header_hits = sum([
            bool(re.search(r"(?i)\bitem\b", ln)),
            bool(re.search(r"(?i)\bdescription\b", ln)),
            bool(re.search(r"(?i)\b(qty|quantity)\b", ln)),
            bool(re.search(r"(?i)\b(price|amount)\b", ln)),
        ])

        if header_hits >= 3:
            i += 1
            continue

        # Stop if we are clearly past the item table
        if stop_markers.search(ln):
            i += 1
            continue

        # Many documents have "*" rows before each item
        if ln == "*" or ln.startswith("*"):
            i += 1
            continue

        # Expect a line number starting a row
        if not line_no_re.fullmatch(ln):
            i += 1
            continue

        # Parse fields in the expected vertical order
        j = nxt_nonempty(i + 1)
        if j >= n:
            break
        part = (lines[j] or "").strip()
        if not part_re.fullmatch(part):
            i += 1
            continue

        k = nxt_nonempty(j + 1)
        if k >= n:
            break
        first_desc = (lines[k] or "").strip()

        q = nxt_nonempty(k + 1)
        if q >= n or not qty_re.fullmatch((lines[q] or "").strip()):
            i += 1
            continue
        qty = (lines[q] or "").strip()

        up = nxt_nonempty(q + 1)
        ex = nxt_nonempty(up + 1) if up < n else n
        # Unit/ext prices may be missing, but usually present; don’t hard-fail if not
        # If they exist, they look like 600.00 / 2,506.00 etc.
        if up < n and not money.fullmatch((lines[up] or "").strip()):
            # sometimes extra blank lines; try one more hop
            up2 = nxt_nonempty(up + 1)
            if up2 < n and money.fullmatch((lines[up2] or "").strip()):
                up = up2

        if ex < n and not money.fullmatch((lines[ex] or "").strip()):
            ex2 = nxt_nonempty(ex + 1)
            if ex2 < n and money.fullmatch((lines[ex2] or "").strip()):
                ex = ex2

        # Collect continuation description until we hit UOM / HS Code / next row marker
        cont: List[str] = []
        t = nxt_nonempty(ex + 1 if ex < n else q + 1)
        while t < n:
            s = (lines[t] or "").strip()
            if not s:
                t += 1
                continue
            if s == "*" or s.startswith("*"):
                break
            if line_no_re.fullmatch(s):
                break
            if stop_markers.search(s):
                break
            if uom_or_hscode.search(s):
                break
            # Avoid obviously header-ish repeats
            if s.lower() in {"qty", "unit price", "item description", "item", "ext price", "taxable", "line", "unit"}:
                t += 1
                continue
            cont.append(s)
            t += 1

        desc_parts = [part, first_desc] + cont
        desc = _clean_desc(" ".join(desc_parts))

        if desc and not _is_obvious_junk_desc(desc):
            items.append({"desc": desc, "qty": qty})

        i = t  # continue scanning after this row block

    # Dedup
    seen = set()
    uniq: List[Dict[str, str]] = []
    for it in items:
        key = (it["desc"].lower()[:120], it.get("qty", ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)
    return uniq

def _merge_currency_fragments(line: str) -> str:
    s = line or ""
    s = re.sub(r"\$\s+", "$", s)
    s = re.sub(r"(\d)\s+\.\s+(\d)", r"\1.\2", s)
    s = re.sub(r"(\d)\s+,\s+(\d)", r"\1,\2", s)
    # OCR sometimes: "1 , 234 . 00"
    s = re.sub(r"(\d)\s*,\s*(\d{3})\b", r"\1,\2", s)
    s = re.sub(r"(\d)\s*\.\s*(\d{1,2})\b", r"\1.\2", s)
    return s

def _split_row_cells(line: str) -> List[str]:
    """
    Split a line into "cells" using repeated spaces or pipe separators.
    This works for many text-extracted tables.
    """
    if not line:
        return []
    line = re.sub(r"\t+", " ", line)
    parts = re.split(r"\s{2,}|\s\|\s", line.strip())
    return [p.strip() for p in parts if p and p.strip()]

def _is_obvious_junk_desc(desc: str) -> bool:
    if not desc:
        return True
    d = desc.strip().lower()
    if len(d) < 2:
        return True
    if BACKMATTER_BLACKLIST_RE.search(d):
        return True
    if TERMSY_RE.search(d) and len(d) < 25:
        return True
    if re.search(r"(?i)\b(delivery time|warranty item)\b", d):
        return True
    # 🔥 MUCH STRONGER junk filtering
    if LINE_ITEM_JUNK_RE.search(d) and len(d) < 40:
        return True
    if re.search(r"(?i)\bdelivery time\b", d):
        return True
    if re.search(r"(?i)\bdelivery time item\b", d):
        return True

    if any(k in d for k in [
        "this quotation is made",
        "contract shall",
        "general terms",
        "terms and conditions",
        "non-binding",
        "deemed concluded",
    ]):
        return True
    if TOTALISH_RE.search(d):
        return True
    return False

def _is_probably_heading_or_sentence(desc: str) -> bool:
    if not desc:
        return True
    d = desc.strip()
    if len(d) > 240:
        return True
    # too much punctuation → likely prose
    if sum(1 for ch in d if ch in ".;:!?") >= 3:
        return True
    if re.match(r"(?i)^(the|thanks|remark|payment|delivery|trade term|terms|condition)\b", d):
        return True
    return False

def _clean_desc(s: str) -> str:
    s = clean_text(s or "")
    s = re.sub(r"\s{2,}", " ", s).strip(" -|•*")
    return s

def _normalize_qty_token(q: str) -> str:
    q = (q or "").strip()
    # OCR: 'l' vs '1'
    if q in {"l", "I"}:
        return "1"
    return q

def _extract_qty_from_text(s: str) -> str:
    if not s:
        return ""
    # Prefer explicit inline patterns: "Qty: 2", "2 pcs"
    m = QTY_INLINE_RE.search(s)
    if m:
        return _normalize_qty_token(m.group(1) or m.group(2) or "")
    m = re.search(r"(?i)\bqty\.?\s*[:x]?\s*(\d{1,6}(?:\.\d+)?)\b", s)
    if m:
        return _normalize_qty_token(m.group(1))
    # "2 EA"
    m = re.search(r"(?i)\b(\d{1,6}(?:\.\d+)?)\s*(?:x\s*)?(ea|pcs?|set|lot|pair|hr|hrs|day|days)\b", s)
    if m:
        return _normalize_qty_token(m.group(1))
    # last resort: standalone small int near start
    m = re.search(r"^\s*\d{1,4}\s+(\d{1,6})(?:\s|$)", s)
    if m:
        return _normalize_qty_token(m.group(1))
    # 🔥 NEW: detect standalone qty before units like "1 pc(s)"
    m = re.search(r"\b(\d{1,6})\s*(?:pc\(s\)|pcs?|ea|each|units?)\b", s, re.I)
    if m:
        return _normalize_qty_token(m.group(1))
    return ""

def _strip_money_and_numbers_for_desc(s: str) -> str:
    if not s:
        return ""

    # Preserve "Year 1/2/3" before stripping numeric columns
    year_map = {}

    def _protect_year(m: re.Match) -> str:
        tok = f"__YEAR_{len(year_map)}__"
        year_map[tok] = m.group(0)  # e.g., "Year 2"
        return tok

    s2 = re.sub(r"(?i)\byear\s+\d{1,2}\b", _protect_year, s)

    # Remove currency amounts
    s2 = re.sub(r"[$€£¥]\s*[\d,]+(?:\.\d{1,2})?", " ", s2)
    s2 = re.sub(r"\b(?:USD|EUR|RMB|CNY)\b", " ", s2, flags=re.I)

    # Remove numeric columns that look like amounts, but:
    # - do NOT remove digits that are part of alphanumeric codes (e.g., "8K00UD")
    # - do NOT remove protected "Year N"
    s2 = re.sub(r"\b\d[\d,]*(?:\.\d{1,4})?\b(?![A-Za-z])", " ", s2)

    # Restore protected Year tokens
    for tok, orig in year_map.items():
        s2 = s2.replace(tok, orig)

    s2 = re.sub(r"\s{2,}", " ", s2).strip()
    return s2

# -----------------------------
# Table parsing with header mapping
# -----------------------------

_HEADER_SYNONYMS = {
    "desc": [
        r"desc(?:ription)?",
        r"item\s*description",
        r"material",
        r"product(?:\s*description)?",
        r"service\s*description",
        r"details?",
        r"品名",
        r"产品名称",
        r"描述",
        r"规格",
        r"line\s*item\s*description",
    ],
    "qty": [
        r"qty",
        r"quantity",
        r"order\s*qty",
        r"数量",
        r"数\s*量",
    ],
    "uom": [
        r"uom",
        r"unit",
        r"unit\s*of\s*measure",
        r"单位",
    ],
    "unit_price": [
        r"unit\s*price",
        r"price\s*each",
        r"net\s*price",
        r"price",
        r"单价",
        r"sales\s*price",
    ],
    "amount": [
        r"amount",
        r"ext\s*price",
        r"extended(?:\s*price)?",
        r"line\s*total",
        r"total",
        r"金额",
        r"合计",
        r"总价",
        r"总金额",
        r"total\s*price",
    ],
    "part": [
        r"part\s*no\.?",
        r"part\s*number",
        r"p/n",
        r"\bpn\b",
        r"product\s*code",
        r"prod(?:uct)?\s*code",
        r"sku",
        r"item\s*no\.?",
        r"item\s*#",
        r"catalog\s*no\.?",
        r"code",
        r"型号",
        r"model",
        r"spec",
    ],
}

def _cell_matches(cell: str, pats: Iterable[str]) -> bool:
    c = (cell or "").strip().lower()
    for p in pats:
        if re.search(rf"(?i)\b{p}\b", c) or re.search(p, c, flags=re.I):
            return True
    return False

@dataclass
class HeaderMap:
    desc_idx: Optional[int] = None
    qty_idx: Optional[int] = None
    part_idx: Optional[int] = None

def _detect_header_map(cells: List[str]) -> Optional[HeaderMap]:
    if not cells or len(cells) < 2:
        return None

    hits = {k: [] for k in _HEADER_SYNONYMS.keys()}
    for i, c in enumerate(cells):
        for k, pats in _HEADER_SYNONYMS.items():
            if _cell_matches(c, pats):
                hits[k].append(i)

    # require at least 2 major headers (desc/qty/amount/unit_price/part)
    major = 0
    if hits["desc"]:
        major += 1
    if hits["qty"]:
        major += 1
    if hits["amount"] or hits["unit_price"]:
        major += 1
    if hits["part"]:
        major += 1

    if major < 2:
        return None

    hm = HeaderMap(
        desc_idx=hits["desc"][0] if hits["desc"] else None,
        qty_idx=hits["qty"][0] if hits["qty"] else None,
        part_idx=hits["part"][0] if hits["part"] else None,
    )
    return hm

def _looks_like_header_line(line: str) -> bool:
    l = (line or "").lower()

    if TABLE_HEADER_RE.search(line or ""):
        return True

    # 🔥 NEW: handle Carbon-style headers
    header_hits = sum([
        "product" in l,
        "description" in l,
        "price" in l or "amount" in l,
        "quantity" in l or "qty" in l,
    ])

    return header_hits >= 3

def _parse_table_region(lines: List[str]) -> List[Dict[str, str]]:
    """
    Given a list of lines likely to contain a table, detect header and parse rows.
    Returns list of items with keys: desc, qty.
    """
    items: List[Dict[str, str]] = []
    hm: Optional[HeaderMap] = None
    in_rows = False

    cur_desc_parts: List[str] = []
    cur_qty: str = ""
    cur_part: str = ""

    def flush_current():
        nonlocal cur_desc_parts, cur_qty, cur_part
        desc = _clean_desc(" ".join(cur_desc_parts))
        qty = _normalize_qty_token(cur_qty)
        # Part can be appended into desc if it's meaningful and not already included
        if cur_part and cur_part not in desc:
            if len(cur_part) <= 40:
                desc2 = f"{cur_part} {desc}".strip()
                desc = desc2

        if desc and not _is_obvious_junk_desc(desc) and not _is_probably_heading_or_sentence(desc):
            items.append({"desc": desc, "qty": qty})
        cur_desc_parts, cur_qty, cur_part = [], "", ""

    for raw in lines:
        ln = _merge_currency_fragments(raw).strip()
        if not ln:
            continue
        if BACKMATTER_BLACKLIST_RE.search(ln.lower()):
            # stop table region
            break
        if TOTALISH_RE.search(ln):
            # don't treat totals as items, but allow flush and then stop
            if cur_desc_parts:
                flush_current()
            continue

        cells = _split_row_cells(ln)
        if not cells:
            continue

        if not in_rows:
            # detect header row
            hm2 = _detect_header_map(cells)
            if hm2:
                hm = hm2
                in_rows = True
            continue

        # row lines
        # If cells look like another header, reset
        if _detect_header_map(cells):
            if cur_desc_parts:
                flush_current()
            continue

        # Heuristic: if this line is obviously a continuation (few cells or no qty/amount), append to desc.
        is_continuation = False
        if hm and hm.qty_idx is not None:
            # if qty cell missing or not numeric and line is indented-ish, continuation
            if len(cells) <= (hm.qty_idx + 1) and len(ln) < 120:
                is_continuation = True

        # Row start if: looks like row-start OR has a quantity in its own cell OR many cells
        row_start = bool(ROW_START_RE.search(ln)) or (len(cells) >= 3)

        if row_start and cur_desc_parts:
            # flush previous row
            flush_current()

        # parse this line into current
        if hm:
            # qty
            if hm.qty_idx is not None and hm.qty_idx < len(cells):
                c = cells[hm.qty_idx]
                if re.fullmatch(r"\d{1,6}(?:\.\d+)?", c):
                    cur_qty = c
                else:
                    q = _extract_qty_from_text(c)
                    if q:
                        cur_qty = q
            else:
                # qty might be embedded
                q = _extract_qty_from_text(ln)
                if q:
                    cur_qty = q

            # part number
            if hm.part_idx is not None and hm.part_idx < len(cells):
                p = cells[hm.part_idx].strip()
                if p and not LINE_ITEM_JUNK_RE.search(p):
                    cur_part = p

            # description
            if hm.desc_idx is not None and hm.desc_idx < len(cells):
                d = cells[hm.desc_idx]
            else:
                # take all non-money-ish cells, excluding qty/amount
                d = " ".join([c for c in cells if not CURRENCY_RE.search(c)])
            d = _clean_desc(_strip_money_and_numbers_for_desc(d)) if d else ""

            if d and re.search(r"(?i)\b(delivery time|warranty item)\b", d):
                continue

            if d:
                cur_desc_parts.append(d)
            else:
                # if we stripped too much, keep a raw-ish version
                cur_desc_parts.append(_clean_desc(" ".join(cells[:2])))

        else:
            # no header map; conservative
            q = _extract_qty_from_text(ln)
            if q:
                cur_qty = q
            cur_desc_parts.append(_clean_desc(_strip_money_and_numbers_for_desc(ln)))

        # If continuation, do not flush until next row-start
        # else: keep accumulating

    if cur_desc_parts:
        flush_current()

    # De-dup
    seen = set()
    uniq: List[Dict[str, str]] = []
    for it in items:
        key = (it.get("desc", "").lower()[:100], it.get("qty", ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)

    return uniq

# -----------------------------
# Row-assembler fallback (non-table)
# -----------------------------

def _is_backmatter_line(ln: str) -> bool:
    if not ln:
        return True

    l = ln.strip().lower()

    # Explicit page break artifacts (many shapes from OCR/text cleanup)
    if "page_break" in l:
        return True
    if "<<page_break>>" in l:
        return True
    if "pagebreak" in l:
        return True

    if BACKMATTER_BLACKLIST_RE.search(l):
        return True
    if LINE_ITEM_JUNK_RE.search(l) and len(l) < 120:
        return True
    if TOTALISH_RE.search(l):
        return True
    return False

def _iter_candidate_regions(lines: List[str], max_regions: int = 3) -> List[List[str]]:
    """
    Find likely regions containing items.

    LECO OCR case: headers/currency/qty signals may be weak, so we also score
    windows by part-number density (MX400321, 811-710-750), including OCR-spaced
    variants like "MX 400321" and "811 - 710 - 750".
    """
    if not lines:
        return []

    # part-number-ish tokens (OCR tolerant)
    PARTISH_RE = re.compile(
        r"""(?ix)
        \b(
            [A-Z]{1,6}\s*\d{2,12}                              # MX 400321 -> MX400321
          | [A-Z0-9]{2,}(?:\s*[-/]\s*[A-Z0-9]{2,}){1,6}        # 811 - 710 - 750
        )\b
        """
    )

    scored: List[Tuple[int, int, int]] = []
    n = len(lines)
    window_sizes = [80, 140, 220]

    for w in window_sizes:
        if n < 10:
            continue
        step = max(20, w // 3)

        for start in range(0, max(1, n - 5), step):
            end = min(n, start + w)
            block = lines[start:end]
            joined = "\n".join(block)

            score = 0

            # Strong table header signal
            score += 4 if TABLE_HEADER_RE.search(joined) else 0

            # Strong currency signal (heavily weighted)
            currency_hits = len(CURRENCY_ANY_RE.findall(joined))
            score += currency_hits * 3

            # Strong numeric amount signal (like 12,640.00)
            amount_hits = len(re.findall(r"\b\d{1,3}(?:,\d{3})+(?:\.\d{2})?\b", joined))
            score += amount_hits * 2

            # Qty signal
            qty_hits = len(QTY_INLINE_RE.findall(joined))
            score += qty_hits * 2

            # Part-number-ish tokens (keep your PARTISH_RE)
            part_hits = len(PARTISH_RE.findall(joined))
            score += part_hits * 2

            # discourage blocks full of terms
            score -= min(6, len(LINE_ITEM_JUNK_RE.findall(joined)) // 3)

            # IMPORTANT: lower threshold so we don’t return 0 regions on sparse OCR
            if score > 2:
                scored.append((score, start, end))

    scored.sort(reverse=True, key=lambda x: (x[0], -x[1]))

    regions: List[List[str]] = []
    used: List[Tuple[int, int]] = []
    for score, start, end in scored:
        if any(not (end <= s or start >= e) for s, e in used):
            continue
        regions.append(lines[start:end])
        used.append((start, end))
        if len(regions) >= max_regions:
            break

    # As a last resort, if we still found nothing, return one broad region (top-heavy)
    # so the row assembler gets *a chance* on OCR docs.
    if not regions and n >= 20:
        regions = [lines[: min(n, 260)]]

    return regions

def _assemble_rows_from_lines(lines: List[str]) -> List[str]:
    """
    Assemble multi-line rows. Works on non-table formatted lists.

    Improvements:
    - Accept OCR-spaced part numbers like "MX 400321" and "811 - 710 - 750" for row-start detection.
    - Keep bullets/wrapped lines attached to the current item (do NOT start a new item when already in a row).
    """
    rows: List[str] = []
    cur: List[str] = []

    BULLET_RE = re.compile(r"^\s*[-•*]\s+\S")
    UNIT_QTY_RE = re.compile(r"^\s*\d{1,6}\s*(?:ea|pcs?|set|lot|hr|hrs|day|days)\b", re.I)

    def _norm_for_rowstart(s: str) -> str:
        # "MX 400321" -> "MX400321" at start of line
        t = re.sub(r"^\s*([A-Z]{1,6})\s+(\d{2,12})\b", r"\1\2", s, flags=re.I)
        # "811 - 710 - 750" -> "811-710-750"
        t = re.sub(r"(?<=\w)\s*-\s*(?=\w)", "-", t)
        t = re.sub(r"(?<=\w)\s*/\s*(?=\w)", "/", t)
        return t

    def flush():
        nonlocal cur
        if cur:
            rows.append(_clean_desc(" ".join(cur)))
            cur = []

    for raw in lines:
        ln = _merge_currency_fragments(raw).rstrip()
        if not ln.strip():
            continue
        if _is_backmatter_line(ln):
            flush()
            continue
        if ZERO_VALUE_SERVICE_RE.search(ln):
            continue

        is_bullet = bool(BULLET_RE.match(ln))
        norm = _norm_for_rowstart(ln)

        start_new = False
        if ROW_START_RE.search(norm):
            start_new = True
        elif UNIT_QTY_RE.match(ln):
            start_new = True
        elif is_bullet:
            # bullet lines are almost always description continuations
            start_new = False if cur else True

        if start_new:
            # 🔥 DO NOT split if this looks like a continuation of a part number
            if cur and re.match(r"^[A-Z0-9\-_/\.]{3,}$", cur[-1]):
                cur.append(ln.strip())
            else:
                flush()
                cur.append(ln.strip())
        else:
            if not cur:
                cur.append(ln.strip())
            else:
                cur.append(ln.strip())

    flush()
    return rows

def _parse_rows_to_items(rows: List[str]) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    for r in rows:
        s = r.strip()
        if not s:
            continue
        if TOTALISH_RE.search(s) or _is_backmatter_line(s):
            continue

        qty = _extract_qty_from_text(s)
        # remove leading item index
        s2 = re.sub(r"^\s*(?:[-•*]\s*)?\d{1,4}[.)-]?\s*", "", s)
        desc = _strip_money_and_numbers_for_desc(s2)
        desc = _clean_desc(desc)

        # If we stripped too much, keep a gentler version
        if len(desc) < 3:
            desc = _clean_desc(re.sub(r"^\s*(?:[-•*]\s*)?\d{1,4}[.)-]?\s*", "", s2))
            desc = re.sub(r"\s{2,}", " ", desc).strip()

        if _is_obvious_junk_desc(desc) or _is_probably_heading_or_sentence(desc):
            continue
        if re.fullmatch(r"[\d\W]+", desc):
            continue

        items.append({"desc": desc, "qty": qty})

    # de-dup
    seen = set()
    uniq: List[Dict[str, str]] = []
    for it in items:
        key = (it.get("desc", "").lower()[:100], it.get("qty", ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)
    return uniq

# -----------------------------
# Candidate scoring and main entry
# -----------------------------

def _score_item_set(items: List[Dict[str, str]]) -> float:
    if not items:
        return -1e9
    score = 0.0
    n = len(items)

    # prefer reasonable number of items
    if 1 <= n <= 60:
        score += 4.0
    if n > 120:
        score -= 8.0

    # average description length
    lens = [len((it.get("desc") or "")) for it in items]
    avg = sum(lens) / max(1, len(lens))
    if 8 <= avg <= 120:
        score += 4.0
    if avg < 6:
        score -= 4.0
    if avg > 180:
        score -= 3.0

    # qty presence
    qty_hits = sum(1 for it in items if (it.get("qty") or "").strip())
    score += min(6.0, qty_hits / max(1, n) * 6.0)

    # junk penalty
    junk = sum(1 for it in items if LINE_ITEM_JUNK_RE.search((it.get("desc") or "").lower()))
    score -= min(8.0, junk * 2.0)

    # duplicates penalty
    uniq_desc = { (it.get("desc") or "").lower().strip() for it in items }
    dup_ratio = 1.0 - (len(uniq_desc) / max(1, n))
    score -= dup_ratio * 6.0

    return score

def _extract_total_amount(text: str) -> Optional[str]:
    total_amt: Optional[str] = None
    for m in SUMMARY_TOTAL_RE.finditer(text or ""):
        chunk = m.group(0)
        cm = CURRENCY_RE.search(chunk)
        if cm and not DISCOUNT_LIKE_RE.search(chunk):
            total_amt = clean_text(cm.group(0))
    return total_amt

def _extract_line_items_generic(text: str):
    """
    Vendor-agnostic line-item extraction from plain text (digital or OCR).
    Captures:
      - numbered rows:   "12  1  EA-DB Drop Bottom Slide Tray ..."
      - qty-first rows:  "1  EA-DB Drop Bottom Slide Tray ..."
      - part-first rows: "EA-DB 1 Drop Bottom Slide Tray ..."
      - misc rows:       "Misc. Freight - Estimate Only"
    Does NOT require prices. Stops near totals/terms sections.
    Returns list of {"desc": ..., "qty": ...} to match your existing canonicalization.
    """
    if not text:
        return [], None

    lines = [ln.rstrip() for ln in (text or "").splitlines() if ln.strip()]
    items = []

    # Stop markers (end of table-ish region)
    stop_re = re.compile(
        r"(?i)^\s*(subtotal|total|grand\s+total|tax|balance|terms|conditions|payment|quote\s+total|amount\s+due)\b"
    )

    # Common patterns:
    # 1) itemNo qty rest
    re_num_qty = re.compile(r"^\s*(\d{1,3})\s+(\d{1,4})\s+(.+?)\s*$")
    # 2) qty rest
    re_qty = re.compile(r"^\s*(\d{1,4})\s+(.+?)\s*$")
    # 3) part qty rest  (part codes like ABC-123, A/B, A_12-3 etc.)
    re_part_qty = re.compile(r"^\s*([A-Z0-9]{2,}(?:[-._/][A-Z0-9]{1,})+)\s+(\d{1,4})\s+(.+?)\s*$", re.I)
    # 4) misc rows
    re_misc = re.compile(r"(?i)^\s*misc\.\s+(.+?)\s*$")

    def strip_trailing_price(s: str) -> str:
        # remove a trailing "$1,234.56" or "1,234.56" or "Included" or "N/C"
        s = re.sub(r"\s+\$\s*[\d,]+\.\d{2}\s*$", "", s)
        s = re.sub(r"\s+[\d,]+\.\d{2}\s*$", "", s)
        s = re.sub(r"\s+(included|incl\.?|no\s*charge|n/c)\s*$", "", s, flags=re.I)
        return s.strip()

    # Continuation handling: if next line is indented / bullet-like, append to previous desc
    def looks_like_continuation(ln: str) -> bool:
        return bool(re.match(r"^\s{3,}[-•]?\s*\S", ln)) or bool(re.match(r"^\s*[-•]\s+\S", ln))

    i = 0
    while i < len(lines):
        ln = lines[i]

        if stop_re.search(ln):
            break

        qty = ""
        desc = ""

        m = re_misc.match(ln)
        if m:
            qty = ""
            desc = "Misc. " + m.group(1).strip()
        else:
            m = re_part_qty.match(ln)
            if m:
                part, q, rest = m.group(1), m.group(2), m.group(3)
                qty = q
                desc = (part + " " + rest).strip()
            else:
                m = re_num_qty.match(ln)
                if m:
                    qty = m.group(2)
                    desc = m.group(3).strip()
                else:
                    # qty-first is dangerous (can match addresses etc), so only accept if it "looks item-ish"
                    m = re_qty.match(ln)
                    if m:
                        q, rest = m.group(1), m.group(2).strip()
                        looks_itemish = bool(re.search(r"(?i)\b(misc\.|freight|shipping|part|item|model)\b", rest)) or bool(
                            re.match(r"^[A-Z0-9]{2,}(?:[-._/][A-Z0-9]{1,})+", rest)
                        )
                        if looks_itemish:
                            qty = q
                            desc = rest

        if desc:
            desc = strip_trailing_price(desc)

            # Pull in continuation lines
            j = i + 1
            while j < len(lines) and looks_like_continuation(lines[j]):
                desc = (desc + " " + lines[j].strip()).strip()
                j += 1

            items.append({"desc": desc, "qty": qty})
            i = j
        else:
            i += 1

    return items, None

def harvest_line_items_product_code_stacked(text: str):
    """
    Handles stacked column tables with headers like:
      Product Code
      Product
      Quantity
      Sales Price
      Total Price

    And rows like:
      <code>
      <product>
      <qty>
      USD <price>
      USD <total>
    """
    if not text:
        return [], None

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    joined = " ".join(lines[:200]).lower()

    if "product code" not in joined or "quantity" not in joined or "total price" not in joined:
        return [], None

    items = []
    i = 0

    code_re = re.compile(r"^[A-Z0-9]{1,12}(?:[-_/\.][A-Z0-9]{1,20})+$", re.I)  # looks like a product/part code
    qty_re = re.compile(r"^\d{1,6}(?:\.\d+)?$")

    # scan for a code, then try to read product + qty within the next few lines
    while i < len(lines) - 2:
        if not code_re.match(lines[i]):
            i += 1
            continue

        code = lines[i]
        product = ""
        qty = ""

        # next non-money-ish line = product (best-effort)
        j = i + 1
        while j < len(lines) and (lines[j].upper() in {"USD", "EUR", "CAD"} or CURRENCY_RE.search(lines[j])):
            j += 1
        if j < len(lines):
            product = lines[j]
            j += 1

        # find qty within next ~4 lines
        for k in range(j, min(len(lines), j + 6)):
            if qty_re.match(lines[k]):
                qty = lines[k]
                break

        desc = f"{code} {product}".strip()
        if desc and len(desc) >= 4:
            items.append({"desc": desc, "qty": qty})

        i += 1

    # de-dup
    seen = set()
    uniq = []
    for it in items:
        key = (it["desc"].lower()[:120], it.get("qty", ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)

    return uniq, None

def harvest_line_items_product_code_table(text: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    Handles stacked/vertical tables like:
      Product Code
      Product
      Quantity
      Sales Price
      Total Price
      49-0001
      PSLA 270
      1.00
      USD 115,000.00
      USD 115,000.00
      ...

    Returns [{desc, qty}], total_amt optional.
    """
    if not text:
        return [], None

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 10:
        return [], None

    joined_head = " ".join(lines[:120]).lower()
    header_hit = (
        ("product code" in joined_head)
        and ("quantity" in joined_head)
        and ("total price" in joined_head or "sales price" in joined_head)
    )
    if not header_hit:
        return [], None

    stop_re = re.compile(r"(?i)^\s*(subtotal|grand\s*total|total\b|tax\b|amount\s+due|terms\b|conditions\b)\b")
    code_re = re.compile(r"^[A-Z0-9]{1,10}(?:[-_/\.][A-Z0-9]{1,20})+$", re.I)  # e.g., 49-0001, 3DSPNTBSCCMPL-LIC-ONA
    qty_re = re.compile(r"^\d{1,6}(?:\.\d+)?$")

    def looks_money(ln: str) -> bool:
        return bool(re.search(r"(?i)\bUSD\b|[$€£¥]\s*\d|\b\d{1,3}(?:,\d{3})+(?:\.\d{2})\b", ln))

    # Find where the header block ends (after the last of these labels)
    header_labels = {"product code", "product", "quantity", "sales price", "total price"}
    start_idx = 0
    for i, ln in enumerate(lines[:200]):
        if ln.lower() in header_labels:
            start_idx = i + 1

    items: List[Dict[str, str]] = []
    i = start_idx

    while i < len(lines):
        ln = lines[i]
        if stop_re.search(ln):
            break

        # Expect a code line to start a record
        if not code_re.match(ln):
            i += 1
            continue

        code = ln.strip()
        i += 1

        # Product/description: accumulate until we hit a qty token or stop marker
        desc_parts = []
        while i < len(lines):
            t = lines[i].strip()
            if stop_re.search(t):
                break
            if qty_re.match(t):
                break
            # skip pure currency-only fragments
            if looks_money(t) and len(t) <= 18:
                i += 1
                continue
            desc_parts.append(t)
            i += 1

        qty = ""
        if i < len(lines) and qty_re.match(lines[i].strip()):
            qty = lines[i].strip()
            i += 1

        # Skip price lines (often 2 lines: Sales Price + Total Price, sometimes split)
        skip_budget = 6
        while i < len(lines) and skip_budget > 0:
            if stop_re.search(lines[i]):
                break
            if code_re.match(lines[i]):  # next item
                break
            if looks_money(lines[i]) or lines[i].lower() in header_labels:
                i += 1
                skip_budget -= 1
                continue
            # If it's not money/header and not next code, it's probably continuation description
            break

        desc = " ".join(desc_parts).strip()
        desc = (f"{code} {desc}".strip() if desc else code)

        if desc and len(desc) >= 3:
            items.append({"desc": desc[:240], "qty": qty})

    return items, None

def parse_item_sections(text: str):
    items = []

    pattern = re.compile(
        r"(?im)^\s*Item\s+(\d{1,2}(?:\.\d{2})?)\s+(.+?)\s*$"
    )

    matches = list(pattern.finditer(text or ""))

    for m in matches:
        item_num = m.group(1).strip()
        title = m.group(2).strip()

        if not title:
            continue

        # avoid obvious headers/fragments
        if re.search(r"(?i)\b(page no\.|proposal|technical description)\b", title):
            continue

        items.append({
            "desc": f"Item {item_num} {title}",
            "qty": "1"
        })

    # de-dup
    seen = set()
    uniq = []
    for it in items:
        key = it["desc"].lower()
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)

    return uniq

def parse_inline_price_rows(text: str):
    items = []

    pattern = re.compile(
        r"""(?ix)
        (.+?)                                # description
        \s+
        (?:USD|EUR|\$)?\s*[\d,]+\.\d{2}      # price somewhere
        .*?
        (\d+(?:\.\d+)?)                      # quantity
        .*?
        (?:USD|EUR|\$)?\s*[\d,]+\.\d{2}      # another price
        """,
    )

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        if len(line) < 20:
            continue

        # 🔥 KEY CHANGE: use search instead of match
        m = pattern.search(line)
        if not m:
            continue

        desc = m.group(1).strip()
        qty = m.group(2).strip()

        # clean trailing junk
        desc = re.sub(r"\bUSD\b.*$", "", desc).strip()

        items.append({
            "desc": desc,
            "qty": qty
        })

    return items

def parse_two_line_items(text: str):
    items = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    qty_re = re.compile(r"^\d{1,4}$")
    price_re = re.compile(r"^\$?[\d,]+\.\d{2}$")

    bad_line_re = re.compile(
        r"(?i)\b(product\s*name|quantity|unit\s*price|total\s*amount|"
        r"model\s*and\s*specifications|quotation\s*list|thank you|"
        r"remark|payment|trade\s*term|delivery\s*date|valid)\b"
    )

    buffer = []
    max_buffer = 20
    i = 0

    while i < len(lines):
        ln = lines[i]

        if qty_re.match(ln):
            if (
                i + 2 < len(lines)
                and price_re.match(lines[i + 1])
                and price_re.match(lines[i + 2])
            ):
                qty = ln

                desc_candidates = [
                    x for x in buffer[-10:]
                    if len(x) > 3 and not bad_line_re.search(x)
                ]

                # Prefer the closest useful English/product line
                desc = max(desc_candidates, key=len) if desc_candidates else ""

                if desc:
                    items.append({"desc": desc, "qty": qty})

                buffer = []
                i += 3
                continue

        if not bad_line_re.search(ln):
            buffer.append(ln)
            if len(buffer) > max_buffer:
                buffer.pop(0)

        i += 1

    return items

def extract_numbered_line_items(text: str):
    items = []

    pattern = re.compile(
        r"(?m)^\s*\d+\.\d+\.\d+\.\s+(.*?)\s+\$[\d,]+\.\d{2}",
        re.IGNORECASE
    )

    for m in pattern.finditer(text or ""):
        desc = re.sub(r"\.{3,}.*$", "", m.group(1)).strip()
        desc = re.sub(r"\s+", " ", desc)

        if len(desc) > 5:
            items.append({
                "desc": desc,
                "qty": "1"
            })

    return items, None

def parse_product_description_quantity_table(text: str) -> List[Dict[str, str]]:
    """
    Generic parser for tables with headers like:
    Product | Product Description | Line Item Description | Sales Price | Quantity | Total Price
    """
    if not text:
        return []

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    required_headers = [
        r"\bProduct\b",
        r"\bProduct Description\b",
        r"\bQuantity\b",
        r"\bTotal Price\b",
    ]

    if not all(re.search(h, joined, re.I) for h in required_headers):
        return []

    items = []

    row_re = re.compile(
        r"""(?ix)
        ^
        ([A-Z0-9][A-Za-z0-9\s\-\/]+?)       # product/name
        \s+
        (.*?)                               # middle description text
        \s+
        (?:USD|\$)?\s*[\d,]+\.\d{2}         # sales price
        \s+
        (\d+(?:\.\d+)?)                     # quantity
        \s+
        (?:USD|\$)?\s*[\d,]+\.\d{2}         # discount/total
        """,
        re.I | re.X,
    )

    for ln in lines:
        if re.search(r"(?i)\b(Product Description|Line Item Description|Sales Price|Discount Amount|Total Price)\b", ln):
            continue

        if re.search(r"(?i)\b(Sales Price|Grand Total|Terms and Conditions)\b", ln):
            break

        m = row_re.search(ln)
        if not m:
            continue

        product = clean_text(m.group(1)).strip()
        qty = clean_text(m.group(3)).strip()

        if len(product) < 4:
            continue

        items.append({"desc": product, "qty": qty})

    seen = set()
    out = []
    for it in items:
        key = (it["desc"].lower(), it["qty"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)

    return out

def extract_items_from_text_block(full_text: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    Multi-pass extraction:
      1) Parse table region(s) using header mapping.
      2) Assemble row-like candidates in best-scoring regions.
      3) If still empty, attempt legacy "money-dense" parsing.
    """
    text = full_text or ""
    is_section_based = bool(re.search(r"(?i)\bItem\s+\d{1,2}(?:\.\d{2})?\b", text))
    total_amt = _extract_total_amount(text)

    product_table_items = parse_product_description_quantity_table(text)
    if len(product_table_items) >= 2:
        return product_table_items, total_amt

    # Pre-clean lines
    lines = [ln.rstrip("\n") for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and ln.strip()]
    if not lines:
        return [], total_amt
    
    section_items = parse_item_sections(text)

    # Use section parser only for long proposal-style docs
    if len(section_items) >= 8:
        return section_items, total_amt
    
    inline_items = parse_inline_price_rows(text)

    two_line_items = parse_two_line_items(text)

    # 🔥 Only early return if it's clearly a complete extraction
    if len(inline_items) >= 5 and any(it.get("qty") for it in inline_items):
        return inline_items, total_amt

    if len(two_line_items) >= 5:
        return two_line_items, total_amt

    # 1) Table regions: collect contiguous blocks after header lines
    table_candidates: List[List[Dict[str, str]]] = []
    current_block: List[str] = []
    in_table = False
    table_blocks: List[List[str]] = []

    for raw in lines:
        ln = _merge_currency_fragments(raw).strip()
        if not ln:
            continue

        if _looks_like_header_line(ln):
            # start a new block; flush any prior
            if current_block:
                table_blocks.append(current_block)
                current_block = []
            in_table = True
            # include header line itself so we can map columns
            current_block.append(ln)
            continue

        if in_table:
            if BACKMATTER_BLACKLIST_RE.search(ln.lower()):
                if current_block:
                    table_blocks.append(current_block)
                current_block = []
                in_table = False
                continue
            # stop table if we hit a very "terms" line and we already have content
            if LINE_ITEM_JUNK_RE.search(ln.lower()) and len(current_block) > 6:
                table_blocks.append(current_block)
                current_block = []
                in_table = False
                continue
            current_block.append(ln)

    if current_block:
        table_blocks.append(current_block)

    for blk in table_blocks:
        parsed = _parse_table_region(blk)
        if parsed:
            table_candidates.append(parsed)

    # 2) Region-based row assembly fallback
    fallback_candidates: List[List[Dict[str, str]]] = []
    regions = _iter_candidate_regions(lines) or [lines]  # <-- IMPORTANT: whole-doc fallback
    for reg in regions:
        rows = _assemble_rows_from_lines(reg)
        items = _parse_rows_to_items(rows)
        if items:
            fallback_candidates.append(items)

    # 3) Legacy money-dense parse (very conservative)
    legacy_items: List[Dict[str, str]] = []
    joined = "\n".join(lines[:2000])
    if len(CURRENCY_ANY_RE.findall(joined)) >= 5 and len(lines) >= 8:
        # Keep legacy behavior but re-use our row parser
        rows = _assemble_rows_from_lines(lines[:2000])
        legacy_items = _parse_rows_to_items(rows)

    # Pick best set by score
    vertical_items = _parse_vertical_column_table(lines)
    product_code_items, _ = harvest_line_items_product_code_table(text)
    multiheader_items = _parse_multiheader_table_items(lines)
    stacked_items = _parse_stacked_header_items(lines)

    candidates = (
        ([vertical_items] if vertical_items else [])   # 🔥 MOVE TO TOP
        + ([inline_items] if inline_items else [])
        + ([two_line_items] if two_line_items else [])
        + ([product_code_items] if product_code_items else [])
        + table_candidates
        + fallback_candidates
        + ([legacy_items] if legacy_items else [])
        + ([stacked_items] if stacked_items else [])
        + ([multiheader_items] if multiheader_items else [])
    )

    if not candidates:
        return [], total_amt
    
    prod_code_items, _ = harvest_line_items_product_code_stacked(text)
    if prod_code_items:
        candidates.append(prod_code_items)

    def _combined_score(items):
        quality = _score_item_set(items)
        n = len(items)

        qty_rate = sum(1 for it in items if (it.get("qty") or "").strip()) / max(1, n)
        part_rate = sum(1 for it in items if _part_re.search(it.get("desc", ""))) / max(1, n)

        # 🔥 NEW: reward part numbers when present
        part_bonus = part_rate * 2.5

        # 🔥 NEW: penalize sets with ZERO part numbers IF better option exists
        if part_rate == 0 and qty_rate >= 0.8:
            quality -= 0.4

        # Only reward count if quality is already good
        count_bonus = 0.0
        if quality >= 0.7:
            count_bonus = min(n * 0.1, 1.5)

        # Penalize huge noisy sets
        if n > 50:
            count_bonus -= 3.0

        return quality + part_bonus + count_bonus

    best = max(candidates, key=_combined_score)
    return best, total_amt

_money_re = re.compile(r"(?i)\b(?:usd|eur|gbp|cad)?\s*\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})?\b")
_int_re = re.compile(r"^\s*\d+\s*$")
_part_re = re.compile(
    r"(?i)\b("
    r"[A-Z]{2,}\d{2,}[A-Z0-9]*"
    r"|[A-Z0-9]{2,}(?:[-_/\.][A-Z0-9]{1,})+"
    r"|\d{2,}(?:-\d{2,}){1,6}"
    r")\b"
)

def score_line_items_quality(items: List[Dict[str, Any]]) -> Tuple[float, Dict[str, float]]:
    """
    Returns (score 0..1, breakdown).
    Higher scores mean the row set looks more like real line items.
    """

    if not items:
        return 0.0, {"rows": 0}

    rows = len(items)
    hits_part = 0
    hits_desc = 0
    hits_qty = 0
    hits_price = 0
    strong_rows = 0

    desc_part_re = re.compile(
        r"(?i)\b("
        r"[A-Z0-9]{2,}(?:[-_/\.][A-Z0-9]{1,})+"
        r"|[A-Z]{1,6}\d{2,12}"
        r"|\d{2,}(?:-\d{2,}){1,6}"
        r")\b"
    )

    numeric_qty_re = re.compile(r"^\s*\d{1,6}(?:\.\d+)?\s*$")
    money_like_re = re.compile(r"(?i)(?:usd|eur|gbp|cad)?\s*[$€£¥]?\s*\d[\d,]*(?:\.\d{2})?\b")

    for it in items:
        part = str(
            it.get("part_number") or
            it.get("Part Number") or
            it.get("Part") or
            ""
        ).strip()

        desc = str(
            it.get("Item") or
            it.get("item") or
            it.get("description") or
            it.get("Description") or
            it.get("desc") or
            it.get("Desc") or
            ""
        ).strip()

        qty = str(
            it.get("Quantity") or
            it.get("Qty") or
            it.get("QTY") or
            it.get("quantity") or
            it.get("qty") or
            ""
        ).strip()

        up = str(
            it.get("unit_price") or
            it.get("Unit Price") or
            it.get("UnitPrice") or
            ""
        ).strip()

        ext = str(
            it.get("ext_price") or
            it.get("Ext Price") or
            it.get("Extended Price") or
            it.get("Extended") or
            it.get("amount") or
            it.get("Amount") or
            ""
        ).strip()

        has_part = False
        if part and _part_re.search(part):
            has_part = True
        elif desc and desc_part_re.search(desc):
            has_part = True

        has_desc = bool(desc and len(desc) >= 6 and not _is_probably_heading_or_sentence(desc))
        has_qty = bool(qty and numeric_qty_re.search(qty))
        has_price = bool((up and money_like_re.search(up)) or (ext and money_like_re.search(ext)))

        if has_part:
            hits_part += 1
        if has_desc:
            hits_desc += 1
        if has_qty:
            hits_qty += 1
        if has_price:
            hits_price += 1

        signals = sum([has_part, has_desc, has_qty, has_price])
        if signals >= 3:
            strong_rows += 1

    part_rate = hits_part / rows
    desc_rate = hits_desc / rows
    qty_rate = hits_qty / rows
    price_rate = hits_price / rows
    strong_row_rate = strong_rows / rows

    score = (
        0.30 * part_rate +      # ↑ increase
        0.30 * desc_rate +
        0.30 * qty_rate +       # ↑ increase
        0.05 * price_rate +
        0.05 * strong_row_rate
    )

    # Hard reject weak sets that only look like descriptions/prose
    if qty_rate < 0.20 and part_rate < 0.20:
        score = 0.0

    return float(score), {
        "rows": rows,
        "part_rate": part_rate,
        "desc_rate": desc_rate,
        "qty_rate": qty_rate,
        "price_rate": price_rate,
        "strong_row_rate": strong_row_rate,
    }

def harvest_line_items_regex_fallback(full_text: str) -> List[Dict[str, str]]:
    """
    Generic fallback for quote tables where rows are split across lines like:

      1.1 MODEL
      Description line 1
      Description line 2
      PART.NUMBER  QTY  UNIT_PRICE  TOTAL_PRICE

    Returns [{"desc": "...", "qty": "..."}]
    """
    if not full_text:
        return []

    lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]
    items: List[Dict[str, str]] = []

    model_line_re = re.compile(r"^\d+(?:\.\d+)+\s+([A-Z0-9][A-Z0-9\-_/\.]{2,})\b\s*$", re.I)

    part_qty_price_re = re.compile(
        r"""(?ix)
        ^
        ([A-Z0-9]{2,}(?:[-_/\.][A-Z0-9]{1,})+|\d{3,}(?:\.\d{2,})+)
        \s+
        (\d{1,6}(?:\.\d+)?)
        \s+
        [\d,]+\.\d{2}
        \s+
        [\d,]+\.\d{2}
        $
        """
    )

    stop_re = re.compile(
        r"(?i)\b(total\s+net\s+price|terms|conditions|payment|offer validity|tax)\b"
    )

    i = 0
    while i < len(lines):
        m = model_line_re.match(lines[i])
        if not m:
            i += 1
            continue

        model = m.group(1).strip()
        desc_parts = []
        qty = ""

        j = i + 1
        while j < len(lines):
            ln = lines[j].strip()

            if stop_re.search(ln):
                break

            # Next item starts
            if model_line_re.match(ln):
                break

            # Final row line with part number, qty, unit price, total price
            pm = part_qty_price_re.match(ln)
            if pm:
                qty = pm.group(2).strip()
                j += 1
                break

            # Skip operational junk
            if re.search(r"(?i)\b(delivery time|warranty item)\b", ln):
                j += 1
                continue

            # Keep description lines
            if ln and not re.fullmatch(r"\d{1,6}", ln):
                desc_parts.append(ln)

            j += 1

        desc = " ".join([model] + desc_parts).strip()
        desc = re.sub(r"\s{2,}", " ", desc)

        if desc and qty:
            items.append({"desc": desc, "qty": qty})

        i = max(j, i + 1)

    # de-dup
    seen = set()
    out = []
    for it in items:
        key = (it["desc"].lower(), it["qty"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)

    return out

def harvest_line_items_part_based(text: str) -> List[Dict[str, str]]:
    """
    Generic fallback for rows shaped like:

      1.1 MODEL
      description lines...
      PART.NUMBER QTY UNIT_PRICE TOTAL_PRICE

    Does not stop on terms/conditions before an item table has started.
    """
    if not text:
        return []

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    items: List[Dict[str, str]] = []

    model_re = re.compile(
        r"""(?ix)
        ^
        \d+(?:\.\d+)+        # item number (1.1, 1.2)
        \s+
        ([A-Z0-9\-_/\.]{2,}) # model
        (?:\s+(.*))?         # OPTIONAL rest of line (description)
        $
        """
    )

    part_qty_price_re = re.compile(
        r"""(?ix)
        ^
        (\d{3,}(?:\.\d{2,}){1,}|[A-Z0-9]{2,}(?:[-_/\.][A-Z0-9]{1,})+)
        \s+
        (\d{1,6})
        \s+
        [\d,]+\.\d{2}
        \s+
        [\d,]+\.\d{2}
        \s*$
        """
    )

    hard_stop_re = re.compile(
        r"(?i)\b(total\s+net\s+price|subtotal|grand\s+total|offer validity)\b"
    )

    junk_re = re.compile(r"(?i)\b(delivery time|lead time|warranty item|validity)\b")

    cur_model = ""
    cur_desc_parts: List[str] = []
    table_started = False

    for ln in lines:
        m_model = model_re.match(ln)

        if m_model:
            table_started = True
            cur_model = m_model.group(1).strip()
            extra = (m_model.group(2) or "").strip()
            cur_desc_parts = [extra] if extra else []
            continue

        # Only stop AFTER we have actually entered an item table
        if table_started and hard_stop_re.search(ln):
            break

        if not table_started:
            continue

        m_part = part_qty_price_re.match(ln)
        if m_part:
            qty = m_part.group(2).strip()
            desc = " ".join(([cur_model] if cur_model else []) + cur_desc_parts).strip()
            desc = re.sub(r"\s{2,}", " ", desc)

            if desc and not junk_re.search(desc):
                items.append({"desc": desc, "qty": qty})

            cur_model = ""
            cur_desc_parts = []
            continue

        if cur_model:
            if junk_re.search(ln):
                continue
            if not re.fullmatch(r"\d{1,6}", ln):
                cur_desc_parts.append(ln)

    seen = set()
    out = []
    for it in items:
        key = (it["desc"].lower(), it["qty"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)

    return out

def harvest_line_items_table_first(full_text: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    Backwards-compatible entrypoint used by pipeline.py.
    Returns a de-duplicated list of {desc, qty} and an optional total amount.
    """
    # Generic parser for rows like:
    # 1 P0005755 1 pc(s) Bode 100 - Vector Network Analyzer 6,390.00 6,390.00
    # 2 ABC-123 4 ea Some Product Description 125.00 500.00
    structured_items = []

    structured_row_re = re.compile(
        r"""(?ix)
        ^\s*
        \d{1,4}
        \s+
        ([A-Z0-9][A-Z0-9\-_/\.]{2,})
        \s+
        (\d+(?:\.\d+)?)
        \s+
        (?:pc\(s\)|pcs?|ea|each|set|lot|unit|units)?
        \s+
        (.+?)
        \s+
        (?:USD\s*)?[\d,]+\.\d{2}
        (?:\s+(?:USD\s*)?[\d,]+\.\d{2})?
        (?:\s+.*)?$
        """,
        re.IGNORECASE | re.VERBOSE,
    )

    for line in (full_text or "").splitlines():
        m = structured_row_re.match(line.strip())
        if not m:
            continue

        part = m.group(1).strip()
        qty = m.group(2).strip()
        desc = m.group(3).strip()

        structured_items.append({
            "desc": f"{part} {desc}",
            "qty": qty,
        })

    if structured_items:
        return structured_items, None

    items, total_amt = extract_items_from_text_block(full_text)

    # final cleanup: remove obvious junk & normalize qty
    cleaned: List[Dict[str, str]] = []
    for it in items or []:
        desc = _clean_desc(it.get("desc") or "")
        qty = _normalize_qty_token(it.get("qty") or "")

        # Only drop "junk" rows if they ALSO have no quantity.
        # OCR tables often produce short/coded descriptions that would otherwise be filtered out.
        if (_is_obvious_junk_desc(desc) or _is_probably_heading_or_sentence(desc)) and not qty:
            continue

        cleaned.append({"desc": desc, "qty": qty})

    # de-dup again after cleanup
    seen = set()
    uniq: List[Dict[str, str]] = []
    for it in cleaned:
        key = (it.get("desc", "").lower()[:100], it.get("qty", ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)

    return uniq, total_amt

def clean_line_items(canon_items, log, name):
    """
    Clean extracted line items without over-filtering valid industrial parts.
    Goal:
    - Keep real extracted rows
    - Remove obvious junk/footer/header rows
    - Preserve product codes like HR-C5N, MD-AD-3D, OP-99025
    """
    cleaned = []

    junk_re = re.compile(
        r"(?i)\b("
        r"quote\s+date|terms\s+and\s+conditions|subtotal|grand\s+total|"
        r"total\s+quotation|sales\s+tax|tax\s+amount|payment\s+terms|net\s*\d+|"
        r"customer:|enduser:|po\s*box|page\s+\d+|thank\s+you|"
        r"shipping\s+terms|expiry\s+date|shipped\s+by|"
        r"this\s+quotation|contract\s+shall|general\s+terms|"
        r"receipt\s+date\s+of\s+the\s+order|otherwise\s+indicated|"
        r"normally\s+within|prepayment|"
        r"product\s+details|delivery\s+includes"
        r")\b"
    )

    code_re = re.compile(
        r"(?i)\b("
        r"[A-Z]{1,8}\d{2,12}[A-Z0-9]*"
        r"|[A-Z0-9]{2,}(?:[-_/\.][A-Z0-9]{1,})+"
        r"|\d{2,}(?:-\d{2,}){1,6}"
        r")\b"
    )

    addr_re = re.compile(
        r"(?i)\b\d{1,5}\s+\w+.*\b(street|st|road|rd|ave|avenue|blvd|drive|dr)\b"
        r"|\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b"
    )

    for it in canon_items or []:
        item = (
            it.get("Item")
            or it.get("desc")
            or it.get("Description")
            or ""
        ).strip()

        qty = (
            it.get("Quantity")
            or it.get("qty")
            or it.get("Qty")
            or ""
        ).strip()

        if not item:
            continue

        item = re.sub(r"\s*-\s*", "-", item)
        item = re.sub(r"\s*/\s*", "/", item)
        item = re.sub(r"\s{2,}", " ", item).strip(" -|•*")

        if not item:
            continue

        low = item.lower()

        has_code = bool(code_re.search(item))
        has_qty = bool(qty)
        letters = sum(ch.isalpha() for ch in item)

        # Drop plain headers
        if low in {"description", "summary", "conditions", "product details"}:
            continue

        # Drop company/address/contact rows unless they are real item rows with qty/code
        if re.search(r"(?i)\b(corporation|inc\.?|llc|ltd\.?|united states|phone|e-mail|email)\b", item):
            if not has_qty and not has_code:
                continue

        # Drop delivery/payment/terms paragraphs
        if re.search(
            r"(?i)\b(normally within|receipt date of the order|otherwise indicated|"
            r"prepayment|terms below|deemed concluded|non-binding|general terms)\b",
            item
        ):
            continue

        if "page_break" in low or "pagebreak" in low:
            continue

        # Drop obvious junk unless it contains a real product code
        if junk_re.search(item) and not (has_code or has_qty):
            continue

        # Drop address-looking rows unless they contain a product code
        if addr_re.search(item) and not has_code:
            continue

        # Drop money-only or number-only rows
        if re.fullmatch(r"(?i)(usd|eur|cad)?\s*[$€£¥]?\s*[\d,]+(?:\.\d{2})?", item):
            continue

        # Require either a product code, a qty, or enough text to be meaningful
        if not has_code and not has_qty and letters < 4:
            continue

        # Avoid giant paragraphs
        if len(item) > 240:
            item = item[:240].rstrip()

        cleaned.append({
            "Item": item,
            "Quantity": qty,
        })

    # De-dup preserve order
    seen = set()
    deduped = []
    for row in cleaned:
        key = (row["Item"].lower(), row.get("Quantity", ""))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)

    if log:
        log.info(f"[{name}] line_items cleaned: {len(canon_items or [])} -> {len(deduped)}")

    return deduped