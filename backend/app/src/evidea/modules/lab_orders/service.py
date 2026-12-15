from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from evidea.core.errors import ConflictError, NotFoundError, ServiceUnavailableError
from evidea.core.sql import violated_constraint
from evidea.modules.audit.service import record_event
from evidea.modules.catalog.models import LabPanel
from evidea.modules.doctors.models import Doctor
from evidea.modules.lab_orders.models import LabOrder
from evidea.modules.lab_orders.repository import (
    ONE_OPEN_ORDER_CONSTRAINT,
    LabOrderRepository,
    OrderRow,
)
from evidea.modules.patients.models import Patient
from evidea.modules.patients.repository import PatientRepository
from evidea.modules.patients.service import PatientArchivedError

RETRY_AFTER_SECONDS = 2


class LabOrderInProgressError(ConflictError):
    code, title = "LAB_ORDER_IN_PROGRESS", "A lab order is already in progress for this patient"

    def __init__(self, existing_order_id: UUID) -> None:
        super().__init__(extra={"existingOrderId": str(existing_order_id)})


class NoLabPanelsError(ServiceUnavailableError):
    code, title = "NO_LAB_PANELS", "No active lab panels"


@dataclass(frozen=True)
class OrderView:
    order: LabOrder
    ordered_by: Doctor
    panels: list[LabPanel]
    report_count: int


class LabOrderService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = LabOrderRepository(session)
        self.patients = PatientRepository(session)

    def create(self, patient_id: UUID, *, actor: Doctor) -> OrderView:
        patient = self._patient(patient_id)
        if patient.is_archived:
            raise PatientArchivedError()
        existing = self.repo.open_order(patient.id)
        if existing is not None:
            raise LabOrderInProgressError(existing.id)
        panels = self.repo.active_panels()
        if not panels:
            raise NoLabPanelsError("Load the lab catalog first.")

        order = LabOrder(patient_id=patient.id, ordered_by=actor.id)
        try:
            self.repo.add_order(order, panels)
        except IntegrityError as error:
            self.session.rollback()
            if violated_constraint(error) == ONE_OPEN_ORDER_CONSTRAINT:
                current = self.repo.open_order(patient.id)
                if current is not None:
                    raise LabOrderInProgressError(current.id) from error
            raise
        record_event(self.session, "lab_order.requested", actor_id=actor.id, subject_id=order.id)
        self.session.commit()
        return self.get(order.id)

    def get(self, order_id: UUID) -> OrderView:
        row = self.repo.get_order(order_id)
        if row is None:
            raise NotFoundError()
        return self._views([row])[0]

    def list_for_patient(self, patient_id: UUID) -> list[OrderView]:
        self._patient(patient_id)
        return self._views(self.repo.patient_orders(patient_id))

    def _patient(self, patient_id: UUID) -> Patient:
        patient = self.patients.get(patient_id)
        if patient is None:
            raise NotFoundError()
        return patient

    def _views(self, rows: list[OrderRow]) -> list[OrderView]:
        ids = [order.id for order, _ in rows]
        panels = self.repo.panels(ids)
        counts = self.repo.report_counts(ids)
        return [
            OrderView(
                order=order,
                ordered_by=doctor,
                panels=panels.get(order.id, []),
                report_count=counts.get(order.id, 0),
            )
            for order, doctor in rows
        ]
