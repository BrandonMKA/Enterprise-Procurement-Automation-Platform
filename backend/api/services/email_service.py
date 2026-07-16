from __future__ import annotations

import re
from typing import Any

from jinja2 import Environment
from sqlalchemy.orm import Session

from db import crud
from email_gen import render_email
from utils.docx_templates import parse_docx_template


def list_email_templates_service(db: Session):
    templates = crud.list_email_templates(db)

    return {
        "templates": [
            {
                "id": t.id,
                "name": t.name,
                "description": t.description,
                "subject_template": t.subject_template,
                "body_template": t.body_template,
                "is_active": t.is_active,
            }
            for t in templates
        ]
    }


def upload_email_template_service(
    *,
    db: Session,
    template_path: str,
    original_filename: str,
):
    with open(template_path, "rb") as f:
        raw_bytes = f.read()

    parsed = parse_docx_template(raw_bytes, original_filename)

    template = crud.create_email_template(
        db,
        name=parsed.name,
        template_subject=parsed.subject_template,
        template_text=parsed.body_template,
        raw_json={"description": parsed.description},
    )

    return {
        "ok": True,
        "template_id": template.id,
        "id": template.id,
        "name": template.name,
    }


def delete_email_template_service(*, db: Session, template_id: int):
    deleted = crud.delete_email_template(db, template_id)
    if not deleted:
        return None

    return {
        "ok": True,
        "template_id": template_id,
    }


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _build_context(data):
    return dict(data or {})


def _render_template(text: str, context: dict):
    if not text:
        return ""

    text = re.sub(r"^\s*(Subject:|Body:)\s*", "", text, flags=re.IGNORECASE)

    env = Environment(autoescape=False)
    safe_context = {k: _clean(v) for k, v in context.items()}

    try:
        return env.from_string(text).render(**safe_context).strip()
    except Exception:
        def repl(match):
            key = match.group(1).strip()
            return str(safe_context.get(key, ""))

        return re.sub(r"{{\s*([^{}]+?)\s*}}", repl, text).strip()


def _extract_placeholders_from_text(text: str) -> list[str]:
    if not text:
        return []

    matches = re.findall(r"{{\s*([^{}]+?)\s*}}", text)
    seen = set()
    out = []

    for m in matches:
        key = m.strip()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(key)

    return out


def _is_missing_value(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def _preview_template_against_context(
    *,
    template_name: str,
    subject_template: str,
    body_template: str,
    order_id: int,
    context: dict[str, Any],
):
    available_fields = sorted(context.keys(), key=lambda x: str(x).lower())

    rendered_subject = _render_template(subject_template, context)
    rendered_body = _render_template(body_template, context)

    placeholders = _extract_placeholders_from_text(subject_template)
    body_placeholders = _extract_placeholders_from_text(body_template)
    placeholders = list(dict.fromkeys(placeholders + body_placeholders))

    missing_placeholders = [
        p for p in placeholders
        if _is_missing_value(context.get(p))
    ]

    return {
        "ok": True,
        "order_id": order_id,
        "template_name": template_name,
        "subject_template": subject_template,
        "body_template": body_template,
        "rendered_subject": rendered_subject,
        "rendered_body": rendered_body,
        "placeholders": placeholders,
        "missing_placeholders": missing_placeholders,
        "available_fields": available_fields,
    }


def preview_template_for_order_service(
    *,
    db: Session,
    order_id: int,
    template_id: int | None = None,
    extra_context: dict[str, Any] | None = None,
):
    order = crud.get_order(db, order_id)
    if not order:
        return None

    data = (
        crud.get_latest_order_edited_json(db, order_id=order_id)
        or crud.get_latest_order_json(db, order_id=order_id)
    )
    if not data:
        return None

    context = _build_context({**data, **(extra_context or {})})

    if template_id:
        template = crud.get_email_template(db, template_id)
        if not template:
            return None

        return _preview_template_against_context(
            template_name=template.name or "(Saved Template)",
            subject_template=template.subject_template or "",
            body_template=template.body_template or "",
            order_id=order_id,
            context=context,
        )

    rendered_subject, rendered_body = render_email(context)

    return {
        "ok": True,
        "order_id": order_id,
        "template_name": "(Default Template)",
        "subject_template": "",
        "body_template": "",
        "rendered_subject": rendered_subject,
        "rendered_body": rendered_body,
        "placeholders": [],
        "missing_placeholders": [],
        "available_fields": sorted(context.keys(), key=lambda x: str(x).lower()),
    }


def preview_local_template_for_order_service(
    *,
    db: Session,
    order_id: int,
    raw_bytes: bytes,
    filename: str,
    extra_context: dict[str, Any] | None = None,
):
    order = crud.get_order(db, order_id)
    if not order:
        return None

    data = (
        crud.get_latest_order_edited_json(db, order_id=order_id)
        or crud.get_latest_order_json(db, order_id=order_id)
    )
    if not data:
        return None

    parsed = parse_docx_template(raw_bytes, filename)
    context = _build_context({**data, **(extra_context or {})})

    return _preview_template_against_context(
        template_name=parsed.name or filename or "(Local Template)",
        subject_template=parsed.subject_template or "",
        body_template=parsed.body_template or "",
        order_id=order_id,
        context=context,
    )


def generate_email_for_order_service(
    *,
    db: Session,
    order_id: int,
    template_id: int | None = None,
    extra_context: dict[str, Any] | None = None,
):
    order = crud.get_order(db, order_id)
    if not order:
        return None

    data = (
        crud.get_latest_order_edited_json(db, order_id=order_id)
        or crud.get_latest_order_json(db, order_id=order_id)
    )

    if not data:
        return None

    context = _build_context({**data, **(extra_context or {})})

    template = None
    if template_id:
        template = crud.get_email_template(db, template_id)

    if template:
        subject = _render_template(template.subject_template, context)
        body = _render_template(template.body_template, context)
    else:
        subject, body = render_email(context)

    saved = crud.create_email_sent(
        db,
        order_id=order_id,
        subject=subject,
        body=body,
        template_id=template.id if template else None,
        status="generated",
    )

    return {
        "ok": True,
        "order_id": order_id,
        "email_id": saved.id,
        "template_id": template.id if template else None,
        "subject": subject,
        "body": body,
    }


def preview_email_for_order_service(*, db: Session, order_id: int):
    email = crud.get_latest_email_for_order(db, order_id)

    if not email:
        return {"subject": "", "body": ""}

    return {
        "subject": email.edited_email_subject or email.generated_email_subject or "",
        "body": email.edited_email_body or email.generated_email_body or "",
    }