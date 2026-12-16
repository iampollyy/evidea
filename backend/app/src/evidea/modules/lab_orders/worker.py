from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from random import Random
from uuid import UUID, uuid4

from sqlalchemy.orm import Session, sessionmaker

from evidea.core.logging import get_logger
from evidea.domain.person import age_on
from evidea.modules.audit.service import record_event
from evidea.modules.cases.domain import to_columns, value_matches_type
from evidea.modules.cases.models import LabReport, LabResultItem
from evidea.modules.catalog.models import LabAnalyte
from evidea.modules.lab_orders.models import LabOrder
from evidea.modules.lab_orders.repository import LabOrderRepository
from evidea.modules.lab_orders.simulator import (
    ARCHIVE_DRAWS,
    HEALTHY,
    SCENARIOS,
    LabDraw,
    draw,
    pick_scenario,
)
from evidea.modules.patients.models import Patient

log = get_logger("evidea.worker")

NOTHING_TO_REPORT_MESSAGE = "The lab could not run any of the ordered tests."
FAILED_MESSAGE = "The lab could not process this order."


class NothingToReportError(Exception):
    pass


@dataclass(frozen=True)
class Draw:
    collected_at: datetime
    values: LabDraw


class LabOrderWorker:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        *,
        accept_after: timedelta,
        turnaround: timedelta,
    ) -> None:
        self.session_factory = session_factory
        self.accept_after = accept_after
        self.turnaround = turnaround

    def step(self) -> bool:
        accepted = self.accept_next()
        completed = self.complete_next()
        return accepted or completed

    def process_all(self) -> int:
        processed = 0
        while self.step():
            processed += 1
        return processed

    def accept_next(self) -> bool:
        with self.session_factory() as session:
            order = LabOrderRepository(session).claim_pending(older_than=self.accept_after)
            if order is None:
                return False
            order.status = "processing"
            patient = session.get(Patient, order.patient_id)
            age = age_on(patient.birth_date, datetime.now(UTC).date()) if patient else None
            order.scenario = pick_scenario(_rng(order.id, -1), age).code
            session.commit()
            log.info("lab_order_accepted", order_id=str(order.id))
            return True

    def complete_next(self) -> bool:
        with self.session_factory() as session:
            repo = LabOrderRepository(session)
            order = repo.claim_processing(older_than=self.turnaround)
            if order is None:
                return False
            order_id = order.id
            try:
                reports = self._fulfil(session, repo, order)
            except Exception as error:
                session.rollback()
                self._fail(session, order_id, error)
                return True
            order.status = "completed"
            record_event(session, "lab_order.completed", subject_id=order_id)
            session.commit()
            log.info("lab_order_completed", order_id=str(order_id), reports=reports)
            return True

    def _fulfil(self, session: Session, repo: LabOrderRepository, order: LabOrder) -> int:
        panels = repo.panels([order.id]).get(order.id, [])
        analytes = repo.active_analytes(panel.id for panel in panels)
        collected_at = order.started_at or order.created_at
        scenario = SCENARIOS.get(order.scenario or HEALTHY.code, HEALTHY)
        patient = session.get(Patient, order.patient_id)
        sex = patient.sex if patient else None
        draws = [Draw(collected_at, draw(_rng(order.id, 0), scenario, sex))]
        if not repo.has_lab_reports(order.patient_id):
            draws += [
                Draw(collected_at - age, draw(_rng(order.id, index), HEALTHY, sex))
                for index, age in enumerate(ARCHIVE_DRAWS, start=1)
            ]
        reports = 0
        for item in draws:
            for panel in panels:
                results = _results([a for a in analytes if a.panel_id == panel.id], item.values)
                if not results:
                    continue
                report = LabReport(
                    id=uuid4(),
                    patient_id=order.patient_id,
                    panel_id=panel.id,
                    collected_at=item.collected_at,
                    order_id=order.id,
                )
                session.add(report)
                session.flush()
                session.add_all(
                    LabResultItem(
                        report_id=report.id,
                        analyte_id=analyte.id,
                        numeric_val=numeric_val,
                        text_val=text_val,
                    )
                    for analyte, (numeric_val, text_val) in results
                )
                reports += 1
        if reports == 0:
            raise NothingToReportError()
        session.flush()
        return reports

    def _fail(self, session: Session, order_id: UUID, error: Exception) -> None:
        order = session.get_one(LabOrder, order_id, with_for_update=True)
        nothing = isinstance(error, NothingToReportError)
        order.status = "failed"
        order.error_message = NOTHING_TO_REPORT_MESSAGE if nothing else FAILED_MESSAGE
        record_event(
            session,
            "lab_order.failed",
            subject_id=order_id,
            level="WARN" if nothing else "ERROR",
            error_code="NOTHING_TO_REPORT" if nothing else "LAB_ERROR",
        )
        session.commit()
        if nothing:
            log.warning("lab_order_failed", order_id=str(order_id), reason="nothing_to_report")
        else:
            log.exception("lab_order_failed", order_id=str(order_id))


def _rng(order_id: UUID, index: int) -> Random:
    return Random(f"{order_id}:{index}")


def _results(
    analytes: list[LabAnalyte], values: LabDraw
) -> list[tuple[LabAnalyte, tuple[Decimal | None, str | None]]]:
    found = []
    for analyte in analytes:
        value = values.get(analyte.code)
        if value is not None and value_matches_type(value, analyte.data_type):
            found.append((analyte, to_columns(value)))
    return found
