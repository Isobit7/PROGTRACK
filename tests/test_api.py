"""FastAPI REST API & SQLite persistence integration tests."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import backend.server as srv


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_progtrack.db"
    monkeypatch.setenv("PROGTRACK_DB_PATH", str(db_file))
    srv.REGISTRY.uploaded.clear()
    srv.REGISTRY.active_key = "Palo Alto Networks"
    with TestClient(srv.app) as client:
        yield client


def test_health_workspace_and_role_scope(api_client: TestClient) -> None:
    res = api_client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["rows"] == 1470

    ws = api_client.get("/api/workspace").json()
    assert ws["totalEmployees"] == 1470
    assert ws["kpis"]["eligibleRetentionCount"] == 386
    assert len(ws["segments"]) == 4
    assert len(ws["teams"]) == 11

    scoped = api_client.get(
        "/api/workspace",
        params={"role_scope": "department_lead", "department_lead": "Human Resources"},
    ).json()
    assert 0 < scoped["filteredCount"] < 1470
    assert all(t["department"] == "Human Resources" for t in scoped["teams"])


def test_employee_dossier_search_and_sqlite_persistence(api_client: TestClient) -> None:
    emp_list = api_client.get("/api/employees", params={"search": "1362"}).json()
    assert emp_list["total"] >= 1
    first_id = emp_list["items"][0]["employeeId"]

    patch_res = api_client.patch(
        f"/api/employees/{first_id}/action",
        json={
            "status": "Scheduled",
            "owner": "Sarah Chen",
            "notes": "Booked Q1 career growth 1:1",
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "Scheduled"

    dossier = api_client.get(f"/api/employees/{first_id}").json()
    assert dossier["workflowStatus"] == "Scheduled"
    assert dossier["workflowOwner"] == "Sarah Chen"
    assert "career growth" in dossier["workflowNotes"]

    ws_after = api_client.get("/api/workspace").json()
    assert ws_after["workflowProgress"]["Scheduled"] == 1


def test_saved_views_methodology_upload_and_exports(api_client: TestClient) -> None:
    # Saved views CRUD
    created = api_client.post(
        "/api/saved-views",
        json={
            "name": "Sales High-Gap Queue",
            "page": "/promotion-gaps",
            "filters": {"department": "Sales", "gapThreshold": 70},
            "role_scope": "hr_leadership",
        },
    )
    assert created.status_code == 200
    view_id = created.json()["id"]

    listed = api_client.get("/api/saved-views").json()["views"]
    assert any(v["id"] == view_id and v["name"] == "Sales High-Gap Queue" for v in listed)

    deleted = api_client.delete(f"/api/saved-views/{view_id}")
    assert deleted.status_code == 200

    # Methodology & Viva data
    meth = api_client.get("/api/methodology").json()
    assert meth["clustering"]["chosenK"] == 4
    assert meth["clustering"]["ariVsHierarchical"] >= 0.80
    assert meth["attritionModel"]["rocAucAll"] >= 0.80
    assert meth["outliers"]["n_outliers"] == 27

    # Exports
    ret_csv = api_client.get("/api/export/retention.csv")
    assert ret_csv.status_code == 200
    assert "RetentionOpportunityIndex" in ret_csv.text

    docx_res = api_client.get("/api/export/report/executive_summary")
    assert docx_res.status_code == 200
    assert len(docx_res.content) > 10000

    # Upload variant CSV without corrupting default baseline
    sample = pd.DataFrame(
        {
            "EmployeeID": [101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
            "Attrition": ["No", "Yes", "No", "No", "Yes", "No", "No", "Yes", "No", "No"],
            "Department": ["Engineering"] * 5 + ["Product"] * 5,
            "JobRole": ["SWE"] * 5 + ["PM"] * 5,
            "YearsAtCompany": [1, 2, 4, 6, 3, 5, 2, 1, 7, 4],
            "YearsSinceLastPromotion": [0, 1, 3, 4, 2, 2, 0, 1, 5, 1],
            "YearsInCurrentRole": [1, 2, 3, 5, 2, 4, 1, 1, 5, 2],
            "TrainingTimesLastYear": [3, 1, 2, 0, 1, 2, 3, 1, 0, 3],
            "YearsWithCurrManager": [1, 0, 3, 4, 1, 2, 1, 0, 5, 2],
        }
    )
    buf = io.BytesIO(sample.to_csv(index=False).encode("utf-8"))
    up = api_client.post(
        "/api/datasets/upload",
        files={"file": ("Custom_Upload.csv", buf.getvalue(), "text/csv")},
    )
    assert up.status_code == 200
    assert up.json()["activeDataset"] == "Custom_Upload"

    ws_up = api_client.get("/api/workspace").json()
    assert ws_up["activeDataset"] == "Custom_Upload"
    assert ws_up["totalEmployees"] == 10


def test_spa_production_serving_and_api_404(api_client: TestClient) -> None:
    health = api_client.get("/api/health").json()
    assert health["spaBuilt"] is True

    root_res = api_client.get("/")
    assert root_res.status_code == 200
    assert "PROGTRACK" in root_res.text

    spa_res = api_client.get("/promotion-gaps")
    assert spa_res.status_code == 200
    assert "root" in spa_res.text

    missing_api = api_client.get("/api/does-not-exist")
    assert missing_api.status_code == 404

    # Verify cascading roles and Department Lead scoped CSV export
    scoped_ws = api_client.get("/api/workspace", params={"department": "Human Resources"}).json()
    assert "Laboratory Technician" not in scoped_ws["filterOptions"]["jobRoles"]

    lead_csv = api_client.get(
        "/api/export/workforce.csv",
        params={"role_scope": "department_lead", "department_lead": "Human Resources"},
    )
    assert lead_csv.status_code == 200
    assert "Sales Executive" not in lead_csv.text
