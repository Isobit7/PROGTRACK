# PROGTRACK: Career Progression & Promotion Gap Analysis for Retention Optimization

**Organization Focus:** Palo Alto Networks (`N = 1,470` employees, `31` features)  
**Goal:** Move beyond reactive attrition prediction by explaining which structural career bottlenecks—promotion gaps, role stagnation, low training intensity, and weak manager continuity—drive departures, and identifying engaged, low-risk current employees to retain proactively before they disengage.

---

## Project Structure

```text
PROGTRACK/
├── data/
│   └── Palo Alto Networks.csv
├── src/
│   ├── __init__.py
│   ├── preprocess.py      # Schema audit, encoding fallback, EmployeeID assignment, outlier flagging, imputer
│   ├── features.py        # 4 progression ratios, career-problem impact, Training Need, ManagerStabilityImpact
│   ├── clustering.py      # K-Means (Elbow + Silhouette), Ward ARI validation, PCA, adaptive naming
│   ├── scoring.py         # Promotion Gap Score, OOF Filter + Career Drivers, Retention Index, Action Rationales
│   └── reporting.py       # Dynamic matplotlib chart & Word (.docx) report generator (CLI & Streamlit)
├── tests/
│   ├── test_backend.py    # Ingestion, schema normalization, outliers, imputation, features
│   ├── test_models.py     # Clustering constraints, ARI, OOF Risk, ROI gates, adaptive naming, reporting
│   └── test_frontend.py   # Streamlit AppTest (all 4 pages, sliders, search, reset, exports) & notebook
├── notebooks/
│   └── eda.ipynb          # Executed exploratory data analysis & visual verification
├── reports/
│   ├── figures/           # Exported high-DPI PNG charts
│   ├── Career_Progression_Research_Paper.docx
│   └── Executive_Summary_Government_Stakeholders.docx
├── .streamlit/
│   └── config.toml        # Warm HR Ledger theme (Deep Teal + Terracotta on Warm Paper)
├── .gitignore
├── app.py                 # 4-page interactive Streamlit + Plotly dashboard
├── requirements.txt
└── README.md
```

---

## Data Audit & Dataset-Agnostic Design

- **Multi-Dataset & CSV Upload Support (`app.py`, `src/preprocess.py`):** Automatically discovers any `.csv` inside `data/` (defaulting to `Palo Alto Networks.csv`) and supports uploading any compatible HR CSV from the Streamlit sidebar.
- **Schema Normalization & Audit:** Automatically maps spaced/variant column names (e.g. `Years At Company` → `YearsAtCompany`, `emp no` → `EmployeeID`, `manager_id` → `ManagerID`), standardizes `Attrition` (`0/1` or `Yes/No`), imputes missing values (`SimpleImputer` inside `build_preprocessor()`), drops exact duplicates, and logs all mismatches in a live Data Audit banner.
- **Palo Alto Networks Baseline (`data/Palo Alto Networks.csv`):** `1,470` rows and all `31` expected columns with `0` missing values and `0` duplicate rows (`Attrition`: `0` = `1,233` active, `1` = `237` departures / `16.12%`).
- **Identifiers & Grouping:** Uses `EmployeeID` from CSV if present, otherwise 1-based row numbers (`1..N`). Uses `ManagerID` for teams when present; otherwise defines teams explicitly as `Department × JobRole` (`11` teams on the baseline dataset).
- **Important Caveat:** Because standard cross-sectional HR CSVs contain no historical promotion or transfer timestamps, promotion frequency and role-change speed are **cross-sectional estimates** derived from tenure ratios using `max(YearsAtCompany, 1)`.
- **Outlier Handling:** `27` extreme late-career outliers (`1.84%`, exceeding both Tukey upper fences `TotalWorkingYears > 28.5` and `YearsAtCompany > 18.0`) are excluded from fitting (`StandardScaler`, `KMeans`, `AgglomerativeClustering`, and Logistic Regression training folds) and scored post-fit (with an automatic inlier-count guard on tiny datasets).

---

## Pipeline Summary & Observed Results

1. **Engineered Ratios (`src/features.py`):**
   - `PromotionGapRatio = YearsSinceLastPromotion / max(YearsAtCompany, 1)` (mean `0.290`)
   - `RoleStagnationIndex = YearsInCurrentRole / max(YearsAtCompany, 1)` (mean `0.578`)
   - `TrainingIntensity = TrainingTimesLastYear / max(YearsAtCompany, 1)` (mean `0.884`)
   - `ManagerStability = YearsWithCurrManager / max(YearsAtCompany, 1)` (mean `0.559`)
2. **Career Path Clustering (`src/clustering.py`):**
   - Trained on the 4 progression ratios + `YearsAtCompany` (explicitly excluding `Attrition`, `Gender`, `Age`, and `MaritalStatus`).
   - Selected **`k = 4`** via Elbow inflection + non-trivial Silhouette peak (**`0.3649`**), validated against Ward Hierarchical clustering (**`ARI = 0.8456`**):
     - `Early-Tenure Explorers` (`200`, `13.6%`) — `0.82` yrs at company, `0.010` manager stability, **`35.5%` attrition**
     - `Promotion-Stalled Stagnation` (`292`, `19.9%`) — `4.49` yrs since last promotion (`PromotionGapRatio = 0.845`), **`18.2%` attrition**
     - `Steady Contributors` (`750`, `51.0%`) — `0.63` yrs since last promotion (`PromotionGapRatio = 0.116`), **`12.1%` attrition**
     - `Long-Tenure Senior Veterans` (`228`, `15.5%`, includes all `27` scored outliers) — `18.39` yrs at company, **`9.6%` attrition**
3. **Scoring & Risk Filtering (`src/scoring.py`):**
   - **Promotion Gap Score (`0–100`):** Combines `PromotionGapRatio` (40%), `RoleStagnationIndex` (25%), training deficit (15%), and cluster stagnation weight (20%). Default thresholds (`Low < 35`, `Medium 35–64.99`, `High >= 65`) classify `610` Low, `558` Medium, and `302` High employees.
   - **OOF Logistic Regression (Filter Only):** 5-fold stratified out-of-fold evaluation achieved **`ROC-AUC = 0.8338`** (`0.8442` inliers), **`Precision = 0.7203`**, **`Recall = 0.4346`** (cutoff `0.50`), confirming `YearsSinceLastPromotion` (`+0.586`) pushes exit risk upward while `TrainingTimesLastYear` (`-0.376`) and `ManagerStability` (`-0.219`) protect against exits.
   - **Retention Opportunity Index (`0–100`):** Identifies **`386` Eligible Priority** active employees (`Attrition = 0`, `AttritionRisk < 0.35`, `EngagementAvg >= 2.0/4.0`, clear stagnation floor dynamically linked to the dashboard slider), separating them cleanly from `731` low-stagnation, `98` high-risk, `18` low-engagement, and `237` exited employees (mean eligible ROI **`73.06`**).
   - **Rule-Based Actions & Rationales (All / Eligible):** `Promotion Review` (`341` / `245`), `Role Rotation` (`429` / `105`), `Manager Check-in` (`222` / `4`), `Training` (`67` / `32`), `Maintain Current Path` (`411` / `0`), each paired with a plain-English `ActionRationale`.

---

## Run Locally

```powershell
# 1. Activate the conda environment containing project dependencies
conda activate ml

# 2. Run from project root
cd S:\PROGTRACK

# 3. Verify the pipeline modules and full automated test suite
python -m src.scoring
pytest -v

# 4. Regenerate Word reports (.docx) and charts from live outputs
python -m src.reporting

# 5. Launch the Streamlit dashboard
streamlit run app.py
```

---

## Deploy on Streamlit Community Cloud

1. Push `S:\PROGTRACK` (including `app.py`, `src/`, `data/Palo Alto Networks.csv`, and `requirements.txt`) to a GitHub repository.
2. Sign in to [share.streamlit.io](https://share.streamlit.io) with GitHub and click **New app**.
3. Select your repository, branch (`main`), and set **Main file path** to `app.py`.
4. Click **Deploy** — Streamlit Cloud automatically reads `requirements.txt` and launches the dashboard.
