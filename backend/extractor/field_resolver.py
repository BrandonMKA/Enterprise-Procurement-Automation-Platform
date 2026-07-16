# extractor/field_resolver.py
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict

EMAIL_RE = re.compile(r"(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b")

# Words that indicate vendor/sales context
REP_ANCHOR_RE = re.compile(r"(?i)\b(sales|sales\s*rep|representative|rep|account\s*manager|quote\s*by|prepared\s*by|contact)\b")
# Words that indicate buyer/customer/request context
REQ_ANCHOR_RE = re.compile(r"(?i)\b(buyer|requester|requested\s*by|purchas(e|ing)|ship\s*to|bill\s*to|sold\s*to|end\s*user|customer)\b")

# Basic company-ish line detection for supplier name
SUPPLIER_ANCHOR_RE = re.compile(r"(?i)\b(quote|quotation|proposal|sales|invoice|estimate)\b")
LEGALY_RE = re.compile(r"(?i)\b(terms|conditions|liability|warranty|shall|hereby|agreement)\b")

def _domain(email: str) -> str:
    return (email.split("@", 1)[1].lower().strip() if "@" in email else "")

def extract_all_emails(text: str) -> List[str]:
    if not text:
        return []
    # de-dupe preserve order
    seen = set()
    out = []
    for m in EMAIL_RE.finditer(text):
        e = m.group(0).strip()
        if e.lower() in seen:
            continue
        seen.add(e.lower())
        out.append(e)
    return out

def _window_around(text: str, token: str, radius: int = 240) -> str:
    if not text or not token:
        return ""
    t_low = text.lower()
    tok = token.lower()
    idx = t_low.find(tok)
    if idx == -1:
        return ""
    start = max(0, idx - radius)
    end = min(len(text), idx + len(token) + radius)
    return text[start:end]

@dataclass
class Pick:
    value: str
    confidence: float
    source: str
    note: str = ""

def pick_sales_rep_email(body_only: str, full_text: str, customer_name: str = "") -> Optional[Pick]:
    """
    Choose best vendor/sales contact email from text.
    Works across vendors by scoring:
      + near 'sales/rep/quote/prepared' anchors
      + NOT near buyer/ship-to/bill-to anchors
      + NOT matching customer domain when known
    """
    text = (body_only or "") + "\n" + (full_text or "")
    emails = extract_all_emails(text)
    if not emails:
        return None

    # infer customer domains from customer_name occurrences isn't reliable.
    # Instead: if customer_name is TE Connectivity, treat te.com as customer domain (common).
    customer_domains = set()
    if customer_name and "te" in customer_name.lower():
        customer_domains.add("te.com")

    best = None

    for e in emails:
        dom = _domain(e)
        score = 0.0
        ctx = _window_around(text, e, radius=260)

        if REP_ANCHOR_RE.search(ctx):
            score += 0.55
        if REQ_ANCHOR_RE.search(ctx):
            score -= 0.45
        if LEGALY_RE.search(ctx):
            score -= 0.20

        # Domain heuristics
        if dom in customer_domains:
            score -= 0.45
        else:
            score += 0.10

        # shorter emails slightly preferred (less likely OCR garbage)
        if len(e) <= 35:
            score += 0.05

        conf = max(0.0, min(1.0, 0.55 + score))
        cand = Pick(value=e, confidence=conf, source="email_scoring", note=f"domain={dom}")
        if best is None or cand.confidence > best.confidence:
            best = cand

    # require at least moderate confidence
    if best and best.confidence >= 0.55:
        return best
    return best  # return even if low; pipeline decides if it needs LLM

def pick_requester_email(body_only: str, full_text: str, customer_name: str = "") -> Optional[Pick]:
    """
    Choose requester/buyer email.
    Scoring emphasizes buyer/ship-to/bill-to anchors and customer domains (when known).
    """
    text = (body_only or "") + "\n" + (full_text or "")
    emails = extract_all_emails(text)
    if not emails:
        return None

    customer_domains = set()
    if customer_name and "te" in customer_name.lower():
        customer_domains.add("te.com")

    best = None
    for e in emails:
        dom = _domain(e)
        score = 0.0
        ctx = _window_around(text, e, radius=260)

        if REQ_ANCHOR_RE.search(ctx):
            score += 0.55
        if REP_ANCHOR_RE.search(ctx):
            score -= 0.35
        if LEGALY_RE.search(ctx):
            score -= 0.15

        if dom in customer_domains:
            score += 0.25

        conf = max(0.0, min(1.0, 0.45 + score))
        cand = Pick(value=e, confidence=conf, source="email_scoring", note=f"domain={dom}")
        if best is None or cand.confidence > best.confidence:
            best = cand

    if best and best.confidence >= 0.55:
        return best
    return best

_SUPPLIER_LINE_RE = re.compile(
    r"(?i)^\s*([A-Z0-9][A-Z0-9&().,\-/' ]{2,60})\s*$"
)

def pick_supplier_name(body_only: str, full_text: str, customer_name: str = "") -> Optional[Pick]:
    """
    Vendor-agnostic supplier picker:
      - looks at first ~80 lines (logo/title blocks are usually there)
      - prefers lines that look like company names
      - penalizes if it matches customer_name
      - boosts if near 'quote/proposal' headers
    """
    text = full_text or body_only or ""
    if not text:
        return None

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    head = lines[:80]

    cust_low = (customer_name or "").lower().strip()
    best = None

    for idx, ln in enumerate(head):
        if len(ln) < 3 or len(ln) > 70:
            continue
        # skip lines that are obviously addresses/phones
        if re.search(r"(?i)\b(ave|street|st\.|road|rd\.|drive|dr\.|suite|ste\.|fax|phone)\b", ln):
            continue
        if re.search(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b", ln):
            continue
        if EMAIL_RE.search(ln):
            continue

        m = _SUPPLIER_LINE_RE.match(ln)
        if not m:
            continue

        candidate = m.group(1).strip()
        cand_low = candidate.lower()

        score = 0.0
        # earlier lines get preference
        score += max(0.0, (40 - idx) / 100.0)

        # looks company-ish
        if re.search(r"(?i)\b(inc|corp|corporation|ltd|llc|gmbh|co\.)\b", candidate):
            score += 0.20

        # nearby quote/proposal header context
        ctx = " ".join(head[max(0, idx - 2): min(len(head), idx + 3)])
        if SUPPLIER_ANCHOR_RE.search(ctx):
            score += 0.15

        # penalize if it matches customer
        if cust_low and cust_low in cand_low:
            score -= 0.70

        conf = max(0.0, min(1.0, 0.40 + score))
        cand = Pick(value=candidate, confidence=conf, source="head_company_line", note=f"line={idx+1}")
        if best is None or cand.confidence > best.confidence:
            best = cand

    if best and best.confidence >= 0.55:
        return best
    return best