from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from evidea.core.db import get_session
from evidea.modules.auth.dependencies import get_current_user
from evidea.modules.catalog.schemas import PanelRef
from evidea.modules.doctors.models import Doctor
from evidea.modules.doctors.schemas import DoctorRef
from evidea.modules.lab_orders.schemas import (
    LabOrderCreate,
    LabOrderList,
    LabOrderOut,
    LabScenarioList,
    LabScenarioOut,
)
from evidea.modules.lab_orders.service import RETRY_AFTER_SECONDS, LabOrderService, OrderView

router = APIRouter(tags=["Lab orders"])


def get_lab_order_service(
    request: Request, session: Session = Depends(get_session)
) -> LabOrderService:
    return LabOrderService(
        session, scenarios_enabled=request.app.state.settings.lab_simulator_scenarios
    )


def _order_out(view: OrderView) -> LabOrderOut:
    order, doctor = view.order, view.ordered_by
    return LabOrderOut(
        id=order.id,
        patient_id=order.patient_id,
        status=order.status,
        scenario=order.scenario,
        panels=[PanelRef.model_validate(panel) for panel in view.panels],
        ordered_by=DoctorRef(id=doctor.id, name=doctor.name, surname=doctor.surname),
        report_count=view.report_count,
        created_at=order.created_at,
        started_at=order.started_at,
        completed_at=order.completed_at,
        error_message=order.error_message,
    )


@router.post(
    "/patients/{patient_id}/lab-orders",
    response_model=LabOrderOut,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="createLabOrder",
)
def create_lab_order(
    patient_id: UUID,
    body: LabOrderCreate,
    response: Response,
    user: Doctor = Depends(get_current_user),
    service: LabOrderService = Depends(get_lab_order_service),
) -> LabOrderOut:
    view = service.create(patient_id, body, actor=user)
    response.headers["Location"] = f"/api/v1/lab-orders/{view.order.id}"
    response.headers["Retry-After"] = str(RETRY_AFTER_SECONDS)
    return _order_out(view)


@router.get(
    "/patients/{patient_id}/lab-orders",
    response_model=LabOrderList,
    operation_id="listPatientLabOrders",
)
def list_patient_lab_orders(
    patient_id: UUID,
    _: Doctor = Depends(get_current_user),
    service: LabOrderService = Depends(get_lab_order_service),
) -> LabOrderList:
    return LabOrderList(items=[_order_out(view) for view in service.list_for_patient(patient_id)])


@router.get(
    "/lab-orders/scenarios",
    response_model=LabScenarioList,
    operation_id="listLabScenarios",
)
def list_lab_scenarios(
    _: Doctor = Depends(get_current_user),
    service: LabOrderService = Depends(get_lab_order_service),
) -> LabScenarioList:
    return LabScenarioList(
        items=[LabScenarioOut(code=s.code, name=s.name, group=s.group) for s in service.scenarios()]
    )


@router.get("/lab-orders/{order_id}", response_model=LabOrderOut, operation_id="getLabOrder")
def get_lab_order(
    order_id: UUID,
    _: Doctor = Depends(get_current_user),
    service: LabOrderService = Depends(get_lab_order_service),
) -> LabOrderOut:
    return _order_out(service.get(order_id))
