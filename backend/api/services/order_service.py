from __future__ import annotations

from sqlalchemy.orm import Session
from db import crud


def _pick_json_payload(order_data):
    if not order_data:
        return {}

    edited = getattr(order_data, "edited_json", None)
    raw = getattr(order_data, "raw_json", None)

    if isinstance(edited, dict) and edited:
        return edited
    if isinstance(raw, dict) and raw:
        return raw
    return {}


def _first_present(payload: dict, *keys: str):
    for key in keys:
        value = payload.get(key)
        if value is not None and str(value).strip() != "":
            return value
    return None


def list_orders_service(db: Session, limit: int = 50):
    rows = crud.list_orders_with_latest_json(db, limit=limit)

    result = []
    for order, order_data in rows:
        payload = _pick_json_payload(order_data)

        result.append(
            {
                "id": order.id,
                "created_at": order.created_at.isoformat() if order.created_at else None,
                "updated_at": order.updated_at.isoformat() if order.updated_at else None,
                "tracking_stage": order.tracking_stage,
                "status": order.status,
                "pdf_filename": order.pdf_filename,
                "pdf_bucket": order.pdf_bucket,
                "pdf_path": order.pdf_path,
                "supplier": _first_present(
                    payload,
                    "Supplier",
                    "supplier",
                    "Vendor",
                    "vendor",
                    "Seller",
                    "seller",
                ),
                "quote_number": _first_present(
                    payload,
                    "Quote Number",
                    "Quote_Number",
                    "quote_number",
                    "Quote #",
                    "Quote",
                ),
                "po_number": _first_present(
                    payload,
                    "PO Number",
                    "PO_Number",
                    "po_number",
                    "PO #",
                    "PO",
                ),
            }
        )

    return result


def get_order_service(db: Session, order_id: int):
    try:
        return crud.get_order_workspace(db, order_id)
    except ValueError:
        return None


def update_order_json_service(db: Session, order_id: int, payload: dict):
    try:
        rec = crud.save_order_edited_json(db, order_id=order_id, edited_json=payload)
        return {
            "ok": True,
            "order_id": order_id,
            "saved_at": getattr(rec, "created_at", None),
        }
    except ValueError:
        return None


def update_order_stage_service(db: Session, order_id: int, stage: str):
    try:
        order = crud.set_order_stage(db, order_id, stage)
        return {
            "ok": True,
            "order_id": order.id,
            "tracking_stage": order.tracking_stage,
        }
    except ValueError:
        return None


def delete_order_service(db: Session, order_id: int) -> bool:
    return crud.delete_order(db, order_id)