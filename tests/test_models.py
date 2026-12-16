"""ML model tests: clustering constraints, ARI, OOF logistic regression, scoring & actions."""

from __future__ import annotations

import io
import numpy as np
import pandas as pd
import pytest

from src.clustering import (
    CLUSTERING_FEATURES,
    _assert_valid_clustering_features,
    fit_and_assign_clusters,
)
from src.features import engineer_career_features
from src.preprocess import flag_extreme_late_career_outliers, load_and_validate_data
from src.scoring import (
    assign_suggested_actions,
    compute_oof_attrition_risk,
    compute_promotion_gap_score,
    compute_retention_opportunity_index,
    run_full_pipeline,
)


@pytest.mark.parametrize("forbidden", ["Attrition", "Gender", "Age", "MaritalStatus"])
def test_clustering_forbids_sensitive_and_target_cols(forbidden: str) -> None:
    with pytest.raises(ValueError, match="Forbidden columns"):
        _assert_valid_clustering_features(CLUSTERING_FEATURES + [forbidden])


def test_full_pipeline_models_and_metrics_on_real_csv() -> None:
    df, meta = run_full_pipeline()

    # Clustering checks
    cinfo = meta["clustering"]
    assert cinfo["chosen_k"] == 4
    assert 0.30 <= cinfo["silhouette_inliers"] <= 0.60
    assert cinfo["ari_vs_hierarchical"] >= 0.80
    assert int(cinfo["cluster_profiles"]["OutliersScored"].sum()) == 27
    assert set(df["ClusterName"].unique()) == {
        "Early-Tenure Explorers",
        "Promotion-Stalled Stagnation",
        "Steady Contributors",
        "Long-Tenure Senior Veterans",
    }

    # OOF Logistic Regression checks
    lr = meta["attrition_model"]
    assert lr["roc_auc_all"] >= 0.80
    assert lr["roc_auc_inliers"] >= 0.80
    assert lr["precision_all"] > 0.65
    assert lr["recall_all"] > 0.35
    assert df["AttritionRisk"].between(0.0, 1.0).all()
    assert len(lr["career_driver_coefficients"]) > 0

    # Promotion Gap Score checks
    assert df["PromotionGapScore"].between(0.0, 100.0).all()
    assert meta["promotion_gap"]["level_counts"] == {"Low": 610, "Medium": 558, "High": 302}

    # Retention Opportunity Index strict eligibility checks
    assert (df.loc[df["Attrition"] == 1, "RetentionEligible"] == False).all()
    assert (df.loc[df["Attrition"] == 1, "RetentionOpportunityIndex"] == 0.0).all()
    assert (df.loc[df["AttritionRisk"] >= 0.35, "RetentionEligible"] == False).all()
    assert (df.loc[df["EngagementAvg"] < 2.0, "RetentionEligible"] == False).all()
    assert (df.loc[~df["RetentionEligible"], "RetentionOpportunityIndex"] == 0.0).all()
    eligible_df = df[df["RetentionEligible"]]
    assert len(eligible_df) == 386
    assert (eligible_df["RetentionOpportunityIndex"] > 0.0).all()
    assert (eligible_df["RetentionOpportunityIndex"] <= 100.0).all()

    # Suggested actions & rationales
    expected_actions = {"Promotion Review", "Role Rotation", "Manager Check-in", "Training", "Maintain Current Path"}
    assert expected_actions.issubset(set(df["SuggestedAction"].unique()))
    assert df["ActionRationale"].str.len().min() > 10


def test_slider_threshold_updates_gap_tiers_and_retention_eligibility() -> None:
    df_low, meta_low = run_full_pipeline(high_gap_threshold=50.0)
    df_def, meta_def = run_full_pipeline(high_gap_threshold=65.0)
    df_high, meta_high = run_full_pipeline(high_gap_threshold=80.0)

    assert meta_low["promotion_gap"]["level_counts"]["High"] > meta_def["promotion_gap"]["level_counts"]["High"]
    assert meta_def["promotion_gap"]["level_counts"]["High"] > meta_high["promotion_gap"]["level_counts"]["High"]
    assert meta_low["retention_opportunity"]["eligible_employees"] >= meta_def["retention_opportunity"]["eligible_employees"]
    assert meta_def["retention_opportunity"]["eligible_employees"] >= meta_high["retention_opportunity"]["eligible_employees"]


def test_single_class_and_tiny_dataset_oof_fallback() -> None:
    single_class = pd.DataFrame(
        {
            "EmployeeID": list(range(1, 13)),
            "Attrition": [0] * 12,
            "Department": ["Sales"] * 12,
            "JobRole": ["Exec"] * 12,
            "YearsAtCompany": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
            "YearsSinceLastPromotion": [0, 0, 1, 2, 3, 4, 0, 1, 1, 2, 3, 5],
            "YearsInCurrentRole": [1, 1, 2, 3, 4, 5, 1, 2, 2, 3, 4, 5],
            "TrainingTimesLastYear": [3, 2, 2, 1, 1, 0, 3, 2, 2, 1, 1, 0],
            "YearsWithCurrManager": [1, 1, 2, 3, 4, 5, 1, 1, 2, 3, 4, 5],
        }
    )
    buf = io.BytesIO(single_class.to_csv(index=False).encode("utf-8"))
    df_out, meta_out = run_full_pipeline(buf)
    assert len(df_out) == 12
    assert meta_out["attrition_model"]["n_splits_used"] == 0
    assert meta_out["attrition_model"]["roc_auc_all"] == 0.5
    assert (df_out["AttritionRisk"] == 0.0).all()


def test_adaptive_cluster_naming_supports_fast_track_when_present() -> None:
    # Build synthetic dataset with clear Fast-Track, High-Risk Stagnation, and Early Explorers
    rows = []
    eid = 1
    # Cluster A: Fast-Track Risers (low prom gap, high job level, low attrition, high training)
    for i in range(30):
        rows.append([eid, 0, 4 + (i % 2), 4, 0, 1, 3 + (i % 2), 3])
        eid += 1
    # Cluster B: High-Risk Stagnation (high prom gap, high role stag, high attrition)
    for i in range(30):
        rows.append([eid, 1, 6 + (i % 2), 2, 5, 5, 1, 5])
        eid += 1
    # Cluster C: Early-Tenure Explorers (<=1 yr, near-zero manager stability, high attrition)
    for i in range(30):
        rows.append([eid, 1, 1, 1, 0, 0, 3 + (i % 2), 0])
        eid += 1

    synth = pd.DataFrame(
        rows,
        columns=[
            "EmployeeID",
            "Attrition",
            "YearsAtCompany",
            "JobLevel",
            "YearsSinceLastPromotion",
            "YearsInCurrentRole",
            "TrainingTimesLastYear",
            "YearsWithCurrManager",
        ],
    )
    synth["Department"] = "R&D"
    synth["JobRole"] = "Engineer"
    synth["TotalWorkingYears"] = synth["YearsAtCompany"] + 2
    buf = io.BytesIO(synth.to_csv(index=False).encode("utf-8"))
    df_s, meta_s = run_full_pipeline(buf)
    names = set(df_s["ClusterName"].unique())
    assert "Fast-Track Risers" in names
    assert "Early-Tenure Explorers" in names


def test_live_reporting_module_has_no_hardcoded_palo_alto_stats() -> None:
    from docx import Document
    from src.reporting import generate_reports_bytes

    rows = []
    for i in range(60):
        rows.append([
            i + 1,
            1 if i % 3 == 0 else 0,
            "Engineering" if i % 2 == 0 else "Operations",
            "Platform Dev" if i % 2 == 0 else "Ops Lead",
            1 + (i % 7),
            1 + (i % 3),
            i % 4,
            i % 5,
            1 + (i % 4),
            i % 4,
        ])
    synth = pd.DataFrame(
        rows,
        columns=[
            "EmployeeID",
            "Attrition",
            "Department",
            "JobRole",
            "YearsAtCompany",
            "JobLevel",
            "YearsSinceLastPromotion",
            "YearsInCurrentRole",
            "TrainingTimesLastYear",
            "YearsWithCurrManager",
        ],
    )
    buf = io.BytesIO(synth.to_csv(index=False).encode("utf-8"))
    buf.name = "Acme_Workforce.csv"
    df_a, meta_a = run_full_pipeline(buf)
    docs = generate_reports_bytes(df_a, meta_a)

    paper_doc = Document(io.BytesIO(docs["research_paper.docx"]))
    exec_doc = Document(io.BytesIO(docs["executive_summary.docx"]))
    paper_txt = "\n".join(p.text for p in paper_doc.paragraphs)
    exec_txt = "\n".join(p.text for p in exec_doc.paragraphs)

    assert "Acme_Workforce" in paper_txt
    assert "Acme_Workforce" in exec_txt
    assert "Palo Alto Networks" not in paper_txt
    assert "Palo Alto Networks" not in exec_txt
    assert "cross-sectional estimates" in paper_txt
    assert "cross-sectional estimates" in exec_txt
