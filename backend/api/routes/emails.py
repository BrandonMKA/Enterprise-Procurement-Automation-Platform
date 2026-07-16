from __future__ import annotations
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db.session import get_db
from db import crud
from api.services.email_service import (
    generate_email_for_order_service,
    preview_email_for_order_service,
    preview_template_for_order_service,
)

router = APIRouter()


@router.post("/orders/{order_id}/email/generate")
def generate_email(order_id: int, payload: Optional[dict] = None, db: Session = Depends(get_db)):
    payload = payload or {}

    result = generate_email_for_order_service(
        db=db,
        order_id=order_id,
        template_id=payload.get("template_id"),
        extra_context=payload.get("context") or {},
    )
    if not result:
        raise HTTPException(status_code=404, detail="Order or template not found")
    return result


@router.post("/orders/{order_id}/email/template-preview")
def preview_template(order_id: int, payload: Optional[dict] = None, db: Session = Depends(get_db)):
    payload = payload or {}

    result = preview_template_for_order_service(
        db=db,
        order_id=order_id,
        template_id=payload.get("template_id"),
        extra_context=payload.get("context") or {},
    )
    if not result:
        raise HTTPException(status_code=404, detail="Order or template not found")
    return result


@router.get("/orders/{order_id}/email/preview")
def preview_email(order_id: int, db: Session = Depends(get_db)):
    result = preview_email_for_order_service(db=db, order_id=order_id)
    if not result:
        raise HTTPException(status_code=404, detail="Order not found")
    return result


@router.put("/emails/{email_id}")
def update_email(email_id: int, payload: dict, db: Session = Depends(get_db)):
    subject = payload.get("subject", "")
    body = payload.get("body", "")

    try:
        rec = crud.save_email_edits(
            db,
            email_id=email_id,
            subject=subject,
            body=body,
            status="edited",
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Email not found")

    return {
        "id": rec.id,
        "edited_email_subject": rec.edited_email_subject,
        "edited_email_body": rec.edited_email_body,
        "status": rec.status,
    }