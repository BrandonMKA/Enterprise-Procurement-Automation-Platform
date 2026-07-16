# backend/db/models.py
from __future__ import annotations

from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

Base = declarative_base()


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)

    customer_email = Column(String, nullable=True)  # allow NULL
    status = Column(String, nullable=False, default="extracted")

    pdf_bucket = Column(String, nullable=True)
    pdf_path = Column(String, nullable=True)
    pdf_filename = Column(String, nullable=True)
    pdf_sha256 = Column(String, nullable=True)

    tracking_stage = Column(String, nullable=False, default="Pre-PO")

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class OrderData(Base):
    """
    Matches `order_data` table.
    Stores extracted JSON, plus optional edited JSON.
    """
    __tablename__ = "order_data"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)

    raw_json = Column(JSONB, nullable=False)
    edited_json = Column(JSONB, nullable=True)

    # ✅ Add created_at so crud can order by latest
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class EmailTemplate(Base):
    """
    Matches `email_templates` table.
    These are user-uploaded templates (DOCX/DOC/PDF parsed to text).
    Rendered with Jinja:
      subject_template, body_template
    """
    __tablename__ = "email_templates"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False, unique=True)
    description = Column(String(255), nullable=True)

    subject_template = Column(Text, nullable=False, default="")
    body_template = Column(Text, nullable=False, default="")

    is_active = Column(Boolean, nullable=False, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)


class EmailSent(Base):
    __tablename__ = "emails_sent"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    template_id = Column(Integer, nullable=True)

    to_address = Column(Text, nullable=True)
    status = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)

    generated_email_subject = Column(Text, nullable=True)
    generated_email_body = Column(Text, nullable=True)
    edited_email_subject = Column(Text, nullable=True)
    edited_email_body = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)