# backend/db/crud.py
from __future__ import annotations

from typing import Any, Dict, Optional, List, Tuple
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from .models import Order, OrderData, EmailSent, EmailTemplate


# ----------------------------
# Orders
# ----------------------------
def create_order(
    db: Session,
    *,
    customer_email: Optional[str],
    status: str = "extracted",
    pdf_bucket: Optional[str] = None,
    pdf_path: Optional[str] = None,
    pdf_filename: Optional[str] = None,
    pdf_sha256: Optional[str] = None,
) -> Order:
    order = Order(
        customer_email=customer_email,
        status=status,
        pdf_bucket=pdf_bucket,
        pdf_path=pdf_path,
        pdf_filename=pdf_filename,
        pdf_sha256=pdf_sha256,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def update_order_pdf_fields(
    db: Session,
    *,
    order_id: int,
    pdf_bucket: Optional[str] = None,
    pdf_path: Optional[str] = None,
    pdf_filename: Optional[str] = None,
    pdf_sha256: Optional[str] = None,
) -> Order:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("Order not found")

    if pdf_bucket is not None:
        order.pdf_bucket = pdf_bucket
    if pdf_path is not None:
        order.pdf_path = pdf_path
    if pdf_filename is not None:
        order.pdf_filename = pdf_filename
    if pdf_sha256 is not None:
        order.pdf_sha256 = pdf_sha256

    db.commit()
    db.refresh(order)
    return order


STAGES = {"Spec", "Pre-RFQ", "Pre-PO", "Ongoing", "Implemented", "Cancelled"}


def list_orders(
    db: Session,
    limit: int = 50,
    offset: int = 0,
) -> List[Order]:
    return (
        db.query(Order)
        .order_by(Order.updated_at.desc(), Order.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def list_orders_with_latest_json(
    db: Session,
    *,
    start_dt: Optional[datetime] = None,
    end_dt: Optional[datetime] = None,
    limit: int = 200,
    offset: int = 0,
) -> List[Tuple[Order, Optional[OrderData]]]:
    latest_subq = (
        db.query(
            OrderData.order_id.label("order_id"),
            func.max(OrderData.id).label("max_id"),
        )
        .group_by(OrderData.order_id)
        .subquery()
    )

    q = (
        db.query(Order, OrderData)
        .outerjoin(latest_subq, Order.id == latest_subq.c.order_id)
        .outerjoin(OrderData, OrderData.id == latest_subq.c.max_id)
    )

    if start_dt is not None:
        q = q.filter(Order.created_at >= start_dt)
    if end_dt is not None:
        q = q.filter(Order.created_at <= end_dt)

    return (
        q.order_by(Order.updated_at.desc(), Order.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def set_order_stage(db: Session, order_id: int, stage: str) -> Order:
    if stage not in STAGES:
        raise ValueError(f"Invalid stage: {stage}")
    o = db.query(Order).filter(Order.id == order_id).first()
    if not o:
        raise ValueError("Order not found")
    o.tracking_stage = stage
    db.commit()
    db.refresh(o)
    return o


def delete_order(db: Session, order_id: int) -> bool:
    rec = db.query(Order).filter(Order.id == order_id).first()
    if not rec:
        return False

    db.delete(rec)
    db.commit()
    return True


def get_order_workspace(db, order_id: int):
    o = db.query(Order).filter(Order.id == order_id).first()
    if not o:
        raise ValueError("Order not found")

    od = (
        db.query(OrderData)
        .filter(OrderData.order_id == order_id)
        .order_by(desc(OrderData.id))
        .first()
    )

    email = (
        db.query(EmailSent)
        .filter(EmailSent.order_id == order_id)
        .order_by(desc(EmailSent.id))
        .first()
    )

    return {
        "order": {
            "id": o.id,
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "tracking_stage": o.tracking_stage,
            "pdf_bucket": o.pdf_bucket,
            "pdf_path": o.pdf_path,
            "pdf_filename": o.pdf_filename,
            "pdf_sha256": o.pdf_sha256,
        },
        "json": (
            od.edited_json if (od and od.edited_json is not None)
            else (od.raw_json if od else None)
        ),
        "email": (
            {
                "id": email.id,
                "generated_email_subject": email.generated_email_subject,
                "generated_email_body": email.generated_email_body,
                "edited_email_subject": email.edited_email_subject,
                "edited_email_body": email.edited_email_body,
            }
            if email else None
        ),
    }


# ----------------------------
# Order JSON
# ----------------------------
def save_order_json(db: Session, *, order_id: int, raw_json: Dict[str, Any]) -> OrderData:
    rec = (
        db.query(OrderData)
        .filter(OrderData.order_id == order_id)
        .order_by(desc(OrderData.id))
        .first()
    )
    if rec:
        rec.raw_json = raw_json
    else:
        rec = OrderData(order_id=order_id, raw_json=raw_json)

    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def save_order_edited_json(db: Session, *, order_id: int, edited_json: Dict[str, Any]) -> OrderData:
    rec = (
        db.query(OrderData)
        .filter(OrderData.order_id == order_id)
        .order_by(desc(OrderData.id))
        .first()
    )
    if not rec:
        rec = OrderData(order_id=order_id, raw_json={}, edited_json=edited_json)
    else:
        rec.edited_json = edited_json

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("Order not found")

    order.updated_at = func.now()

    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_latest_order_json(db: Session, *, order_id: int) -> Optional[Dict[str, Any]]:
    rec = (
        db.query(OrderData)
        .filter(OrderData.order_id == order_id)
        .order_by(desc(OrderData.id))
        .first()
    )
    return rec.raw_json if rec else None


def get_latest_order_edited_json(db: Session, *, order_id: int) -> Optional[Dict[str, Any]]:
    rec = (
        db.query(OrderData)
        .filter(OrderData.order_id == order_id)
        .order_by(desc(OrderData.id))
        .first()
    )
    return rec.edited_json if rec else None


# ----------------------------
# Email Templates
# ----------------------------
def list_email_templates(db: Session) -> List[EmailTemplate]:
    return (
        db.query(EmailTemplate)
        .filter(EmailTemplate.is_active.is_(True))
        .order_by(EmailTemplate.created_at.desc(), EmailTemplate.id.desc())
        .all()
    )


def get_email_template(db: Session, template_id: int) -> Optional[EmailTemplate]:
    return (
        db.query(EmailTemplate)
        .filter(EmailTemplate.id == template_id)
        .first()
    )


def get_default_email_template(db: Session) -> Optional[EmailTemplate]:
    return (
        db.query(EmailTemplate)
        .filter(EmailTemplate.is_active.is_(True))
        .order_by(EmailTemplate.created_at.desc(), EmailTemplate.id.desc())
        .first()
    )


def create_email_template(
    db: Session,
    *,
    name: str,
    template_subject: str = "",
    template_text: str = "",
    raw_json: Optional[Dict[str, Any]] = None,
) -> EmailTemplate:
    # Map service-layer names onto your actual model fields
    description = None
    if isinstance(raw_json, dict):
        description = raw_json.get("description")

    rec = EmailTemplate(
        name=name,
        description=description,
        subject_template=template_subject or "",
        body_template=template_text or "",
        is_active=True,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def delete_email_template(db: Session, template_id: int) -> bool:
    template = db.query(EmailTemplate).filter(EmailTemplate.id == template_id).first()
    if not template:
        return False

    # ✅ Detach all emails using this template
    db.query(EmailSent).filter(
        EmailSent.template_id == template_id
    ).update(
        {EmailSent.template_id: None},
        synchronize_session=False
    )

    # ✅ Now safe to delete
    db.delete(template)
    db.commit()

    return True


# ----------------------------
# Emails
# ----------------------------
def create_or_overwrite_generated_email(
    db: Session,
    *,
    order_id: int,
    to_address: Optional[str],
    subject: str,
    body: str,
    template_id: Optional[int] = None,
    status: str = "generated",
    reset_edits_on_regen: bool = False,
) -> int:
    rec = (
        db.query(EmailSent)
        .filter(EmailSent.order_id == order_id)
        .order_by(desc(EmailSent.id))
        .first()
    )

    if rec:
        rec.to_address = to_address
        rec.template_id = template_id
        rec.generated_email_subject = subject
        rec.generated_email_body = body
        rec.status = status
        if reset_edits_on_regen:
            rec.edited_email_subject = None
            rec.edited_email_body = None
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return int(rec.id)

    rec = EmailSent(
        order_id=order_id,
        template_id=template_id,
        to_address=to_address,
        status=status,
        generated_email_subject=subject,
        generated_email_body=body,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return int(rec.id)


def create_email_sent(
    db: Session,
    *,
    order_id: int,
    subject: str,
    body: str,
    to_address: Optional[str] = None,
    template_id: Optional[int] = None,
    status: str = "generated",
) -> EmailSent:
    rec = EmailSent(
        order_id=order_id,
        template_id=template_id,
        to_address=to_address,
        status=status,
        generated_email_subject=subject,
        generated_email_body=body,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_latest_email_for_order(db: Session, order_id: int) -> Optional[EmailSent]:
    return (
        db.query(EmailSent)
        .filter(EmailSent.order_id == order_id)
        .order_by(desc(EmailSent.id))
        .first()
    )


def save_email_edits(
    db: Session,
    *,
    email_id: int,
    subject: str,
    body: str,
    status: str = "edited",
) -> EmailSent:
    rec = db.query(EmailSent).filter(EmailSent.id == email_id).first()
    if not rec:
        raise ValueError("Email record not found")

    rec.edited_email_subject = subject
    rec.edited_email_body = body
    rec.status = status

    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_order(db: Session, order_id: int) -> Optional[Order]:
    return db.query(Order).filter(Order.id == order_id).first()