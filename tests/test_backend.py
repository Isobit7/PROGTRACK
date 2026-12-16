"""Backend tests: CSV ingestion, schema normalization, outliers, preprocessing, features."""

from __future__ import annotations

import io
import numpy as np
import pandas as pd
import pytest

from src.features import (
    CAREER_RATIO_COLUMNS,
    compute_career_problem_impact,
    compute_manager_stability_summary,
    engineer_career_features,
)
from src.preprocess import (
    DEFAULT_DATA_PATH,
    build_preprocessor,
    flag_extreme_late_career_outliers,
    load_and_validate_data,
)


def test_real_dataset_audit_and_row_id() -> None:
    df, report = load_and_validate_data(DEFAULT_DATA_PATH)
    assert len(df) == 1470
    assert report["n_raw_columns"] == 31
    assert report["missing_expected_columns"] == []
    assert report["extra_columns"] == []
    assert report["missing_values_total"] == 0
    assert report["duplicate_rows"] == 0
    assert report["employee_id_created_from_row"] is True
    assert df["EmployeeID"].iloc[0] == 1 and df["EmployeeID"].iloc[-1] == 1470
    assert set(df["Attrition"].unique()) == {0, 1}
    assert report["attrition_count"] == 237


def test_messy_csv_normalization_imputation_and_dedupe() -> None:
    raw = pd.DataFrame(
        {
            "Attrition": ["Yes", "No", "Left", "Stayed", "No", "Yes"],
            "Business Travel": ["Travel_Rarely", None, "Non-Travel", "Travel_Frequently", "Travel_Rarely", "Travel_Frequently"],
            "Department": ["Sales", "R&D", "Sales", "R&D", "HR", "Engineering"],
            "Job Role": ["Sales Exec", "Scientist", "Sales Rep", "Tech", "HR", "Lead"],
            "ManagerID": ["M1", "M2", "M1", "M2", "M3", "M3"],
            "Years At Company": [0.0, 5.0, np.nan, 10.0, 3.0, 2.0],
            "Years Since Last Promotion": [0.0, 1.0, 2.0, 4.0, 0.0, 1.0],
            "Years In Current Role": [0.0, 3.0, 2.0, 5.0, 2.0, 2.0],
            "Training Times Last Year": [2.0, np.nan, 1.0, 3.0, 2.0, 4.0],
            "Years With Curr Manager": [0.0, 2.0, 1.0, 6.0, 1.0, 2.0],
        }
    )
    # Append exact duplicate row (row 0 repeated)
    raw = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    buf = io.BytesIO(raw.to_csv(index=False).encode("utf-8"))
    buf.name = "Variant_HR.csv"

    df, report = load_and_validate_data(buf)
    assert len(df) == 6
    assert report["duplicate_rows"] == 1
    assert report["attrition_converted"] is True
    assert report["has_manager_id"] is True
    assert report["missing_values_total"] > 0
    assert "Years At Company" in report["normalized_columns"]
    assert set(df["Attrition"].unique()) == {0, 1}
    assert df["YearsAtCompany"].isna().sum() == 0


@pytest.mark.parametrize(
    "bad_df,err_match",
    [
        (pd.DataFrame({"YearsAtCompany": [1, 2]}), "Attrition"),
        (pd.DataFrame({"Attrition": [0, 1]}), "YearsAtCompany"),
        (pd.DataFrame({"Attrition": ["Maybe", "No"], "YearsAtCompany": [1, 2]}), "Unsupported Attrition"),
    ],
)
def test_invalid_csv_raises_clear_error(bad_df: pd.DataFrame, err_match: str) -> None:
    buf = io.BytesIO(bad_df.to_csv(index=False).encode("utf-8"))
    with pytest.raises(ValueError, match=err_match):
        load_and_validate_data(buf)


def test_outlier_flagging_and_small_dataset_guard() -> None:
    raw_df, _ = load_and_validate_data(DEFAULT_DATA_PATH)
    flagged, out_rep = flag_extreme_late_career_outliers(raw_df)
    assert out_rep["n_outliers"] == 27
    assert out_rep["n_inliers"] == 1443
    assert out_rep["outlier_guard_triggered"] is False

    tiny_df = raw_df.iloc[:6].copy()
    tiny_flagged, tiny_rep = flag_extreme_late_career_outliers(tiny_df)
    assert tiny_rep["n_outliers"] == 0
    assert tiny_flagged["IsExtremeOutlier"].sum() == 0


def test_build_preprocessor_handles_missing_values() -> None:
    df = pd.DataFrame(
        {
            "YearsAtCompany": [1.0, np.nan, 4.0, 5.0],
            "OverTime": ["Yes", None, "No", "No"],
            "IsExtremeOutlier": [False, False, False, True],
        }
    )
    pre = build_preprocessor(["YearsAtCompany"], ["OverTime"])
    inliers = ~df["IsExtremeOutlier"]
    pre.fit(df.loc[inliers, ["YearsAtCompany", "OverTime"]])
    X = pre.transform(df[["YearsAtCompany", "OverTime"]])
    assert X.shape[0] == 4
    assert not np.isnan(X).any()


def test_feature_engineering_ratios_and_team_detection() -> None:
    raw_df, _ = load_and_validate_data(DEFAULT_DATA_PATH)
    flagged, _ = flag_extreme_late_career_outliers(raw_df)
    feat = engineer_career_features(flagged)

    assert int((feat["YearsAtCompany"] == 0).sum()) == 44
    for col in CAREER_RATIO_COLUMNS:
        assert not feat[col].isna().any()
        assert np.isfinite(feat[col]).all()

    assert set(feat["TrainingNeedLevel"].unique()).issubset({"Low", "Moderate", "High"})
    assert len(feat["ManagerStabilityImpact"].unique()) == 4

    mgr_summary = compute_manager_stability_summary(feat)
    assert "Department × JobRole" in mgr_summary["team_definition"]
    assert len(mgr_summary["team_summary"]) == 11
    assert len(mgr_summary["tenure_growth_summary"]) == 4

    impact = compute_career_problem_impact(feat)
    assert len(impact["tenured_over_2yrs"]) == 5

    # Verify ManagerID branch aggregates strictly 1 row per ManagerID even across multiple JobRoles
    with_mgr = flagged.copy()
    with_mgr["ManagerID"] = ["M1" if i % 2 == 0 else "M2" for i in range(len(with_mgr))]
    feat_mgr = engineer_career_features(with_mgr)
    mgr_sum_2 = compute_manager_stability_summary(feat_mgr)
    assert "ManagerID" in mgr_sum_2["team_definition"]
    assert len(mgr_sum_2["team_summary"]) == 2


def test_semicolon_and_utf8_bom_csv_resilience() -> None:
    df_semi = pd.DataFrame(
        {
            "Attrition": ["No", "Yes", "No", "No"],
            "YearsAtCompany": [1, 2, 4, 6],
            "YearsSinceLastPromotion": [0, 1, 2, 4],
            "YearsInCurrentRole": [1, 2, 3, 4],
            "TrainingTimesLastYear": [2, 1, 3, 1],
            "YearsWithCurrManager": [1, 0, 2, 4],
        }
    )
    raw_bytes = ("\ufeff" + df_semi.to_csv(index=False, sep=";")).encode("utf-8")
    buf = io.BytesIO(raw_bytes)
    buf.name = "Semicolon_BOM.csv"
    df_out, rep = load_and_validate_data(buf)
    assert len(df_out) == 4
    assert rep["dataset_name"] == "Semicolon_BOM"
