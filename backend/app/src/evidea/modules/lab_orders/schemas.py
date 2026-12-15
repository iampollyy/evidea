from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from evidea.core.schemas import ApiModel, InputModel
from evidea.modules.catalog.schemas import PanelRef
from evidea.modules.doctors.schemas import DoctorRef
from evidea.modules.lab_orders.simulator import ScenarioGroup

OrderStatus = Literal["pending", "processing", "completed", "failed"]


class LabOrderCreate(InputModel):
    panel_codes: list[str] = Field(min_length=1, max_length=50)
    scenario: str | None = Field(default=None, max_length=50)


class LabOrderOut(ApiModel):
    id: UUID
    patient_id: UUID
    status: OrderStatus
    scenario: str | None
    panels: list[PanelRef]
    ordered_by: DoctorRef
    report_count: int
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None


class LabOrderList(ApiModel):
    items: list[LabOrderOut]


class LabScenarioOut(ApiModel):
    code: str
    name: str
    group: ScenarioGroup


class LabScenarioList(ApiModel):
    items: list[LabScenarioOut]
