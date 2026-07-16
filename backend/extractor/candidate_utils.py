from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Iterable, List, Optional
import re


@dataclass
class FieldCandidate:
    field: str
    value: str
    confidence: float
    method: str
    page: Optional[int] = None
    label: str = ""
    raw_text: str = ""
    region: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def clean_text(value: Any) -> str:
    s = "" if value is None else str(value)
    s = s.replace("\u00a0", " ")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def unique_candidates(candidates: Iterable[FieldCandidate]) -> List[FieldCandidate]:
    out: List[FieldCandidate] = []
    seen = set()

    for cand in candidates:
        if not cand:
            continue

        cand.value = clean_text(cand.value)
        if not cand.value:
            continue

        key = (cand.field, cand.value.lower(), cand.method, cand.label.lower())
        if key in seen:
            continue

        seen.add(key)
        out.append(cand)

    return out


def choose_best_candidate(candidates: Iterable[FieldCandidate], *, validator=None, min_confidence: float = 0.0) -> Optional[FieldCandidate]:
    pool = unique_candidates(candidates)

    if validator is not None:
        pool = [c for c in pool if validator(c.value)]

    pool = [c for c in pool if c.confidence >= min_confidence]

    if not pool:
        return None

    pool.sort(key=lambda c: (float(c.confidence), len(clean_text(c.value)), 1 if c.label else 0, 1 if c.raw_text else 0), reverse=True)
    return pool[0]


def candidates_to_debug(candidates: Iterable[FieldCandidate]) -> List[Dict[str, Any]]:
    return [c.to_dict() for c in unique_candidates(candidates)]


def build_meta_block(meta: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}

    for key, cand in meta.items():
        if isinstance(cand, FieldCandidate):
            out[key] = cand.to_dict()
        elif isinstance(cand, list):
            out[key] = candidates_to_debug(cand)
        else:
            out[key] = cand

    return out
