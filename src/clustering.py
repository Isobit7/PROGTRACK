"""Dataset-adaptive career path clustering (K-Means + Hierarchical ARI validation)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score

from src.preprocess import build_preprocessor

CLUSTERING_FEATURES: list[str] = [
    "PromotionGapRatio",
    "RoleStagnationIndex",
    "TrainingIntensity",
    "ManagerStability",
    "YearsAtCompany",
]

EXCLUDED_SENSITIVE_OR_TARGET_COLS: set[str] = {
    "Attrition",
    "Gender",
    "Age",
    "MaritalStatus",
}


def _assert_valid_clustering_features(features: list[str]) -> None:
    overlap = set(features).intersection(EXCLUDED_SENSITIVE_OR_TARGET_COLS)
    if overlap:
        raise ValueError(
            f"Forbidden columns present in clustering features: {sorted(overlap)}"
        )


def evaluate_k_range(
    df: pd.DataFrame,
    k_min: int = 2,
    k_max: int = 8,
    random_state: int = 42,
) -> tuple[pd.DataFrame, int]:
    """Evaluate K-Means inertia, silhouette, and Ward ARI on non-outlier rows."""
    _assert_valid_clustering_features(CLUSTERING_FEATURES)

    inlier_mask = ~df["IsExtremeOutlier"].astype(bool)
    scaler = build_preprocessor(numeric_cols=CLUSTERING_FEATURES, categorical_cols=[])
    X_fit = scaler.fit_transform(df.loc[inlier_mask, CLUSTERING_FEATURES])

    n_distinct = int(np.unique(np.round(X_fit, 6), axis=0).shape[0])
    if len(X_fit) < 3 or n_distinct < 2:
        raise ValueError("Clustering needs at least three rows and two distinct career profiles.")
    safe_k_max = min(k_max, max(2, min(n_distinct, max(2, len(X_fit) - 1))))
    safe_k_min = min(k_min, safe_k_max)

    rows: list[dict[str, Any]] = []
    for k in range(safe_k_min, safe_k_max + 1):
        km = KMeans(n_clusters=k, random_state=random_state, n_init=20)
        km_labels = km.fit_predict(X_fit)

        hc = AgglomerativeClustering(n_clusters=k, linkage="ward")
        hc_labels = hc.fit_predict(X_fit)

        sil = float(silhouette_score(X_fit, km_labels)) if len(set(km_labels)) > 1 else 0.0
        ari = float(adjusted_rand_score(km_labels, hc_labels))

        rows.append(
            {
                "k": k,
                "inertia": float(km.inertia_),
                "silhouette": sil,
                "ari_vs_hierarchical": ari,
            }
        )

    metrics_df = pd.DataFrame(rows)
    candidates = metrics_df[metrics_df["k"] >= 3] if (metrics_df["k"] >= 3).any() else metrics_df
    best_k = int(candidates.loc[candidates["silhouette"].idxmax(), "k"])
    return metrics_df, best_k


def _name_clusters_from_profiles(df: pd.DataFrame) -> dict[int, str]:
    """Assign cluster names strictly from relative centroid profiles (no forced labels)."""
    summary = (
        df.groupby("ClusterID")
        .agg(
            YearsAtCompany=("YearsAtCompany", "mean"),
            JobLevel=("JobLevel", "mean"),
            PromotionGapRatio=("PromotionGapRatio", "mean"),
            RoleStagnationIndex=("RoleStagnationIndex", "mean"),
            TrainingIntensity=("TrainingIntensity", "mean"),
            ManagerStability=("ManagerStability", "mean"),
            Attrition=("Attrition", "mean"),
        )
    )

    mean_yac = float(df["YearsAtCompany"].mean())
    mean_lvl = float(df["JobLevel"].mean()) if "JobLevel" in df.columns else 2.0
    mean_prom = float(df["PromotionGapRatio"].mean())
    mean_role = float(df["RoleStagnationIndex"].mean())
    mean_trn = float(df["TrainingIntensity"].mean())
    mean_mgr = float(df["ManagerStability"].mean())
    mean_attr = float(df["Attrition"].mean())

    names: dict[int, str] = {}
    used_names: set[str] = set()

    for cid, row in summary.iterrows():
        if row["YearsAtCompany"] <= max(1.5, 0.35 * mean_yac) and row["ManagerStability"] <= max(
            0.15, 0.40 * mean_mgr
        ):
            label = "Early-Tenure Explorers"
        elif row["YearsAtCompany"] >= max(8.0, 1.75 * mean_yac) and row["TrainingIntensity"] <= max(
            0.30, 0.55 * mean_trn
        ):
            label = "Long-Tenure Senior Veterans"
        elif row["PromotionGapRatio"] >= max(0.45, 1.45 * mean_prom) and row[
            "RoleStagnationIndex"
        ] >= max(0.65, 1.05 * mean_role):
            if row["Attrition"] > max(0.25, 1.45 * mean_attr):
                label = "High-Risk Stagnation"
            else:
                label = "Promotion-Stalled Stagnation"
        elif (
            row["PromotionGapRatio"] <= min(0.20, 0.70 * max(mean_prom, 0.05))
            and row["JobLevel"] >= max(2.2, 1.15 * mean_lvl)
            and row["Attrition"] <= max(0.18, 1.10 * max(mean_attr, 0.05))
        ):
            label = "Fast-Track Risers"
        elif row["PromotionGapRatio"] < max(0.25, 0.85 * max(mean_prom, 0.05)):
            label = "Steady Contributors"
        elif row["Attrition"] > max(0.25, 1.50 * max(mean_attr, 0.05)):
            label = "Elevated-Risk Transitioners"
        elif row["RoleStagnationIndex"] >= max(0.65, 1.15 * mean_role):
            label = "Role-Anchored Contributors"
        else:
            label = f"Mid-Tenure Segment ({cid})"

        if label in used_names:
            label = f"{label} ({cid})"
        used_names.add(label)
        names[int(cid)] = label

    return names


def fit_and_assign_clusters(
    df: pd.DataFrame,
    k: int | None = None,
    random_state: int = 42,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fit K-Means on non-outliers, validate with Hierarchical ARI, and score all rows."""
    _assert_valid_clustering_features(CLUSTERING_FEATURES)
    k_eval_df, auto_k = evaluate_k_range(df, k_min=2, k_max=8, random_state=random_state)
    chosen_k = k if k is not None else auto_k

    out_df = df.copy()
    inlier_mask = ~out_df["IsExtremeOutlier"].astype(bool)

    scaler = build_preprocessor(numeric_cols=CLUSTERING_FEATURES, categorical_cols=[])
    X_fit = scaler.fit_transform(out_df.loc[inlier_mask, CLUSTERING_FEATURES])
    X_all = scaler.transform(out_df[CLUSTERING_FEATURES])

    km = KMeans(n_clusters=chosen_k, random_state=random_state, n_init=20)
    inlier_km_labels = km.fit_predict(X_fit)

    hc = AgglomerativeClustering(n_clusters=chosen_k, linkage="ward")
    inlier_hc_labels = hc.fit_predict(X_fit)

    inlier_sil = (
        float(silhouette_score(X_fit, inlier_km_labels))
        if len(set(inlier_km_labels)) > 1
        else 0.0
    )
    inlier_ari = float(adjusted_rand_score(inlier_km_labels, inlier_hc_labels))

    # Score ALL rows (including extreme late-career outliers) using fitted K-Means.
    out_df["ClusterID"] = km.predict(X_all)

    n_comp = min(2, X_fit.shape[1], X_fit.shape[0])
    pca = PCA(n_components=n_comp, random_state=random_state)
    pca.fit(X_fit)
    pca_coords = pca.transform(X_all)
    out_df["PC1"] = pca_coords[:, 0]
    out_df["PC2"] = pca_coords[:, 1] if n_comp == 2 else 0.0

    cluster_name_map = _name_clusters_from_profiles(out_df)
    out_df["ClusterName"] = out_df["ClusterID"].map(cluster_name_map)

    profile_cols = [
        c
        for c in [
            "YearsAtCompany",
            "TotalWorkingYears",
            "JobLevel",
            "YearsSinceLastPromotion",
            "YearsInCurrentRole",
            "YearsWithCurrManager",
            "TrainingTimesLastYear",
            "PromotionGapRatio",
            "RoleStagnationIndex",
            "TrainingIntensity",
            "ManagerStability",
            "JobSatisfaction",
            "Attrition",
        ]
        if c in out_df.columns
    ]
    profiles = (
        out_df.groupby(["ClusterID", "ClusterName"], as_index=False)
        .agg(
            Employees=("EmployeeID", "count"),
            OutliersScored=("IsExtremeOutlier", "sum"),
            **{col: (col, "mean") for col in profile_cols},
        )
        .sort_values("Attrition", ascending=False)
        .reset_index(drop=True)
    )
    profiles["SharePct"] = profiles["Employees"] / len(out_df)

    artifacts: dict[str, Any] = {
        "chosen_k": int(chosen_k),
        "k_evaluation": k_eval_df,
        "silhouette_inliers": inlier_sil,
        "ari_vs_hierarchical": inlier_ari,
        "pca_explained_variance": [float(v) for v in pca.explained_variance_ratio_],
        "cluster_name_map": cluster_name_map,
        "cluster_profiles": profiles,
        "clustering_features": list(CLUSTERING_FEATURES),
    }
    return out_df, artifacts


if __name__ == "__main__":
    from src.features import engineer_career_features
    from src.preprocess import flag_extreme_late_career_outliers, load_and_validate_data

    raw_df, _ = load_and_validate_data()
    flagged_df, _ = flag_extreme_late_career_outliers(raw_df)
    feat_df = engineer_career_features(flagged_df)
    clustered_df, info = fit_and_assign_clusters(feat_df)

    print("Chosen k:", info["chosen_k"], "| Silhouette:", round(info["silhouette_inliers"], 4), "| ARI:", round(info["ari_vs_hierarchical"], 4))
    print(info["cluster_profiles"][["ClusterName", "Employees", "OutliersScored", "PromotionGapRatio", "RoleStagnationIndex", "Attrition"]].round(3).to_string(index=False))
