# extractor/pipeline.py
from __future__ import annotations

from logging import log
import os
import time
import json
import re
from typing import Optional, Tuple, Any

import fitz

from .text_extract import extract_text_any
from .line_items import (
    harvest_line_items_table_first,
    extract_items_from_text_block,
    extract_numbered_line_items,
    score_line_items_quality,
    harvest_line_items_itemqty_table,
    harvest_line_items_itemqty_blocks,
    clean_line_items,
    harvest_line_items_regex_fallback,
    harvest_line_items_part_based,
)
from .heuristics import (
    harvest_supplier_sales_rep,
    harvest_requester,
    harvest_customer,
    make_hints_block,
    harvest_quote_from_text,
    harvest_incoterms_code,
    harvest_ship_together,
    normalize_cost_loose,
    resolve_supplier_from_text,
    extract_contact_email,
    guess_from_filename,
    harvest_site,
)
from .top_level_extractors import collect_top_level_candidates, pick_top_level_fields, _looks_like_supplier
from .candidate_utils import build_meta_block
from .llama_snapper import send_to_model_llama
from .validation import force_po_empty, validate_doc_or_raise
from .utils import atomic_write_json

from .translate_json import (
    json_contains_non_english,
    collect_translatables,
    set_by_path,
    Translator,
)

from .field_resolver import (
    pick_supplier_name,
    pick_sales_rep_email,
    pick_requester_email,
)

from extractor.debug_dump import dump_extraction_debug

_TRANSLATOR = None

PERSON_COMMA_RE = re.compile(
    r"[A-Z][A-Z'`.\-]+,\s*[A-Z][A-Z'`.\-]+(?:\s+\([A-Z]+\))?"
)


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


APP_ENV = os.getenv("APP_ENV", "dev").strip().lower()
IS_PROD = APP_ENV in {"prod", "production"}
IS_DEV = not IS_PROD

USE_LLM = _env_bool("USE_LLM", False if IS_DEV else True)
FORCE_LLM = _env_bool("FORCE_LLM", False)
LLAMA_MAX_TIME_SEC = _env_int("LLAMA_MAX_TIME_SEC", 120 if IS_DEV else 300)


class StageTimer:
    def __init__(self):
        self.marks = {}
        self.last = time.time()

    def mark(self, name, log=None):
        now = time.time()
        delta = now - self.last
        self.marks[name] = delta
        if log:
            log.info(f"[TIMER] {name}: {delta:.3f}s")
        self.last = now

    def summary(self, log=None):
        total = sum(self.marks.values())
        if log:
            log.info("[TIMER] ---- Stage Breakdown ----")
            for k, v in self.marks.items():
                log.info(f"[TIMER] {k:25s} {v:.3f}s")
            log.info(f"[TIMER] TOTAL: {total:.3f}s")
        return total


def get_translator():
    global _TRANSLATOR
    if _TRANSLATOR is not None:
        return _TRANSLATOR
    _TRANSLATOR = Translator(
        engine="nllb",
        model_name="facebook/nllb-200-distilled-600M",
        target_lang="eng_Latn",
    )
    return _TRANSLATOR


def save_json_sidecar(file_path: str, data: dict, log, *, display_name: Optional[str] = None):
    base_name = os.path.splitext(os.path.basename(display_name or file_path))[0]
    out_path = os.path.join(os.path.dirname(file_path), f"{base_name}_extracted.json")
    try:
        atomic_write_json(out_path, data)
        log.info(f"Saved JSON: {out_path}")
    except Exception as e:
        log.error(f"Could not save JSON for {file_path}: {e}")


def _pdf_digital_text(pdf_path: str, max_pages: int = 50) -> str:
    doc = fitz.open(pdf_path)
    try:
        n = min(len(doc), max_pages)
        parts = []
        for i in range(n):
            t = doc[i].get_text("text") or ""
            t = "\n".join(ln for ln in t.splitlines() if ln.strip())
            if t.strip():
                parts.append(t)
        return "\n\n<<PAGE_BREAK>>\n\n".join(parts)
    finally:
        doc.close()


def _best_numeric_quote_candidate(top_field_candidates: dict[str, Any], body_only: str) -> str:
    pool = top_field_candidates.get("Quote Number") or []
    ranked = []

    for cand in pool:
        if hasattr(cand, "value"):
            raw_value = str(getattr(cand, "value", "") or "").strip()
            method = str(getattr(cand, "method", "") or "")
            conf = float(getattr(cand, "confidence", 0.0) or 0.0)
        elif isinstance(cand, dict):
            raw_value = str(cand.get("value") or "").strip()
            method = str(cand.get("method") or "")
            conf = float(cand.get("confidence") or 0.0)
        else:
            continue

        if not raw_value:
            continue

        digits = re.findall(r"\d{6,}", raw_value)
        if not digits:
            continue

        number = digits[0]
        score = conf

        if raw_value == number:
            score += 0.40

        if method == "quote_regex":
            score += 0.25
        elif method == "filename_guess":
            score += 0.05
        elif method == "anchored_same_line":
            if len(raw_value) > len(number) + 8:
                score -= 0.20

        if number and number in (body_only or ""):
            score += 0.10

        ranked.append((score, number, raw_value, method))

    if not ranked:
        return ""

    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked[0][1]

def _is_weak_supplier_value(value: str) -> bool:
    v = (value or "").strip()

    if not v:
        return True
    
    # Reject hallucinated/generic sentence values
    if re.search(r"(?i)\b(the following|list of|countries of the world|located at)\b", v):
        return True

    # Reject sentence-like supplier values
    if len(v.split()) >= 5 and re.search(r"(?i)\b(is|are|was|were|located|provided|includes?)\b", v):
        return True
    
    # Reject person names (Paul Savage) BUT allow real companies
    if (
        re.fullmatch(r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2}", v)
        and "," not in v
        and "-" not in v
        and not re.search(r"(?i)\b(inc|corp|llc|ltd|company|co)\b", v)
    ):
        return True
    
    if PERSON_COMMA_RE.fullmatch(v):
        return True

    # Reject very short or acronym-like values (EXT DS, ABC, XYZ CORP-lite junk)
    if len(v) <= 6:
        # allow real company suffixes
        if not re.search(r"(?i)\b(inc|corp|llc|ltd|company|co)\b", v):
            return True

    # Reject ALL CAPS short phrases (EXT DS, ABC TECH)
    if v.isupper() and len(v.split()) <= 3:
        return True

    if "@" in v:
        return True

    if re.search(r"(?i)^to\s*:", v):
        return True

    if re.search(r"\d{3}[-.\s]?\d{3}[-.\s]?\d{4}", v):
        return True

    # Reject sentence/spec/control lines being mistaken as companies
    if re.search(
        r"(?i)\b("
        r"is\s+provided|provided\s+standard|includes?|consists?|"
        r"controls?|fixtures?|wired|standards?|enclosures?|"
        r"plc|motor|drive|cabinet|assembly|system|equipment"
        r")\b",
        v,
    ):
        # Allow real company names with suffixes
        if not re.search(r"(?i)\b(inc\.?|corp\.?|corporation|llc|l\.l\.c\.|ltd\.?|co\.?|company)\b", v):
            return True

    if len(v.split()) > 7:
        return True

    letters = re.sub(r"[^A-Za-z]", "", v)
    if len(letters) <= 4 and not re.search(r"(?i)\b(inc|corp|llc|ltd|company|co)\b", v):
        return True

    return False


def _normalize_supplier_name(value: str) -> str:
    v = (value or "").strip()

    # Convert domain-style company guesses like emicorp -> Emi Corp
    if re.fullmatch(r"(?i)[a-z]+corp", v):
        return re.sub(r"(?i)corp$", " Corp", v).title()

    # domain/company guess cleanup: carbon3d -> Carbon 3D, emicorp -> Emicorp
    v = re.sub(r"([A-Za-z]+)(\d+[A-Za-z]*)$", r"\1 \2", v)

    words = []
    for w in v.split():
        if len(w) <= 3 and w.isalpha():
            words.append(w.upper())
        elif any(ch.isdigit() for ch in w):
            words.append(w.upper())
        else:
            words.append(w.capitalize())

    return " ".join(words).strip()

def _finalize_sales_rep(data: dict, body_only: str) -> None:
    rep = harvest_supplier_sales_rep(body_only)

    bad_rep_re = re.compile(
        r"(?i)\b("
        r"misc\.?\s*charges|shipping|handling|tax|total|subtotal|"
        r"customer\s*service|customer\s*service\s*dept|dept\.?|department|"
        r"quoted\s*to|attn|fax|tel|ext|email|reference|quotation|quote|"
        r"terms|delivery|page|change"
        r")\b"
    )

    def looks_valid_name(s: str) -> bool:
        s = (s or "").strip()
        if not s:
            return False
        if bad_rep_re.search(s):
            return False
        if PERSON_COMMA_RE.fullmatch(s):
            return True
        if re.fullmatch(r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}", s):
            return True
        return False

    if looks_valid_name(rep):
        rep = re.sub(r",.*$", "", rep).strip()
        data["Supplier Sales Rep"] = rep
        return

    cand = (data.get("Supplier Sales Rep") or "").strip()
    if looks_valid_name(cand):
        cand = re.sub(r",.*$", "", cand).strip()
        data["Supplier Sales Rep"] = cand
        return

    data["Supplier Sales Rep"] = ""


def process_one(file_path: str, log, display_name: Optional[str] = None) -> Tuple[Optional[dict], Optional[Tuple[str, str]]]:
    debug = {}
    data = None
    name = os.path.basename(display_name or file_path)
    start = time.time()
    timer = StageTimer()

    t0 = time.time()

    def _stage(stage: str):
        now = time.time()
        delta = now - _stage.last
        total = now - t0
        log.info(f"[TIMER] {name} | {stage}: +{delta:.3f}s (total {total:.3f}s)")
        _stage.last = now

    _stage.last = time.time()

    try:
        extracted_text = extract_text_any(file_path, log)
        log.info(f"[{name}] extracted_text length={len(extracted_text or '')}")
        _stage("text_extraction_done")
        timer.mark("text_extraction", log)

        lines = extracted_text.splitlines()
        body_only = "\n".join(lines[1:]).strip() if len(lines) > 1 else extracted_text.strip()

        if not body_only or len(body_only) < 50:
            log.warning(f"[{name}] Weak body_only — forcing full extracted_text usage")
            body_only = (extracted_text or "").strip()

        log.info(f"[{name}] body_only length={len(body_only)}")

        if len(body_only) < 100:
            log.warning(f"[{name}] Weak extraction — likely OCR output is small or noisy")

        if not body_only:
            log.error(f"[{name}] extraction extremely weak — continuing anyway (no early exit)")
            body_only = extracted_text or ""

        incoterm_code = harvest_incoterms_code(body_only) or ""
        ext = os.path.splitext(file_path)[1].lower()

        items_raw, total_amt = [], None

        if ext == ".pdf":
            a_items, a_total = harvest_line_items_table_first(extracted_text)
            b_items, b_total = extract_items_from_text_block(extracted_text)

            digital_text = _pdf_digital_text(file_path)
            c_items, c_total = extract_items_from_text_block(digital_text)
            d_items, d_total = harvest_line_items_table_first(digital_text)
            e_items, e_total = harvest_line_items_itemqty_table(extracted_text)
            f_items, f_total = harvest_line_items_itemqty_table(digital_text)
            g_items, g_total = harvest_line_items_itemqty_blocks(digital_text)
            h_items = harvest_line_items_regex_fallback(digital_text)
            k_items = harvest_line_items_part_based(digital_text)
            i_items, i_total = extract_numbered_line_items(extracted_text)
            j_items, j_total = extract_numbered_line_items(digital_text)

            def _to_canonical(items):
                out = []
                for it in (items or []):
                    desc = (it.get("desc") or "").strip()
                    qty = (it.get("qty") or "").strip()
                    if desc:
                        out.append({"Item": desc, "Quantity": qty})
                return out

            cands = [
                ("numbered_list_ocr", i_items, i_total),
                ("numbered_list_digital", j_items, j_total),
                ("table_first_ocr", a_items, a_total),
                ("textblock_ocr", b_items, b_total),
                ("textblock_digital", c_items, c_total),
                ("table_first_digital", d_items, d_total),
                ("itemqty_table_ocr", e_items, e_total),
                ("itemqty_table_digital", f_items, f_total),
                ("itemqty_blocks_digital", g_items, g_total),
                ("regex_fallback_digital", h_items, None if not h_items else "HAS_ITEMS"),
                ("part_based_fallback", k_items, None if not k_items else "HAS_ITEMS"),
            ]

            best = ("table_first_ocr", a_items, a_total, -1.0, 0)
            for label, its, tot in cands:
                canon = _to_canonical(its)
                s, dbg = score_line_items_quality(canon)

                # 🔥 HARD BOOST for regex fallback when it finds real rows
                if label == "regex_fallback_digital" and len(canon) >= 2:
                    s += 2.0

                # 🔥 ADD THIS BLOCK
                part_rate = dbg.get("part_rate", 0.0)
                qty_rate = dbg.get("qty_rate", 0.0)

                # Strong boost if part numbers exist
                if part_rate > 0:
                    s += part_rate * 1.5

                # Penalize "fake tables" (qty but no parts)
                if part_rate == 0 and qty_rate > 0.8:
                    s -= 0.5

                looks_itemish = (
                    (dbg.get("part_rate", 0.0) > 0.0)
                    or (dbg.get("qty_rate", 0.0) > 0.0)
                    or (dbg.get("price_rate", 0.0) > 0.0)
                )
                if label.startswith("numbered_list") and len(canon) >= 2:
                    s += 0.35
                if label == "table_first_digital" and looks_itemish and dbg.get("part_rate", 0) > 0:
                    s += 0.25
                elif label == "textblock_digital" and looks_itemish:
                    s += 0.10
                elif label == "table_first_ocr":
                    s += 0.04

                if "table_first" in label:
                    s += 0.05

                n = len(canon)
                log.info(f"[{name}] LI cand={label} n={n} score={s:.2f} dbg={dbg}")
                if (s > best[3]) or (abs(s - best[3]) < 1e-6 and n > best[4]):
                    best = (label, its, tot, s, n)

            chosen_label, items_raw, total_amt, best_score, best_n = best

            log.info(
                f"[{name}] item candidates: "
                f"table_first_ocr={len(a_items or [])}, "
                f"textblock_ocr={len(b_items or [])}, "
                f"textblock_digital={len(c_items or [])}, "
                f"table_first_digital={len(d_items or [])} "
                f"-> chosen={chosen_label} n={best_n} score={best_score:.2f}"
            )
        else:
            items_raw, total_amt = extract_items_from_text_block(extracted_text)

        canonical_line_items = [
            {"Item": (it.get("desc") or "").strip(), "Quantity": (it.get("qty") or "").strip()}
            for it in (items_raw or [])
            if (it.get("desc") or "").strip()
        ]

        canonical_line_items = clean_line_items(canonical_line_items, log, name)

        log.info(f"[{name}] items_raw={len(items_raw or [])} canonical_line_items={len(canonical_line_items)}")
        _stage("line_items_done")
        timer.mark("line_item_extraction", log)

        LINEITEMS_GOOD_THRESHOLD = float(os.environ.get("LINEITEMS_GOOD_THRESHOLD", "0.72"))
        canon_score, canon_dbg = score_line_items_quality(canonical_line_items)
        log.info(f"[{name}] canonical_line_items score={canon_score:.2f} dbg={canon_dbg}")

        top_field_candidates = collect_top_level_candidates(
            body_only,
            extracted_text,
            file_path,
            display_name=display_name,
        )
        top_field_values = pick_top_level_fields(
            body_only,
            extracted_text,
            file_path,
            display_name=display_name,
        )

        site_value = harvest_site(body_only)

        meta_hints = {
            "Quote Number": top_field_values.get("Quote Number", "") or "",
            "Date": top_field_values.get("Date", "") or "",
            "Supplier": top_field_values.get("Supplier", "") or "",
            "Supplier Sales Rep": top_field_values.get("Supplier Sales Rep", "") or "",
            "Customer": top_field_values.get("Customer", "") or "",
            "Requester": top_field_values.get("Requester", "") or "",
            "BU": "",
            "Site": site_value or top_field_values.get("Site", "") or "",
            "Cost": top_field_values.get("Cost", "") or "",
            "Ship Date": top_field_values.get("Ship Date", "") or "",
        }

        customer_hint = (meta_hints.get("Customer") or "").strip()

        if not (meta_hints.get("Supplier") or "").strip():
            pick = pick_supplier_name(body_only, extracted_text, customer_name=customer_hint)
            if pick and pick.value:
                meta_hints["Supplier"] = pick.value

        if not (meta_hints.get("Supplier Sales Rep") or "").strip():
            pick = pick_sales_rep_email(body_only, extracted_text, customer_name=customer_hint)
            if pick and pick.value:
                meta_hints["Supplier Sales Rep"] = pick.value

        if not (meta_hints.get("Requester") or "").strip():
            pick = pick_requester_email(body_only, extracted_text, customer_name=customer_hint)
            if pick and pick.value:
                meta_hints["Requester"] = pick.value

        debug = {}
        debug["top_field_candidates"] = build_meta_block(top_field_candidates)
        debug["deterministic_customer_hint"] = customer_hint
        debug["deterministic_meta_hints"] = {
            k: meta_hints.get(k, "")
            for k in [
                "Quote Number",
                "Date",
                "Supplier",
                "Supplier Sales Rep",
                "Requester",
                "Customer",
                "Cost",
                "Ship Date",
            ]
        }

        # 🔥 PRIORITY 0: Header extraction (TOP of document)
        def extract_header_supplier(text: str) -> Optional[str]:
            lines = text.splitlines()

            # General fallback: infer supplier from company email/domain in top/footer text
            for s in lines[:80]:
                m = re.search(r"(?i)\b[A-Z0-9._%+-]+@([A-Z0-9.-]+)\.com\b", s)
                if not m:
                    continue

                domain = m.group(1).lower()

                if domain in {"te", "gmail", "yahoo", "hotmail", "outlook"}:
                    continue

                domain = domain.replace("www.", "")
                domain = re.sub(r"[^a-z0-9]", " ", domain).strip()

                if domain:
                    return domain.title()

            for ln in lines[:60]:  # only top of doc
                s = ln.strip()

                if not s:
                    continue

                # Skip TE (customer)
                if re.search(r"(?i)TE\s+Connectivity", s):
                    continue

                # Strong company signal
                if re.search(r"(?i)\b(inc|llc|corp|corporation|ltd|company|co\.)\b", s):
                    m = re.search(r"(?i)^(.+?\b(?:inc\.?|llc|l\.l\.c\.|corp\.?|corporation|ltd\.?|company|co\.?))\b", s)
                    if m:
                        return m.group(1).strip(" ,;-")[:80]
                    return s[:80]

                # Accept ALL CAPS company names
                if s.isupper() and 1 < len(s.split()) <= 6:
                    return s[:80]

                # Accept hyphen companies like DAVIS-STANDARD
                if re.search(r"[A-Z]+-[A-Z]+", s):
                    return s[:80]

            return None

        used_header_supplier = False

        header_sup = extract_header_supplier(extracted_text)

        log.info(f"[{name}] DEBUG header_sup={header_sup!r}")
        log.info(f"[{name}] DEBUG header_sup_weak={_is_weak_supplier_value(header_sup or '')}")

        if header_sup and not _is_weak_supplier_value(header_sup):
            meta_hints["Supplier"] = header_sup
            used_header_supplier = True
            log.info(f"[{name}] Supplier from header: {header_sup!r}")

        if not (meta_hints.get("Requester") or "").strip():
            email = extract_contact_email(body_only) or extract_contact_email(extracted_text)
            if email:
                meta_hints["Requester"] = email

        if not (meta_hints.get("Supplier Sales Rep") or "").strip():
            rep = harvest_supplier_sales_rep(body_only)
            if rep:
                meta_hints["Supplier Sales Rep"] = rep

        req = harvest_requester(body_only)
        if req:
            meta_hints["Requester"] = req

        cust = harvest_customer(body_only)
        if cust:
            meta_hints["Customer"] = cust

        hints_block = make_hints_block(items_raw, total_amt, meta_hints)

        try:
            CORE_FIELDS = ["Quote Number", "Date", "Supplier", "Customer"]
            SECONDARY_FIELDS = ["Ship Date", "Site"]

            missing_core = sum(1 for k in CORE_FIELDS if not (meta_hints.get(k) or "").strip())
            missing_secondary = sum(1 for k in SECONDARY_FIELDS if not (meta_hints.get(k) or "").strip())
            incoterm_missing = not (incoterm_code or "").strip()
            canon_score, _ = score_line_items_quality(canonical_line_items)

            need_llm = False

            if not USE_LLM:
                need_llm = False
            elif FORCE_LLM:
                need_llm = True
            else:
                core_present = len(CORE_FIELDS) - missing_core
                strong_lines = canon_score >= LINEITEMS_GOOD_THRESHOLD and len(canonical_line_items) > 0

                if core_present >= 3 and strong_lines:
                    need_llm = False
                    log.info(f"[{name}] Skipping LLaMA (strong rule-based extraction)")
                else:
                    if canon_score < LINEITEMS_GOOD_THRESHOLD:
                        need_llm = True
                    elif missing_core >= 1:
                        need_llm = True
                    elif missing_secondary >= 2:
                        need_llm = True
                    elif incoterm_missing and (missing_secondary >= 1 or missing_core >= 1):
                        need_llm = True

            log.info(
                f"[{name}] LLM decision: need_llm={need_llm} | "
                f"USE_LLM={USE_LLM} | FORCE_LLM={FORCE_LLM} | "
                f"missing_core={missing_core} | "
                f"missing_secondary={missing_secondary} | "
                f"canon_score={canon_score:.2f}"
            )

            if not need_llm:
                data = {
                    "PO Number": "",
                    "Quote Number": meta_hints.get("Quote Number", "") or "",
                    "Date": meta_hints.get("Date", "") or "",
                    "Supplier": meta_hints.get("Supplier", "") or "",
                    "Supplier Sales Rep": meta_hints.get("Supplier Sales Rep", "") or "",
                    "Customer": meta_hints.get("Customer", "") or "",
                    "Requester": meta_hints.get("Requester", "") or "",
                    "BU": meta_hints.get("BU", "") or "",
                    "Site": meta_hints.get("Site", "") or "",
                    "Cost": meta_hints.get("Cost", "") or "",
                    "Ship Date": meta_hints.get("Ship Date", "") or "",
                    "Line Items": canonical_line_items[:],
                    "Incoterms": {"Code": incoterm_code},
                    "Ship Together": True,
                }
            else:
                llm_start = time.time()
                raw_json = send_to_model_llama(extracted_text, hints_block, log)
                llm_elapsed = time.time() - llm_start

                if llm_elapsed > LLAMA_MAX_TIME_SEC:
                    raise TimeoutError(
                        f"LLM exceeded LLAMA_MAX_TIME_SEC={LLAMA_MAX_TIME_SEC}s (took {llm_elapsed:.2f}s)"
                    )

                data = json.loads(raw_json)
                _stage("llama_json_done")
                timer.mark("llama_json", log)

        except Exception as e:
            log.warning(f"[{name}] LLaMA JSON failure, falling back to rule-based only: {e}")

            data = {
                "PO Number": "",
                "Quote Number": meta_hints.get("Quote Number", "") or "",
                "Date": meta_hints.get("Date", "") or "",
                "Supplier": meta_hints.get("Supplier", "") or "",
                "Supplier Sales Rep": meta_hints.get("Supplier Sales Rep", "") or "",
                "Customer": meta_hints.get("Customer", "") or "",
                "Requester": meta_hints.get("Requester", "") or "",
                "BU": "",
                "Site": meta_hints.get("Site", "") or "",
                "Cost": meta_hints.get("Cost", "") or "",
                "Ship Date": meta_hints.get("Ship Date", "") or "",
                "Line Items": canonical_line_items[:],
                "Incoterms": {"Code": incoterm_code},
                "Ship Together": True,
            }

            timer.mark("llama_fallback", log)

        data = force_po_empty(data)

        if data.get("Cost"):
            data["Cost"] = normalize_cost_loose(data["Cost"], body_only)
        elif total_amt:
            data["Cost"] = normalize_cost_loose(total_amt, body_only)

        def _normalize_line_items(li):
            out = []
            if not isinstance(li, list):
                return out

            for it in li:
                if not isinstance(it, dict):
                    continue

                desc = (
                    it.get("Item")
                    or it.get("item")
                    or it.get("Description")
                    or it.get("desc")
                    or ""
                ).strip()
                qty = (
                    it.get("Quantity")
                    or it.get("Qty")
                    or it.get("quantity")
                    or it.get("qty")
                    or ""
                ).strip()

                if desc:
                    out.append({"Item": desc, "Quantity": qty})

            seen = set()
            deduped = []
            for it in out:
                key = (it["Item"].lower(), it["Quantity"])
                if key in seen:
                    continue
                seen.add(key)
                deduped.append(it)

            return deduped[:250]

        llm_line_items = clean_line_items(_normalize_line_items(data.get("Line Items")), log, name)
        canon_line_items = clean_line_items(_normalize_line_items(canonical_line_items), log, name)

        llm_score, llm_dbg = score_line_items_quality(llm_line_items)
        canon_score, canon_dbg = score_line_items_quality(canon_line_items)

        log.info(
            f"[{name}] line-item scores: canonical={canon_score:.2f} (n={len(canon_line_items)}), "
            f"llm={llm_score:.2f} (n={len(llm_line_items)})"
        )

        if canon_score >= LINEITEMS_GOOD_THRESHOLD and len(canon_line_items) > 0:
            data["Line Items"] = canon_line_items
            log.info(f"[{name}] Line Items source=canonical (threshold pass)")
        elif llm_score > canon_score and len(llm_line_items) > 0:
            data["Line Items"] = llm_line_items
            log.info(f"[{name}] Line Items source=llm (better score)")
        else:
            data["Line Items"] = canon_line_items
            log.info(f"[{name}] Line Items source=canonical (fallback)")

        hints = guess_from_filename(os.path.basename(display_name or file_path)) if (display_name or file_path) else {}
        if hints.get("Quote Number") and not (data.get("Quote Number") or "").strip():
            data["Quote Number"] = hints["Quote Number"]

        if not (data.get("Quote Number") or "").strip():
            rescued_quote_number = _best_numeric_quote_candidate(top_field_candidates, body_only)
            if rescued_quote_number:
                data["Quote Number"] = rescued_quote_number

        q_from_body = harvest_quote_from_text(body_only)
        if q_from_body:
            current_q = (data.get("Quote Number") or "").strip()

            if current_q and (current_q.lower() not in (body_only or "").lower()):
                current_q = ""

            if (not current_q or len(current_q) < 3 or not any(ch.isdigit() for ch in current_q)):
                digits = re.findall(r"\d{6,}", q_from_body or "")
                if digits:
                    data["Quote Number"] = digits[0]

        for k in [
            "Quote Number",
            "Site",
            "Ship Date",
            "Supplier",
            "Customer",
            "Requester",
            "Supplier Sales Rep",
            "Date",
            "Cost",
        ]:
            if k == "Supplier":
                current = (data.get("Supplier") or "").strip()
                candidate = (meta_hints.get("Supplier") or "").strip()

                # Only allow if current is empty AND candidate looks valid
                if not current and candidate and _looks_like_supplier(candidate):
                    data["Supplier"] = candidate
                continue

        sup = (data.get("Supplier") or "").strip()
        if sup:
            if PERSON_COMMA_RE.fullmatch(sup):
                if not (data.get("Supplier Sales Rep") or "").strip():
                    data["Supplier Sales Rep"] = sup
                data["Supplier"] = ""
            elif (
                len(sup) > 80  # only kill clearly long address blocks
                and (
                    re.search(r"(?i)\b(located at|ave|street|road|boulevard|drive|suite|ste)\b", sup)
                    or re.search(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b", sup)
                    or re.search(r"\d{3}[-\s]\d{3}[-\s]\d{4}", sup)
                )
            ):
                log.info(f"[{name}] Supplier looked like full address; clearing: {sup!r}")
                data["Supplier"] = ""

        current_supplier = (data.get("Supplier") or "").strip()

        if not used_header_supplier and _is_weak_supplier_value(current_supplier):
            supplier_pool = top_field_candidates.get("Supplier") or []

            ranked = []

            for cand in supplier_pool:
                value = getattr(cand, "value", "") if hasattr(cand, "value") else cand.get("value", "")
                method = getattr(cand, "method", "") if hasattr(cand, "method") else cand.get("method", "")
                confidence = getattr(cand, "confidence", 0.0) if hasattr(cand, "confidence") else cand.get("confidence", 0.0)

                value = (value or "").strip()

                if _is_weak_supplier_value(value):
                    continue

                if method == "resolve_supplier_from_text":
                    priority = 0
                elif method == "email_domain_guess":
                    priority = 1
                elif method == "filename_guess":
                    priority = 7
                else:
                    priority = 5

                ranked.append((priority, -float(confidence or 0), value))

            if ranked:
                ranked.sort()
                data["Supplier"] = _normalize_supplier_name(ranked[0][2])

        sd = (data.get("Ship Date") or "").strip()
        if sd:
            if re.search(r"(?i)\bquote\s+expires\b", sd):
                data["Ship Date"] = ""
                sd = ""

        if sd:
            too_long = len(sd) > 60
            looks_legal = bool(re.search(r"(?i)\b(buyer|seller|within\s+\d+|otherwise|shall|warranty|liability)\b", sd))
            if too_long or looks_legal:
                log.info(f"[{name}] Ship Date looked invalid; clearing: {sd!r}")
                data["Ship Date"] = ""

        data["Incoterms"] = {"Code": harvest_incoterms_code(body_only) or ""}

        inc = data.get("Incoterms")
        if isinstance(inc, str):
            data["Incoterms"] = {"Code": inc.strip()}
        elif isinstance(inc, dict):
            data["Incoterms"] = {"Code": (inc.get("Code") or inc.get("code") or "").strip()}
        else:
            data["Incoterms"] = {"Code": ""}

        st = harvest_ship_together(body_only)
        data["Ship Together"] = True if st is None else bool(st)

        data = force_po_empty(data)
        data = validate_doc_or_raise(data, body_only, file_path, log)
        _stage("validation_done")
        timer.mark("validation", log)
        data = force_po_empty(data)

        current_supplier = (data.get("Supplier") or "").strip()

        if not used_header_supplier and _is_weak_supplier_value(current_supplier):
            supplier_pool = top_field_candidates.get("Supplier") or []

            ranked = []

            for cand in supplier_pool:
                value = getattr(cand, "value", "") if hasattr(cand, "value") else cand.get("value", "")
                method = getattr(cand, "method", "") if hasattr(cand, "method") else cand.get("method", "")
                confidence = getattr(cand, "confidence", 0.0) if hasattr(cand, "confidence") else cand.get("confidence", 0.0)

                value = (value or "").strip()

                if _is_weak_supplier_value(value):
                    continue

                if method == "resolve_supplier_from_text":
                    priority = 0
                elif method == "email_domain_guess":
                    priority = 1
                elif method == "filename_guess":
                    priority = 2
                else:
                    priority = 5

                ranked.append((priority, -float(confidence or 0), value))

            if ranked:
                ranked.sort()
                data["Supplier"] = _normalize_supplier_name(ranked[0][2])

        _finalize_sales_rep(data, body_only)

        timer.mark("translation_and_cleanup", log)

        if json_contains_non_english(data):
            log.info(f"[{name}] [Translator] Non-English detected; translating JSON fields...")
            translator = get_translator()
            to_translate = collect_translatables(data)
            if to_translate:
                paths = [p for (p, _, _) in to_translate]
                texts = [t for (_, t, _) in to_translate]
                translated = translator.translate_texts(texts, source_lang=None, batch_size=8)
                for p, new_txt in zip(paths, translated):
                    if isinstance(new_txt, str) and new_txt.strip():
                        set_by_path(data, p, new_txt.strip())

        data = force_po_empty(data)

        data["BU"] = ""
        data["PO Number"] = ""

        data.setdefault("_meta", {})
        data["_meta"]["top_field_candidates"] = debug.get("top_field_candidates", {})
        data["_meta"]["line_items_quality"] = {
            "canonical_score": canon_score,
            "canonical_debug": canon_dbg,
            "llm_score": llm_score,
            "llm_debug": llm_dbg,
        }
        data["_meta"]["llm_policy"] = {
            "APP_ENV": APP_ENV,
            "USE_LLM": USE_LLM,
            "FORCE_LLM": FORCE_LLM,
            "LLAMA_MAX_TIME_SEC": LLAMA_MAX_TIME_SEC,
        }

        # 🔥 DEBUG DUMP (ADD THIS BLOCK)
        try:
            dump_extraction_debug(
                filename=name,
                raw_data={
                    "meta_hints": meta_hints,
                    "top_field_candidates": top_field_candidates,
                    "debug": debug,
                },
                clean_data=data,
                text=extracted_text,
                body_only=body_only,
                meta_hints=hints_block,
            )
            log.info(f"[{name}] Debug dump saved")
        except Exception as e:
            log.warning(f"[{name}] Debug dump failed: {e}")


        _stage("pre_save_done")
        save_json_sidecar(file_path, data, log, display_name=display_name)
        timer.summary(log)
        _stage("DONE")
        log.info(f"[{name}] Processed in {time.time() - start:.2f}s")
        return data, None

    except Exception as e:
        import traceback

        tb = traceback.format_exc()
        err = f"{type(e).__name__}: {e}"

        try:
            log.exception(f"[{name}] process_one failed: {err}")
        except Exception:
            pass

        if isinstance(data, dict):
            data["_debug"] = debug

        return None, (name, f"{err}\n{tb}")


def process_directory(input_path: str, output_csv_name: str, log):
    json_results = []
    failures = []
    exts = (".pdf", ".doc", ".docx", ".xlsx")

    if os.path.isdir(input_path):
        files = [f for f in sorted(os.listdir(input_path)) if f.lower().endswith(exts)]
        work_list = [os.path.join(input_path, f) for f in files]
        out_dir = input_path
    elif os.path.isfile(input_path) and input_path.lower().endswith(exts):
        work_list = [input_path]
        out_dir = os.path.dirname(input_path) or "."
    else:
        raise SystemExit(f"Input not found or not a supported file/directory: {input_path}")

    t0 = time.time()

    for p in work_list:
        data, fail = process_one(p, log)
        if data:
            json_results.append(data)
        if fail:
            failures.append(fail)

    log.info("=== Run Summary ===")
    log.info(f"Processed: {len(work_list)} file(s) in {time.time() - t0:.1f}s")
    log.info(f"Succeeded: {len(json_results)}")
    log.info(f"Failed   : {len(failures)}")

    for fname, why in failures[:25]:
        log.warning(f"  - {fname}: {why}")

    if len(failures) > 25:
        log.warning(f"  ... and {len(failures) - 25} more")