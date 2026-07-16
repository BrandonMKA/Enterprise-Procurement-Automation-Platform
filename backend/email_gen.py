# -*- coding: utf-8 -*-
"""
PO Email Generator
Default template is based on your official PO email format.

Usage:
  python email_gen.py extracted.json
  python email_gen.py extracted.json --out email.txt --subject-out subject.txt
"""

from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

DEFAULT_CONFIRM_TO = "kellen.haile@te.com"

# -------------------------
# Incoterm Paragraphs
# -------------------------
INCOTERMS = {
    "FCA": """**Please ship FCA - Free Carrier, Origin via FedEx # 655308610 or if over 200 lbs or on a skid follow PO instructions for carrier. If no other instruction for skid or over 200lb please contact teconnectivity@t-insight.com to schedule shipment. Any questions with freight contact Buyer. No freight to be added to this PO and do not invoice for freight. Use only TE Collect carriers. If not using FedEx plan on contacting TE Logistics 1 week prior to shipment being ready so information can be exchanged in proactive manner.""",

    "EXW": """**Please ship EXW – Ex-Works via FedEx # 655308610 or if over 200 lbs or on a skid follow PO instructions for carrier. If no other instruction for skid or over 200lb please contact teconnectivity@t-insight.com to schedule shipment. Any questions with freight contact Buyer. No freight to be added to this PO and do not invoice for freight. Use only TE Collect carriers. If not using FedEx plan on contacting TE Logistics 1 week prior to shipment being ready so information can be exchanged in proactive manner.""",

    "DAP": """**This PO to be shipped Inco Terms DAP - TE Final Destination per PO.

Any questions with freight contact Buyer. Shipping costs are included in this PO. Do not utilize TE Carriers.""",

    "DDP": """**Please ship Inco Term DDP per quote utilizing SUPPLIER Carriers only and not TE carriers to final destination per PO. Any questions with freight contact Buyer. No freight to be added to this PO and do not invoice for freight.""",

    "DDU": """**Please ship Inco Term DDU per quote utilizing SUPPLIER Carriers only and not TE carriers to final destination per PO. Any questions with freight contact Buyer. No freight to be added to this PO and do not invoice for freight."""
}

SERVICE_RE = re.compile(r"\b(service|labor|labour|installation|training|consulting|engineering|commissioning)\b", re.I)


def _s(x: Any) -> str:
    return x if isinstance(x, str) else ("" if x is None else str(x))


def detect_service(items: List[Dict[str, str]]) -> bool:
    if not items:
        return False
    matches = 0
    for it in items:
        desc = _s(it.get("Item", ""))
        if SERVICE_RE.search(desc):
            matches += 1
    return matches == len(items)


def detect_unclear_items(items: List[Dict[str, str]]) -> List[str]:
    flags = []
    for it in items:
        desc = _s(it.get("Item", "")).strip()
        if desc and len(desc.split()) <= 1:
            flags.append(f'FLAG: Item may be model-only / unclear: "{desc}"')
    return flags


def build_line_items_block(items: List[Dict[str, str]]) -> str:
    if not items:
        return "0"
    out = []
    for i, it in enumerate(items, 1):
        desc = _s(it.get("Item", "")).strip()
        qty = _s(it.get("Quantity", "")).strip()
        out.append(f"{i}. {desc} (Qty: {qty})")
    return "\n".join(out)


def pick_incoterm(code: str) -> str:
    code = (code or "").upper()
    for key in INCOTERMS:
        if key in code:
            return INCOTERMS[key]
    return INCOTERMS["FCA"]  # default


def render_email(data: Dict[str, Any]) -> Tuple[str, str]:

    po = _s(data.get("PO Number", "")).strip()
    quote = _s(data.get("Quote Number", "")).strip()
    date = _s(data.get("Date", "")).strip()
    supplier = _s(data.get("Supplier", "")).strip()
    sales_rep = _s(data.get("Supplier Sales Rep", "")).strip()
    customer = _s(data.get("Customer", "")).strip()
    requester = _s(data.get("Requester", "")).strip()
    bu = _s(data.get("BU", "")).strip()
    site = _s(data.get("Site", "")).strip()
    cost = _s(data.get("Cost", "")).strip()
    ship_date = _s(data.get("Ship Date", "")).strip()
    ship_together = data.get("Ship Together", None)

    inc_obj = data.get("Incoterms", {}) or {}
    inc_code = _s(inc_obj.get("Code", "")).strip()

    items = data.get("Line Items", []) or []
    items = [it for it in items if isinstance(it, dict)]

    service_order = detect_service(items)
    flags = detect_unclear_items(items)

    headline = f"PO {po}, {supplier}, ITEM(S), {customer}, {bu}, {site}, {cost}"

    confirm_line = DEFAULT_CONFIRM_TO
    if requester:
        confirm_line += f" and {requester}"
    else:
        confirm_line += " and REQUESTER EMAIL"

    confirm_type = "Confirm best lead time." if service_order else "Confirm best ship date."
    incoterm_paragraph = "" if service_order else pick_incoterm(inc_code)

    include_ship_together = (
        not service_order and ship_together and len(items) > 1
    )

    lines = []
    lines.append("Hello,\n")
    lines.append(headline)
    lines.append("\nPlease review the attached PO and the notes below, and confirm as requested. Advise of any issues.\n")
    lines.append(f"***Please confirm receipt of this PO back to {confirm_line} in the next 1-2 business days.\n")
    lines.append(f"**Reference Quote # {quote} dated {date} from {sales_rep} to {customer}.\n")
    lines.append(f"**{confirm_type} Quote indicates {ship_date}.\n")
    lines.append("**REQUESTER is the PO \"Recipient\" and responsible for prompt GR creations upon receipt of all items.\n")
    lines.append("**Upload invoice only via the TE Supplier Portal (much preferred and most efficient) or if Portal is not an option follow directions on page 1 of the PO to e-mail invoice to TE AP, and at same time send a .pdf to Kellen and REQUESTER.\n")

    if include_ship_together:
        lines.append("**Ship all items together unless approved by buyer.\n")

    if incoterm_paragraph:
        lines.append(incoterm_paragraph + "\n")

    if flags:
        lines.append("\n----\nAuto Flags:")
        lines.extend(flags)

    lines.append("\nThank you,\n\nKellen")

    body = "\n".join(lines).rstrip() + "\n"
    subject = f"PO {po} | {supplier} | Quote {quote}"

    return subject, body


def load_json(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json_path")
    ap.add_argument("--out", default="")
    ap.add_argument("--subject-out", default="")
    args = ap.parse_args()

    data = load_json(args.json_path)
    subject, body = render_email(data)

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    else:
        print(body)

    if args.subject_out:
        Path(args.subject_out).write_text(subject + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
