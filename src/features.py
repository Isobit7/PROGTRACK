"""Dataset-agnostic career progression feature engineering and team diagnostics."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

CAREER_RATIO_COLUMNS: list[str] = [
    "PromotionGapRatio",
    "RoleStagnationIndex",
    "TrainingIntensity",
    "ManagerStability",
]

CAREER_STAGE_ORDER: list[str] = [
    "Early Career (0-5 yrs)",
    "Mid Career (6-12 yrs)",
    "Experienced (13-20 yrs)",
    "Senior (21+ yrs)",
]


def engineer_career_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create progression ratios, career stage, dynamic Team key, training need, and manager impact."""
    feat = df.copy()
    denom = feat["YearsAtCompany"].clip(lower=1)

    feat["PromotionGapRatio"] = feat["YearsSinceLastPromotion"] / denom
    feat["RoleStagnationIndex"] = feat["YearsInCurrentRole"] / denom
    feat["TrainingIntensity"] = feat["TrainingTimesLastYear"] / denom
    feat["ManagerStability"] = feat["YearsWithCurrManager"] / denom

    twy_series = feat["TotalWorkingYears"] if "TotalWorkingYears" in feat.columns else feat["YearsAtCompany"]
    feat["CareerStage"] = pd.cut(
        twy_series,
        bins=[-1, 5, 12, 20, np.inf],
        labels=CAREER_STAGE_ORDER,
    ).astype(str)

    # Use ManagerID when present in the dataset; otherwise define team as Department x JobRole.
    if "ManagerID" in feat.columns and not feat["ManagerID"].isna().all():
        feat["Team"] = "Mgr " + feat["ManagerID"].astype(str)
        feat["_TeamDefinition"] = "ManagerID (from CSV)"
    else:
        feat["Team"] = feat["Department"].astype(str) + " | " + feat["JobRole"].astype(str)
        feat["_TeamDefinition"] = "Department × JobRole (no ManagerID in CSV)"

    engagement_cols = [
        c
        for c in ["JobSatisfaction", "EnvironmentSatisfaction", "JobInvolvement", "WorkLifeBalance"]
        if c in feat.columns
    ]
    feat["EngagementObserved"] = False
    if engagement_cols:
        eng_df = feat[engagement_cols].apply(pd.to_numeric, errors="coerce")
        if ((eng_df < 1) | (eng_df > 4)).any().any():
            raise ValueError("Engagement ratings must be between 1 and 4.")
        feat["EngagementObserved"] = eng_df.notna().sum(axis=1) >= 2
        feat["EngagementAvg"] = eng_df.mean(axis=1).fillna(2.5)
    else:
        feat["EngagementAvg"] = 2.5
    feat["EngagementNorm"] = np.clip((feat["EngagementAvg"] - 1.0) / 3.0, 0.0, 1.0)

    # Training Need Indicator (0-100): high when training is scarce and stagnation is high.
    low_training_count = 1.0 - np.clip(feat["TrainingTimesLastYear"] / 4.0, 0.0, 1.0)
    low_training_intensity = 1.0 - np.clip(feat["TrainingIntensity"] / 1.0, 0.0, 1.0)
    stagnation_signal = 0.5 * np.clip(feat["PromotionGapRatio"], 0.0, 1.0) + 0.5 * np.clip(
        feat["RoleStagnationIndex"], 0.0, 1.0
    )
    feat["TrainingNeedScore"] = (
        100.0 * (0.40 * low_training_count + 0.30 * low_training_intensity + 0.30 * stagnation_signal)
    ).round(2)

    feat["TrainingNeedLevel"] = np.select(
        [feat["TrainingNeedScore"] >= 60.0, feat["TrainingNeedScore"] >= 35.0],
        ["High", "Moderate"],
        default="Low",
    )

    # Manager Stability Tier & Employee-Level Impact Signal
    feat["ManagerStabilityTier"] = np.select(
        [feat["ManagerStability"] < 0.25, feat["ManagerStability"] <= 0.65],
        ["Low Continuity (<0.25)", "Moderate Continuity (0.25-0.65)"],
        default="High Continuity (>0.65)",
    )
    feat["ManagerStabilityImpact"] = np.select(
        [
            (feat["ManagerStability"] < 0.25) & (feat["YearsAtCompany"] <= 2),
            (feat["ManagerStability"] < 0.25) & (feat["YearsAtCompany"] > 2),
            feat["ManagerStability"] <= 0.65,
        ],
        [
            "Early-Tenure Vulnerability",
            "Manager Disruption Risk",
            "Healthy Continuity Window",
        ],
        default="Extended Same-Manager Stagnation",
    )
    return feat


def compute_career_problem_impact(df: pd.DataFrame) -> dict[str, Any]:
    """Compare career progression bottlenecks between Leavers (1) and Active Staff (0)."""
    indicators = [
        ("PromotionGapRatio", "Promotion Gap Ratio"),
        ("RoleStagnationIndex", "Role Stagnation Index"),
        ("TrainingIntensity", "Training Intensity"),
        ("ManagerStability", "Manager Stability"),
        ("TrainingNeedScore", "Training Need Score"),
    ]

    overall_rows: list[dict[str, Any]] = []
    tenured_rows: list[dict[str, Any]] = []
    tenured_df = df[df["YearsAtCompany"] > 2]
    early_df = df[df["YearsAtCompany"] <= 2]

    for col, label in indicators:
        has_both_all = df["Attrition"].nunique() == 2
        act_mean = float(df.loc[df["Attrition"] == 0, col].mean()) if (df["Attrition"] == 0).any() else float(df[col].mean())
        left_mean = float(df.loc[df["Attrition"] == 1, col].mean()) if (df["Attrition"] == 1).any() else act_mean
        if has_both_all and df[col].nunique() > 1:
            r_all, p_all = spearmanr(df[col], df["Attrition"])
        else:
            r_all, p_all = 0.0, 1.0
        overall_rows.append(
            {
                "Indicator": label,
                "Column": col,
                "ActiveMean": act_mean,
                "LeaverMean": left_mean,
                "Diff": left_mean - act_mean,
                "SpearmanR": float(r_all) if np.isfinite(r_all) else 0.0,
                "PValue": float(p_all) if np.isfinite(p_all) else 1.0,
            }
        )

        if not tenured_df.empty and tenured_df["Attrition"].nunique() == 2 and tenured_df[col].nunique() > 1:
            t_act = float(tenured_df.loc[tenured_df["Attrition"] == 0, col].mean())
            t_left = float(tenured_df.loc[tenured_df["Attrition"] == 1, col].mean())
            r_ten, p_ten = spearmanr(tenured_df[col], tenured_df["Attrition"])
        else:
            t_act, t_left, r_ten, p_ten = act_mean, left_mean, 0.0, 1.0
        tenured_rows.append(
            {
                "Indicator": label,
                "Column": col,
                "ActiveMean": t_act,
                "LeaverMean": t_left,
                "Diff": t_left - t_act,
                "SpearmanR": float(r_ten) if np.isfinite(r_ten) else 0.0,
                "PValue": float(p_ten) if np.isfinite(p_ten) else 1.0,
            }
        )

    return {
        "overall": pd.DataFrame(overall_rows),
        "tenured_over_2yrs": pd.DataFrame(tenured_rows),
        "early_tenure_count": int(len(early_df)),
        "early_tenure_attrition": float(early_df["Attrition"].mean()) if len(early_df) else 0.0,
        "tenured_count": int(len(tenured_df)),
        "tenured_attrition": float(tenured_df["Attrition"].mean()) if len(tenured_df) else 0.0,
    }


def compute_manager_stability_summary(df: pd.DataFrame) -> dict[str, Any]:
    """Summarize manager stability tiers, tenure vs growth, correlations, and teams."""
    tier_order = [
        "Low Continuity (<0.25)",
        "Moderate Continuity (0.25-0.65)",
        "High Continuity (>0.65)",
    ]
    tier_summary = (
        df.groupby("ManagerStabilityTier")
        .agg(
            Employees=("EmployeeID", "count"),
            AttritionRate=("Attrition", "mean"),
            AvgPromotionGapRatio=("PromotionGapRatio", "mean"),
            AvgRoleStagnationIndex=("RoleStagnationIndex", "mean"),
            AvgYearsAtCompany=("YearsAtCompany", "mean"),
            AvgYearsWithCurrManager=("YearsWithCurrManager", "mean"),
        )
        .reindex(tier_order)
        .reset_index()
    )

    mgr_bins = pd.cut(
        df["YearsWithCurrManager"],
        bins=[-1, 1, 4, 7, np.inf],
        labels=["0-1 yrs", "2-4 yrs", "5-7 yrs", "8+ yrs"],
    )
    hike_col = "PercentSalaryHike" if "PercentSalaryHike" in df.columns else "JobLevel"
    tenure_growth_summary = (
        df.assign(ManagerTenureBand=mgr_bins.astype(str))
        .groupby("ManagerTenureBand", as_index=False)
        .agg(
            Employees=("EmployeeID", "count"),
            AttritionRate=("Attrition", "mean"),
            AvgYearsSinceLastPromotion=("YearsSinceLastPromotion", "mean"),
            AvgJobLevel=("JobLevel", "mean"),
            AvgPercentSalaryHike=(hike_col, "mean"),
            AvgPromotionGapRatio=("PromotionGapRatio", "mean"),
            AvgRoleStagnationIndex=("RoleStagnationIndex", "mean"),
        )
    )
    band_order = {"0-1 yrs": 0, "2-4 yrs": 1, "5-7 yrs": 2, "8+ yrs": 3}
    tenure_growth_summary["_ord"] = tenure_growth_summary["ManagerTenureBand"].map(band_order)
    tenure_growth_summary = (
        tenure_growth_summary.sort_values("_ord").drop(columns="_ord").reset_index(drop=True)
    )

    tenured = df[df["YearsAtCompany"] >= 1]
    if len(df) >= 2 and df["ManagerStability"].nunique() > 1 and df["Attrition"].nunique() > 1:
        corr_attr_r, corr_attr_p = spearmanr(df["ManagerStability"], df["Attrition"])
    else:
        corr_attr_r, corr_attr_p = 0.0, 1.0

    if len(tenured) >= 2 and tenured["ManagerStability"].nunique() > 1:
        corr_prom_r, corr_prom_p = spearmanr(tenured["ManagerStability"], tenured["PromotionGapRatio"])
        corr_role_r, corr_role_p = spearmanr(tenured["ManagerStability"], tenured["RoleStagnationIndex"])
    else:
        corr_prom_r, corr_prom_p, corr_role_r, corr_role_p = 0.0, 1.0, 0.0, 1.0

    team_def = (
        str(df["_TeamDefinition"].iloc[0])
        if "_TeamDefinition" in df.columns and not df.empty
        else "Department × JobRole (no ManagerID in CSV)"
    )

    if "ManagerID" in df.columns and not df["ManagerID"].isna().all():
        team_summary = (
            df.groupby("Team", as_index=False)
            .agg(
                ManagerID=("ManagerID", "first"),
                PrimaryDepartment=("Department", lambda s: s.mode().iloc[0] if not s.mode().empty else str(s.iloc[0])),
                DistinctRoles=("JobRole", "nunique"),
                Headcount=("EmployeeID", "count"),
                AttritionCount=("Attrition", "sum"),
                AttritionRate=("Attrition", "mean"),
                AvgYearsAtCompany=("YearsAtCompany", "mean"),
                AvgYearsSinceLastPromotion=("YearsSinceLastPromotion", "mean"),
                AvgPromotionGapRatio=("PromotionGapRatio", "mean"),
                AvgRoleStagnationIndex=("RoleStagnationIndex", "mean"),
                AvgManagerStability=("ManagerStability", "mean"),
                AvgTrainingIntensity=("TrainingIntensity", "mean"),
            )
            .sort_values(["AttritionRate", "AvgPromotionGapRatio"], ascending=[False, False])
            .reset_index(drop=True)
        )
    else:
        team_summary = (
            df.groupby(["Department", "JobRole", "Team"], as_index=False)
            .agg(
                Headcount=("EmployeeID", "count"),
                AttritionCount=("Attrition", "sum"),
                AttritionRate=("Attrition", "mean"),
                AvgYearsAtCompany=("YearsAtCompany", "mean"),
                AvgYearsSinceLastPromotion=("YearsSinceLastPromotion", "mean"),
                AvgPromotionGapRatio=("PromotionGapRatio", "mean"),
                AvgRoleStagnationIndex=("RoleStagnationIndex", "mean"),
                AvgManagerStability=("ManagerStability", "mean"),
                AvgTrainingIntensity=("TrainingIntensity", "mean"),
            )
            .sort_values(["AttritionRate", "AvgPromotionGapRatio"], ascending=[False, False])
            .reset_index(drop=True)
        )

    return {
        "tier_summary": tier_summary,
        "tenure_growth_summary": tenure_growth_summary,
        "team_summary": team_summary,
        "team_definition": team_def,
        "correlations": {
            "manager_stability_vs_attrition_r": float(corr_attr_r) if np.isfinite(corr_attr_r) else 0.0,
            "manager_stability_vs_attrition_p": float(corr_attr_p) if np.isfinite(corr_attr_p) else 1.0,
            "manager_stability_vs_promotion_gap_r": float(corr_prom_r) if np.isfinite(corr_prom_r) else 0.0,
            "manager_stability_vs_promotion_gap_p": float(corr_prom_p) if np.isfinite(corr_prom_p) else 1.0,
            "manager_stability_vs_role_stagnation_r": float(corr_role_r) if np.isfinite(corr_role_r) else 0.0,
            "manager_stability_vs_role_stagnation_p": float(corr_role_p) if np.isfinite(corr_role_p) else 1.0,
        },
    }


if __name__ == "__main__":
    from src.preprocess import flag_extreme_late_career_outliers, load_and_validate_data

    raw_df, _ = load_and_validate_data()
    flagged_df, _ = flag_extreme_late_career_outliers(raw_df)
    feat_df = engineer_career_features(flagged_df)
    mgr_summary = compute_manager_stability_summary(feat_df)
    print("Team definition:", mgr_summary["team_definition"])
    print("ManagerStabilityImpact counts:", feat_df["ManagerStabilityImpact"].value_counts().to_dict())
    print("Tenure vs Growth:")
    print(mgr_summary["tenure_growth_summary"].round(3).to_string(index=False))
