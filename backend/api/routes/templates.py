from __future__ import annotations

import os
import tempfile

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from db.session import get_db
from api.services.email_service import (
    delete_email_template_service,
    list_email_templates_service,
    preview_local_template_for_order_service,
    upload_email_template_service,
)

router = APIRouter()


@router.get("/templates")
def list_templates(db: Session = Depends(get_db)):
    return list_email_templates_service(db)


@router.post("/template-file-preview")
async def template_file_preview(
    file: UploadFile = File(...),
    order_id: int = Form(...),
    db: Session = Depends(get_db),
):
    if not file:
        raise HTTPException(status_code=400, detail="No template uploaded")

    filename = file.filename or "template.docx"
    lower = filename.lower()

    if not (lower.endswith(".docx") or lower.endswith(".doc") or lower.endswith(".pdf")):
        raise HTTPException(status_code=400, detail="Only .docx, .doc, or .pdf is supported")

    try:
        raw_bytes = await file.read()

        result = preview_local_template_for_order_service(
            db=db,
            order_id=order_id,
            raw_bytes=raw_bytes,
            filename=filename,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Order not found")

        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Template preview failed: {e}") from e


@router.post("/templates/upload")
async def upload_template(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file:
        raise HTTPException(status_code=400, detail="No template uploaded")

    suffix = os.path.splitext(file.filename or "")[1] or ".docx"
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            contents = await file.read()
            tmp.write(contents)
            tmp_path = tmp.name

        return upload_email_template_service(
            db=db,
            template_path=tmp_path,
            original_filename=file.filename or "template.docx",
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Template upload failed: {e}") from e
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


@router.delete("/templates/{template_id}")
def delete_template(template_id: int, db: Session = Depends(get_db)):
    result = delete_email_template_service(db=db, template_id=template_id)
    if not result:
        raise HTTPException(status_code=404, detail="Template not found")
    return result