from __future__ import annotations

from typing import Any, Dict, Iterable, List, Tuple

from .config import (
    FORCE_LLM,
    LLM_MIN_CORE_FIELDS_TO_SKIP,
    LLM_MIN_LINE_SCORE_TO_SKIP,
    SKIP_LLM_ON_STRONG_RULES,
    USE_LLM,
)


CORE_FIELDS = [
    "Quote Number",
    "Supplier",
    "Customer",
    "Date",
    "Cost",
]


def _clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def count_present_core_fields(data: Dict[str, Any]) -> int:
    return sum(1 for key in CORE_FIELDS if _clean(data.get(key)))


def line_items_look_strong(
    canonical_line_items: List[Dict[str, Any]],
    canon_score: float,
) -> bool:
    return bool(canonical_line_items) and float(canon_score or 0.0) >= float(
        LLM_MIN_LINE_SCORE_TO_SKIP
    )


def should_run_llm(
    *,
    current_data: Dict[str, Any],
    canonical_line_items: List[Dict[str, Any]],
    canon_score: float,
) -> Tuple[bool, Dict[str, Any]]:
    """
    Decide whether LLM should run for this extraction.
    """

    core_present = count_present_core_fields(current_data)
    strong_lines = line_items_look_strong(canonical_line_items, canon_score)

    debug = {
        "use_llm_enabled": USE_LLM,
        "force_llm": FORCE_LLM,
        "skip_llm_on_strong_rules": SKIP_LLM_ON_STRONG_RULES,
        "core_present": core_present,
        "core_threshold_to_skip": LLM_MIN_CORE_FIELDS_TO_SKIP,
        "strong_lines": strong_lines,
        "line_score": float(canon_score or 0.0),
        "line_threshold_to_skip": float(LLM_MIN_LINE_SCORE_TO_SKIP),
        "decision": None,
        "reason": None,
    }

    if not USE_LLM:
        debug["decision"] = False
        debug["reason"] = "USE_LLM disabled"
        return False, debug

    if FORCE_LLM:
        debug["decision"] = True
        debug["reason"] = "FORCE_LLM enabled"
        return True, debug

    if SKIP_LLM_ON_STRONG_RULES:
        if core_present >= LLM_MIN_CORE_FIELDS_TO_SKIP and strong_lines:
            debug["decision"] = False
            debug["reason"] = "Rule-based extraction already strong"
            return False, debug

    debug["decision"] = True
    debug["reason"] = "Need LLM for missing/weak fields"
    return True, debug