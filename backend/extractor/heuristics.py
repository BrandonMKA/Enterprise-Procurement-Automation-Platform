# extractor/heuristics.py
import re
from typing import Dict, Optional, List

from .utils import clean_text

PAGE_BREAK_RE = re.compile(r"<<\s*page_break\s*>>", re.I)

def _strip_page_break_tokens(text: str) -> str:
    if not text:
        return ""
    return PAGE_BREAK_RE.sub(" ", text)

# ----------------------------
# English-only KEYWORDS for your schema
# ----------------------------
KEYWORDS = [
    "purchase order", "po number", "po no", "po #",
    "quote number", "quotation number", "quote no", "quotation no",
    "rfq", "proposal",
    "date", "dated", "issue date",
    "delivery date", "ship date", "shipping date",
    "lead time", "delivery within",
    "supplier", "vendor",
    "customer", "client",
    "sales rep", "sales representative",
    "contact", "attention", "attn",
    "requester",
    "business unit", "bu",
    "site", "address", "location",
    "unit price", "price",
    "amount", "line total",
    "subtotal", "grand total",
    "total amount", "amount due",
    "cost",
    "currency", "usd", "us$", "$",
    "item", "items",
    "description", "desc",
    "part", "part number", "part no",
    "model", "specification", "spec",
    "quantity", "qty",
    "uom", "unit",
    "incoterms",
    "exw", "fca", "dap", "ddp", "ddu",
    "cif", "fob", "cfr",
    "ship together", "complete shipment",
    "partial shipment", "split shipment",
    "ship complete",
]

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)

PHONE_RE = re.compile(r"(?:(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})")
COMPANY_SUFFIX_RE = re.compile(r"(?i)\b(inc|inc\.|corp|corp\.|corporation|llc|l\.l\.c\.|ltd|ltd\.|co|co\.|company|gmbh|s\.a\.|sarl|bv|plc)\b")

CUSTOMER_BLOCK_LABEL_RE = re.compile(
    r"""(?ix)
    ^\s*(
        sold\s*to
      | bill\s*to
      | ship\s*to
      | customer
      | to
      | deliver\s*to
      | end\s*user
      | purchaser
      | buyer
      | quoted\s*to
    )\s*(?:[:\-]\s*(.*))?\s*$
    """
)

# Stop capturing a block when we hit another label-ish line
BLOCK_STOP_RE = re.compile(
    r"""(?ix)
    ^\s*(
        sold\s*to|bill\s*to|ship\s*to|customer|to|vendor|supplier|from|issued\s*by|
        quote|quotation|reference|date|total|subtotal|tax|incoterms|payment|terms
    )\s*[:\-]
    """
)

SUPPLIER_LABEL_RE = re.compile(
    r"""(?ix)
    \b(
        supplier
      | vendor
      | seller
      | manufacturer
      | from
      | issued\s*by
      | sold\s*by
      | remit\s*to
      | bill\s*from
      | ship\s*from
    )\b
    \s*[:\-]\s*
    (.{2,120})
    """
)

# Lines that are definitely NOT a supplier name even if labeled
SUPPLIER_BAD_VALUE_RE = re.compile(
    r"(?i)\b("
    r"terms|conditions|warranty|liability|payment|incoterms|quote|quotation|"
    r"subtotal|total|tax|currency|date|valid"
    r")\b"
)
SUPPLIER_TAIL_TRIM_RE = re.compile(
    r"""(?ix)
    (?:,|\s)+
    (
        freight\s+(?:collect|prepaid)
      | fob\b.*
      | exw\b.*
      | incoterms?\b.*
      | terms?\b.*
      | shipping\b.*
    )
    $
    """
)

CURRENCY_RE = re.compile(
    r"(?:(?:USD|US\$|\$)\s?\d[\d,]*(?:\.\d{2})?)|(?:\d[\d,]*(?:\.\d{2})?\s?(?:USD|US\$))",
    re.I,
)

DATE_RE = re.compile(
    r"(\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b)|(\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b)",
    re.I,
)

MONTH_NAME_DATE_RE = re.compile(
    r"""(?ix)
    \b(
        (?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|
         jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)
    )\s+
    ([0-9]{1,2})(?:st|nd|rd|th)?  # day
    (?:,)?\s+
    ([0-9]{2,4})                 # year
    \b
    """
)

DAY_MONTH_NAME_DATE_RE = re.compile(
    r"""(?ix)
    \b
    ([0-9]{1,2})(?:st|nd|rd|th)?  # day
    [\s\-\/]+
    (jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|
     jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)
    [\s\-\/]+
    ([0-9]{2,4})                  # year
    \b
    """
)

INCOTERM_RE = re.compile(r"\b(EXW|FCA|DAP|DDP|DDU|CIF|FOB|CFR)\b", re.I)

INCOTERM_CONTEXT_RE = re.compile(
    r"(?i)\b(incoterms?|delivery\s+terms|shipping\s+terms|delivery\s+condition|"
    r"freight\s+terms|transfer\s+of\s+risk|carriage\s+clause)\b"
)

INCOTERM_BAD_CONTEXT_RE = re.compile(
    r"(?i)\b(warranty|limitation\s+of\s+liability|liability|governing\s+law|"
    r"privacy|cookies|disclaimer|arbitration)\b"
)

# Prefer explicit "INCOTERMS ... DDP" / "Incoterms: DAP" patterns
INCOTERM_LABELED_RE = re.compile(
    r"(?is)\bincoterms?\b.{0,80}\b(EXW|FCA|DAP|DDP|DDU|CIF|FOB|CFR)\b"
)

SHIP_TOGETHER_POS_RE = re.compile(r"\b(ship\s+together|ship\s+complete|complete\s+shipment|do\s+not\s+split)\b", re.I)
SHIP_TOGETHER_NEG_RE = re.compile(r"\b(partial\s+shipments?\s+allowed|split\s+shipment|ship\s+separately)\b", re.I)

SHIP_DATE_LABEL_RE = re.compile(
    r"(?i)\b(ship\s*date|ship\s*by|delivery\s*date|delivery|estimated\s*delivery|eta)\b\s*[:\-]?\s*(.+)$"
)

LEAD_TIME_RE = re.compile(
    r"""(?ix)
    \b(
        lead\s*time
      | delivery
      | shipment
      | ship(?:ping)?
      | turnaround
    )\b
    \s*(?:is|:)?\s*
    (?:
        (?:approximately|approx\.?|about)?\s*
        (\d{1,3})(?:\s*[-to]+\s*(\d{1,3}))?\s*
        (day|days|week|weeks|month|months)
        (?:\s*(?:after|from)\s*(?:receipt\s+of\s+order|order|aro|a\.r\.o\.))?
      |
        (\d{1,3})\s*(day|days|week|weeks|month|months)\s*\b(?:aro|a\.r\.o\.)\b
      |
        \b(after\s+receipt\s+of\s+order)\b
    )
    """
)

BAD_SHIP_CONTEXT_RE = re.compile(
    r"(?i)\b(valid\s+to|valid\s+until|expires?|expiration|terms\s+of\s+payment|payment\s+terms|net\s+\d+)\b"
)

DATE_ANY_RE = re.compile(r"\b([0-9]{1,4}[-/][0-9]{1,2}[-/][0-9]{1,4})\b")

QUOTE_RE = re.compile(r"\b(quote|quotation)\s*(no\.?|number|#|:)?\s*([A-Z0-9][A-Z0-9\-_/]{4,})\b", re.I)
QNUM_GENERIC_RE = re.compile(r"\bQ(?:uote)?\s*[:#]?\s*([0-9]{3,})\b", re.I)

VALIDITY_RE = re.compile(r"(?i)\b(valid(?:ity)?|quotation\s+valid)\b|有效期|报价有效期")
SHIP_KEYWORDS_RE = re.compile(r"(?i)\b(delivery|deliver|ship(?:ping)?|lead\s*time|delivery\s*date)\b|交货|交期|发货|交货日期")
DELIVERY_WITHIN_DAYS_RE = re.compile(r"(?i)\bdelivery\b.{0,40}\bwithin\b.{0,20}(\d{1,4})\s*days\b")
DEPOSIT_CONTEXT_RE = re.compile(r"(?i)\b(deposit|advance|down\s*payment)\b|定金|预付款")

QUOTE_NUMBER_STRONG_RE = re.compile(
    r"""(?ix)
    \b(
        quote(?:\s*no\.?|(?:\s*number)?)     # Quote No / Quote Number
      | quotation(?:\s*no\.?)?              # Quotation / Quotation No
      | quotation\s*\#                      # Quotation#
    )
    \s*[:#]?\s*
    ([A-Z0-9][A-Z0-9\-_\/]{2,})
    \b
    """
)

# --- More general Quote/Ref patterns (vendor-agnostic) ---
QUOTE_NUMBER_REFERENCE_RE = re.compile(
    r"""(?ix)
    \b(
        reference
      | your\s+reference
      | ref(?:erence)?\s*(?:no\.?|number)?
      | ref\.
    )\b
    \s*[:#]?\s*
    ([A-Z0-9][A-Z0-9\-_\/]{3,})
    \b
    """
)

QUOTE_NUMBER_DOCNO_RE = re.compile(
    r"""(?ix)
    \b(
        document\s*(?:no\.?|number)
      | doc(?:ument)?\s*no\.?
      | id
    )\b
    \s*[:#]?\s*
    ([A-Z0-9][A-Z0-9\-_\/]{3,})
    \b
    """
)

QUOTE_NUMBER_QTOKEN_RE = re.compile(r"\b(Q[\-_\/]?\d{5,})\b", re.I)

QUOTE_TOKEN_FALLBACK_RE = re.compile(r"\b([A-Z]{2,}[A-Z0-9]{6,})\b")

TABLE_HEADER_RE = re.compile(
    r"(?i)\b(item|description|desc|qty|quantity|unit\s*price|price|amount|total|subtotal|grand\s*total|part|part\s*no|model|spec)\b"
    r"|产品名称|品名|描述|规格|型号|数量|单价|金额|总金额|合计|合计金额|单位|币种"
)
HEADER_WEAK_RE = re.compile(r"\b(total|subtotal|grand\s*total|amount\s*due)\b|合计|总计", re.I)

BACKMATTER_BLACKLIST_RE = re.compile(
    r"\b(warranty|terms\s+and\s+conditions|liability|payment\s+terms|bank\s+details|confidential)\b",
    re.I,
)
TERMSY_RE = re.compile(r"\b(terms|conditions|warranty|liability|governing\s+law)\b", re.I)

SUMMARY_TOTAL_RE = re.compile(
    r"""(?ix)
    \b(
        grand\s*total
      | total\s*due
      | amount\s*due
      | total\s*amount
      | invoice\s*total
      | order\s*total
      | quote\s*total
      | quotation\s*total
      | total\s*quotation\s*price
      | total\s*price
      | total
    )\b
    .*?
    (?:USD|US\$|\$)?\s*\d[\d,]*(?:\.\d{2})?
    |
    合计金额|合计|总计\s*[:：]?\s*(?:USD|US\$|\$)?\s*\d[\d,]*(?:\.\d{2})?
    """,
    re.I,
)

DISCOUNT_LIKE_RE = re.compile(r"\b(discount|rebate|credit)\b", re.I)

TOTAL_STRONG_RE = re.compile(
    r"(?i)\b("
    r"grand\s*total|amount\s*due|total\s*due|invoice\s*total|order\s*total|"
    r"quote\s*total|quotation\s*total|total\s*amount|total\s*price|"
    r"total\s*for\s+\d+\s+units?|total\s*-\s*item"
    r")\b"
)

SUBTOTAL_OR_TAX_RE = re.compile(r"(?i)\b(subtotal|tax|vat|gst|hst|sales\s+tax)\b")

# Discount lines that are *only* the discount (e.g., "3% Discount ($1,485.78)")
DISCOUNT_ONLY_LINE_RE = re.compile(
    r"(?i)^\s*\d{1,3}\s*%\s*discount\b|^\s*discount\b.*\(\s*[-\$\d]"
)

# Discount lines that are actually the FINAL net total (e.g., "Total ... less 3% Discount $47,980.22")
DISCOUNT_NET_OK_RE = re.compile(r"(?i)\b(total|amount\s+due|net)\b.*\b(less|after)\b.*\bdiscount\b")

QTY_INLINE_RE = re.compile(r"(?i)\bqty\.?\s*[:#]?\s*(\d+)\b|数量\s*[:：]?\s*(\d+)\b")
ZERO_VALUE_SERVICE_RE = re.compile(r"\b(no\s+charge|free\s+of\s+charge)\b", re.I)


def _clean_space(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _looks_garbled(text: str) -> bool:
    """
    Detect truly broken digital text (bad encoding / unreadable noise).
    IMPORTANT: Many PDFs extract with lots of whitespace/layout artifacts.
    That should NOT force OCR if the text still contains strong quote signals.
    """
    if not text:
        return True

    t = text.strip()

    # Short text is not necessarily "garbled" — could be a cover page, or a short quote.
    # We'll let other logic decide whether OCR is needed (e.g., min lengths / currency).
    if len(t) < 60:
        return False

    # Replacement characters / control chars are strong indicators of garbling
    bad = sum(1 for ch in t if ch == "\ufffd" or ord(ch) < 9)
    if bad / max(1, len(t)) > 0.01:
        return True

    # If we see strong "quote-like" signals, do NOT call it garbled even if layout is messy.
    lower = t.lower()
    strong_signals = 0
    if CURRENCY_RE.search(t):
        strong_signals += 2
    if DATE_RE.search(t):
        strong_signals += 1
    if re.search(r"\b(quote|quotation|proposal|estimate|invoice)\b", lower):
        strong_signals += 2
    if re.search(r"\b(total|subtotal|grand\s*total|amount\s*due)\b", lower):
        strong_signals += 1
    if re.search(r"\b(item|items|description|desc|qty|quantity|unit\s*price|part|model)\b", lower):
        strong_signals += 1
    if re.search(r"\b(incoterms|exw|fca|dap|ddp|fob|cif|cfr)\b", lower):
        strong_signals += 1

    # Original "alnum ratio" check, but only apply it if we DON'T have strong signals.
    alnum = sum(1 for ch in t if ch.isalnum())
    alnum_ratio = alnum / max(1, len(t))

    if strong_signals >= 2:
        # We have enough structured evidence that the text is meaningful.
        return False

    # If there's very little alnum and no strong signals, it likely *is* garbled.
    if alnum_ratio < 0.12:
        return True

    # Long repeated characters are a typical corruption pattern
    if re.search(r"(.)\1\1\1\1\1\1\1\1", t):
        return True

    return False


def is_quote_number_valid(q: str) -> bool:
    if not q:
        return False

    q = clean_text(str(q)).strip()

    if len(q) < 4:
        return False
    
    if re.search(r"(?i)\b(valid|validity|days|remark|offer)\b", q):
        return False

    # 🔥 Reject validity / terms phrases
    if re.search(r"(?i)\b(valid|validity|days|remark|offer|expires?|expiration)\b", q):
        return False

    # must contain digit
    if not any(ch.isdigit() for ch in q):
        return False

    # safe characters only
    if not re.fullmatch(r"[A-Za-z0-9\-_\/]+", q):
        return False

    # reject generic tokens
    if q.lower() in {"valid", "validity", "quotation", "quote", "list"}:
        return False

    return True


def _best_ship_date_from_text(text: str) -> Optional[str]:
    """
    Returns a best-effort ship/delivery value:
    - Prefer explicit dated ship/delivery lines
    - Else return lead-time style expressions (e.g., "8-10 weeks after receipt of order", "6 weeks ARO")
    - Avoid lines that are really about validity/payment terms
    """
    if not text:
        return None

    text = _strip_page_break_tokens(text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # 1) Prefer labeled ship/delivery lines that contain an actual date
    best_date_line = None
    for ln in lines:
        if BAD_SHIP_CONTEXT_RE.search(ln):
            continue
        if SHIP_DATE_LABEL_RE.search(ln) and DATE_ANY_RE.search(ln):
            # Keep the whole line (your pipeline stores "Ship Date" as a string)
            best_date_line = ln
            break

    if best_date_line:
        return best_date_line

    # 2) Unlabeled explicit dates near ship/delivery keywords
    for ln in lines:
        if BAD_SHIP_CONTEXT_RE.search(ln):
            continue
        if re.search(r"(?i)\b(ship|delivery|eta|estimated\s+delivery|lead\s*time|shipment)\b", ln) and DATE_ANY_RE.search(ln):
            return ln

    # 3) Lead time extraction (weeks/days/months, ranges, ARO, after receipt)
    # Score lines that mention lead time / shipment / delivery and a duration
    best = ("", -1)
    for ln in lines:
        if BAD_SHIP_CONTEXT_RE.search(ln):
            continue
        m = LEAD_TIME_RE.search(ln)
        if not m:
            continue

        score = 0
        if re.search(r"(?i)\blead\s*time\b", ln):
            score += 20
        if re.search(r"(?i)\bshipment|ship|delivery\b", ln):
            score += 10
        if re.search(r"(?i)\bafter\s+receipt\s+of\s+order\b|\baro\b|a\.r\.o\.", ln):
            score += 10
        if len(ln) <= 140:
            score += 5

        if score > best[1]:
            best = (ln, score)

    if best[0]:
        return best[0]

    return None

def _normalize_year(y: str) -> str:
    y = (y or "").strip()
    if len(y) == 2:
        # assume 20xx for quotes
        return "20" + y
    return y

def _month_to_num(m: str) -> str:
    m = (m or "").strip().lower()
    mapping = {
        "jan": "01", "january": "01",
        "feb": "02", "february": "02",
        "mar": "03", "march": "03",
        "apr": "04", "april": "04",
        "may": "05",
        "jun": "06", "june": "06",
        "jul": "07", "july": "07",
        "aug": "08", "august": "08",
        "sep": "09", "sept": "09", "september": "09",
        "oct": "10", "october": "10",
        "nov": "11", "november": "11",
        "dec": "12", "december": "12",
    }
    return mapping.get(m, "00")

def harvest_site(text: str) -> Optional[str]:
    def _valid_site_block(site: str) -> bool:
        s = (site or "").strip()
        low = s.lower()

        if re.search(r"(?i)\b(submit\s+pos|orders@|supplier|vendor|remit\s+to|bill\s+from|ship\s+from)\b", s):
            return False

        if len(re.findall(r"\b\d{2,6}\s+[A-Za-z0-9.\- ]+\b", s)) >= 2:
            return False

        if not s:
            return False

        # ❌ reject label junk (THIS is your current bug)
        if re.search(r"(?i)\b(enduser|customer:\s*c?\d+|your reference|inquiry|requested quotation)\b", s):
            return False

        # ✅ require real address signals
        has_street = bool(re.search(r"\b\d{2,6}\s+[A-Za-z0-9.\- ]+\b", s))
        has_zip = bool(re.search(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b", s))
        has_country = "united states" in low or "usa" in low

        return has_street or has_zip or has_country
    blocks = extract_party_blocks(text)
    if "ship_to" in blocks:
        formatted = format_party_block(blocks["ship_to"])
        if formatted:
            return formatted
    if not text:
        return None

    lines = [clean_text(ln) for ln in text.splitlines() if clean_text(ln)]

    # Simple TE customer address fallback
    joined = "\n".join(lines)

    te_pos = joined.lower().find("te connectivity")
    if te_pos != -1:
        window = joined[te_pos:te_pos + 1000]

        street_m = re.search(
            r"(?i)\b(\d{2,6}\s+[A-Za-z0-9 .'-]+(?:Rd|Road|St|Street|Ave|Avenue|Blvd|Boulevard|Dr|Drive|Lane|Ln)\b)",
            window,
        )

        city_m = re.search(
            r"(?i)\b([A-Za-z .'-]+,\s*[A-Za-z .'-]+\s+\d{5}(?:-\d{4})?)\b",
            window,
        )

        if street_m and city_m:
            street = clean_text(street_m.group(1)).strip()
            city_state_zip = clean_text(city_m.group(1)).strip()

            return f"TE Connectivity | {street} | {city_state_zip}"[:200]

    # Remove legal/terms pages from site searching
    LEGAL_PAGE_RE = re.compile(
        r"(?i)\b("
        r"terms\s+and\s+conditions|acceptance:|limitation\s+of\s+liability|"
        r"confidential\s+information|waiver\s+and\s+severability|"
        r"payment\s+terms\s*&\s*credit|security\s+interest|"
        r"cancellation\s*&\s*termination"
        r")\b"
    )

    lines = [ln for ln in lines if not LEGAL_PAGE_RE.search(ln)]

    BAD_LINE_RE = re.compile(
        r"(?i)\b("
        r"email|fax|tel|ext|phone|contact|sales|reference|quote|date|terms|"
        r"shipping|handling|charges|page|total|subtotal|tax|"
        r"hs\s*code|general\s*information|custom|clearance|import\s*purposes|"
        r"sub\s*total|misc\.?\s*charges|"
        r"freight|carrier|transportation|delivery|shipment|claims|"
        r"responsibility|responsible|payment|prepaid|collect|"
        r"acceptance|acknowledgement|agreement|buyer|seller|liability|"
        r"confidential|warranty|security\s*interest|cancellation"
        r"controls?|fixtures?|wired|standards?|enclosures?|"
        r"plc|motor|drive|cabinet|assembly|system|equipment|"
        r")\b"
    )

    ADDRESS_HINT_RE = re.compile(
        r"""
        (
            \d{2,5}\s+[A-Za-z0-9.\- ]+   # street
            |
            [A-Za-z ]+,\s*[A-Z]{2}\s*\d{5}  # city, state zip
        )
        """,
        re.IGNORECASE | re.VERBOSE,
    )

    def _bad_site_text(site: str) -> bool:
        return bool(re.search(
            r"(?i)\b("
            r"remark|validity|quotation\s+valid|offer\s+validity|"
            r"payment|terms|delivery|shipping|freight|"
            r"agreement|acceptance"
            r")\b",
            site or ""
        ))
    
    # Fallback: quoted-to customer address block where city/state appears before street
    for i, ln in enumerate(lines):
        if re.search(r"(?i)\bquoted\s+to\b", ln) or (
            re.search(r"(?i)\bTE\s+Connectivity\b", ln)
            and i > 0
            and re.search(r"(?i)\bquoted\s+to\b", " ".join(lines[max(0, i-3):i+1]))
        ):
            block = [clean_text(x).strip() for x in lines[i:i + 18] if clean_text(x).strip()]

            street = ""
            city_state_zip = ""

            for b in block:
                if BAD_LINE_RE.search(b):
                    continue

                if re.search(
                    r"(?i)\b\d{2,6}\s+[A-Za-z0-9 .'-]+\b(?:Rd|Road|St|Street|Ave|Avenue|Blvd|Boulevard|Dr|Drive|Lane|Ln)\b",
                    b,
                ):
                    street = b

                if re.search(
                    r"(?i)\b[A-Za-z .'-]+,\s*[A-Za-z .'-]+\s+\d{5}(?:-\d{4})?\b",
                    b,
                ):
                    city_state_zip = b

            if street and city_state_zip:
                site = f"TE Connectivity | {street} | {city_state_zip}"
                if _valid_site_block(site):
                    return site[:200]

    for i, ln in enumerate(lines):
        if re.match(r"(?i)^to\s*:", ln):
            block = lines[i:i+6]

            addr = []
            for b in block:
                if BAD_LINE_RE.search(b):
                    continue
                if "@" in b:
                    continue
                if re.search(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", b):
                    continue

                if re.search(r"\d{2,6}\s+[A-Za-z]", b) or re.search(r"\b[A-Z]{2}\s+\d{5}\b", b):
                    addr.append(b)

            if addr:
                site = " | ".join(addr[:3])[:200]
                if _bad_site_text(site):
                    return None
                if re.match(r"(?i)^(remark|note|terms?)", site.strip()):
                    return None
                if _valid_site_block(site):
                    return site

    # 🔥 PASS 1: Look for "Quoted to" or similar blocks
    for i, ln in enumerate(lines):
        if re.search(r"(?i)\b(quoted\s*to|ship\s*to|sold\s*to|bill\s*to|customer)\b", ln):

            block = lines[i+1:i+7]

            addr = []

            for b in block:
                if not b:
                    continue

                # reject money / totals-looking lines
                if re.search(r"\$\s*\d|\b\d{1,3}(?:,\d{3})+(?:\.\d{2})?\b", b):
                    continue

                # ❌ reject obvious garbage
                if BAD_LINE_RE.search(b):
                    continue
                if "@" in b:
                    continue
                if b in {":", "-", "|"}:
                    continue

                # ❌ reject short meaningless words
                if len(b) <= 4:
                    continue

                if re.fullmatch(r"(?i)(attn|dept|department|contact)", b):
                    continue

                is_address_like = (
                    re.search(r"\d{2,6}\s+\w+", b) or                 # street: 123 Main
                    re.search(r"\b[A-Z]{2}\s+\d{5}\b", b) or          # state + zip
                    re.search(r"\b\d{5}(?:-\d{4})?\b", b) or          # zip
                    ("," in b and len(b) < 60)                        # city, state (short only)
                )

                if is_address_like:
                    addr.append(b)
                    continue

                if len(b.split()) > 10:
                    continue

                # allow company name ONLY if first line
                if not addr:
                    addr.append(b)

            # ✅ require at least 2 GOOD lines
            if len(addr) >= 1:
                site = " | ".join(addr[:3])[:200]
                if _bad_site_text(site):
                    return None
                if re.match(r"(?i)^(remark|note|terms?)", site.strip()):
                    return None
                if _valid_site_block(site):
                    return site
            
    for i, ln in enumerate(lines):
        if re.search(r"\b[A-Za-z ]+,\s*(?:[A-Z]{2}|[A-Za-z]+)\s+\d{5}", ln):
            if re.search(r"(?i)sales and engineering|manufacturing|corporate office", ln):
                continue
            site = ln

            if i > 0:
                prev = lines[i - 1]
                if re.search(r"\d{1,5}\s+\w+", prev):
                    site = prev + " | " + site

            site = site[:200]
            if _bad_site_text(site):
                return None
            if re.match(r"(?i)^(remark|note|terms?)", site.strip()):
                return None
            if _valid_site_block(site):
                return site

    # 🔥 PASS 2: Look for address-like sequences anywhere
    for i in range(len(lines) - 2):
        chunk = lines[i:i+3]
        chunk_text = " ".join(chunk)

        # reject terms/freight/legal chunks
        if BAD_LINE_RE.search(chunk_text):
            continue

        # reject chunks with money/totals
        if re.search(r"\$\s*\d|\b\d{1,3}(?:,\d{3})+(?:\.\d{2})?\b", chunk_text):
            continue

        if any(ADDRESS_HINT_RE.search(x) for x in chunk):
            cleaned = []
            for x in chunk:
                if BAD_LINE_RE.search(x):
                    continue
                cleaned.append(x)

            if cleaned:
                site = " | ".join(cleaned[:3])[:200]

                if _bad_site_text(site):
                    return None

                if re.match(r"(?i)^(remark|note|terms?)", site.strip()):
                    return None

                if _valid_site_block(site):
                    return site
                
    # Fallback: TE Connectivity address block near top of quote
    for i, ln in enumerate(lines[:40]):
        if re.search(r"(?i)\bTE\s+Connectivity\b", ln):
            block = lines[i:i + 5]
            addr = []

            for b in block:
                b = clean_text(b).strip()

                b = re.sub(r"(?i)\bcell\s*:\s*\d{3}[-.\s]?\d{3}[-.\s]?\d{4}", "", b).strip()
                b = re.sub(r"(?i)\bemail\s*:\s*\S+", "", b).strip()

                if not b:
                    continue

                if re.search(r"(?i)\b(attn|dear|reference|proposal)\b", b):
                    continue

                if re.search(r"(?i)\bTE\s+Connectivity\b", b):
                    addr.append("TE Connectivity")
                    continue

                if re.search(r"\d{2,6}\s+[A-Za-z]", b) or re.search(r"\b[A-Z]{2}\s+\d{5}\b", b):
                    addr.append(b)

            site = " | ".join(addr[:3]).strip()
            if site and _valid_site_block(site):
                return site[:200]

    return None

def harvest_quote_from_text(text: str) -> Optional[str]:
    if not text:
        return None

    # Prefer strongest label-based patterns first
    m = QUOTE_NUMBER_STRONG_RE.search(text)
    if m:
        v = (m.group(2) or "").strip()
        return v if is_quote_number_valid(v) else None

    m = QUOTE_RE.search(text)
    if m:
        v = (m.group(3) or "").strip()
        return v if is_quote_number_valid(v) else None

    # Common "Reference / Ref / Document No" patterns in many quotes
    m = QUOTE_NUMBER_REFERENCE_RE.search(text)
    if m:
        v = (m.group(2) or "").strip()
        return v if is_quote_number_valid(v) else None

    m = QUOTE_NUMBER_DOCNO_RE.search(text)
    if m:
        v = (m.group(2) or "").strip()
        return v if is_quote_number_valid(v) else None

    # Q-like tokens (Q-123456, Q_123456, Q123456)
    m = QUOTE_NUMBER_QTOKEN_RE.search(text)
    if m:
        v = (m.group(1) or "").strip()
        return v if is_quote_number_valid(v) else None

    # Existing generic numeric fallback
    m = QNUM_GENERIC_RE.search(text)
    if m:
        raw = (m.group(0) or "").strip()
        raw = re.sub(r"(?i)^quote\s*[:#]?\s*", "", raw).strip()
        raw = re.sub(r"\s+", "", raw)
        return raw or None

    return None


def harvest_customer(text: str) -> Optional[str]:
    if not text:
        return None
    if re.search(r"\bTE\s+Connectivity\b", text, re.I):
        return "TE Connectivity"
    m = re.search(r"\bCustomer\s*[:\-]\s*(.{2,80})", text, re.I)
    if m:
        return clean_text(m.group(1))[:80]
    return None

def harvest_supplier_sales_rep(text: str) -> Optional[str]:
    if not text:
        return None
    
    BAD_VALUES = re.compile(
        r"(?i)\b("
        r"misc|charges|shipping|handling|tax|total|subtotal|"
        r"dept|department|customer\s*service|terms|net\s*\d+|"
        r"quote|reference|page|change|fax|tel|phone"
        r")\b"
    )
    
    NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")

    def is_valid_name(s: str) -> bool:
        if not s or BAD_VALUES.search(s):
            return False

        # ❌ reject "To: Name"
        if re.search(r"(?i)^to\s*:", s):
            return False

        # ❌ reject TE customer names
        if re.search(r"(?i)te\s+connectivity", s):
            return False

        return bool(NAME_RE.fullmatch(s.strip()))

    # Explicit contact person patterns (vendor-agnostic)
    m = re.search(
        r"(?i)supplier'?s?\s+contact\s*person\s*[:：]\s*([A-Za-z][A-Za-z\s]+)",
        text
    )
    if m:
        rep = clean_text(m.group(1)).strip()
        return rep[:80]

    lines = [clean_text(ln) for ln in text.splitlines() if clean_text(ln)]

    # Signature block: Best regards, / Sincerely, / Regards, then name + title
    SIGNOFF_RE = re.compile(r"(?i)^(best\s+regards|regards|sincerely|thank\s+you),?$")

    TITLE_RE = re.compile(
        r"(?i)\b("
        r"sales|engineer|manager|representative|account|director|specialist|"
        r"president|owner|coordinator"
        r")\b"
    )

    for i, ln in enumerate(lines):
        if SIGNOFF_RE.match(ln.strip()):
            block = lines[i + 1:i + 6]

            for j, b in enumerate(block):
                b = clean_text(b).strip()

                if not b:
                    continue

                if "@" in b or BAD_VALUES.search(b):
                    continue

                if is_valid_name(b):
                    # Prefer if a title follows the name
                    next_line = block[j + 1] if j + 1 < len(block) else ""
                    if TITLE_RE.search(next_line):
                        return b[:80]

                    return b[:80]

    if not lines:
        return None

    EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

    def name_from_email(email: str) -> str:
        local = email.split("@")[0]
        parts = re.split(r"[._\-]+", local)
        parts = [p.capitalize() for p in parts if p]
        if len(parts) >= 2:
            return " ".join(parts[:3])
        return ""

    def get_supplier_domain(text: str) -> str:
        emails = EMAIL_RE.findall(text)
        domains = []
        for e in emails:
            dom = e.split("@")[1].lower()
            if dom != "te.com":
                domains.append(dom)
        if not domains:
            return ""
        return max(set(domains), key=domains.count)

    supplier_domain = get_supplier_domain(text)

    candidates = []

    def push(score, val):
        if not is_valid_name(val):
            return
        candidates.append((score, val))

    # -------------------------
    # 1. Sales Contact block (highest priority)
    # -------------------------
    for i, ln in enumerate(lines):
        if re.search(r"(?i)sales\s*contact|sales\s*rep", ln):

            block = lines[max(0, i-5):min(len(lines), i+6)]

            for b in block:
                # emails first (strongest)
                for email in EMAIL_RE.findall(b):
                    dom = email.split("@")[1].lower()
                    name = name_from_email(email)

                    if not name:
                        continue

                    if dom == supplier_domain:
                        push(1.5, name)   # 🔥 highest
                    elif dom == "te.com":
                        continue   # ❌ heavily penalize
                    else:
                        push(0.7, name)

            # fallback: direct names near label
            for b in block:
                # ❌ skip customer "To:" lines
                if re.search(r"(?i)\bto\s*:", b):
                    continue

                if is_valid_name(b):
                    push(1.0, b)

    # -------------------------
    # 2. Global supplier email fallback
    # -------------------------
    for ln in lines:
        for email in EMAIL_RE.findall(ln):
            dom = email.split("@")[1].lower()
            name = name_from_email(email)

            if not name:
                continue

            if dom == supplier_domain:
                push(1.2, name)
            elif dom == "te.com":
                continue  # ❌ skip TE emails globally
            else:
                push(0.6, name)

    if not candidates:
        return None

    # dedupe + sort
    seen = set()
    candidates = sorted(candidates, key=lambda x: x[0], reverse=True)

    for score, val in candidates:
        key = val.lower()
        if key not in seen:
            return val
        seen.add(key)

    return None

def extract_party_blocks(text: str, max_lines_after: int = 6) -> Dict[str, List[str]]:
    """
    Extract labeled party blocks like Sold To / Bill To / Ship To / Customer.
    Returns {label: [lines...]}.
    """
    blocks: Dict[str, List[str]] = {}
    if not text:
        return blocks

    text = _strip_page_break_tokens(text)
    lines = [ln.rstrip() for ln in text.splitlines()]

    i = 0
    while i < len(lines):
        ln = lines[i]
        m = CUSTOMER_BLOCK_LABEL_RE.match(ln)
        if not m:
            i += 1
            continue

        label = m.group(1).strip().lower().replace(" ", "_")  # sold_to, bill_to, ship_to, customer
        first_tail = clean_text(m.group(2) or "").strip()

        block: List[str] = []
        if first_tail:
            block.append(first_tail)

        # capture following lines
        j = i + 1
        while j < len(lines) and len(block) < max_lines_after:
            nxt = (lines[j] or "").strip()
            if not nxt:
                # allow a blank line inside block but don’t keep many
                j += 1
                continue
            if BLOCK_STOP_RE.match(nxt):
                break
            # stop if looks like a section divider
            if nxt.startswith("---") or nxt.lower().startswith("page "):
                break
            block.append(clean_text(nxt))
            j += 1

        if block:
            blocks[label] = block

        i = j
    return blocks


def pick_party_name_from_block(block: List[str]) -> str:
    """
    Choose the most likely company/person name from a party block.
    Typically the first non-empty line that isn't phone/email/address-only.
    """
    if not block:
        return ""

    for ln in block:
        v = (ln or "").strip(" ,.-")
        if not v:
            continue
        if EMAIL_RE.search(v) or PHONE_RE.search(v):
            continue
        # reject lines that are mostly digits/zip codes
        if sum(ch.isdigit() for ch in v) >= 8 and len(v) <= 15:
            continue
        # reject address-only cues (keep names like "TE Connectivity" though)
        if re.search(r"(?i)\b(street|st\.|ave|road|rd\.|blvd|suite|ste\.|floor|fl\.|zip)\b", v) and len(v) < 18:
            continue
        return v[:80]
    return ""

def format_party_block(block: List[str], max_lines: int = 5) -> str:
    """
    Convert a party block into a single string for the JSON fields:
      "Company | Address line 1 | City, ST ZIP | Country"
    Keeps it compact and readable in your UI/email generation.
    """
    if not block:
        return ""

    cleaned: List[str] = []
    for ln in block:
        v = (ln or "").strip()
        if not v:
            continue
        # Drop obvious noise
        if v.lower().startswith("page "):
            continue
        cleaned.append(v)

    cleaned = cleaned[:max_lines]
    return " | ".join(cleaned)[:240]

def harvest_parties(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not text:
        return out

    # --- helpers ---
    def _is_address_like(s: str) -> bool:
        s = (s or "").strip()
        if not s:
            return False
        # city, state zip OR zip alone OR "United States"
        if re.search(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b", s):
            return True
        if re.search(r"\b\d{5}(?:-\d{4})?\b", s):
            return True
        if re.search(r"\b(United States|USA|US)\b", s, re.I):
            return True
        # begins with street-like number
        if re.match(r"^\d{2,6}\s+\w+", s):
            return True
        return False

    def _is_company_like(s: str) -> bool:
        s = (s or "").strip()
        if not s:
            return False
        if _is_address_like(s):
            return False
        # Has company-ish suffix OR multiple capitalized tokens
        if re.search(r"\b(inc\.?|llc|ltd\.?|limited|gmbh|s\.a\.|sarl|corp\.?|corporation|company|co\.)\b", s, re.I):
            return True
        words = [w for w in re.split(r"\s+", s) if w]
        cap_words = sum(1 for w in words if re.match(r"^[A-Z][A-Za-z&'.-]+$", w))
        return cap_words >= 2 and len(s) <= 80

    def _header_company_candidate(text_: str) -> str:
        # look at the very top of the doc (where letterhead lives)
        top = "\n".join([ln.strip() for ln in text_.splitlines()[:40] if ln.strip()])
        # remove filename lines if present
        top = re.sub(r"(?im)^FILENAME:.*$", "", top).strip()

        # pick the first company-like line that isn't TE Connectivity
        for ln in top.splitlines():
            lnc = clean_text(ln).strip()
            if not lnc:
                continue
            if re.search(r"\bTE\s+Connectivity\b", lnc, re.I):
                continue
            if _is_company_like(lnc):
                return lnc[:80]
        return ""

    # --- Supplier: 1) explicit label ---
    m = re.search(r"\bSupplier\s*[:\-]\s*(.{2,80})", text, re.I)
    if m:
        cand = clean_text(m.group(1)).strip()
        if cand and not _is_address_like(cand):
            out["Supplier"] = cand[:80]

    # --- Supplier: 2) try header letterhead if missing or bad ---
    if not out.get("Supplier"):
        cand = _header_company_candidate(text)
        if cand:
            out["Supplier"] = cand[:80]

    # If supplier still ended up as an address somehow, blank it
    if out.get("Supplier") and _is_address_like(out["Supplier"]):
        out["Supplier"] = ""

    # Sales rep
    m = re.search(r"\b(Sales\s*Rep|Contact|Attn|Prepared\s+By)\s*[:\-]?\s*(.{2,80})", text, re.I)
    if m:
        out["Supplier Sales Rep"] = clean_text(m.group(2))[:80]

    # Site
    site = harvest_site(text)
    if site:
        out["Site"] = site

    # Customer (your existing helper)
    te = harvest_customer(text)
    if te:
        out["Customer"] = te

    return out

def harvest_total_amount(text: str) -> Optional[str]:
    """
    Vendor-agnostic total picker:
    - Prefer strong "grand total / amount due / quote total" lines with currency
    - Avoid subtotal/tax lines
    - Avoid discount-only lines, but allow "total ... less discount $X" as net total
    - Avoid global "last currency anywhere" unless we have supporting total context
    """
    if not text:
        return None

    text = _strip_page_break_tokens(text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    best_val = None
    best_score = -10**9

    for idx, ln in enumerate(lines):
        # Must contain currency to be a candidate
        cur_matches = CURRENCY_RE.findall(ln)
        if not cur_matches:
            continue

        # Normalize currency match output shape (your CURRENCY_RE sometimes returns tuples)
        def _pick_last_currency(cm):
            last = cm[-1]
            if isinstance(last, tuple):
                last = next((x for x in last if x), "")
            return clean_text(str(last))

        val = _pick_last_currency(cur_matches)

        score = 0

        # Strong "total" cues
        if TOTAL_STRONG_RE.search(ln):
            score += 80
        if re.search(r"(?i)\btotal\b", ln):
            score += 10

        # Prefer later lines slightly (totals often near the end)
        score += int((idx / max(1, len(lines))) * 10)

        # Penalize subtotal/tax
        if SUBTOTAL_OR_TAX_RE.search(ln):
            score -= 60

        # Discount handling
        if DISCOUNT_LIKE_RE.search(ln):  # your existing discount regex :contentReference[oaicite:4]{index=4}
            # Pure discount line? drop hard.
            if DISCOUNT_ONLY_LINE_RE.search(ln) and not DISCOUNT_NET_OK_RE.search(ln):
                score -= 200
            else:
                # "total ... less discount $X" is often the final net payable
                if DISCOUNT_NET_OK_RE.search(ln):
                    score += 40
                else:
                    score -= 15

        # Avoid obvious "amount due: $0.00" style traps if present
        if re.search(r"(?i)\b0\.00\b", ln):
            score -= 10

        if score > best_score:
            best_score = score
            best_val = val

    if best_val:
        return best_val

    # If nothing line-based worked, fall back to SUMMARY_TOTAL_RE but still avoid discount-only chunks
    for m in SUMMARY_TOTAL_RE.finditer(text):  # your existing summary pattern :contentReference[oaicite:5]{index=5}
        chunk = m.group(0)
        cm = CURRENCY_RE.search(chunk)
        if not cm:
            continue
        if DISCOUNT_ONLY_LINE_RE.search(chunk) and not DISCOUNT_NET_OK_RE.search(chunk):
            continue
        return clean_text(cm.group(0))

    return None


def harvest_meta_fields(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not text:
        return out

    text = _strip_page_break_tokens(text)

    m_explicit = re.search(
        r"(?i)\b("
        r"quotation\s*no\.?|"
        r"quote\s*no\.?|"
        r"reference\s*no\.?|"
        r"document\s*no\.?"
        r")\b\s*[:：#]?\s*([A-Z0-9\-_/]{5,})",
        text
    )
    if m_explicit:
        qv = m_explicit.group(2).strip()
        if is_quote_number_valid(qv):
            out["Quote Number"] = qv

    m = re.search(r"\b(Date|Dated)\s*[:\-]\s*([0-9]{1,4}[-/][0-9]{1,2}[-/][0-9]{1,4})\b", text, re.I)
    if m:
        out["Date"] = m.group(2)
    else:
        # numeric anywhere
        m2 = DATE_RE.search(text)
        if m2:
            out["Date"] = m2.group(0)
        else:
            # Month name formats: "May 5, 2025"
            m3 = MONTH_NAME_DATE_RE.search(text)
            if m3:
                mm = _month_to_num(m3.group(1))
                dd = str(int(m3.group(2))).zfill(2)
                yy = _normalize_year(m3.group(3))
                out["Date"] = f"{mm}/{dd}/{yy}"
            else:
                # "5 May 2025" or "5-May-25"
                m4 = DAY_MONTH_NAME_DATE_RE.search(text)
                if m4:
                    dd = str(int(m4.group(1))).zfill(2)
                    mm = _month_to_num(m4.group(2))
                    yy = _normalize_year(m4.group(3))
                    out["Date"] = f"{mm}/{dd}/{yy}"

    q = out.get("Quote Number", "")
    m = QUOTE_NUMBER_STRONG_RE.search(text)
    if m:
        candidate = (m.group(2) or "").strip()

        if is_quote_number_valid(candidate):
            q = candidate

    if not is_quote_number_valid(q):
        q2 = harvest_quote_from_text(text)
        if q2 and is_quote_number_valid(q2):
            q = q2

    if not is_quote_number_valid(q):
        # Only allow token fallback if near quote/reference wording
        CONTEXT_RE = re.compile(
            r"(?i)\b(quote|quotation|reference|ref\.?|document\s*no\.?|doc\s*no\.?)\b"
        )

        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        for ln in lines:
            if not CONTEXT_RE.search(ln):
                continue
            for tok in QUOTE_TOKEN_FALLBACK_RE.findall(ln):
                if is_quote_number_valid(tok):
                    q = tok
                    break
            if is_quote_number_valid(q):
                break

    if is_quote_number_valid(q):
        if not re.search(r"(?i)\b(valid|days|remark|offer|validity)\b", q):
            out["Quote Number"] = q

    ship_line = _best_ship_date_from_text(text)
    if ship_line:
        out["Ship Date"] = ship_line

    return out


def harvest_incoterms_code(text: str) -> Optional[str]:
    """
    Vendor-agnostic Incoterms extraction.
    Prefer codes near Incoterms/shipping/delivery context.
    Avoid picking codes that appear only in legal boilerplate.
    """
    if not text:
        return None

    text = _strip_page_break_tokens(text)

    # 1) Strong labeled pattern: "INCOTERMS ... DDP"
    m = INCOTERM_LABELED_RE.search(text)
    if m:
        return (m.group(1) or "").upper().strip() or None

    # 2) Line-scored search: look for codes near context words
    best = ("", -1)  # (code, score)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    for ln in lines:
        # 🔥 MOVE THIS TO THE TOP (before ANY matching)
        if re.search(r"(?i)\bnet\s*\d+\b", ln):
            continue

        # Skip legal boilerplate
        if INCOTERM_BAD_CONTEXT_RE.search(ln) and not INCOTERM_CONTEXT_RE.search(ln):
            continue

        codes = [c.upper() for c in INCOTERM_RE.findall(ln)]
        if not codes:
            continue

        score = 0
        if INCOTERM_CONTEXT_RE.search(ln):
            score += 50

        # Prefer explicit separators like ":" which often indicates a field label
        if re.search(r"(?i)\bincoterms?\b\s*[:\-]", ln):
            score += 20

        # Prefer shorter, more “field-like” lines over long paragraphs
        if len(ln) <= 120:
            score += 10
        elif len(ln) >= 220:
            score -= 10

        # Prefer lines that also mention a place/term word (Destination/Origin/Delivered)
        if re.search(r"(?i)\b(destination|origin|delivered|customer\s+place|named\s+place)\b", ln):
            score += 10

        # If multiple codes appear, choose the first one on the best-scoring line
        code = codes[0]

        if re.search(r"(?i)\bnet\s*\d+\b", ln):
            continue

        if score > best[1]:
            best = (code, score)

    if best[0]:
        return best[0]

    # 3) Last resort: global search, but avoid pages that are heavily legal
    # If the whole document is very “termsy”, don't guess.
    if TERMSY_RE.search(text) and not INCOTERM_CONTEXT_RE.search(text):
        return None

    m = INCOTERM_RE.search(text)
    return (m.group(1).upper().strip() if m else None)


def harvest_requester(text: str) -> Optional[str]:
    if not text:
        return None
    emails = EMAIL_RE.findall(text)
    if not emails:
        return None
    for e in emails:
        el = e.lower()
        if any(bad in el for bad in ["sales@", "info@", "support@", "service@"]):
            continue
        return e
    return emails[0] if emails else None


def harvest_ship_together(text: str) -> Optional[bool]:
    if not text:
        return None
    if SHIP_TOGETHER_NEG_RE.search(text):
        return False
    if SHIP_TOGETHER_POS_RE.search(text):
        return True
    return None


def normalize_cost_loose(s: str, _unused=None) -> str:
    """
    Backwards-compat: pipeline may call normalize_cost_loose(value, body_only/log/etc).
    Second arg is ignored.
    """
    if not s:
        return ""
    ss = str(s).strip()
    m = re.search(r"(\d[\d,]*(?:\.\d{1,2})?)", ss)
    if not m:
        return clean_text(ss)
    num = m.group(1).replace(",", "")
    try:
        val = float(num)
        return f"${val:,.2f}"
    except Exception:
        return clean_text(ss)


def make_hints_block(items_raw: List[Dict[str, str]], total_amt: Optional[str], meta_hints: Dict[str, str]) -> str:
    lines: List[str] = []
    lines.append("STRUCTURED_HINTS:")
    for k in ["Quote Number", "Date", "Supplier", "Supplier Sales Rep", "Customer", "Requester", "Site", "Cost", "Ship Date"]:
        v = (meta_hints or {}).get(k, "")
        if v:
            # Quote the hint value to make the exact substring explicit for the model
            lines.append(f'- {k}: "{clean_text(v)}"')

    if total_amt:
        lines.append(f"- Total Amount (heuristic): {clean_text(total_amt)}")

    lines.append("")
    lines.append("LINE_ITEMS_DETECTED:")
    if not items_raw:
        lines.append("- (none)")
    else:
        for it in items_raw[:80]:
            desc = clean_text(it.get("desc", ""))[:180]
            qty = clean_text(it.get("qty", ""))[:20]
            if qty:
                lines.append(f'- Item: "{desc}" | Qty: "{qty}"')
            else:
                lines.append(f'- Item: "{desc}"')

    return "\n".join(lines)

def _domain_to_company_guess(domain: str) -> str:
    """
    best-effort: 'emicorp.com' -> 'Emicorp'
    """
    if not domain:
        return ""
    d = domain.lower().strip()
    d = re.sub(r"^(mail|smtp|mx|www|secure)\.", "", d)
    root = d.split(".")[0]
    if not root or len(root) < 2:
        return ""
    return root.replace("-", " ").replace("_", " ").strip().title()


def extract_contact_email(text: str) -> Optional[str]:
    """
    Pick a 'best' email from the text.
    Avoid generic inboxes when possible.
    """
    if not text:
        return None
    emails = EMAIL_RE.findall(text)
    if not emails:
        return None
    for e in emails:
        el = e.lower()
        if any(bad in el for bad in ["sales@", "info@", "support@", "service@", "noreply@", "no-reply@"]):
            continue
        return e
    return emails[0]

def extract_supplier_candidates(text: str, max_cands: int = 20) -> List[str]:
    """
    Weak heuristic list of likely company/vendor lines.
    Prefer suffixes (Inc/LLC/etc) and header-ish lines.
    """
    if not text:
        return []

    BAD_SUPPLIER_RE = re.compile(
        r"(?i)\b("
        r"quote|date|page|shipping|handling|charges|terms|net|"
        r"reference|expires|change"
        r")\b"
    )

    cands: List[str] = []
    for ln in text.splitlines():
        s = clean_text(ln).strip()
        # ❌ reject attention / header noise
        if re.search(r"(?i)^\*?attention\*?$", s):
            continue
        # ❌ reject "To:" lines
        if re.search(r"(?i)^to\s*:", s):
            continue
        # ❌ reject legal definition lines
        if re.search(r"(?i)^definitions?:", s):
            continue
        if re.fullmatch(r"[A-Z0-9\-]{4,}", s):
            continue
        if not s:
            continue

        # Reject equipment/spec sentences that contain company-like words
        if re.search(
            r"(?i)\b("
            r"is\s+provided|provided\s+standard|includes?|consists?|"
            r"controls?|fixtures?|wired|standards?|enclosures?|"
            r"plc|motor|drive|cabinet|assembly|system|equipment"
            r")\b",
            s,
        ):
            continue

        # Reject table headers / spec rows (vendor-agnostic)
        if re.search(
            r"(?i)\b("
            r"product|quantity|unit\s*price|total\s*amount|description|specification|"
            r"model|part|qty|price"
            r")\b",
            s
        ):
            continue

        if re.search(
            r"(?i)\b(adapter|cable|model|reader|assembly|mounting|bracket|unit|accessory|ethernet)\b",
            s
        ):
            continue

        if s == "<<page_break>>":
            continue

        if len(s) < 3 or len(s) > 80:
            continue
        # ❌ reject single-word junk (unless it has company suffix)
        if len(s.split()) == 1 and not COMPANY_SUFFIX_RE.search(s):
            continue
        if "@" in s:
            continue

        # Reject obvious non-supplier label/noise lines
        if BAD_SUPPLIER_RE.search(s):
            continue

        # --- Reject lines that are clearly NOT a supplier name (addresses/phones/generic sentences) ---
        if PHONE_RE.search(s):
            continue
        digit_count = sum(ch.isdigit() for ch in s)
        if digit_count >= 6:
            continue

        if re.search(
            r"(?i)\b(ave|avenue|st|street|rd|road|blvd|boulevard|dr|drive|ln|lane|hwy|highway|suite|ste|floor|fl|building|bldg|p\.?\s*o\.?\s*box|po\s*box)\b",
            s,
        ):
            continue

        if re.search(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b", s):
            continue

        if re.search(r"(?i)\b(the company|company is located|located at|our address|headquarters)\b", s):
            continue

        if "•" in s or "·" in s:
            continue

        if COMPANY_SUFFIX_RE.search(s):
            cands.append(s[:80])
        elif (
            sum(ch.isalpha() and ch.isupper() for ch in s) >= 6
            and not re.search(r"\d", s)
            and len(s.split()) <= 4
        ):
            cands.append(s.title()[:80])

        if len(cands) >= max_cands:
            break

        if "<<" in s:
            continue

        if re.search(
            r"(?i)\b("
            r"product|quantity|unit\s*price|total\s*amount|description|specification|"
            r"model|part|qty|price|control|system|oven|tension"
            r")\b",
            s
        ):
            continue
        
        if COMPANY_SUFFIX_RE.search(s):
            cands.append(s[:80])
            continue

    # de-dup preserve order
    seen = set()
    out: List[str] = []
    for x in cands:
        k = re.sub(r"\s+", " ", x).strip().lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(re.sub(r"\s+", " ", x).strip())
    return out

def extract_supplier_from_labeled_lines(text: str, customer_hint: str = "") -> str:
    """
    Extract supplier using explicit labels (Vendor/Issued By/Remit To/etc).
    Vendor-agnostic and higher precision than header guessing.
    """
    if not text:
        return ""
    text = _strip_page_break_tokens(text)

    cust_low = (customer_hint or "").strip().lower()

    for m in SUPPLIER_LABEL_RE.finditer(text):
        raw = clean_text(m.group(2)).strip()
        if not raw or len(raw) < 3:
            continue

        # Trim trailing shipping/terms fragments that sometimes get captured
        raw = re.sub(SUPPLIER_TAIL_TRIM_RE, "", raw).strip(" ,.-")

        # Reject obvious junk
        if PHONE_RE.search(raw):
            continue
        if EMAIL_RE.search(raw):
            continue
        if SUPPLIER_BAD_VALUE_RE.search(raw):
            continue
        if sum(ch.isdigit() for ch in raw) >= 6:
            continue

        # Avoid returning the customer as supplier
        if cust_low and cust_low == raw.lower():
            continue
        if raw.lower() in {"te connectivity", "te"} and cust_low != raw.lower():
            # TE appears often as the customer; don't pick it as supplier unless customer_hint says so
            continue

        return raw[:80]

    return ""

def resolve_supplier_from_text(text: str, customer_hint: str = "") -> str:
    """
    Choose a supplier candidate with simple evidence scoring.
    Leaves blank if uncertain.
    """
    if not text:
        return ""

    text = _strip_page_break_tokens(text)

    # 1) Highest precision: labeled supplier lines (Vendor/Issued By/Remit To/etc.)
    labeled = extract_supplier_from_labeled_lines(text, customer_hint=customer_hint)
    if labeled:
        return labeled

    email = extract_contact_email(text) or ""
    domain_guess = ""
    if email and "@" in email:
        domain_guess = _domain_to_company_guess(email.split("@", 1)[1])

    cands = extract_supplier_candidates(text)
    if not cands and domain_guess:
        # if nothing explicit, allow domain guess as last resort (low confidence)
        cands = [domain_guess]

    head = (text[:2000] or "").lower()

    def score(c: str) -> float:
        s = 0.0
        cl = (c or "").strip()
        # ❌ penalize generic words
        clean_cl = re.sub(r"[^a-z]", "", cl.lower())
        if clean_cl in {"attention", "included", "misc", "description"}:
            return -1.0
        if re.search(r"(?i)^definitions?:", cl):
            return -1.0
        # ❌ reject long sentence-like supplier names
        if len(cl.split()) > 8:
            return -1.0
        if re.search(r"(?i)freight|collect|shipping|delivery|terms|payment", cl):
            return -1.0
        if not cl:
            return -1.0
        if cl.lower() in head:
            s += 2.0
        if domain_guess and domain_guess.lower() in cl.lower():
            s += 6.0
        if COMPANY_SUFFIX_RE.search(cl):
            s += 3.0
        if re.search(r"(?i)^corp\b", cl):
            s -= 2.0
        # Penalize if it equals customer (common confusion)
        if customer_hint and cl.strip().lower() == customer_hint.strip().lower():
            s -= 2.0
        return s

    best = max(cands, key=score) if cands else ""
    if not best or score(best) < 0.5:
        return ""

    # Final sanity: must not look like an address/phone sentence
    bl = best.lower()
    if PHONE_RE.search(best):
        return ""
    if re.search(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b", best):
        return ""
    if re.search(r"(?i)\b(ave|street|road|boulevard|drive|suite|ste|located at)\b", best):
        return ""

    # Trim common trailing shipping/terms fragments accidentally captured with supplier
    best = re.sub(SUPPLIER_TAIL_TRIM_RE, "", best).strip(" ,.-")
    return best

def guess_from_filename(file_name: str) -> Dict[str, str]:
    """
    Extract lightweight hints from filename.
    """
    out: Dict[str, str] = {}
    if not file_name:
        return out

    file_name = _strip_page_break_tokens(file_name)

    base = file_name.rsplit("/", 1)[-1]
    base = re.sub(r"\.[A-Za-z0-9]+$", "", base)
    s = re.sub(r"[_\-]+", " ", base)
    s = re.sub(r"\s+", " ", s).strip()

    m = re.search(r"(?i)\b(?:quote|quotation|qt|q)\s*[#:\-]?\s*([A-Z0-9][A-Z0-9\-_\/]{5,})\b", s)
    if m:
        q = m.group(1).strip()
        if is_quote_number_valid(q):
            out["Quote Number"] = q

    if "Quote Number" not in out:
        toks = re.findall(r"\b[A-Z0-9][A-Z0-9\-_\/]{5,}\b", base.upper())
        for tok in toks:
            if is_quote_number_valid(tok):
                out["Quote Number"] = tok
                break

    m = re.search(r"(?i)\bPO\s*[#:\-]?\s*([A-Z0-9][A-Z0-9\-_\/]{4,})\b", s)
    if m:
        po = m.group(1).strip()
        if po.lower() not in {"number", "no", "po"}:
            out["PO Number"] = po

    if re.search(r"(?i)\bTE\s*Connectivity\b|\bTE\b", s):
        out["Customer"] = "TE Connectivity"

    m = re.search(r"(?i)^(.*?)\b(quote|quotation|qt|po)\b", s)
    if m:
        lead = clean_text(m.group(1)).strip(" -_#")
        if lead and len(lead) >= 3 and lead.lower() not in {"new", "final", "revised", "updated"}:
            out["Supplier"] = lead[:80]

    return out