from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from evidea.modules.doctors.models import Doctor
from evidea.modules.lab_orders.simulator import HEALTHY_RANGES
from evidea.modules.lab_orders.worker import NOTHING_TO_REPORT_MESSAGE, LabOrderWorker
from tests.integration.conftest import Catalog, audit_messages


@pytest.fixture
def lab(app_session_factory: sessionmaker[Session]) -> LabOrderWorker:
    return LabOrderWorker(app_session_factory, accept_after=timedelta(0), turnaround=timedelta(0))


def create_patient(api: TestClient) -> dict[str, Any]:
    response = api.post(
        "/api/v1/patients",
        json={
            "name": "Alberto",
            "surname": "Ripley",
            "birthDate": "1998-01-25",
            "sex": "male",
            "email": f"alberto-{uuid4().hex[:6]}@mail.example",
        },
    )
    assert response.status_code == 201, response.text
    patient: dict[str, Any] = response.json()
    return patient


def order(api: TestClient, patient_id: str, *codes: str, **extra: Any) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/patients/{patient_id}/lab-orders",
        json={"panelCodes": list(codes or ("MUSCLE", "CBC")), **extra},
    )
    assert response.status_code == 202, response.text
    created: dict[str, Any] = response.json()
    return created


def lab_reports(api: TestClient, patient_id: str) -> list[dict[str, Any]]:
    response = api.get(f"/api/v1/patients/{patient_id}/lab-reports")
    assert response.status_code == 200, response.text
    items: list[dict[str, Any]] = response.json()["items"]
    return items


def test_order_is_queued_as_pending(
    api: TestClient, clinician: Doctor, lab_catalog: Catalog, owner_session: Session
) -> None:
    patient = create_patient(api)

    response = api.post(
        f"/api/v1/patients/{patient['id']}/lab-orders", json={"panelCodes": ["MUSCLE", "CBC"]}
    )

    assert response.status_code == 202
    created = response.json()
    assert response.headers["Location"] == f"/api/v1/lab-orders/{created['id']}"
    assert response.headers["Retry-After"] == "2"
    assert created["status"] == "pending"
    assert created["patientId"] == patient["id"]
    assert created["scenario"] is None
    assert created["reportCount"] == 0
    assert created["startedAt"] is None and created["completedAt"] is None
    assert created["orderedBy"]["id"] == str(clinician.id)
    assert [p["code"] for p in created["panels"]] == ["CBC", "MUSCLE"]
    assert f"lab_order.requested id={created['id']}" in audit_messages(owner_session, clinician.id)


def test_second_order_while_open_returns_the_existing_one(
    api: TestClient, clinician: Doctor, lab_catalog: Catalog
) -> None:
    patient = create_patient(api)
    first = order(api, patient["id"])

    again = api.post(f"/api/v1/patients/{patient['id']}/lab-orders", json={"panelCodes": ["CBC"]})

    assert again.status_code == 409
    assert again.json()["code"] == "LAB_ORDER_IN_PROGRESS"
    assert again.json()["existingOrderId"] == first["id"]


def test_lab_accepts_then_returns_results_with_archive_for_a_new_patient(
    api: TestClient,
    clinician: Doctor,
    lab_catalog: Catalog,
    lab: LabOrderWorker,
    owner_session: Session,
) -> None:
    patient = create_patient(api)
    created = order(api, patient["id"])

    assert lab.accept_next() is True
    accepted = api.get(f"/api/v1/lab-orders/{created['id']}").json()
    assert accepted["status"] == "processing" and accepted["startedAt"] is not None

    assert lab.complete_next() is True
    done = api.get(f"/api/v1/lab-orders/{created['id']}").json()
    assert done["status"] == "completed"
    assert done["completedAt"] is not None and done["errorMessage"] is None
    assert done["reportCount"] == 6

    reports = lab_reports(api, patient["id"])
    assert len(reports) == 6
    started = datetime.fromisoformat(done["startedAt"])
    collected = sorted({datetime.fromisoformat(r["collectedAt"]) for r in reports})
    assert collected == [started - timedelta(days=180), started - timedelta(days=60), started]

    muscle = next(r for r in reports if r["panel"]["code"] == "MUSCLE")
    values = {item["analyte"]["code"]: item["value"] for item in muscle["results"]}
    assert set(values) == {"CK", "ALT", "MYO_U"}
    assert values["MYO_U"] is False
    for code in ("CK", "ALT"):
        assert HEALTHY_RANGES[code].low <= values[code] <= HEALTHY_RANGES[code].high

    assert f"lab_order.completed id={created['id']}" in audit_messages(owner_session)
    assert lab.process_all() == 0


def test_patient_with_labs_gets_only_the_fresh_draw_and_can_order_again(
    api: TestClient, clinician: Doctor, lab_catalog: Catalog, lab: LabOrderWorker
) -> None:
    patient = create_patient(api)
    first = order(api, patient["id"], "CBC")
    lab.process_all()

    second = order(api, patient["id"], "CBC")
    lab.process_all()

    done = api.get(f"/api/v1/lab-orders/{second['id']}").json()
    assert done["reportCount"] == 1
    assert len(lab_reports(api, patient["id"])) == 4
    listed = api.get(f"/api/v1/patients/{patient['id']}/lab-orders").json()["items"]
    assert [o["id"] for o in listed] == [second["id"], first["id"]]


def test_lab_waits_for_the_turnaround(
    api: TestClient,
    clinician: Doctor,
    lab_catalog: Catalog,
    app_session_factory: sessionmaker[Session],
) -> None:
    patient = create_patient(api)
    created = order(api, patient["id"])
    slow = LabOrderWorker(
        app_session_factory, accept_after=timedelta(hours=1), turnaround=timedelta(hours=1)
    )

    assert slow.step() is False
    assert api.get(f"/api/v1/lab-orders/{created['id']}").json()["status"] == "pending"


def test_new_case_links_the_delivered_reports(
    api: TestClient, clinician: Doctor, lab_catalog: Catalog, lab: LabOrderWorker
) -> None:
    patient = create_patient(api)
    order(api, patient["id"], "CBC")
    lab.process_all()

    response = api.post(
        f"/api/v1/patients/{patient['id']}/cases",
        json={"anamnesis": {"chiefComplaint": "Fatigue for three weeks"}},
    )

    assert response.status_code == 201, response.text
    assert len(response.json()["labReports"]) == 3


def test_order_fails_when_the_lab_has_nothing_to_report(
    api: TestClient,
    clinician: Doctor,
    lab_catalog: Catalog,
    lab: LabOrderWorker,
    owner_session: Session,
) -> None:
    panel_id = uuid4()
    owner_session.execute(
        text(
            "INSERT INTO lab_panels (panel_id, category_id, code, name, is_active) "
            "SELECT :p, category_id, 'NOTES', 'Lab notes', TRUE FROM lab_categories LIMIT 1"
        ),
        {"p": panel_id},
    )
    owner_session.execute(
        text(
            "INSERT INTO lab_analytes (panel_id, code, name, unit, data_type, is_active) "
            "VALUES (:p, 'NOTE', 'Lab note', NULL, 'text', TRUE)"
        ),
        {"p": panel_id},
    )
    owner_session.commit()
    patient = create_patient(api)
    created = order(api, patient["id"], "NOTES")

    lab.process_all()

    failed = api.get(f"/api/v1/lab-orders/{created['id']}").json()
    assert failed["status"] == "failed"
    assert failed["errorMessage"] == NOTHING_TO_REPORT_MESSAGE
    assert lab_reports(api, patient["id"]) == []
    assert f"lab_order.failed id={created['id']}" in audit_messages(owner_session)


def test_invalid_panels_and_scenarios_are_rejected(
    api: TestClient, clinician: Doctor, lab_catalog: Catalog
) -> None:
    patient = create_patient(api)

    response = api.post(
        f"/api/v1/patients/{patient['id']}/lab-orders",
        json={"panelCodes": ["CBC", "NOPE", "OLD", "CBC"], "scenario": "healthy"},
    )

    assert response.status_code == 422
    errors = {(e["field"], e["code"]) for e in response.json()["errors"]}
    assert errors == {
        ("panelCodes.1", "unknown_panel"),
        ("panelCodes.2", "unknown_panel"),
        ("panelCodes.3", "duplicate"),
        ("scenario", "unknown_scenario"),
    }
    empty = api.post(f"/api/v1/patients/{patient['id']}/lab-orders", json={"panelCodes": []})
    assert empty.status_code == 422


def test_scenarios_are_offered_only_in_demo_mode(
    api: TestClient, clinician: Doctor, lab_catalog: Catalog
) -> None:
    assert api.get("/api/v1/lab-orders/scenarios").json() == {"items": []}

    api.app.state.settings.lab_simulator_scenarios = True  # type: ignore[attr-defined]
    scenarios = api.get("/api/v1/lab-orders/scenarios").json()["items"]
    patient = create_patient(api)
    created = order(api, patient["id"], "CBC", scenario="healthy")

    assert {"code": "healthy", "name": "Healthy", "group": "healthy"} in scenarios
    assert created["scenario"] == "healthy"


def test_archived_and_unknown_patients_and_orders(
    api: TestClient, clinician: Doctor, lab_catalog: Catalog
) -> None:
    patient = create_patient(api)
    assert api.post(f"/api/v1/patients/{patient['id']}/archive").status_code == 200

    archived = api.post(
        f"/api/v1/patients/{patient['id']}/lab-orders", json={"panelCodes": ["CBC"]}
    )
    missing = uuid4()

    assert archived.status_code == 409
    assert archived.json()["code"] == "PATIENT_ARCHIVED"
    assert (
        api.post(f"/api/v1/patients/{missing}/lab-orders", json={"panelCodes": ["CBC"]}).status_code
        == 404
    )
    assert api.get(f"/api/v1/patients/{missing}/lab-orders").status_code == 404
    assert api.get(f"/api/v1/lab-orders/{missing}").status_code == 404


def test_lab_orders_require_a_session(api: TestClient) -> None:
    assert api.get("/api/v1/lab-orders/scenarios").status_code == 401
    assert api.get(f"/api/v1/lab-orders/{uuid4()}").status_code == 401
