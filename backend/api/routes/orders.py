from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from db.session import get_db
from db import crud
from db import storage
from api.services.order_service import (
    delete_order_service,
    get_order_service,
    list_orders_service,
    update_order_json_service,
    update_order_stage_service,
)

router = APIRouter(prefix="/orders")


def _build_signed_pdf_url(db: Session, order_id: int):
    try:
        ws = crud.get_order_workspace(db, order_id)
    except ValueError:
        return None, None, None, "Order not found"

    order = ws.get("order") or {}
    pdf_bucket = order.get("pdf_bucket")
    pdf_path = order.get("pdf_path")
    pdf_filename = order.get("pdf_filename") or f"order-{order_id}.pdf"

    if not pdf_bucket or not pdf_path:
        return None, None, None, "No stored PDF is associated with this order"

    try:
        signed_url = storage.create_signed_url(
            bucket=pdf_bucket,
            path=pdf_path,
            expires_in=600,
        )
        return signed_url, pdf_filename, pdf_bucket, None
    except Exception as e:
        return None, None, None, f"Failed to create signed PDF URL: {e}"


@router.get("")
def list_orders(limit: int = 50, db: Session = Depends(get_db)):
    return list_orders_service(db, limit=limit)


@router.get("/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    result = get_order_service(db, order_id)
    if not result:
        raise HTTPException(status_code=404, detail="Order not found")
    return result


@router.get("/{order_id}/pdf-url")
def get_order_pdf_url(order_id: int, db: Session = Depends(get_db)):
    signed_url, pdf_filename, pdf_bucket, err = _build_signed_pdf_url(db, order_id)
    if err == "Order not found":
        raise HTTPException(status_code=404, detail=err)
    if err:
        raise HTTPException(status_code=500, detail=err)

    return {
        "url": signed_url,
        "filename": pdf_filename,
        "bucket": pdf_bucket,
        "expires_in": 600,
    }


@router.get("/{order_id}/pdf")
def get_order_pdf_legacy(order_id: int, db: Session = Depends(get_db)):
    """
    Legacy compatibility route for older frontend code.
    Redirects to the signed Supabase URL.
    """
    signed_url, _pdf_filename, _pdf_bucket, err = _build_signed_pdf_url(db, order_id)
    if err == "Order not found":
        raise HTTPException(status_code=404, detail=err)
    if err:
        raise HTTPException(status_code=500, detail=err)

    return RedirectResponse(url=signed_url, status_code=307)


@router.put("/{order_id}/json")
def update_order_json(order_id: int, payload: dict, db: Session = Depends(get_db)):
    result = update_order_json_service(db, order_id, payload)
    if not result:
        raise HTTPException(status_code=404, detail="Order not found")
    return result


@router.patch("/{order_id}/stage")
def update_order_stage(order_id: int, payload: dict, db: Session = Depends(get_db)):
    stage = payload.get("stage")
    if not stage:
        raise HTTPException(status_code=400, detail="stage is required")

    result = update_order_stage_service(db, order_id, stage)
    if not result:
        raise HTTPException(status_code=404, detail="Order not found or invalid stage")
    return result


@router.delete("/{order_id}")
def delete_order(order_id: int, db: Session = Depends(get_db)):
    deleted = delete_order_service(db, order_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"ok": True}