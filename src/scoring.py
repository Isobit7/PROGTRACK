"""Adaptive Promotion Gap Score, OOF Attrition Risk, Retention Index, and Action Rules."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from src.preprocess import CATEGORICAL_COLUMNS, build_preprocessor

MODEL_NUMERIC_COLUMNS: list[str] = [
    "Age",
    "DailyRate",
    "DistanceFromHome",
    "Education",
    "EnvironmentSatisfaction",
    "HourlyRate",
    "JobInvolvement",
    "JobLevel",
    "JobSatisfaction",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "PercentSalaryHike",
    "PerformanceRating",
    "RelationshipSatisfaction",
    "StockOptionLevel",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "WorkLifeBalance",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
    "PromotionGapRatio",
    "RoleStagnationIndex",
    "TrainingIntensity",
    "ManagerStability",
]


def classify_promotion_gap(
    scores: pd.Series,
    high_threshold: float = 65.0,
    medium_threshold: float = 35.0,
) -> pd.Series:
    """Classify PromotionGapScore into Low, Medium, or High using clear thresholds."""
    return pd.Series(
        np.select(
            [scores >= high_threshold, scores >= medium_threshold],
            ["High", "Medium"],
            default="Low",
        ),
        index=scores.index,
    )


def compute_promotion_gap_score(
    df: pd.DataFrame,
    high_threshold: float = 65.0,
    medium_threshold: float = 35.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute Promotion Gap Score (0-100) and Low/Medium/High bands."""
    out = df.copy()

    cluster_means = out.groupby("ClusterName")["PromotionGapRatio"].mean()
    max_cluster_mean = float(cluster_means.max()) if float(cluster_means.max()) > 0 else 1.0
    cluster_weights = (cluster_means / max_cluster_mean).to_dict()
    out["ClusterStagnationWeight"] = out["ClusterName"].map(cluster_weights)

    prom_comp = np.clip(out["PromotionGapRatio"], 0.0, 1.0)
    role_comp = np.clip(out["RoleStagnationIndex"], 0.0, 1.0)
    train_deficit_comp = 1.0 - np.clip(out["TrainingIntensity"] / 2.0, 0.0, 1.0)
    cluster_comp = np.clip(out["ClusterStagnationWeight"], 0.0, 1.0)

    out["PromotionGapScore"] = (
        100.0
        * (
            0.40 * prom_comp
            + 0.25 * role_comp
            + 0.15 * train_deficit_comp
            + 0.20 * cluster_comp
        )
    ).round(2)

    out["PromotionGapLevel"] = classify_promotion_gap(
        out["PromotionGapScore"],
        high_threshold=high_threshold,
        medium_threshold=medium_threshold,
    )

    info: dict[str, Any] = {
        "cluster_weights": {k: round(float(v), 4) for k, v in cluster_weights.items()},
        "medium_threshold": float(medium_threshold),
        "high_threshold": float(high_threshold),
        "level_counts": out["PromotionGapLevel"].value_counts().to_dict(),
    }
    return out, info


def compute_oof_attrition_risk(
    df: pd.DataFrame,
    n_splits: int = 5,
    random_state: int = 42,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute OOF Logistic Regression probabilities using available columns."""
    out = df.copy()
    y = out["Attrition"].values
    inlier_mask = ~out["IsExtremeOutlier"].astype(bool).values

    avail_num = [
        c
        for c in MODEL_NUMERIC_COLUMNS
        if c in out.columns and pd.api.types.is_numeric_dtype(out[c]) and not out[c].isna().all()
    ]
    avail_cat = [
        c
        for c in CATEGORICAL_COLUMNS
        if c in out.columns and not out[c].isna().all() and out[c].nunique(dropna=True) > 1
    ]
    feature_cols = avail_num + avail_cat

    inlier_y_counts = pd.Series(y[inlier_mask]).value_counts()
    can_fit_cv = (len(inlier_y_counts) == 2) and (int(inlier_y_counts.min()) >= 2)

    out["RiskEstimated"] = bool(can_fit_cv and feature_cols)
    if not can_fit_cv or not feature_cols:
        base_rate = float(y.mean()) if len(y) else 0.0
        out["AttritionRisk"] = np.round(np.full(len(out), base_rate), 4)
        tn, fp, fn, tp = confusion_matrix(y, np.zeros_like(y), labels=[0, 1]).ravel()
        return out, {
            "roc_auc_all": 0.5,
            "precision_all": 0.0,
            "recall_all": 0.0,
            "roc_auc_inliers": 0.5,
            "precision_inliers": 0.0,
            "recall_inliers": 0.0,
            "n_splits_used": 0,
            "model_note": "Insufficient class variation for Logistic Regression CV; used base attrition rate.",
            "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
            "top_risk_drivers": [],
            "top_protective_drivers": [],
            "career_driver_coefficients": [],
            "features_used_count": len(feature_cols),
        }

    actual_splits = min(n_splits, int(inlier_y_counts.min()))
    oof_probs = np.zeros(len(out), dtype=float)
    cv = StratifiedKFold(n_splits=actual_splits, shuffle=True, random_state=random_state)

    for train_idx, val_idx in cv.split(out, y):
        clean_train_idx = train_idx[inlier_mask[train_idx]]
        if pd.Series(y[clean_train_idx]).nunique() < 2:
            oof_probs[val_idx] = float(y[clean_train_idx].mean()) if len(clean_train_idx) else float(y.mean())
            continue
        pre = build_preprocessor(avail_num, avail_cat)
        X_tr = pre.fit_transform(out.iloc[clean_train_idx][feature_cols])
        X_va = pre.transform(out.iloc[val_idx][feature_cols])

        clf = LogisticRegression(max_iter=2000, random_state=random_state)
        clf.fit(X_tr, y[clean_train_idx])
        oof_probs[val_idx] = clf.predict_proba(X_va)[:, 1]

    out["AttritionRisk"] = np.round(oof_probs, 4)

    preds = (oof_probs >= 0.50).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, preds, labels=[0, 1]).ravel()

    full_pre = build_preprocessor(avail_num, avail_cat)
    X_inliers = full_pre.fit_transform(out.loc[inlier_mask, feature_cols])
    full_clf = LogisticRegression(max_iter=2000, random_state=random_state)
    full_clf.fit(X_inliers, y[inlier_mask])
    coef_df = pd.DataFrame(
        {
            "Feature": full_pre.get_feature_names_out(),
            "Coefficient": full_clf.coef_[0],
        }
    ).sort_values("Coefficient", ascending=False)

    career_driver_names = {
        "num__PromotionGapRatio",
        "num__RoleStagnationIndex",
        "num__TrainingIntensity",
        "num__ManagerStability",
        "num__YearsSinceLastPromotion",
        "num__YearsInCurrentRole",
        "num__TrainingTimesLastYear",
        "num__YearsWithCurrManager",
        "num__YearsAtCompany",
        "num__JobLevel",
        "num__JobSatisfaction",
        "num__EnvironmentSatisfaction",
        "cat__OverTime_Yes",
    }
    career_drivers = coef_df[coef_df["Feature"].isin(career_driver_names)].copy()
    career_drivers["Feature"] = (
        career_drivers["Feature"]
        .str.replace("num__", "", regex=False)
        .str.replace("cat__", "", regex=False)
    )

    roc_all = float(roc_auc_score(y, oof_probs)) if len(np.unique(y)) == 2 else 0.5
    roc_inl = float(roc_auc_score(y[inlier_mask], oof_probs[inlier_mask])) if len(np.unique(y[inlier_mask])) == 2 else 0.5

    metrics: dict[str, Any] = {
        "roc_auc_all": roc_all,
        "precision_all": float(precision_score(y, preds, zero_division=0)),
        "recall_all": float(recall_score(y, preds, zero_division=0)),
        "roc_auc_inliers": roc_inl,
        "precision_inliers": float(precision_score(y[inlier_mask], preds[inlier_mask], zero_division=0)),
        "recall_inliers": float(recall_score(y[inlier_mask], preds[inlier_mask], zero_division=0)),
        "n_splits_used": int(actual_splits),
        "model_note": "",
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "top_risk_drivers": coef_df.head(8).to_dict(orient="records"),
        "top_protective_drivers": coef_df.tail(8).to_dict(orient="records"),
        "career_driver_coefficients": career_drivers.to_dict(orient="records"),
        "features_used_count": len(feature_cols),
    }
    return out, metrics


def compute_retention_opportunity_index(
    df: pd.DataFrame,
    high_gap_threshold: float = 65.0,
    risk_cutoff: float = 0.35,
    min_engagement: float = 2.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute Retention Opportunity Index (0-100) and explicit eligibility status."""
    out = df.copy()

    stagnation_score_floor = max(35.0, float(high_gap_threshold) - 20.0)
    active = out["Attrition"] == 0
    low_risk = out["AttritionRisk"] < risk_cutoff
    reasonable_engagement = out["EngagementAvg"] >= min_engagement
    clear_stagnation = (
        (out["PromotionGapScore"] >= stagnation_score_floor)
        & (out["YearsAtCompany"] >= 2)
        & (
            (out["PromotionGapRatio"] >= 0.35)
            | (out["RoleStagnationIndex"] >= 0.55)
        )
    )

    evidence = out["RiskEstimated"] & out["EngagementObserved"] & out["CareerObserved"]
    eligible = active & evidence & low_risk & reasonable_engagement & clear_stagnation
    out["RetentionEligible"] = eligible

    out["RetentionStatus"] = np.select(
        [~active, ~evidence, ~low_risk, ~reasonable_engagement, ~clear_stagnation],
        [
            "Exited (Attrition=1)",
            "Insufficient evidence",
            "Excluded: High Flight Risk",
            "Excluded: Low Engagement",
            "Excluded: Low Stagnation",
        ],
        default="Eligible Priority",
    )

    safety = np.clip(1.0 - out["AttritionRisk"], 0.0, 1.0)
    engagement = np.clip(out["EngagementNorm"], 0.0, 1.0)
    stagnation = np.clip(
        0.40 * np.clip(out["PromotionGapRatio"], 0.0, 1.0)
        + 0.30 * np.clip(out["RoleStagnationIndex"], 0.0, 1.0)
        + 0.30 * np.clip(out["YearsSinceLastPromotion"] / 7.0, 0.0, 1.0),
        0.0,
        1.0,
    )

    raw_index = 100.0 * (0.30 * safety + 0.30 * engagement + 0.40 * stagnation)
    out["RetentionOpportunityIndex"] = np.round(np.where(eligible, raw_index, 0.0), 2)

    summary: dict[str, Any] = {
        "risk_cutoff": float(risk_cutoff),
        "min_engagement": float(min_engagement),
        "stagnation_score_floor": float(stagnation_score_floor),
        "active_employees": int(active.sum()),
        "eligible_employees": int(eligible.sum()),
        "status_counts": out["RetentionStatus"].value_counts().to_dict(),
        "mean_roi_eligible": float(out.loc[eligible, "RetentionOpportunityIndex"].mean())
        if eligible.any()
        else 0.0,
    }
    return out, summary


def assign_suggested_actions(
    df: pd.DataFrame,
    high_gap_threshold: float = 65.0,
) -> pd.DataFrame:
    """Assign a single clear HR intervention and plain-English rationale per employee."""
    out = df.copy()

    def _pick_action_and_reason(row: pd.Series) -> tuple[str, str]:
        perf = float(row.get("PerformanceRating", 3))
        rel_sat = float(row.get("RelationshipSatisfaction", 3))
        if (
            row["PromotionGapScore"] >= high_gap_threshold
            and row["YearsSinceLastPromotion"] >= 3
            and perf >= 3
        ) or (row["PromotionGapRatio"] >= 0.55 and row["YearsSinceLastPromotion"] >= 2):
            return (
                "Promotion Review",
                f"Gap score {row['PromotionGapScore']:.1f} with {int(row['YearsSinceLastPromotion'])} yrs "
                f"since promotion (ratio {row['PromotionGapRatio']:.2f}) and rating {int(perf)}.",
            )
        if (row["RoleStagnationIndex"] >= 0.65 and row["YearsInCurrentRole"] >= 3) or (
            row["PromotionGapScore"] >= high_gap_threshold and row["RoleStagnationIndex"] >= 0.50
        ):
            return (
                "Role Rotation",
                f"Role stagnation index {row['RoleStagnationIndex']:.2f} across "
                f"{int(row['YearsInCurrentRole'])} yrs in current role ({row['JobRole']}).",
            )
        if (
            (row["ManagerStability"] < 0.25 and row["YearsAtCompany"] >= 1)
            or (row["YearsWithCurrManager"] <= 1 and rel_sat <= 2)
            or (row["ManagerStability"] < 0.40 and row["PromotionGapScore"] >= 50.0)
        ):
            return (
                "Manager Check-in",
                f"Low manager stability ({row['ManagerStability']:.2f}, "
                f"{int(row['YearsWithCurrManager'])} yrs with manager) · {row['ManagerStabilityImpact']}.",
            )
        if (
            row["TrainingNeedLevel"] == "High"
            or row["TrainingTimesLastYear"] <= 1
            or row["PromotionGapScore"] >= 45.0
        ):
            return (
                "Training",
                f"Training need {row['TrainingNeedLevel']} ({int(row['TrainingTimesLastYear'])} sessions last yr, "
                f"intensity {row['TrainingIntensity']:.2f}).",
            )
        return (
            "Maintain Current Path",
            "Progression ratios and manager continuity sit within healthy ranges.",
        )

    results = out.apply(_pick_action_and_reason, axis=1)
    out["SuggestedAction"] = [r[0] for r in results]
    out["ActionRationale"] = [r[1] for r in results]
    return out


def run_full_pipeline(
    csv_source: str | Path | io.BytesIO | None = None,
    dataset_name: str | None = None,
    high_gap_threshold: float = 65.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run preprocessing, feature engineering, clustering, and scoring end-to-end on any CSV."""
    from src.clustering import fit_and_assign_clusters
    from src.features import (
        compute_career_problem_impact,
        compute_manager_stability_summary,
        engineer_career_features,
    )
    from src.preprocess import (
        DEFAULT_DATA_PATH,
        flag_extreme_late_career_outliers,
        load_and_validate_data,
    )

    source = csv_source if csv_source is not None else DEFAULT_DATA_PATH
    raw_df, val_report = load_and_validate_data(source, dataset_name=dataset_name)
    flagged_df, outlier_report = flag_extreme_late_career_outliers(raw_df)
    feat_df = engineer_career_features(flagged_df)
    career_impact = compute_career_problem_impact(feat_df)
    mgr_summary = compute_manager_stability_summary(feat_df)

    clustered_df, cluster_info = fit_and_assign_clusters(feat_df)
    scored_df, gap_info = compute_promotion_gap_score(
        clustered_df, high_threshold=high_gap_threshold
    )
    scored_df, lr_metrics = compute_oof_attrition_risk(scored_df)
    scored_df, roi_summary = compute_retention_opportunity_index(
        scored_df, high_gap_threshold=high_gap_threshold
    )
    final_df = assign_suggested_actions(scored_df, high_gap_threshold=high_gap_threshold)

    metadata: dict[str, Any] = {
        "validation": val_report,
        "outliers": outlier_report,
        "clustering": cluster_info,
        "career_problem_impact": career_impact,
        "promotion_gap": gap_info,
        "attrition_model": lr_metrics,
        "retention_opportunity": roi_summary,
        "manager_stability": mgr_summary,
        "action_counts": final_df["SuggestedAction"].value_counts().to_dict(),
    }
    return final_df, metadata


if __name__ == "__main__":
    df_out, meta = run_full_pipeline()
    print("=== PIPELINE COMPLETE ===")
    print("Dataset:", meta["validation"]["dataset_name"], "| Rows:", len(df_out), "| Outliers:", meta["outliers"]["n_outliers"])
    print("Chosen k:", meta["clustering"]["chosen_k"], "| Silhouette:", round(meta["clustering"]["silhouette_inliers"], 4), "| ARI:", round(meta["clustering"]["ari_vs_hierarchical"], 4))
    print("Clusters:", meta["clustering"]["cluster_name_map"])
    print("LogReg OOF (All): ROC-AUC=", round(meta["attrition_model"]["roc_auc_all"], 4), "Precision=", round(meta["attrition_model"]["precision_all"], 4), "Recall=", round(meta["attrition_model"]["recall_all"], 4))
    print("Retention Eligible:", meta["retention_opportunity"]["eligible_employees"], "Mean ROI:", round(meta["retention_opportunity"]["mean_roi_eligible"], 2))
