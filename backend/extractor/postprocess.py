# extractor/postprocess.py
from __future__ import annotations
from typing import Dict

from .heuristics import harvest_parties


def disambiguate_parties(data: Dict, src_text: str) -> Dict:
    """
    Conservative party fixups using anchored labels.
    """
    anchors = harvest_parties(src_text)
    sup_a = anchors.get("Supplier", "")
    cus_a = anchors.get("Customer", "")

    sup = (data.get("Supplier") or "").strip()
    cus = (data.get("Customer") or "").strip()

    # If model found supplier but missed customer, use anchored customer
    if sup and not cus and cus_a:
        data["Customer"] = cus_a

    # If model found customer but missed supplier, use anchored supplier
    if cus and not sup and sup_a:
        data["Supplier"] = sup_a

    # If TE appears in text, and supplier isn't TE, then customer is likely TE (only if missing)
    if (
        not (data.get("Customer") or "").strip()
        and "te connectivity" in (src_text or "").lower()
        and (data.get("Supplier") or "").strip()
        and (data.get("Supplier") or "").strip().lower() not in {"te connectivity"}
    ):
        data["Customer"] = "TE Connectivity"

    return data