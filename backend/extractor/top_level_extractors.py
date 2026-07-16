from __future__ import annotations

from typing import Callable, Dict, List, Optional
import os
import re
from collections import Counter

from docx import parts

from .candidate_utils import FieldCandidate, choose_best_candidate, unique_candidates
from .heuristics import (
    harvest_meta_fields,
    harvest_parties,
    harvest_quote_from_text,
    harvest_incoterms_code,
    guess_from_filename,
    resolve_supplier_from_text,
    harvest_customer,
)

MONTH_RE = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b", re.I)
DATE_NUM_RE = re.compile(r"\b\d{1,4}[/-]\d{1,2}[/-]\d{1,4}\b")
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@([A-Z0-9.-]+\.[A-Z]{2,})", re.I)
INCOTERMS = {"EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP", "FAS", "FOB", "CFR", "CIF"}

REP_COMMA_NAME_RE = re.compile(
    r"^[A-Z][A-Z'`.\-]+,\s*[A-Z][A-Z'`.\-]+(?:\s+\([A-Z]+\))?$"
)
NAME_LIKE_RE = re.compile(r"^[A-Za-z][A-Za-z'`.\-]*(?:\s+[A-Za-z][A-Za-z'`.\-]*){1,3}$")

FIELD_ALIASES: Dict[str, List[str]] = {
    "Quote Number": [
        r"quotation\s*(?:no\.?|number|#)\s*[:：#]?\s*",
        r"quote\s*(?:no\.?|number|#)\s*[:：#]?\s*",
        r"quote\s*(?:no|number)[#:\s]*",
        r"quotation\s*(?:no|number)[#:\s]*",
        r"reference[#:\s]*",
    ],
    "Date": [
        r"quote\s*date",
        r"quotation\s*date",
        r"\bdate\b",
        r"dated",
    ],
    "Ship Date": [
        r"ship\s*date",
        r"delivery\s*date",
        r"requested\s*ship",
        r"estimated\s*ship",
        r"quote\s*expires",
    ],
    "Incoterms": [
        r"incoterms?",
        r"freight\s*terms",
        r"shipping\s*terms",
        r"f\.o\.b\.?\s*point",
        r"fob\s*point",
        r"terms",
    ],
}

BAD_SUPPLIER_VALUES = {
    "quote date", "date", "dept", "fax", "email", "tel", "ext", "reference",
    "quotation", "quote", "to", "to:", "customer", "ship to", "bill to", "sold to",
    "sales contact", "your reference", "attn", "qty", "unit", "line", "tax", "pcs",
}

BAD_REP_VALUES = {
    "dept", "department", "service", "team",
    "attn", "attention",
    "customer service dept.", "customer service",
    "quote date", "date", "quotation", "quote",
    "sales contact", "contact", "sales contacts",
    "your sales contacts for this quote",
    "email", "fax", "tel", "ext",
    "your reference", "reference",
    "qty", "unit", "line", "tax", "pcs",
}

COMPANY_WORD_RE = re.compile(
    r"(?i)\b("
    r"inc|corp|corporation|company|co|llc|ltd|limited|gmbh|plc|sarl|bv|ag|sa|lp|l\.p\.|industries|systems|solutions|group|america"
    r")\b"
)

ADDRESS_RE = re.compile(
    r"(?i)\b("
    r"street|st|road|rd|avenue|ave|boulevard|blvd|drive|dr|lane|ln|court|ct|circle|cir|suite|ste|parkway|pkwy"
    r")\b"
)

PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}")
ZIP_RE = re.compile(r"\b\d{5}(?:-\d{4})?\b")
PRODUCT_CODE_RE = re.compile(
    r"(?i)\b("
    r"[A-Z0-9]{2,}(?:[-_/\.][A-Z0-9]{1,})+"
    r"|[A-Z]{1,6}\d{2,12}"
    r"|\d{2,}(?:-\d{2,}){1,6}"
    r")\b"
)


def _clean(v: str) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip(" \t:-•")


def _lines(text: str) -> List[str]:
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def _looks_like_date(value: str) -> bool:
    v = _clean(value)

    if len(v) > 40:
        return False

    # ❌ reject quote-like strings (letters + long digits)
    if re.search(r"[A-Za-z]{2,}\d{6,}", v):
        return False

    # numeric date
    if DATE_NUM_RE.search(v):
        return True

    # month-based date must include number
    if MONTH_RE.search(v) and re.search(r"\d{1,4}", v):
        return True

    return False


def _looks_like_quote(value: str) -> bool:
    v = _clean(value)

    if not any(ch.isdigit() for ch in v):
        return False

    if len(v) > 30:
        return False

    if len(v.split()) > 3:
        return False

    # 🔥 reject validity / terms text
    if re.search(r"(?i)\b(valid|validity|days|remark|offer|expires?)\b", v):
        return False
    
    if re.fullmatch(r"\d{3,5}", v):
        return True
    
    if re.fullmatch(r"\d{6,}", v):
        return False

    return True


def _looks_like_incoterm(value: str) -> bool:
    v = _clean(value).upper()
    return v in INCOTERMS or "NET" in v or "FOB" in v


def _looks_like_person_name(value: str) -> bool:
    v = _clean(value)
    if not v:
        return False
    if REP_COMMA_NAME_RE.fullmatch(v):
        return True
    if any(ch.isdigit() for ch in v):
        return False
    parts = v.split()
    return 2 <= len(parts) <= 3 and bool(NAME_LIKE_RE.fullmatch(v))


def _looks_like_supplier(value: str) -> bool:
    v = _clean(value)
    low = v.lower()

    if not v or low in BAD_SUPPLIER_VALUES:
        return False
    if low.startswith("to:") or low.startswith("to "):
        return False
    if "@" in v:
        return False
    if PHONE_RE.search(v):
        return False
    # Allow company names that include address fragments
    if ADDRESS_RE.search(v) or ZIP_RE.search(v):
        # Only reject if it's MOSTLY address (not a company)
        if not COMPANY_WORD_RE.search(v):
            return False
    if len(v) > 80 or len(v.split()) > 8:
        return False
    if v.endswith(",") or v.endswith(":"):
        return False
    if any(x in low for x in [
        "warranty", "terms", "conditions", "freight", "shipment", "price", "total",
        "quote", "item", "qty", "unit", "tax", "line", "import purposes"
    ]):
        return False
    if PRODUCT_CODE_RE.fullmatch(v):
        return False
    # ❌ reject product codes BUT allow real companies
    if re.fullmatch(r"[A-Z0-9\-]{4,}", v) and not COMPANY_WORD_RE.search(v):
        return False
    if _looks_like_person_name(v):
        return False

    # ✅ only allow company words if NOT product-like
    if COMPANY_WORD_RE.search(v):
        if re.search(
            r"(?i)\b(license|certificate|marker|model|cable|laser|power|kit|module)\b",
            v
        ):
            return False
        return True
    
    # ❌ HARD BLOCK natural language (THIS IS THE MISSING PIECE)
    if re.search(r"\b(is|are|was|were|have|has|will|shall|going|provide|includes?|using|being)\b", low):
        return False

    # ❌ reject apostrophes (sentences, not company names)
    if "'" in v:
        return False

    # ❌ reject lowercase-heavy strings (sentences)
    lower_ratio = sum(ch.islower() for ch in v) / max(1, len(v))
    if lower_ratio > 0.6:
        return False
    
    # ❌ reject product descriptions (CRITICAL FIX)
    if re.search(
        r"(?i)\b("
        r"license|certificate|marker|model|cable|supply|laser|power|kit|module"
        r")\b",
        low
    ):
        return False

    return 1 <= len(v.split()) <= 3 and not any(ch.isdigit() for ch in v)

def _looks_like_rep(value: str) -> bool:
    v = _clean(value)
    low = v.lower()

    if not v:
        return False

    # ❌ HARD BLOCK phrases
    if re.search(r"\b(dept|department|customer service|service team|sales team|support)\b", low):
        return False

    # ❌ reject all caps phrases
    if v.isupper():
        return False

    # ❌ reject 1-word
    parts = v.split()
    if len(parts) < 2 or len(parts) > 3:
        return False

    # ❌ reject anything with digits/emails/phones
    if any(ch.isdigit() for ch in v):
        return False
    if "@" in v or PHONE_RE.search(v):
        return False

    # ❌ each word must look like a name
    for p in parts:
        if not re.match(r"^[A-Z][a-z'`\-\.]*$", p):
            return False

    return True

def _same_line_candidates(
    field: str,
    text: str,
    aliases: List[str],
    *,
    validator: Optional[Callable[[str], bool]] = None,
) -> List[FieldCandidate]:
    cands: List[FieldCandidate] = []

    for ln in _lines(text):
        for alias in aliases:
            m = re.search(rf"(?i)(?:{alias})(.+)$", ln)
            if not m:
                continue

            value = _clean(m.group(1))
            value = re.sub(r"^[^A-Z0-9]+", "", value).strip()
            if not value:
                continue
            if validator and not validator(value):
                continue

            conf = 0.90
            if len(ln) <= 120:
                conf += 0.03

            cands.append(
                FieldCandidate(
                    field=field,
                    value=value,
                    confidence=min(conf, 0.99),
                    method="anchored_same_line",
                    label=alias,
                    raw_text=ln,
                )
            )

    return cands


def _next_line_candidates(
    field: str,
    text: str,
    aliases: List[str],
    *,
    validator: Optional[Callable[[str], bool]] = None,
) -> List[FieldCandidate]:
    lines = _lines(text)
    cands: List[FieldCandidate] = []

    for i, ln in enumerate(lines[:-1]):
        for alias in aliases:
            if re.search(rf"(?i)\b(?:{alias})\b\s*[:\-]?\s*$", ln):
                value = _clean(lines[i + 1])
                if validator and not validator(value):
                    continue

                cands.append(
                    FieldCandidate(
                        field=field,
                        value=value,
                        confidence=0.78,
                        method="anchored_next_line",
                        label=alias,
                        raw_text=f"{ln} | {lines[i + 1]}",
                    )
                )

    return cands


def _global_regex_candidates(
    field: str,
    text: str,
    regex: re.Pattern,
    *,
    method: str,
    validator: Optional[Callable[[str], bool]] = None,
    confidence: float = 0.62,
) -> List[FieldCandidate]:
    cands: List[FieldCandidate] = []

    for m in regex.finditer(text or ""):
        value = _clean(m.group(1) if m.groups() else m.group(0))
        if validator and not validator(value):
            continue

        cands.append(
            FieldCandidate(
                field=field,
                value=value,
                confidence=confidence,
                method=method,
                raw_text=value,
            )
        )

    return cands


def _extract_email_domains(text: str) -> List[str]:
    domains = []
    for m in EMAIL_RE.finditer(text or ""):
        dom = (m.group(1) or "").lower().strip()
        if dom:
            domains.append(dom)
    return domains


def _domain_to_company_name(domain: str) -> str:
    if not domain:
        return ""

    parts = domain.lower().split(".")
    if not parts:
        return ""

    base = parts[0]

    # skip subdomains like mail., smtp., etc.
    if base in {"www", "mail", "smtp", "mx"} and len(parts) > 1:
        base = parts[1]

    base = re.sub(r"[^a-z0-9\-_]+", "", base)
    if not base:
        return ""

    words = [w for w in re.split(r"[-_]+", base) if w]
    if not words:
        return ""

    cleaned = []
    for w in words:
        # 🔥 case 1: very short → uppercase (3m, te, ibm)
        if len(w) <= 3:
            cleaned.append(w.upper())
            continue

        # 🔥 case 2: ends with common company suffix → split it
        m = re.match(r"([a-z]+)(corp|inc|llc|ltd|co)$", w)
        if m:
            name = m.group(1).capitalize()
            suffix = m.group(2).upper()
            cleaned.append(f"{name} {suffix}")
            continue

        # 🔥 case 3: normal word
        cleaned.append(w.capitalize())

    return " ".join(cleaned).strip()


def _supplier_candidates_from_domains(text: str, *, customer_hint: str = "") -> List[FieldCandidate]:
    cands: List[FieldCandidate] = []
    customer_low = _clean(customer_hint).lower()

    domains = _extract_email_domains(text)
    if not domains:
        return cands

    freq = Counter(domains)
    for domain, count in freq.items():
        if domain.endswith("te.com"):
            continue

        name = _domain_to_company_name(domain)
        if not name:
            continue

        low = name.lower()
        if customer_low and customer_low in low:
            continue

        conf = 0.72 + min(count * 0.03, 0.12)
        cands.append(
            FieldCandidate(
                field="Supplier",
                value=name,
                confidence=min(conf, 0.86),
                method="email_domain_guess",
                raw_text=domain,
            )
        )

    return cands


def _supplier_candidates_from_lines(text: str, *, customer_hint: str = "") -> List[FieldCandidate]:
    cands: List[FieldCandidate] = []
    customer_low = _clean(customer_hint).lower()
    lines = _lines(text)
    if not lines:
        return cands

    line_counts = Counter(lines)

    for i, ln in enumerate(lines):
        v = _clean(ln)
        low = v.lower()

        if not _looks_like_supplier(v):
            continue
        if customer_low and customer_low == low:
            continue
        if customer_low and customer_low in low:
            continue

        conf = 0.68
        if COMPANY_WORD_RE.search(v):
            conf += 0.12
        if v.isupper():
            conf += 0.08
        if line_counts[v] >= 2:
            conf += 0.08
        if i < 15:
            conf += 0.06

        cands.append(
            FieldCandidate(
                field="Supplier",
                value=v,
                confidence=min(conf, 0.90),
                method="company_line_guess",
                raw_text=ln,
            )
        )

    return cands


def _sales_rep_from_email_proximity(text: str) -> List[FieldCandidate]:
    cands: List[FieldCandidate] = []
    lines = _lines(text)

    for i, ln in enumerate(lines):
        if "@" not in ln:
            continue

        # Look above email for a name
        for j in range(max(0, i - 3), i):
            candidate = _clean(lines[j])
            if not candidate:
                continue
            if _looks_like_rep(candidate) and not re.search(r"(?i)TE Connectivity|Keyser|\bto\s*:", candidate):
                cands.append(
                    FieldCandidate(
                        field="Supplier Sales Rep",
                        value=candidate,
                        confidence=0.98,
                        method="email_proximity",
                        raw_text=f"{candidate} -> {ln}",
                    )
                )
                break

                # Fallback from email username
        match = re.search(r"([A-Za-z0-9._%+-]+)@([A-Z0-9.-]+\.[A-Z]{2,})", ln, re.I)
        if match:
            username = match.group(1)
            domain = match.group(2).lower()

            # ❌ never use customer/TE emails as supplier reps
            if domain.endswith("te.com"):
                continue

            name_guess = re.sub(r"[._\-]+", " ", username).title()

            if _looks_like_rep(name_guess):
                cands.append(
                    FieldCandidate(
                        field="Supplier Sales Rep",
                        value=name_guess,
                        confidence=0.88,
                        method="supplier_email_username_guess",
                        raw_text=ln,
                    )
                )
    
    return cands


def _sales_rep_candidates_from_lines(text: str, supplier: str = "") -> List[FieldCandidate]:
    cands: List[FieldCandidate] = []
    lines = _lines(text)

    for i, ln in enumerate(lines):
        low = ln.lower()

        # 🔥 HANDLE BULLET FORMAT: Name • Company • Phone • Email
        if "•" in ln:
            parts = [p.strip() for p in re.split(r"[•\|]", ln) if p.strip()]

            if len(parts) >= 2:
                name = _clean(parts[0])
                company = _clean(parts[1]).lower()

                # ✅ must match supplier company
                if supplier and supplier.lower().split()[0] in company:
                    if _looks_like_rep(name):
                        cands.append(
                            FieldCandidate(
                                field="Supplier Sales Rep",
                                value=name,
                                confidence=0.95,
                                method="bullet_sales_contact",
                                raw_text=ln,
                            )
                        )

        if re.search(r"(?i)sales\s*(contact|rep|manager)", ln):
            m = re.search(r"(?i)sales\s*(contact|rep|manager)\s*[:\-]\s*(.+)", ln)
            if m:
                value = _clean(m.group(2))
                if _looks_like_rep(value):
                    cands.append(
                        FieldCandidate(
                            field="Supplier Sales Rep",
                            value=value,
                            confidence=0.97,
                            method="sales_rep_same_line",
                            raw_text=ln,
                        )
                    )

        if "sales contact" in low or "sales rep" in low or "account manager" in low:
            for j in range(i + 1, min(i + 6, len(lines))):
                candidate = _clean(lines[j])
                if not candidate:
                    continue
                if any(x in candidate.lower() for x in [
                    "unit", "price", "qty", "amount",
                    "description", "item", "line",
                    "sales contact", "contact"
                ]):
                    continue
                if _looks_like_rep(candidate):
                    cands.append(
                        FieldCandidate(
                            field="Supplier Sales Rep",
                            value=candidate,
                            confidence=0.96,
                            method="sales_rep_multiline_search",
                            raw_text=f"{ln} -> {candidate}",
                        )
                    )
                    break

    return cands


def _best_supplier_candidate(pool: List[FieldCandidate], customer_hint: str = "") -> Optional[FieldCandidate]:
    customer_low = _clean(customer_hint).lower()
    usable = []

    for cand in pool:
        v = _clean(cand.value)
        low = v.lower()

        # ❌ reject unicode / OCR junk
        if re.search(r"[^\x00-\x7F]", v):
            continue

        # 🔥 HARD FILTER JUNK SUPPLIERS (THIS IS THE REAL FIX)

        clean_v = re.sub(r"[^a-z]", "", low)

        if clean_v in {
            "attention", "included", "misc", "description",
            "quotation", "pagebreak", "definitions"
        }:
            continue

        if re.search(r"(?i)^to\s*:", v):
            continue

        if re.search(r"(?i)\bto\s*:", v):
            continue

        if v.strip() in {"**ATTENTION**", "<<page_break>>", "***"}:
            continue

        if not _looks_like_supplier(v):
            continue
        # 🔥 HARD BLOCK product descriptions EVEN IF THEY SLIP THROUGH
        if re.search(r"(?i)\b(license|certificate|marker|model|cable|laser|power)\b", v):
            continue
        if customer_low and low == customer_low:
            continue
        if customer_low and customer_low in low:
            continue

        score = float(cand.confidence)
        # 🔥 PRIORITIZE resolved supplier (THIS IS THE FIX)
        if cand.method == "resolve_supplier_from_text":
            score += 8.0
        word_count = len(v.split())

        if word_count > 8:
            continue
        if len(v) > 80:
            continue
        if PRODUCT_CODE_RE.fullmatch(v):
            continue
        if low.startswith("to:") or low.startswith("to "):
            continue

        if any(x in low for x in [
            "qty", "unit", "line", "tax", "shipping",
            "handling", "import", "purpose", "attn",
            "***", "<<page_break>>"
        ]):
            score -= 1.0

        if COMPANY_WORD_RE.search(v):
            score += 6.0
        if v.isupper():
            score += 0.2
        if word_count > 4:
            score -= 0.05
        if word_count == 1:
            score -= 0.15
        if cand.method == "email_domain_guess":
            score += 12.0
        if cand.method == "company_line_guess" and COMPANY_WORD_RE.search(v):
            score += 4.0

        score += min(word_count * 0.05, 0.25)
        usable.append((score, cand))

    if not usable:
        # 🔥 FALLBACK: use email domain guess if available
        domain_cands = [c for c in pool if c.method == "email_domain_guess"]
        if domain_cands:
            return domain_cands[0]

        return None

    usable.sort(key=lambda x: x[0], reverse=True)
    return usable[0][1]


def _best_sales_rep_candidate(pool: List[FieldCandidate]) -> Optional[FieldCandidate]:
    if not pool:
        return None

    filtered = [
        c for c in pool
        if _looks_like_rep(c.value)
        and c.method != "heuristic_existing"
        and not re.search(r"(?i)keyser|te\s*connectivity", c.value)
    ]

    if not filtered:
        return None

    def score(c: FieldCandidate) -> float:
        s = float(c.confidence or 0.0)

        # 🔥 PRIORITIZE BULLET CONTACTS (THIS FIXES YOUR ISSUE)
        if c.method == "bullet_sales_contact":
            s += 2.0
        if c.method == "sales_rep_same_line":
            s += 0.35
        elif c.method == "sales_rep_multiline_search":
            s += 0.25
        elif c.method == "email_proximity":
            s += 0.60
        elif c.method == "supplier_email_username_guess":
            s += 0.70
        elif c.method == "email_username_guess":
            s -= 0.50

        v = _clean(c.value)
        if REP_COMMA_NAME_RE.fullmatch(v):
            s += 0.20
        if 2 <= len(v.split()) <= 3:
            s += 0.05

        return s

    return max(filtered, key=score)


def collect_top_level_candidates(
    body_only: str,
    extracted_text: str,
    file_path: str,
    *,
    display_name: Optional[str] = None,
) -> Dict[str, List[FieldCandidate]]:
    meta = harvest_meta_fields(body_only or "")
    parties = harvest_parties(body_only or "")
    filename_for_guess = os.path.basename(display_name or file_path or "")
    guesses = guess_from_filename(filename_for_guess)
    customer_hint = (parties.get("Customer") or meta.get("Customer") or "").strip()

    out: Dict[str, List[FieldCandidate]] = {
        k: [] for k in [
            "Quote Number",
            "Date",
            "Ship Date",
            "Incoterms",
            "Supplier",
            "Supplier Sales Rep",
            "Customer",
        ]
    }

    def add(field: str, value: str, confidence: float, method: str, raw_text: str = "", label: str = ""):
        value = _clean(value)
        if value:
            out[field].append(
                FieldCandidate(
                    field=field,
                    value=value,
                    confidence=confidence,
                    method=method,
                    raw_text=raw_text,
                    label=label,
                )
            )

    for field, value in {**meta, **parties}.items():
        if field in out and _clean(value):
            add(field, value, 0.84, "heuristic_existing", value)

    if filename_for_guess and not filename_for_guess.lower().startswith("tmp"):
        for field, value in guesses.items():
            if field in out and _clean(value):
                add(field, value, 0.70, "filename_guess", value)

    out["Quote Number"] += _same_line_candidates(
        "Quote Number", body_only, FIELD_ALIASES["Quote Number"], validator=_looks_like_quote
    )
    m = re.search(
        r"(?i)quotation\s*no\.?\s*[:：]?\s*([A-Z0-9\-_\/]{6,})",
        body_only
    )
    m = re.search(r"(?i)quotation\s*#\s*\n?\s*([A-Z0-9\-_\/]{3,})", body_only)
    if m:
        add("Quote Number", m.group(1), 0.96, "stacked_quotation_hash", m.group(0))
    if m:
        add("Quote Number", m.group(1), 0.95, "explicit_quote_no", m.group(0))
    out["Date"] += _same_line_candidates(
        "Date", body_only, FIELD_ALIASES["Date"], validator=_looks_like_date
    )
    out["Ship Date"] += _same_line_candidates(
        "Ship Date", body_only, FIELD_ALIASES["Ship Date"], validator=_looks_like_date
    )
    out["Incoterms"] += _same_line_candidates(
        "Incoterms", body_only, FIELD_ALIASES["Incoterms"], validator=_looks_like_incoterm
    )

    out["Quote Number"] += _next_line_candidates(
        "Quote Number", body_only, FIELD_ALIASES["Quote Number"], validator=_looks_like_quote
    )
    out["Date"] += _next_line_candidates(
        "Date", body_only, FIELD_ALIASES["Date"], validator=_looks_like_date
    )

    q = harvest_quote_from_text(body_only)
    if q:
        add("Quote Number", q, 0.76, "quote_from_text", q)

    for pat in [
        re.compile(r"(?i)quote\s*(?:no|number)[#:\s]*([A-Z0-9\-_\/]{5,})"),
        re.compile(r"(?i)reference[#:\s]*([A-Z0-9\-_\/]{5,})"),
    ]:
        out["Quote Number"] += _global_regex_candidates(
            "Quote Number",
            body_only,
            pat,
            method="quote_regex",
            validator=_looks_like_quote,
            confidence=0.92,
        )

    inc = harvest_incoterms_code(body_only)
    if inc:
        add("Incoterms", inc.upper(), 0.88, "incoterm_heuristic", inc)

    supplier_candidates = []
    supplier_candidates += _supplier_candidates_from_lines(body_only, customer_hint=customer_hint)
    supplier_candidates += _supplier_candidates_from_domains(body_only, customer_hint=customer_hint)

    best_supplier = _best_supplier_candidate(supplier_candidates, customer_hint=customer_hint)
    supplier = best_supplier.value if best_supplier else ""
    if supplier:
        add("Supplier", supplier, 0.82, "resolve_supplier_from_text", supplier)

    out["Supplier Sales Rep"] += _sales_rep_candidates_from_lines(body_only, supplier)
    out["Supplier Sales Rep"] += _sales_rep_from_email_proximity(body_only)

    cust = harvest_customer(body_only)
    if cust:
        add("Customer", cust, 0.80, "harvest_customer", cust)

    out["Date"] += _global_regex_candidates(
        "Date",
        body_only,
        DATE_NUM_RE,
        method="global_date_regex",
        validator=_looks_like_date,
        confidence=0.60,
    )

    for field, cands in list(out.items()):
        out[field] = unique_candidates(cands)

    return out


def pick_top_level_fields(
    body_only: str,
    extracted_text: str,
    file_path: str,
    *,
    display_name: Optional[str] = None,
) -> Dict[str, str]:
    candidates = collect_top_level_candidates(
        body_only,
        extracted_text,
        file_path,
        display_name=display_name,
    )

    customer_hint = ""
    customer_pool = candidates.get("Customer") or []
    if customer_pool:
        customer_hint = _clean(customer_pool[0].value)

    validators = {
        "Quote Number": _looks_like_quote,
        "Date": _looks_like_date,
        "Ship Date": _looks_like_date,
        "Incoterms": _looks_like_incoterm,
        "Supplier": _looks_like_supplier,
        "Supplier Sales Rep": _looks_like_rep,
        "Customer": lambda v: len(_clean(v)) >= 3,
    }

    final: Dict[str, str] = {}

    for field, pool in candidates.items():
        if field == "Supplier":
            best = _best_supplier_candidate(pool, customer_hint=customer_hint)
        elif field == "Supplier Sales Rep":
            best = _best_sales_rep_candidate(pool)
        else:
            if field == "Quote Number":
                alpha = [c for c in pool if re.search(r"[A-Z]", c.value)]
                if alpha:
                    best = choose_best_candidate(alpha, validator=validators.get(field), min_confidence=0.50)
                else:
                    best = choose_best_candidate(pool, validator=validators.get(field), min_confidence=0.50)
            else:
                best = choose_best_candidate(pool, validator=validators.get(field), min_confidence=0.50)

        final[field] = best.value if best else ""

    return final