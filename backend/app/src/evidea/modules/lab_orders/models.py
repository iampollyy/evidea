from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from evidea.core.db import Base

_NOW = text("now()")


class LabOrder(Base):
    __tablename__ = "lab_orders"
    __mapper_args__ = {"eager_defaults": True}

    id: Mapped[UUID] = mapped_column("order_id", primary_key=True, default=uuid4)
    patient_id: Mapped[UUID] = mapped_column(ForeignKey("patients.patient_id"))
    ordered_by: Mapped[UUID] = mapped_column(ForeignKey("doctors_and_admin.doc_id"))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'pending'"))
    scenario: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_NOW)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column("error_msg", Text)


class LabOrderPanel(Base):
    __tablename__ = "lab_order_panels"

    order_id: Mapped[UUID] = mapped_column(ForeignKey("lab_orders.order_id"), primary_key=True)
    panel_id: Mapped[UUID] = mapped_column(ForeignKey("lab_panels.panel_id"), primary_key=True)
