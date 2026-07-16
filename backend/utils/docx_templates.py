# backend/utils/docx_templates.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from io import BytesIO

from docx import Document


@dataclass
class ParsedTemplate:
    name: str
    description: Optional[str]
    subject_template: str
    body_template: str


def _extract_subject_from_lines(lines: list[str]) -> tuple[str, list[str]]:
    """
    Supports:
      - Subject: My subject
      - Subject:
        My subject
    Returns (subject, remaining_lines)
    """
    subject = ""
    out: list[str] = []

    i = 0
    while i < len(lines):
        ln_raw = lines[i]
        ln = ln_raw.strip()

        if ln.lower().startswith("subject:"):
            after = ln.split(":", 1)[1].strip()
            if after:
                subject = after
                i += 1
                continue

            # Subject: on its own line -> take next non-empty line
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                subject = lines[j].strip()
                # skip both Subject: and the subject line
                i = j + 1
                continue

            # Subject: but no next line
            i += 1
            continue

        out.append(ln_raw)
        i += 1

    return subject.strip(), out


def parse_docx_template(raw_bytes: bytes, filename: str) -> ParsedTemplate:
    """
    Reads a DOCX template and extracts:
      - subject_template (from 'Subject:' convention)
      - body_template (remaining text)
    """
    doc = Document(BytesIO(raw_bytes))

    # Collect paragraphs as lines
    lines: list[str] = []
    for p in doc.paragraphs:
        # keep original spacing reasonably
        text = (p.text or "").rstrip()
        lines.append(text)

    # Normalize CRLF-ish behavior
    # (docx paragraphs are already line-separated)
    subject, remaining = _extract_subject_from_lines(lines)

    # Build body: trim leading blank lines
    while remaining and not remaining[0].strip():
        remaining.pop(0)

    body = "\n".join(remaining).strip()

    # Default naming
    base_name = (filename or "Template").rsplit(".", 1)[0].strip() or "Template"

    return ParsedTemplate(
        name=base_name,
        description="Imported from DOCX",
        subject_template=subject,
        body_template=body,
    )