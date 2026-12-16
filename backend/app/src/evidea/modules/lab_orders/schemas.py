from datetime import datetime
from typing import Literal
from uuid import UUID

from evidea.core.schemas import ApiModel
from evidea.modules.catalog.schemas import PanelRef
from evidea.modules.doctors.schemas import DoctorRef

OrderStatus = Literal["pending", "processing", "completed", "failed"]


class LabOrderOut(ApiModel):
    id: UUID
    patient_id: UUID
    status: OrderStatus
    panels: list[PanelRef]
    ordered_by: DoctorRef
    report_count: int
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None


class LabOrderList(ApiModel):
    items: list[LabOrderOut]
