"""Data loading, schema normalization/audit, outlier flagging, and preprocessing."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

EXPECTED_COLUMNS: list[str] = [
    "Age",
    "Attrition",
    "BusinessTravel",
    "DailyRate",
    "Department",
    "DistanceFromHome",
    "Education",
    "EducationField",
    "EnvironmentSatisfaction",
    "Gender",
    "HourlyRate",
    "JobInvolvement",
    "JobLevel",
    "JobRole",
    "JobSatisfaction",
    "MaritalStatus",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "OverTime",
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
]

CORE_PROGRESSION_COLUMNS: list[str] = [
    "Attrition",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
    "TrainingTimesLastYear",
]

CATEGORICAL_COLUMNS: list[str] = [
    "BusinessTravel",
    "Department",
    "EducationField",
    "Gender",
    "JobRole",
    "MaritalStatus",
    "OverTime",
]

NUMERIC_CAREER_COLUMNS: list[str] = [
    "Age",
    "JobLevel",
    "MonthlyIncome",
    "NumCompaniesWorked",
    "PercentSalaryHike",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
]

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_DATA_PATH = DATA_DIR / "Palo Alto Networks.csv"

_COLUMN_ALIASES: dict[str, str] = {
    **{re.sub(r"[^a-z0-9]", "", col.lower()): col for col in EXPECTED_COLUMNS},
    "employeeid": "EmployeeID",
    "empid": "EmployeeID",
    "employeenumber": "EmployeeID",
    "empno": "EmployeeID",
    "managerid": "ManagerID",
    "mgrid": "ManagerID",
    "manager": "ManagerID",
    "worklifebalance": "WorkLifeBalance",
    "yearsatcompany": "YearsAtCompany",
    "yearsincurrentrole": "YearsInCurrentRole",
    "yearssincelastpromotion": "YearsSinceLastPromotion",
    "yearswithcurrmanager": "YearsWithCurrManager",
    "trainingtimeslastyear": "TrainingTimesLastYear",
    "totalworkingyears": "TotalWorkingYears",
}


def discover_csv_files(data_dir: str | Path = DATA_DIR) -> list[Path]:
    """Return sorted CSV files available inside the data directory."""
    d = Path(data_dir)
    if not d.exists():
        return []
    return sorted(p for p in d.glob("*.csv") if p.is_file())


def _normalize_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Map spaced/case-variant column names to canonical schema names without collision."""
    renamed: dict[str, str] = {}
    used_targets: set[str] = set(df.columns)
    new_cols: list[str] = []

    for orig in df.columns:
        key = re.sub(r"[^a-z0-9]", "", str(orig).lower())
        canonical = _COLUMN_ALIASES.get(key)
        if canonical and canonical != orig and canonical not in used_targets:
            renamed[str(orig)] = canonical
            used_targets.add(canonical)
            new_cols.append(canonical)
        else:
            new_cols.append(str(orig))

    out = df.copy()
    out.columns = new_cols
    return out, renamed


def _coerce_attrition(series: pd.Series) -> tuple[pd.Series, bool, list[Any]]:
    """Standardize Attrition column into binary 0/1 across numeric or text encodings."""
    if series.isna().any():
        raise ValueError("Missing Attrition status. Supply 0/1 or Yes/No for every row.")
    raw_vals = sorted(series.dropna().unique().tolist(), key=str)
    if pd.api.types.is_numeric_dtype(series) and set(series.dropna().unique()).issubset({0, 1, 0.0, 1.0}):
        return series.fillna(0).astype(int), False, raw_vals

    mapping = {
        "yes": 1,
        "no": 0,
        "1": 1,
        "0": 0,
        "true": 1,
        "false": 0,
        "left": 1,
        "stayed": 0,
        "exited": 1,
        "active": 0,
        "attrited": 1,
        "current employees": 0,
    }
    mapped = series.astype(str).str.strip().str.lower().map(mapping)
    if mapped.isna().any():
        bad = series[mapped.isna()].unique().tolist()[:5]
        raise ValueError(f"Unsupported Attrition values found: {bad}. Expected 0/1 or Yes/No.")
    return mapped.astype(int), True, raw_vals


def _read_csv_resilient(source: Path | io.BytesIO) -> pd.DataFrame:
    """Read CSV with UTF-8/BOM/Latin-1 encoding fallback and safe delimiter detection."""
    last_err: Exception | None = None
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            if isinstance(source, io.BytesIO):
                source.seek(0)
            df_comma = pd.read_csv(source, encoding=enc)
            if len(df_comma.columns) == 1 and any(sep in str(df_comma.columns[0]) for sep in (";", "\t", "|")):
                if isinstance(source, io.BytesIO):
                    source.seek(0)
                return pd.read_csv(source, encoding=enc, sep=None, engine="python")
            return df_comma
        except UnicodeDecodeError as exc:
            last_err = exc
            continue
    raise ValueError(f"Unable to decode CSV using UTF-8 or Latin-1: {last_err}")


def load_and_validate_data(
    csv_source: str | Path | io.BytesIO = DEFAULT_DATA_PATH,
    dataset_name: str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load any compatible HR CSV, report schema/quality mismatches, and standardize core columns."""
    if isinstance(csv_source, (str, Path)):
        path = Path(csv_source)
        if not path.exists():
            raise FileNotFoundError(f"Dataset not found at {path}")
        raw_df = _read_csv_resilient(path)
        label = dataset_name or path.stem
        source_desc = str(path)
    else:
        raw_df = _read_csv_resilient(csv_source)
        label = dataset_name or getattr(csv_source, "name", "Uploaded Dataset").rsplit(".", 1)[0]
        source_desc = getattr(csv_source, "name", "uploaded_csv")

    if raw_df.empty:
        raise ValueError("Uploaded CSV contains zero rows.")

    df, normalized_map = _normalize_columns(raw_df)
    raw_col_count = int(len(raw_df.columns))
    actual_cols = list(df.columns)

    missing_cols = [c for c in EXPECTED_COLUMNS if c not in actual_cols]
    extra_cols = [c for c in actual_cols if c not in EXPECTED_COLUMNS and c not in {"EmployeeID", "ManagerID"}]

    if "Attrition" not in df.columns:
        raise ValueError("CSV must contain an 'Attrition' column (0/1 or Yes/No).")
    if "YearsAtCompany" not in df.columns:
        raise ValueError("CSV must contain a 'YearsAtCompany' column to normalize career ratios.")

    missing_values_total = int(df.isna().sum().sum())
    missing_by_col = {col: int(cnt) for col, cnt in df.isna().sum().items() if cnt > 0}
    duplicate_rows = int(df.duplicated().sum())

    if duplicate_rows > 0:
        df = df.drop_duplicates().reset_index(drop=True)

    df["Attrition"], attrition_converted, attrition_values = _coerce_attrition(df["Attrition"])

    core = ["YearsAtCompany", "YearsSinceLastPromotion", "YearsInCurrentRole", "YearsWithCurrManager", "TrainingTimesLastYear"]
    observed = df.reindex(columns=core).apply(pd.to_numeric, errors="coerce")
    if (observed < 0).any().any() or np.isinf(observed).any().any():
        raise ValueError("Career durations and training counts must be finite and nonnegative.")
    df["CareerObserved"] = observed.notna().all(axis=1) & observed[core[1:4]].le(observed.YearsAtCompany, axis=0).all(axis=1)
    # Coerce essential career columns if missing/null in partial datasets so downstream math stays safe.
    fallback_filled_cols: list[str] = []
    for col in ["YearsSinceLastPromotion", "YearsInCurrentRole", "TrainingTimesLastYear", "YearsWithCurrManager"]:
        if col not in df.columns:
            df[col] = 0.0
            fallback_filled_cols.append(col)
        else:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df["YearsAtCompany"] = pd.to_numeric(df["YearsAtCompany"], errors="coerce")

    for default_col, default_val in [
        ("Department", "All Departments"),
        ("JobRole", "General Staff"),
        ("TotalWorkingYears", None),
        ("JobLevel", 1),
        ("PerformanceRating", 3),
        ("RelationshipSatisfaction", 3),
    ]:
        if default_col not in df.columns:
            df[default_col] = df["YearsAtCompany"] if default_val is None else default_val
            fallback_filled_cols.append(default_col)

    # Impute core numeric progression columns safely with median for ratio math.
    for num_col in [
        "YearsAtCompany",
        "YearsSinceLastPromotion",
        "YearsInCurrentRole",
        "TrainingTimesLastYear",
        "YearsWithCurrManager",
        "TotalWorkingYears",
        "JobLevel",
        "PerformanceRating",
        "RelationshipSatisfaction",
    ]:
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce")
        if df[num_col].isna().any():
            med = df[num_col].median()
            df[num_col] = df[num_col].fillna(0.0 if pd.isna(med) else float(med))

    if "EmployeeID" in df and df["EmployeeID"].isna().all():
        df = df.drop(columns="EmployeeID")
    if "EmployeeID" in df:
        ids = df.EmployeeID.astype("string").str.strip()
        if ids.isna().any() or ids.eq("").any() or ids.duplicated().any():
            raise ValueError("EmployeeID must be unique and complete.")
    has_employee_id = "EmployeeID" in df.columns and not df["EmployeeID"].isna().all()
    if not has_employee_id:
        df.insert(0, "EmployeeID", np.arange(1, len(df) + 1))

    has_manager_id = "ManagerID" in df.columns and not df["ManagerID"].isna().all()

    report: dict[str, Any] = {
        "dataset_name": label,
        "file_path": source_desc,
        "n_rows": int(len(df)),
        "n_raw_columns": raw_col_count,
        "normalized_columns": normalized_map,
        "missing_expected_columns": missing_cols,
        "extra_columns": extra_cols,
        "fallback_filled_columns": fallback_filled_cols,
        "missing_values_total": missing_values_total,
        "missing_by_column": missing_by_col,
        "duplicate_rows": duplicate_rows,
        "attrition_values_raw": attrition_values,
        "attrition_converted": attrition_converted,
        "employee_id_created_from_row": not has_employee_id,
        "has_manager_id": has_manager_id,
        "attrition_count": int(df["Attrition"].sum()),
        "attrition_rate": float(df["Attrition"].mean()),
    }
    return df, report


def flag_extreme_late_career_outliers(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Flag extreme late-career outliers via Tukey upper fences while guarding small datasets."""
    out_df = df.copy()

    twy_col = "TotalWorkingYears" if "TotalWorkingYears" in out_df.columns else "YearsAtCompany"
    twy_q1, twy_q3 = out_df[twy_col].quantile([0.25, 0.75])
    twy_iqr = float(twy_q3 - twy_q1)
    twy_fence = float(twy_q3 + 1.5 * twy_iqr)

    yac_q1, yac_q3 = out_df["YearsAtCompany"].quantile([0.25, 0.75])
    yac_iqr = float(yac_q3 - yac_q1)
    yac_fence = float(yac_q3 + 1.5 * yac_iqr)

    is_outlier = (out_df[twy_col] > twy_fence) & (out_df["YearsAtCompany"] > yac_fence)

    # Safety guard: if dataset is tiny or degenerate such that fewer than 10 inliers remain, fit on all rows.
    guard_triggered = False
    if int((~is_outlier).sum()) < min(10, len(out_df)):
        is_outlier = pd.Series(False, index=out_df.index)
        guard_triggered = True

    out_df["IsExtremeOutlier"] = is_outlier.astype(bool)
    n_outliers = int(is_outlier.sum())

    report: dict[str, Any] = {
        "total_working_years_fence": twy_fence,
        "years_at_company_fence": yac_fence,
        "n_outliers": n_outliers,
        "n_inliers": int(len(out_df) - n_outliers),
        "outlier_pct": float(n_outliers / len(out_df)),
        "outlier_attrition_rate": float(out_df.loc[is_outlier, "Attrition"].mean())
        if n_outliers > 0
        else 0.0,
        "inlier_attrition_rate": float(out_df.loc[~is_outlier, "Attrition"].mean()),
        "outlier_guard_triggered": guard_triggered,
    }
    return out_df, report


def build_preprocessor(
    numeric_cols: list[str] | None = None,
    categorical_cols: list[str] | None = None,
) -> ColumnTransformer:
    """Create a missing-value-safe Imputer + StandardScaler + OneHotEncoder transformer."""
    num_cols = numeric_cols if numeric_cols is not None else NUMERIC_CAREER_COLUMNS
    cat_cols = categorical_cols if categorical_cols is not None else CATEGORICAL_COLUMNS

    transformers: list[tuple[str, Any, list[str]]] = []
    if num_cols:
        num_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(("num", num_pipe, num_cols))
    if cat_cols:
        cat_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="most_frequent")),
                (
                    "ohe",
                    OneHotEncoder(drop="first", sparse_output=False, handle_unknown="ignore"),
                ),
            ]
        )
        transformers.append(("cat", cat_pipe, cat_cols))
    return ColumnTransformer(transformers=transformers, remainder="drop")


def fit_transform_preprocessing(
    df: pd.DataFrame,
    numeric_cols: list[str] | None = None,
    categorical_cols: list[str] | None = None,
) -> tuple[np.ndarray, ColumnTransformer, list[str]]:
    """Scale available numeric career features and encode categoricals on inliers only."""
    num_cols = [c for c in (numeric_cols if numeric_cols is not None else NUMERIC_CAREER_COLUMNS) if c in df.columns]
    cat_cols = [c for c in (categorical_cols if categorical_cols is not None else CATEGORICAL_COLUMNS) if c in df.columns]

    transformer = build_preprocessor(numeric_cols=num_cols, categorical_cols=cat_cols)
    inlier_mask = ~df["IsExtremeOutlier"].astype(bool)
    transformer.fit(df.loc[inlier_mask, num_cols + cat_cols])
    transformed_all = transformer.transform(df[num_cols + cat_cols])
    feature_names = list(transformer.get_feature_names_out())
    return transformed_all, transformer, feature_names


if __name__ == "__main__":
    raw_df, val_report = load_and_validate_data()
    flagged_df, out_report = flag_extreme_late_career_outliers(raw_df)
    X_pre, _, feat_names = fit_transform_preprocessing(flagged_df)
    print("Validation report:", val_report)
    print("Outlier report:", out_report)
    print("Preprocessed shape:", X_pre.shape, "Features:", len(feat_names))
