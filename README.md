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
├── backend/
│   ├── __init__.py
│   ├── store.py           # SQLite persistence for intervention statuses, manager notes & saved views
│   └── server.py          # FastAPI REST API + compiled React SPA static host
├── frontend/              # React 19 + TypeScript + Tailwind v4 Warm HR Ledger SaaS web app
├── tests/
│   ├── test_backend.py    # Ingestion, schema normalization, outliers, imputation, features
│   ├── test_models.py     # Clustering constraints, ARI, OOF Risk, ROI gates, adaptive naming, reporting
│   ├── test_api.py        # FastAPI endpoints, SQLite persistence, saved views & file exports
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
├── Dockerfile             # Multi-stage production container (Node build + FastAPI runtime)
├── render.yaml            # Render.com one-click web service blueprint
├── vercel.json            # SPA routing rewrites
├── start_app.ps1          # One-command Windows production launcher
├── app.py                 # Streamlit fallback dashboard for Community Cloud submission parity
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

### Production Web App (React + FastAPI + SQLite — Recommended)

```powershell
# 1. Build the production React bundle once
cd S:\PROGTRACK\frontend
npm install
npm run build

# 2. Launch the unified FastAPI + React Web App on http://127.0.0.1:8000
cd S:\PROGTRACK
conda activate ml
uvicorn backend.server:app --host 127.0.0.1 --port 8000
# Or simply: .\start_app.ps1
```

### Verification Tests & Streamlit Parity Mode

```powershell
# Verify all backend, ML model, FastAPI/SQLite API, and Streamlit tests
cd S:\PROGTRACK
conda activate ml
pytest -v

# Regenerate Word reports (.docx) and charts from live outputs
python -m src.reporting

# Optional: Launch the Streamlit fallback interface
streamlit run app.py
```

---

## Publish & Deploy Anywhere

- **Docker / Render / Railway / Fly.io (Recommended):** Ready out of the box via [`Dockerfile`](Dockerfile) and [`render.yaml`](render.yaml). Connect `Isobit7/PROGTRACK` in Render (`New + -> Blueprint`) and it automatically builds the React SPA and serves the full application cleanly on port `8000`.
- **Streamlit Community Cloud (Academic Submission Parity):**
  1. Sign in to [share.streamlit.io](https://share.streamlit.io) with GitHub and click **New app**.
  2. Enter `https://github.com/Isobit7/PROGTRACK/blob/main/app.py` (branch `main`, file `app.py`) and click **Deploy**.
