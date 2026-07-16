from __future__ import annotations

import os
import tempfile

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from db.session import get_db
from api.services.extraction_service import run_extraction_workflow

router = APIRouter()


@router.post("/extract")
async def extract_quote(
    file: UploadFile = File(...),
    use_llm: bool = Form(False),
    translate_to_english: bool = Form(False),
    db: Session = Depends(get_db),
):
    if not file:
        raise HTTPException(status_code=400, detail="No file uploaded")

    suffix = os.path.splitext(file.filename or "")[1] or ".pdf"
    tmp_path = None

    try:
        safe_name = os.path.basename(file.filename or "uploaded_file.pdf")
        with tempfile.NamedTemporaryFile(delete=False, prefix="upload_", suffix=suffix) as tmp:
            contents = await file.read()
            tmp.write(contents)
            tmp_path = tmp.name

        result = run_extraction_workflow(
            db=db,
            file_path=tmp_path,
            original_filename=safe_name,
            use_llm=use_llm,
            translate_to_english=translate_to_english,
        )
        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {e}") from e
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass