from __future__ import annotations

import hashlib
import logging
import time
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from db import crud
from db import storage
from db.models import Order
from extractor.pipeline import process_one

logger = logging.getLogger(__name__)

PDF_BUCKET = "order-pdfs"


class PipelineLogAdapter:
    def __init__(self, file_name: str):
        self.file_tag = f"[{file_name}]"

    def info(self, msg: str) -> None:
        logger.info("%s %s", self.file_tag, msg)

    def warning(self, msg: str) -> None:
        logger.warning("%s %s", self.file_tag, msg)

    def error(self, msg: str) -> None:
        logger.error("%s %s", self.file_tag, msg)

    def debug(self, msg: str) -> None:
        logger.debug("%s %s", self.file_tag, msg)

    def exception(self, msg: str) -> None:
        logger.exception("%s %s", self.file_tag, msg)


def _sha256_file(path: str) -> str:
    hasher = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hasher.update(chunk)

    return hasher.hexdigest()


def _read_file_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def _normalize_extraction_result(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw

    return {"_raw_result": raw}


def _get_order_by_id(db: Session, order_id: int) -> Optional[Order]:
    return db.execute(
        select(Order).where(Order.id == order_id)
    ).scalar_one_or_none()


def _find_existing_order(
    db: Session,
    *,
    original_filename: str,
    file_hash: str,
) -> Optional[Order]:
    """
    Best-effort matching for re-extraction when the frontend did not explicitly
    send the existing order_id.

    Priority:
    1) exact same PDF bytes using sha256
    2) latest order with same filename
    """
    logger.debug(
        "[%s] Checking for existing order by sha256=%s",
        original_filename,
        file_hash[:12],
    )

    by_hash = db.execute(
        select(Order)
        .where(Order.pdf_sha256 == file_hash)
        .order_by(Order.id.desc())
    ).scalars().first()

    if by_hash:
        logger.info(
            "[%s] Matched existing order by hash: order_id=%s",
            original_filename,
            by_hash.id,
        )
        return by_hash

    logger.debug(
        "[%s] No hash match found. Checking latest order by filename.",
        original_filename,
    )

    by_filename = db.execute(
        select(Order)
        .where(Order.pdf_filename == original_filename)
        .order_by(Order.id.desc())
    ).scalars().first()

    if by_filename:
        logger.info(
            "[%s] Matched existing order by filename: order_id=%s",
            original_filename,
            by_filename.id,
        )
        return by_filename

    logger.info("[%s] No existing order match found.", original_filename)
    return None


def _mark_order_extracted(db: Session, order: Order) -> None:
    order.status = "extracted"
    db.add(order)
    db.commit()
    db.refresh(order)


def run_extraction_workflow(
    *,
    db: Session,
    file_path: str,
    original_filename: str,
    use_llm: bool = False,
    translate_to_english: bool = False,
    existing_order_id: Optional[int] = None,
) -> dict[str, Any]:
    """
    Runs extraction for a single PDF, uploads/replaces the original PDF in Supabase storage,
    saves the extracted JSON to the DB, and returns the payload expected by the frontend.

    Re-extraction behavior:
    - If existing_order_id is provided, update that order in place.
    - Else try to match an existing order by pdf_sha256.
    - Else try to match latest order by pdf_filename.
    - Else create a new order.
    """
    total_start = time.time()
    file_tag = f"[{original_filename}]"

    logger.info("%s 🚀 Starting extraction workflow", file_tag)
    logger.info(
        "%s Options: use_llm=%s translate_to_english=%s existing_order_id=%s",
        file_tag,
        use_llm,
        translate_to_english,
        existing_order_id,
    )

    # ---------------------------------------------------------
    # Read/hash PDF
    # ---------------------------------------------------------
    t0 = time.time()

    file_hash = _sha256_file(file_path)
    pdf_bytes = _read_file_bytes(file_path)

    logger.info(
        "%s file_read_done: +%.3fs sha256=%s size_bytes=%s",
        file_tag,
        time.time() - t0,
        file_hash[:12],
        len(pdf_bytes),
    )

    # ---------------------------------------------------------
    # Run extraction pipeline
    # ---------------------------------------------------------
    pipeline_log = PipelineLogAdapter(original_filename)

    t0 = time.time()

    logger.info("%s Running process_one pipeline", file_tag)

    data, fail = process_one(
        file_path,
        pipeline_log,
        display_name=original_filename,
    )

    logger.info(
        "%s pipeline_done: +%.3fs",
        file_tag,
        time.time() - t0,
    )

    if fail:
        name, reason = fail
        logger.error(
            "%s ❌ Extraction failed for %s: %s",
            file_tag,
            name,
            reason,
        )
        raise RuntimeError(f"Extraction failed: {reason}")

    if not data or not isinstance(data, dict):
        logger.error(
            "%s ❌ Extraction returned invalid result. type=%s value_preview=%s",
            file_tag,
            type(data).__name__,
            str(data)[:300],
        )
        raise RuntimeError("Extraction returned empty or invalid data")

    normalized = _normalize_extraction_result(data)

    logger.info(
        "%s extraction_result_keys=%s",
        file_tag,
        list(normalized.keys()),
    )
    logger.info(
        "%s extracted_field_count=%s",
        file_tag,
        len(normalized.keys()),
    )

    # ---------------------------------------------------------
    # Find existing order to update, otherwise create new one
    # ---------------------------------------------------------
    t0 = time.time()

    order: Optional[Order] = None

    if existing_order_id is not None:
        logger.info(
            "%s Looking up explicit existing_order_id=%s",
            file_tag,
            existing_order_id,
        )

        order = _get_order_by_id(db, existing_order_id)

        if order:
            logger.info(
                "%s Re-extraction matched explicit order_id=%s",
                file_tag,
                order.id,
            )
        else:
            logger.warning(
                "%s existing_order_id=%s was provided but not found; falling back to hash/filename matching",
                file_tag,
                existing_order_id,
            )

    if order is None:
        order = _find_existing_order(
            db,
            original_filename=original_filename,
            file_hash=file_hash,
        )

        if order:
            logger.info(
                "%s Re-extraction matched existing order_id=%s",
                file_tag,
                order.id,
            )

    if order is None:
        order = crud.create_order(
            db,
            customer_email=None,
            status="extracted",
            pdf_filename=original_filename,
            pdf_sha256=file_hash,
        )

        logger.info(
            "%s Created new order_id=%s",
            file_tag,
            order.id,
        )
    else:
        _mark_order_extracted(db, order)

        logger.info(
            "%s Marked existing order_id=%s as extracted",
            file_tag,
            order.id,
        )

    logger.info(
        "%s order_resolution_done: +%.3fs order_id=%s",
        file_tag,
        time.time() - t0,
        order.id,
    )

    # ---------------------------------------------------------
    # Upload/replace original PDF in Supabase
    # Same order.id => same storage path => upsert replaces file
    # ---------------------------------------------------------
    t0 = time.time()

    storage_path = f"{order.id}/{original_filename}"

    logger.info(
        "%s Uploading PDF to storage bucket=%s path=%s",
        file_tag,
        PDF_BUCKET,
        storage_path,
    )

    upload_result = storage.upload_bytes(
        bucket=PDF_BUCKET,
        path=storage_path,
        data=pdf_bytes,
        content_type="application/pdf",
        upsert=True,
    )

    logger.info(
        "%s upload_done: +%.3fs bucket=%s path=%s result=%s",
        file_tag,
        time.time() - t0,
        PDF_BUCKET,
        storage_path,
        upload_result,
    )

    # ---------------------------------------------------------
    # Save storage metadata onto the order
    # ---------------------------------------------------------
    t0 = time.time()

    crud.update_order_pdf_fields(
        db,
        order_id=order.id,
        pdf_bucket=PDF_BUCKET,
        pdf_path=storage_path,
        pdf_filename=original_filename,
        pdf_sha256=file_hash,
    )

    logger.info(
        "%s pdf_metadata_saved: +%.3fs order_id=%s",
        file_tag,
        time.time() - t0,
        order.id,
    )

    # ---------------------------------------------------------
    # Save extracted JSON back onto the same order
    # ---------------------------------------------------------
    t0 = time.time()

    def final_order_json(data: dict) -> dict:
        """
        Keep only the clean final JSON fields that should be saved to the database.
        Removes extraction/debug metadata like _meta and candidate traces.
        """
        allowed_keys = [
            "BU",
            "Cost",
            "Date",
            "Site",
            "Customer",
            "Supplier",
            "Incoterms",
            "PO Number",
            "Requester",
            "Ship Date",
            "Line Items",
            "Quote Number",
            "Ship Together",
            "Supplier Sales Rep",
        ]

        return {key: data.get(key, "" if key != "Line Items" else []) for key in allowed_keys}
    
    clean_json = final_order_json(normalized)

    crud.save_order_json(
        db,
        order_id=order.id,
        raw_json=clean_json,
    )

    logger.info(
        "%s json_saved: +%.3fs order_id=%s",
        file_tag,
        time.time() - t0,
        order.id,
    )

    logger.info(
        "%s ✅ Finished extraction workflow: total=%.3fs order_id=%s",
        file_tag,
        time.time() - total_start,
        order.id,
    )

    return {
        "order_id": order.id,
        "filename": original_filename,
        "data": normalized,
    }