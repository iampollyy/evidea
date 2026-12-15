from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from evidea.core.errors import ConflictError, DomainValidationError, NotFoundError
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
from evidea.modules.lab_orders.schemas import LabOrderCreate
from evidea.modules.lab_orders.simulator import SCENARIOS, Scenario
from evidea.modules.patients.models import Patient
from evidea.modules.patients.repository import PatientRepository
from evidea.modules.patients.service import PatientArchivedError

RETRY_AFTER_SECONDS = 2


class LabOrderInProgressError(ConflictError):
    code, title = "LAB_ORDER_IN_PROGRESS", "A lab order is already in progress for this patient"

    def __init__(self, existing_order_id: UUID) -> None:
        super().__init__(extra={"existingOrderId": str(existing_order_id)})


@dataclass(frozen=True)
class OrderView:
    order: LabOrder
    ordered_by: Doctor
    panels: list[LabPanel]
    report_count: int


class LabOrderService:
    def __init__(self, session: Session, *, scenarios_enabled: bool) -> None:
        self.session = session
        self.repo = LabOrderRepository(session)
        self.patients = PatientRepository(session)
        self.scenarios_enabled = scenarios_enabled

    def scenarios(self) -> list[Scenario]:
        return list(SCENARIOS.values()) if self.scenarios_enabled else []

    def create(self, patient_id: UUID, data: LabOrderCreate, *, actor: Doctor) -> OrderView:
        patient = self._patient(patient_id)
        if patient.is_archived:
            raise PatientArchivedError()
        panels = self._validate(data)
        existing = self.repo.open_order(patient.id)
        if existing is not None:
            raise LabOrderInProgressError(existing.id)

        order = LabOrder(patient_id=patient.id, ordered_by=actor.id, scenario=data.scenario)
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

    def _validate(self, data: LabOrderCreate) -> list[LabPanel]:
        errors: list[dict[str, str]] = []
        found = self.repo.active_panels_by_code(data.panel_codes)
        seen: set[str] = set()
        for index, code in enumerate(data.panel_codes):
            field = f"panelCodes.{index}"
            if code in seen:
                errors.append(_error(field, "Panel is listed twice", "duplicate"))
            elif code not in found:
                errors.append(_error(field, "Unknown or inactive lab panel", "unknown_panel"))
            seen.add(code)
        if data.scenario is not None and data.scenario not in {s.code for s in self.scenarios()}:
            errors.append(_error("scenario", "Unknown simulated outcome", "unknown_scenario"))
        if errors:
            raise DomainValidationError(errors)
        return [found[code] for code in dict.fromkeys(data.panel_codes)]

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


def _error(field: str, message: str, code: str) -> dict[str, str]:
    return {"field": field, "message": message, "code": code}
