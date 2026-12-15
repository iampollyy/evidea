from collections import defaultdict
from collections.abc import Iterable
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, literal, select
from sqlalchemy.orm import Session

from evidea.modules.cases.models import LabReport
from evidea.modules.catalog.models import LabAnalyte, LabPanel
from evidea.modules.doctors.models import Doctor
from evidea.modules.lab_orders.models import LabOrder, LabOrderPanel

OPEN_STATUSES = ("pending", "processing")
ONE_OPEN_ORDER_CONSTRAINT = "uq_lab_orders_one_open_per_patient"

OrderRow = tuple[LabOrder, Doctor]


class LabOrderRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def active_panels_by_code(self, codes: Iterable[str]) -> dict[str, LabPanel]:
        codes = set(codes)
        if not codes:
            return {}
        rows = self.session.scalars(
            select(LabPanel).where(LabPanel.code.in_(codes), LabPanel.is_active)
        ).all()
        return {panel.code: panel for panel in rows}

    def open_order(self, patient_id: UUID) -> LabOrder | None:
        return self.session.scalars(
            select(LabOrder).where(
                LabOrder.patient_id == patient_id, LabOrder.status.in_(OPEN_STATUSES)
            )
        ).first()

    def add_order(self, order: LabOrder, panels: Iterable[LabPanel]) -> None:
        self.session.add(order)
        self.session.flush()
        self.session.add_all(LabOrderPanel(order_id=order.id, panel_id=p.id) for p in panels)
        self.session.flush()

    def get_order(self, order_id: UUID) -> OrderRow | None:
        row = self.session.execute(
            select(LabOrder, Doctor)
            .join(Doctor, Doctor.id == LabOrder.ordered_by)
            .where(LabOrder.id == order_id)
        ).first()
        return (row[0], row[1]) if row else None

    def patient_orders(self, patient_id: UUID) -> list[OrderRow]:
        rows = self.session.execute(
            select(LabOrder, Doctor)
            .join(Doctor, Doctor.id == LabOrder.ordered_by)
            .where(LabOrder.patient_id == patient_id)
            .order_by(LabOrder.created_at.desc(), LabOrder.id)
        ).all()
        return [(r[0], r[1]) for r in rows]

    def panels(self, order_ids: Iterable[UUID]) -> dict[UUID, list[LabPanel]]:
        ids = set(order_ids)
        found: dict[UUID, list[LabPanel]] = defaultdict(list)
        if not ids:
            return found
        rows = self.session.execute(
            select(LabOrderPanel.order_id, LabPanel)
            .join(LabPanel, LabPanel.id == LabOrderPanel.panel_id)
            .where(LabOrderPanel.order_id.in_(ids))
            .order_by(LabPanel.name)
        ).all()
        for order_id, panel in rows:
            found[order_id].append(panel)
        return found

    def report_counts(self, order_ids: Iterable[UUID]) -> dict[UUID, int]:
        ids = set(order_ids)
        if not ids:
            return {}
        rows = self.session.execute(
            select(LabReport.order_id, func.count(LabReport.id))
            .where(LabReport.order_id.in_(ids))
            .group_by(LabReport.order_id)
        ).all()
        return {order_id: int(count) for order_id, count in rows if order_id is not None}

    def claim_pending(self, *, older_than: timedelta) -> LabOrder | None:
        return self.session.scalars(
            select(LabOrder)
            .where(
                LabOrder.status == "pending",
                LabOrder.created_at <= func.now() - literal(older_than),
            )
            .order_by(LabOrder.created_at, LabOrder.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()

    def claim_processing(self, *, older_than: timedelta) -> LabOrder | None:
        return self.session.scalars(
            select(LabOrder)
            .where(
                LabOrder.status == "processing",
                LabOrder.started_at <= func.now() - literal(older_than),
            )
            .order_by(LabOrder.started_at, LabOrder.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()

    def active_analytes(self, panel_ids: Iterable[UUID]) -> list[LabAnalyte]:
        ids = set(panel_ids)
        if not ids:
            return []
        return list(
            self.session.scalars(
                select(LabAnalyte)
                .where(LabAnalyte.panel_id.in_(ids), LabAnalyte.is_active)
                .order_by(LabAnalyte.code)
            )
        )

    def has_lab_reports(self, patient_id: UUID) -> bool:
        return (
            self.session.scalar(
                select(LabReport.id).where(LabReport.patient_id == patient_id).limit(1)
            )
            is not None
        )
