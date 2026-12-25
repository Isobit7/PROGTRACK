"""PROGTRACK FastAPI production server powered by the src/ career analytics pipeline."""

from __future__ import annotations

import hashlib
import io
import math
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.store import (
    VALID_ACTION_STATUSES,
    create_saved_view,
    delete_saved_view,
    get_actions_map,
    init_db,
    list_saved_views,
    upsert_employee_action,
)
from src.features import (
    CAREER_STAGE_ORDER,
    compute_career_problem_impact,
    compute_manager_stability_summary,
)
from src.preprocess import DEFAULT_DATA_PATH, discover_csv_files
from src.reporting import generate_reports_bytes
from src.scoring import (
    assign_suggested_actions,
    classify_promotion_gap,
    compute_retention_opportunity_index,
    run_full_pipeline,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

CLUSTER_DESCRIPTIONS = {
    "Early-Tenure Explorers": "Newer hires under 1 yr facing onboarding turnover pressure",
    "Promotion-Stalled Stagnation": "Experienced staff waiting years in the same tier without promotion",
    "Steady Contributors": "Balanced tenure, recent progression, and consistent manager support",
    "Long-Tenure Senior Veterans": "Long-tenured senior specialists with low voluntary exits",
    "Fast-Track Risers": "High-level staff advancing quickly with regular training",
    "High-Risk Stagnation": "Extended role and promotion stagnation paired with high exit risk",
}

DRIVER_LABELS = {
    "OverTime_Yes": "Frequent overtime",
    "OverTime_No": "No overtime",
    "YearsSinceLastPromotion": "Years since last promotion",
    "YearsInCurrentRole": "Years in current role",
    "YearsWithCurrManager": "Years with current manager",
    "YearsAtCompany": "Total company tenure",
    "TrainingTimesLastYear": "Training sessions last year",
    "PromotionGapRatio": "Promotion gap ratio",
    "RoleStagnationIndex": "Role stagnation index",
    "TrainingIntensity": "Training intensity",
    "ManagerStability": "Manager continuity ratio",
    "JobLevel": "Job level",
    "JobSatisfaction": "Job satisfaction",
    "EnvironmentSatisfaction": "Environment satisfaction",
    "JobInvolvement": "Job involvement",
    "WorkLifeBalance": "Work-life balance",
    "TotalWorkingYears": "Total working experience",
    "DistanceFromHome": "Commute distance",
    "BusinessTravel_Travel_Frequently": "Frequent business travel",
    "BusinessTravel_Non-Travel": "No business travel",
}


class ActionUpdateRequest(BaseModel):
    status: str = Field(..., description="One of Needs Review, Scheduled, In Progress, Completed")
    owner: str = Field(default="")
    notes: str = Field(default="")
    dataset: str | None = Field(default=None)


class SavedViewRequest(BaseModel):
    name: str
    page: str = "/"
    filters: dict[str, Any] = Field(default_factory=dict)
    role_scope: str = "hr_leadership"


class _PipelineRegistry:
    """In-memory dataset registry caching computed pipeline outputs per content hash."""

    def __init__(self) -> None:
        self.cache: dict[str, tuple[pd.DataFrame, dict[str, Any]]] = {}
        self.uploaded: dict[str, tuple[bytes, str]] = {}
        self.active_key: str = DEFAULT_DATA_PATH.stem

    def _local_map(self) -> dict[str, Path]:
        files = discover_csv_files()
        return {p.stem: p for p in files}

    def list_datasets(self) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for stem, path in self._local_map().items():
            entries.append(
                {
                    "key": stem,
                    "label": stem,
                    "source": "workspace",
                    "filename": path.name,
                    "active": stem == self.active_key,
                }
            )
        for up_key, (_, filename) in self.uploaded.items():
            entries.append(
                {
                    "key": up_key,
                    "label": up_key,
                    "source": "uploaded",
                    "filename": filename,
                    "active": up_key == self.active_key,
                }
            )
        return entries

    def load(self, dataset_key: str | None = None) -> tuple[pd.DataFrame, dict[str, Any], str]:
        target = dataset_key or self.active_key
        local_map = self._local_map()

        if target in self.uploaded:
            raw_bytes, filename = self.uploaded[target]
            digest = hashlib.md5(raw_bytes).hexdigest()
            cache_id = f"up:{target}:{digest}"
            if cache_id not in self.cache:
                buf = io.BytesIO(raw_bytes)
                buf.name = filename
                self.cache[cache_id] = run_full_pipeline(csv_source=buf, dataset_name=target)
            return self.cache[cache_id][0], self.cache[cache_id][1], target

        if target in local_map:
            path = local_map[target]
            stat = path.stat()
            cache_id = f"fs:{target}:{stat.st_size}:{stat.st_mtime_ns}"
            if cache_id not in self.cache:
                self.cache[cache_id] = run_full_pipeline(csv_source=path, dataset_name=target)
            return self.cache[cache_id][0], self.cache[cache_id][1], target

        if dataset_key is not None:
            raise HTTPException(status_code=404, detail="Dataset unavailable. Upload it again or select a local CSV.")
        if DEFAULT_DATA_PATH.exists():
            fallback = DEFAULT_DATA_PATH.stem
            stat = DEFAULT_DATA_PATH.stat()
            cache_id = f"fs:{fallback}:{stat.st_size}:{stat.st_mtime_ns}"
            if cache_id not in self.cache:
                self.cache[cache_id] = run_full_pipeline(csv_source=DEFAULT_DATA_PATH, dataset_name=fallback)
            return self.cache[cache_id][0], self.cache[cache_id][1], fallback

        raise HTTPException(status_code=404, detail=f"Dataset '{target}' not found.")

    def register_upload(self, filename: str, raw_bytes: bytes) -> tuple[pd.DataFrame, dict[str, Any], str]:
        stem = filename.rsplit(".", 1)[0].strip() or "Uploaded_Workforce"
        if stem in self._local_map() or (stem in self.uploaded and self.uploaded[stem][0] != raw_bytes):
            raise ValueError("Dataset name already in use. Choose a different filename.")
        buf = io.BytesIO(raw_bytes)
        buf.name = filename
        df_out, meta_out = run_full_pipeline(csv_source=buf, dataset_name=stem)
        digest = hashlib.md5(raw_bytes).hexdigest()
        self.uploaded[stem] = (raw_bytes, filename)
        self.cache[f"up:{stem}:{digest}"] = (df_out, meta_out)
        self.active_key = stem
        return df_out, meta_out, stem


REGISTRY = _PipelineRegistry()


def _clean_scalar(val: Any) -> Any:
    """Convert numpy/pandas values into strict JSON-safe Python primitives."""
    if val is None:
        return None
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        fval = float(val)
        return None if (math.isnan(fval) or math.isinf(fval)) else fval
    if pd.isna(val):
        return None
    return val


def _df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    records = df.to_dict(orient="records")
    return [{k: _clean_scalar(v) for k, v in row.items()} for row in records]


def _format_driver_label(raw_name: str) -> str:
    if raw_name in DRIVER_LABELS:
        return DRIVER_LABELS[raw_name]
    return raw_name.replace("_", ": ")


def _prepare_scoped_df(
    base_df: pd.DataFrame,
    dataset_name: str,
    *,
    department: str | None = None,
    job_role: str | None = None,
    career_stage: str | None = None,
    role_scope: str = "hr_leadership",
    department_lead: str | None = None,
    gap_threshold: float = 65.0,
    risk_cutoff: float = 0.35,
) -> pd.DataFrame:
    """Filter cohort and dynamically apply gap threshold, flight-risk cutoff, and SQLite action states."""
    df = base_df.copy()

    # Optional Department Lead simulation scopes automatically to chosen department
    effective_dept = department_lead if (role_scope == "department_lead" and department_lead) else department
    if effective_dept and effective_dept != "All":
        dept_list = [d.strip() for d in effective_dept.split(",") if d.strip()]
        if dept_list:
            df = df[df["Department"].astype(str).isin(dept_list)]

    if job_role and job_role != "All":
        role_list = [r.strip() for r in job_role.split(",") if r.strip()]
        if role_list:
            df = df[df["JobRole"].astype(str).isin(role_list)]

    if career_stage and career_stage != "All":
        stage_list = [s.strip() for s in career_stage.split(",") if s.strip()]
        if stage_list:
            df = df[df["CareerStage"].astype(str).isin(stage_list)]

    if not df.empty:
        df["PromotionGapLevel"] = classify_promotion_gap(
            df["PromotionGapScore"],
            high_threshold=gap_threshold,
            medium_threshold=35.0,
        )
        df, _ = compute_retention_opportunity_index(
            df,
            high_gap_threshold=gap_threshold,
            risk_cutoff=risk_cutoff,
            min_engagement=2.0,
        )
        df = assign_suggested_actions(df, high_gap_threshold=gap_threshold)

    actions_map = get_actions_map(dataset_name)
    df["WorkflowStatus"] = df["EmployeeID"].astype(str).map(
        lambda eid: actions_map.get(eid, {}).get("status", "Needs Review")
    )
    df["WorkflowOwner"] = df["EmployeeID"].astype(str).map(
        lambda eid: actions_map.get(eid, {}).get("owner", "")
    )
    df["WorkflowNotes"] = df["EmployeeID"].astype(str).map(
        lambda eid: actions_map.get(eid, {}).get("notes", "")
    )
    df["WorkflowUpdatedAt"] = df["EmployeeID"].astype(str).map(
        lambda eid: actions_map.get(eid, {}).get("updated_at", "")
    )
    return df


def _serialize_employee_row(row: pd.Series, *, include_full_dossier: bool = False) -> dict[str, Any]:
    """Serialize one employee row in clean HR domain fields."""
    item = {
        "employeeId": str(_clean_scalar(row["EmployeeID"])),
        "department": _clean_scalar(row["Department"]),
        "jobRole": _clean_scalar(row["JobRole"]),
        "careerStage": _clean_scalar(row["CareerStage"]),
        "team": _clean_scalar(row["Team"]),
        "clusterName": _clean_scalar(row["ClusterName"]),
        "attrition": _clean_scalar(row["Attrition"]),
        "yearsAtCompany": _clean_scalar(row["YearsAtCompany"]),
        "yearsInCurrentRole": _clean_scalar(row["YearsInCurrentRole"]),
        "yearsSinceLastPromotion": _clean_scalar(row["YearsSinceLastPromotion"]),
        "yearsWithCurrManager": _clean_scalar(row["YearsWithCurrManager"]),
        "trainingTimesLastYear": _clean_scalar(row["TrainingTimesLastYear"]),
        "promotionGapScore": round(float(row["PromotionGapScore"]), 1),
        "promotionGapLevel": _clean_scalar(row["PromotionGapLevel"]),
        "promotionGapRatio": round(float(row["PromotionGapRatio"]) * 100.0, 1),
        "roleStagnationPct": round(float(row["RoleStagnationIndex"]) * 100.0, 1),
        "managerContinuityPct": round(float(row["ManagerStability"]) * 100.0, 1),
        "trainingNeedLevel": _clean_scalar(row["TrainingNeedLevel"]),
        "trainingNeedScore": round(float(row["TrainingNeedScore"]), 1),
        "managerSignal": _clean_scalar(row["ManagerStabilityImpact"]),
        "engagementAvg": round(float(row["EngagementAvg"]), 2),
        "flightRiskPct": round(float(row["AttritionRisk"]) * 100.0, 1),
        "retentionEligible": bool(row["RetentionEligible"]),
        "retentionStatus": _clean_scalar(row["RetentionStatus"]),
        "opportunityScore": round(float(row["RetentionOpportunityIndex"]), 1),
        "suggestedAction": _clean_scalar(row["SuggestedAction"]),
        "actionRationale": _clean_scalar(row["ActionRationale"]),
        "workflowStatus": _clean_scalar(row.get("WorkflowStatus", "Needs Review")),
        "workflowOwner": _clean_scalar(row.get("WorkflowOwner", "")),
        "workflowNotes": _clean_scalar(row.get("WorkflowNotes", "")),
        "workflowUpdatedAt": _clean_scalar(row.get("WorkflowUpdatedAt", "")),
    }
    if include_full_dossier:
        item.update(
            {
                "jobLevel": _clean_scalar(row.get("JobLevel")),
                "jobSatisfaction": _clean_scalar(row.get("JobSatisfaction")),
                "jobInvolvement": _clean_scalar(row.get("JobInvolvement")),
                "environmentSatisfaction": _clean_scalar(row.get("EnvironmentSatisfaction")),
                "workLifeBalance": _clean_scalar(row.get("WorkLifeBalance")),
                "relationshipSatisfaction": _clean_scalar(row.get("RelationshipSatisfaction")),
                "performanceRating": _clean_scalar(row.get("PerformanceRating")),
                "percentSalaryHike": _clean_scalar(row.get("PercentSalaryHike")),
                "overTime": _clean_scalar(row.get("OverTime")),
                "totalWorkingYears": _clean_scalar(row.get("TotalWorkingYears")),
                "businessTravel": _clean_scalar(row.get("BusinessTravel")),
            }
        )
    return item


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    init_db()
    if DEFAULT_DATA_PATH.exists():
        REGISTRY.load(DEFAULT_DATA_PATH.stem)
    yield


app = FastAPI(title="PROGTRACK API", version="2.0.0", lifespan=_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    _, meta, active_key = REGISTRY.load()
    return {
        "status": "ok",
        "activeDataset": active_key,
        "rows": int(meta["validation"]["n_rows"]),
        "spaBuilt": (FRONTEND_DIST_DIR / "index.html").exists(),
    }


@app.get("/api/datasets")
def get_datasets() -> dict[str, Any]:
    _, _, active_key = REGISTRY.load()
    return {"activeDataset": active_key, "datasets": REGISTRY.list_datasets()}


@app.post("/api/datasets/select")
def select_dataset(dataset: str = Query(...)) -> dict[str, Any]:
    _, meta, key = REGISTRY.load(dataset)
    REGISTRY.active_key = key
    return {"activeDataset": key, "rows": int(meta["validation"]["n_rows"])}


@app.post("/api/datasets/upload")
async def upload_dataset(file: UploadFile = File(...)) -> dict[str, Any]:
    raw_bytes = await file.read(10_485_761)
    if len(raw_bytes) > 10_485_760:
        raise HTTPException(status_code=413, detail="CSV exceeds 10 MiB.")
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    try:
        _, meta, key = REGISTRY.register_upload(file.filename or "Uploaded_Workforce.csv", raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "activeDataset": key,
        "validation": meta["validation"],
    }


@app.get("/api/workspace")
def get_workspace(
    dataset: str | None = None,
    department: str | None = None,
    job_role: str | None = None,
    career_stage: str | None = None,
    role_scope: str = "hr_leadership",
    department_lead: str | None = None,
    gap_threshold: float = Query(65.0, ge=40.0, le=90.0),
    risk_cutoff: float = Query(0.35, ge=0.10, le=0.70),
) -> dict[str, Any]:
    """Return HR-worded KPIs, career segments, bottlenecks, retention funnels, and team signals."""
    base_df, meta, active_key = REGISTRY.load(dataset)
    df = _prepare_scoped_df(
        base_df,
        active_key,
        department=department,
        job_role=job_role,
        career_stage=career_stage,
        role_scope=role_scope,
        department_lead=department_lead,
        gap_threshold=gap_threshold,
        risk_cutoff=risk_cutoff,
    )

    all_depts = sorted(base_df["Department"].astype(str).unique().tolist())
    effective_dept = department_lead if (role_scope == "department_lead" and department_lead) else department
    if effective_dept and effective_dept != "All":
        dept_list = [d.strip() for d in effective_dept.split(",") if d.strip()]
        role_pool = base_df[base_df["Department"].astype(str).isin(dept_list)] if dept_list else base_df
    else:
        role_pool = base_df
    all_roles = sorted(role_pool["JobRole"].astype(str).unique().tolist())
    avail_stages = [s for s in CAREER_STAGE_ORDER if s in set(base_df["CareerStage"].astype(str))]
    extra_stages = sorted(set(base_df["CareerStage"].astype(str)) - set(avail_stages))
    all_stages = avail_stages + extra_stages

    if df.empty:
        return {
            "activeDataset": active_key,
            "totalEmployees": int(len(base_df)),
            "filteredCount": 0,
            "filterOptions": {
                "departments": all_depts,
                "jobRoles": all_roles,
                "careerStages": all_stages,
            },
            "savedViews": list_saved_views(),
            "kpis": None,
            "segments": [],
            "tenuredComparison": [],
            "roleBacklog": [],
            "actionBreakdown": [],
            "retentionFunnel": [],
            "retentionDrivers": [],
            "managerTenureBands": [],
            "managerSignals": [],
            "teams": [],
            "teamDefinition": meta["manager_stability"]["team_definition"],
            "workflowProgress": {s: 0 for s in VALID_ACTION_STATUSES},
        }

    # Workflow completion summary across actionable employees
    wf_counts = {s: int((df["WorkflowStatus"] == s).sum()) for s in VALID_ACTION_STATUSES}
    active_df = df[df["Attrition"] == 0]
    high_gap_df = df[df["PromotionGapLevel"] == "High"]
    elig_df = df[df["RetentionEligible"]]
    healthy_mgr_n = int((df["ManagerStabilityImpact"] == "Healthy Continuity Window").sum())
    early_vuln_n = int((df["ManagerStabilityImpact"] == "Early-Tenure Vulnerability").sum())
    long_mgr_n = int((df["ManagerStabilityImpact"] == "Extended Same-Manager Stagnation").sum())

    kpis = {
        "totalInScope": int(len(df)),
        "activeCount": int(len(active_df)),
        "departedCount": int((df["Attrition"] == 1).sum()),
        "turnoverRatePct": round(float(df["Attrition"].mean()) * 100.0, 1),
        "avgPromotionWaitPct": round(float(df["PromotionGapRatio"].mean()) * 100.0, 1),
        "avgRoleStagnationPct": round(float(df["RoleStagnationIndex"].mean()) * 100.0, 1),
        "avgGapScore": round(float(df["PromotionGapScore"].mean()), 1),
        "highGapCount": int(len(high_gap_df)),
        "mediumGapCount": int((df["PromotionGapLevel"] == "Medium").sum()),
        "highTrainingNeedCount": int((df["TrainingNeedLevel"] == "High").sum()),
        "highTrainingNeedPct": round(float((df["TrainingNeedLevel"] == "High").mean()) * 100.0, 1),
        "eligibleRetentionCount": int(len(elig_df)),
        "eligibleShareActivePct": round((len(elig_df) / max(1, len(active_df))) * 100.0, 1),
        "avgOpportunityScore": round(float(elig_df["RetentionOpportunityIndex"].mean()), 1) if not elig_df.empty else 0.0,
        "immediatePromotionsCount": int((elig_df["SuggestedAction"] == "Promotion Review").sum()) if not elig_df.empty else 0,
        "healthyContinuityCount": healthy_mgr_n,
        "earlyOnboardingRiskCount": early_vuln_n,
        "extendedSameManagerCount": long_mgr_n,
    }

    # Career Segments
    seg_grp = (
        df.groupby("ClusterName", observed=False)
        .agg(
            employees=("EmployeeID", "count"),
            turnoverRate=("Attrition", "mean"),
            avgTenure=("YearsAtCompany", "mean"),
            avgYearsSincePromo=("YearsSinceLastPromotion", "mean"),
            avgPromotionWait=("PromotionGapRatio", "mean"),
            avgRoleStagnation=("RoleStagnationIndex", "mean"),
            avgTrainings=("TrainingTimesLastYear", "mean"),
            avgManagerContinuity=("ManagerStability", "mean"),
        )
        .reset_index()
        .sort_values("turnoverRate", ascending=False)
    )
    segments = [
        {
            "name": str(r["ClusterName"]),
            "description": CLUSTER_DESCRIPTIONS.get(str(r["ClusterName"]), "Workforce career progression group"),
            "employees": int(r["employees"]),
            "sharePct": round(int(r["employees"]) / max(1, len(df)) * 100.0, 1),
            "turnoverRatePct": round(float(r["turnoverRate"]) * 100.0, 1),
            "avgTenure": round(float(r["avgTenure"]), 1),
            "avgYearsSincePromo": round(float(r["avgYearsSincePromo"]), 1),
            "avgPromotionWaitPct": round(float(r["avgPromotionWait"]) * 100.0, 1),
            "avgRoleStagnationPct": round(float(r["avgRoleStagnation"]) * 100.0, 1),
            "avgTrainings": round(float(r["avgTrainings"]), 1),
            "avgManagerContinuityPct": round(float(r["avgManagerContinuity"]) * 100.0, 1),
        }
        for _, r in seg_grp.iterrows()
    ]

    # Tenured (> 2 yrs) stayed vs left bottlenecks
    tenured_sub = df[df["YearsAtCompany"] > 2]
    stayed_sub = tenured_sub[tenured_sub["Attrition"] == 0]
    left_sub = tenured_sub[tenured_sub["Attrition"] == 1]

    def _pct_metric(frame: pd.DataFrame, col: str, is_ratio: bool) -> float:
        if frame.empty:
            return 0.0
        return round(float(frame[col].mean() * 100.0) if is_ratio else float((frame[col] == "High").mean() * 100.0), 1)

    tenured_cmp = {
        "tenuredCount": int(len(tenured_sub)),
        "departedTenuredCount": int(len(left_sub)),
        "metrics": [
            {
                "label": "Promotion wait",
                "stayedPct": _pct_metric(stayed_sub, "PromotionGapRatio", True),
                "leftPct": _pct_metric(left_sub, "PromotionGapRatio", True),
            },
            {
                "label": "Same-role time",
                "stayedPct": _pct_metric(stayed_sub, "RoleStagnationIndex", True),
                "leftPct": _pct_metric(left_sub, "RoleStagnationIndex", True),
            },
            {
                "label": "Same-manager time",
                "stayedPct": _pct_metric(stayed_sub, "ManagerStability", True),
                "leftPct": _pct_metric(left_sub, "ManagerStability", True),
            },
            {
                "label": "High training need",
                "stayedPct": _pct_metric(stayed_sub, "TrainingNeedLevel", False),
                "leftPct": _pct_metric(left_sub, "TrainingNeedLevel", False),
            },
        ],
    }

    # Role promotion backlog
    role_grp = (
        df.groupby(["Department", "JobRole"], observed=False)
        .agg(
            employees=("EmployeeID", "count"),
            highGapCount=("PromotionGapLevel", lambda s: int((s == "High").sum())),
            avgGapScore=("PromotionGapScore", "mean"),
            avgRoleStagnation=("RoleStagnationIndex", "mean"),
            avgYearsSincePromo=("YearsSinceLastPromotion", "mean"),
            turnoverRate=("Attrition", "mean"),
        )
        .reset_index()
        .sort_values("avgGapScore", ascending=False)
    )
    role_backlog = [
        {
            "department": str(r["Department"]),
            "jobRole": str(r["JobRole"]),
            "label": f"{r['JobRole']} ({r['Department']})",
            "employees": int(r["employees"]),
            "highGapCount": int(r["highGapCount"]),
            "avgGapScore": round(float(r["avgGapScore"]), 1),
            "roleStagnationPct": round(float(r["avgRoleStagnation"]) * 100.0, 1),
            "avgYearsSincePromo": round(float(r["avgYearsSincePromo"]), 1),
            "turnoverRatePct": round(float(r["turnoverRate"]) * 100.0, 1),
        }
        for _, r in role_grp.iterrows()
    ]

    # Action counts
    act_vc = df["SuggestedAction"].value_counts()
    action_notes = {
        "Promotion Review": "Extended promotion wait with solid performance",
        "Role Rotation": "Long duration inside the same role",
        "Manager Check-in": "Low manager continuity or early tenure",
        "Training": "Skill refresh gap slowing growth",
        "Maintain Current Path": "Progression and continuity are balanced",
    }
    action_breakdown = [
        {
            "action": str(act),
            "count": int(cnt),
            "sharePct": round(int(cnt) / max(1, len(df)) * 100.0, 1),
            "note": action_notes.get(str(act), "Recommended follow-up"),
        }
        for act, cnt in act_vc.items()
    ]

    # Retention Screening Funnel
    st_counts = df["RetentionStatus"].value_counts()
    funnel_defs = [
        ("Eligible Priority", "Priority retainable", "Low exit risk, engaged, stagnant", "priority"),
        ("Excluded: Low Stagnation", "Balanced growth", "Active with healthy progression", "neutral"),
        ("Excluded: High Flight Risk", "High exit risk", f"Risk >= {int(risk_cutoff*100)}%", "alert"),
        ("Excluded: Low Engagement", "Low engagement", "Engagement < 2.0 / 4.0", "muted"),
        ("Insufficient evidence", "Review data", "Missing ratings, career details or fitted risk model", "muted"),
        ("Exited (Attrition=1)", "Already departed", "Historical departures", "muted"),
    ]
    retention_funnel = [
        {
            "key": raw_k,
            "label": disp_l,
            "note": desc,
            "count": int(st_counts.get(raw_k, 0)),
            "sharePct": round(int(st_counts.get(raw_k, 0)) / max(1, len(df)) * 100.0, 1),
            "tone": tone,
        }
        for raw_k, disp_l, desc, tone in funnel_defs
    ]

    # Plain-English Push/Pull Drivers
    raw_coefs = meta["attrition_model"].get("career_driver_coefficients", [])
    retention_drivers = [
        {
            "label": _format_driver_label(str(c["Feature"])),
            "impact": round(float(c["Coefficient"]), 2),
            "direction": "increases_risk" if float(c["Coefficient"]) > 0 else "supports_retention",
        }
        for c in sorted(raw_coefs, key=lambda x: abs(float(x["Coefficient"])), reverse=True)[:8]
    ]

    # Manager Tenure & Teams
    mgr_sum = compute_manager_stability_summary(df)
    growth_df = mgr_sum["tenure_growth_summary"]
    manager_tenure_bands = [
        {
            "band": str(r["ManagerTenureBand"]),
            "employees": int(r["Employees"]),
            "turnoverRatePct": round(float(r["AttritionRate"]) * 100.0, 1),
            "avgPromotionWaitPct": round(float(r["AvgPromotionGapRatio"]) * 100.0, 1),
            "avgYearsSincePromo": round(float(r["AvgYearsSinceLastPromotion"]), 1),
            "avgJobLevel": round(float(r["AvgJobLevel"]), 2),
        }
        for _, r in growth_df.iterrows()
    ]

    imp_vc = df["ManagerStabilityImpact"].value_counts()
    imp_defs = [
        ("Early-Tenure Vulnerability", "Stability <25% & <=2 yrs tenure", "alert"),
        ("Manager Disruption Risk", "Stability <25% & >2 yrs tenure", "warn"),
        ("Healthy Continuity Window", "Balanced 25–65% continuity", "priority"),
        ("Extended Same-Manager Stagnation", "Over 65% of tenure with one manager", "neutral"),
    ]
    manager_signals = []
    for sname, sdesc, stone in imp_defs:
        sub = df[df["ManagerStabilityImpact"] == sname]
        manager_signals.append(
            {
                "name": sname,
                "note": sdesc,
                "count": int(imp_vc.get(sname, 0)),
                "sharePct": round(int(imp_vc.get(sname, 0)) / max(1, len(df)) * 100.0, 1),
                "turnoverRatePct": round(float(sub["Attrition"].mean()) * 100.0, 1) if not sub.empty else 0.0,
                "tone": stone,
            }
        )

    team_df = mgr_sum["team_summary"]
    teams = [
        {
            "team": str(r["Team"]),
            "department": str(r["Department"]),
            "jobRole": str(r["JobRole"]),
            "headcount": int(r["Headcount"]),
            "departed": int(r["AttritionCount"]),
            "turnoverRatePct": round(float(r["AttritionRate"]) * 100.0, 1),
            "avgTenure": round(float(r["AvgYearsAtCompany"]), 1),
            "avgYearsSincePromo": round(float(r["AvgYearsSinceLastPromotion"]), 1),
            "promotionWaitPct": round(float(r["AvgPromotionGapRatio"]) * 100.0, 1),
            "roleStagnationPct": round(float(r["AvgRoleStagnationIndex"]) * 100.0, 1),
            "managerContinuityPct": round(float(r["AvgManagerStability"]) * 100.0, 1),
        }
        for _, r in team_df.iterrows()
    ]

    return {
        "activeDataset": active_key,
        "totalEmployees": int(len(base_df)),
        "filteredCount": int(len(df)),
        "filterOptions": {
            "departments": all_depts,
            "jobRoles": all_roles,
            "careerStages": all_stages,
        },
        "savedViews": list_saved_views(),
        "kpis": kpis,
        "segments": segments,
        "tenuredComparison": tenured_cmp,
        "roleBacklog": role_backlog,
        "actionBreakdown": action_breakdown,
        "retentionFunnel": retention_funnel,
        "retentionDrivers": retention_drivers,
        "managerTenureBands": manager_tenure_bands,
        "managerSignals": manager_signals,
        "teams": teams,
        "teamDefinition": mgr_sum["team_definition"],
        "managerCorrelations": {
            "stabilityVsTurnover": round(float(mgr_sum["correlations"]["manager_stability_vs_attrition_r"]), 3),
            "stabilityVsRoleStagnation": round(float(mgr_sum["correlations"]["manager_stability_vs_role_stagnation_r"]), 3),
        },
        "workflowProgress": wf_counts,
    }


@app.get("/api/employees")
def list_employees(
    dataset: str | None = None,
    department: str | None = None,
    job_role: str | None = None,
    career_stage: str | None = None,
    role_scope: str = "hr_leadership",
    department_lead: str | None = None,
    gap_threshold: float = Query(65.0, ge=40.0, le=90.0),
    risk_cutoff: float = Query(0.35, ge=0.10, le=0.70),
    search: str | None = None,
    cluster: str | None = None,
    action: str | None = None,
    gap_level: str | None = None,
    retention_only: bool = False,
    active_only: bool = False,
    team: str | None = None,
    workflow_status: str | None = None,
    sort_by: str = "promotionGapScore",
    sort_dir: str = "desc",
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """Search, slice, sort, and paginate employee records merged with SQLite workflow state."""
    base_df, _, active_key = REGISTRY.load(dataset)
    df = _prepare_scoped_df(
        base_df,
        active_key,
        department=department,
        job_role=job_role,
        career_stage=career_stage,
        role_scope=role_scope,
        department_lead=department_lead,
        gap_threshold=gap_threshold,
        risk_cutoff=risk_cutoff,
    )

    if cluster and cluster != "All":
        df = df[df["ClusterName"].astype(str) == cluster]
    if action and action != "All":
        df = df[df["SuggestedAction"].astype(str) == action]
    if gap_level and gap_level != "All":
        df = df[df["PromotionGapLevel"].astype(str) == gap_level]
    if retention_only:
        df = df[df["RetentionEligible"]]
    elif active_only:
        df = df[df["Attrition"] == 0]
    if team and team != "All":
        df = df[df["Team"].astype(str) == team]
    if workflow_status and workflow_status != "All":
        df = df[df["WorkflowStatus"].astype(str) == workflow_status]

    if search and search.strip():
        q = search.strip().lower()
        mask = (
            df["EmployeeID"].astype(str).str.lower().str.contains(q, regex=False)
            | df["Department"].astype(str).str.lower().str.contains(q, regex=False)
            | df["JobRole"].astype(str).str.lower().str.contains(q, regex=False)
            | df["SuggestedAction"].astype(str).str.lower().str.contains(q, regex=False)
            | df["ClusterName"].astype(str).str.lower().str.contains(q, regex=False)
        )
        df = df[mask]

    sort_map = {
        "promotionGapScore": "PromotionGapScore",
        "opportunityScore": "RetentionOpportunityIndex",
        "flightRiskPct": "AttritionRisk",
        "yearsAtCompany": "YearsAtCompany",
        "yearsSinceLastPromotion": "YearsSinceLastPromotion",
        "employeeId": "EmployeeID",
    }
    df_col = sort_map.get(sort_by, "PromotionGapScore")
    ascending = sort_dir.lower() == "asc"
    if not df.empty:
        df = df.sort_values(df_col, ascending=ascending, kind="mergesort")

    total = int(len(df))
    page_df = df.iloc[offset : offset + limit]
    items = [_serialize_employee_row(row) for _, row in page_df.iterrows()]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@app.get("/api/employees/{employee_id}")
def get_employee_dossier(
    employee_id: str,
    dataset: str | None = None,
    gap_threshold: float = Query(65.0, ge=40.0, le=90.0),
    risk_cutoff: float = Query(0.35, ge=0.10, le=0.70),
) -> dict[str, Any]:
    """Return full employee dossier card payload for the slide-over drawer."""
    base_df, _, active_key = REGISTRY.load(dataset)
    df = _prepare_scoped_df(
        base_df,
        active_key,
        gap_threshold=gap_threshold,
        risk_cutoff=risk_cutoff,
    )
    match = df[df["EmployeeID"].astype(str) == str(employee_id)]
    if match.empty:
        raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found.")
    return _serialize_employee_row(match.iloc[0], include_full_dossier=True)


@app.patch("/api/employees/{employee_id}/action")
def update_employee_action(employee_id: str, payload: ActionUpdateRequest) -> dict[str, Any]:
    """Persist employee intervention status, owner, and manager notes to SQLite."""
    base_df, _, active_key = REGISTRY.load(payload.dataset)
    if base_df[base_df["EmployeeID"].astype(str) == str(employee_id)].empty:
        raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found in '{active_key}'.")
    try:
        saved = upsert_employee_action(
            dataset_name=active_key,
            employee_id=employee_id,
            status=payload.status,
            owner=payload.owner,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return saved


@app.get("/api/saved-views")
def api_list_saved_views() -> dict[str, Any]:
    return {"views": list_saved_views()}


@app.post("/api/saved-views")
def api_create_saved_view(payload: SavedViewRequest) -> dict[str, Any]:
    try:
        return create_saved_view(
            name=payload.name,
            page=payload.page,
            filters=payload.filters,
            role_scope=payload.role_scope,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.delete("/api/saved-views/{view_id}")
def api_delete_saved_view(view_id: int) -> dict[str, Any]:
    deleted = delete_saved_view(view_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Saved view not found.")
    return {"deleted": True, "id": view_id}


@app.get("/api/methodology")
def get_methodology(dataset: str | None = None) -> dict[str, Any]:
    """Return full ML validation metrics, schema audit, PCA coordinates, and formulas for /settings."""
    df, meta, active_key = REGISTRY.load(dataset)
    cinfo = meta["clustering"]
    lr = meta["attrition_model"]
    oinfo = meta["outliers"]

    # Downsample PCA cleanly to keep response fast while preserving all segments
    pca_df = df[["EmployeeID", "PC1", "PC2", "ClusterName", "Department", "JobRole", "IsExtremeOutlier"]].copy()
    if len(pca_df) > 650:
        pca_df = pca_df.sample(n=650, random_state=42)

    return {
        "dataset": active_key,
        "validation": {k: _clean_scalar(v) if not isinstance(v, (list, dict)) else v for k, v in meta["validation"].items()},
        "outliers": {k: _clean_scalar(v) for k, v in oinfo.items()},
        "clustering": {
            "chosenK": int(cinfo["chosen_k"]),
            "silhouetteInliers": round(float(cinfo["silhouette_inliers"]), 4),
            "ariVsHierarchical": round(float(cinfo["ari_vs_hierarchical"]), 4),
            "pcaExplainedVariance": [round(float(x) * 100.0, 2) for x in cinfo["pca_explained_variance"]],
            "excludedColumns": ["Attrition", "Gender", "Age", "MaritalStatus"],
            "clusteringFeatures": cinfo["clustering_features"],
            "kEvaluation": _df_to_records(cinfo["k_evaluation"]),
            "clusterProfiles": _df_to_records(cinfo["cluster_profiles"]),
            "pcaSample": _df_to_records(pca_df),
        },
        "attritionModel": {
            "rocAucAll": round(float(lr["roc_auc_all"]), 4),
            "rocAucInliers": round(float(lr["roc_auc_inliers"]), 4),
            "precisionAll": round(float(lr["precision_all"]), 4),
            "recallAll": round(float(lr["recall_all"]), 4),
            "nSplitsUsed": int(lr["n_splits_used"]),
            "confusionMatrix": lr["confusion_matrix"],
            "featuresUsedCount": int(lr["features_used_count"]),
        },
        "formulas": {
            "promotionGapScore": "100 * (0.40 * clip(PromotionGapRatio, 0, 1) + 0.25 * clip(RoleStagnationIndex, 0, 1) + 0.15 * (1 - clip(TrainingIntensity / 2, 0, 1)) + 0.20 * ClusterStagnationWeight)",
            "retentionOpportunityIndex": "100 * (0.30 * (1 - AttritionRisk) + 0.30 * EngagementNorm + 0.40 * StagnationSignal)",
            "stagnationSignal": "0.40 * clip(PromotionGapRatio, 0, 1) + 0.30 * clip(RoleStagnationIndex, 0, 1) + 0.30 * clip(YearsSinceLastPromotion / 7, 0, 1)",
            "caveats": [
                "Promotion frequency and role-change speed are cross-sectional estimates because no promotion log exists.",
                meta["manager_stability"]["team_definition"],
            ],
        },
    }


@app.get("/api/export/retention.csv")
def export_retention_csv(
    dataset: str | None = None,
    department: str | None = None,
    job_role: str | None = None,
    career_stage: str | None = None,
    role_scope: str = "hr_leadership",
    department_lead: str | None = None,
    gap_threshold: float = 65.0,
    risk_cutoff: float = 0.35,
) -> Response:
    base_df, _, active_key = REGISTRY.load(dataset)
    df = _prepare_scoped_df(
        base_df,
        active_key,
        department=department,
        job_role=job_role,
        career_stage=career_stage,
        role_scope=role_scope,
        department_lead=department_lead,
        gap_threshold=gap_threshold,
        risk_cutoff=risk_cutoff,
    )
    elig = df[df["RetentionEligible"]].sort_values("RetentionOpportunityIndex", ascending=False)
    csv_bytes = elig.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="retention_priority_candidates.csv"'},
    )


@app.get("/api/export/workforce.csv")
def export_workforce_csv(
    dataset: str | None = None,
    department: str | None = None,
    job_role: str | None = None,
    career_stage: str | None = None,
    role_scope: str = "hr_leadership",
    department_lead: str | None = None,
    gap_threshold: float = 65.0,
    risk_cutoff: float = 0.35,
) -> Response:
    base_df, _, active_key = REGISTRY.load(dataset)
    df = _prepare_scoped_df(
        base_df,
        active_key,
        department=department,
        job_role=job_role,
        career_stage=career_stage,
        role_scope=role_scope,
        department_lead=department_lead,
        gap_threshold=gap_threshold,
        risk_cutoff=risk_cutoff,
    )
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="workforce_full_scored.csv"'},
    )


@app.get("/api/export/report/{kind}")
def export_docx_report(kind: str, dataset: str | None = None) -> Response:
    df, meta, _ = REGISTRY.load(dataset)
    docs = generate_reports_bytes(df, meta)
    if kind == "research_paper":
        filename = "Career_Progression_Research_Paper.docx"
        payload = docs["research_paper.docx"]
    elif kind == "executive_summary":
        filename = "Executive_Summary_Government_Stakeholders.docx"
        payload = docs["executive_summary.docx"]
    else:
        raise HTTPException(status_code=404, detail="Unknown report type.")
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── Production Frontend Bundle Serving (when frontend/dist exists) ─────────
if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")), name="spa_assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str) -> Response:
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    index_file = FRONTEND_DIST_DIR / "index.html"
    if not index_file.exists():
        return JSONResponse(
            status_code=200,
            content={
                "service": "PROGTRACK API",
                "message": "Frontend build not found yet. Run npm run build inside frontend/ or run Vite dev server.",
            },
        )
    candidate = (FRONTEND_DIST_DIR / full_path).resolve()
    if not candidate.is_relative_to(FRONTEND_DIST_DIR.resolve()):
        raise HTTPException(status_code=404, detail="File not found.")
    if full_path and candidate.exists() and candidate.is_file():
        guessed, _ = mimetypes.guess_type(str(candidate))
        return FileResponse(str(candidate), media_type=guessed)
    return FileResponse(str(index_file))
