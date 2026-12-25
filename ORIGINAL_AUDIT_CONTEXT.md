# PROGTRACK — Project Overview (Audit Package)

> **Note:** This file and `.env.example` were generated exclusively for the audit ZIP archive (`PROGTRACK_AUDIT.zip`). The original project at `C:\Projects\PROGTRACK` was not modified.

---

## 1. Project Purpose

**PROGTRACK** (*Career Progression & Promotion Gap Analysis for Retention Optimization*) is an HR analytics web application and ML pipeline built around the Palo Alto Networks employee dataset (`N = 1,470`, `31` features).

Instead of reactive attrition prediction alone, PROGTRACK:
- Measures structural career bottlenecks (promotion gaps, role stagnation, training deficit, and manager continuity).
- Segments employees into data-driven career paths using unsupervised clustering (`K-Means`, validated with Ward Hierarchical clustering via ARI).
- Scores employees with an interpretable **Promotion Gap Score (0–100)**.
- Uses out-of-fold Logistic Regression as a **flight-risk filter only** to identify *eligible, low-risk, engaged* active employees for proactive retention via a **Retention Opportunity Index (0–100)**.
- Recommends one plain-English HR intervention (`Promotion Review`, `Role Rotation`, `Manager Check-in`, `Training`, or `Maintain Current Path`) per employee and persists manager workflow state in SQLite.

---

## 2. Complete Archive Folder Structure

```text
PROGTRACK/
├── .env.example                                   # (Generated for audit) Optional env var placeholders
├── .gitignore
├── .streamlit/
│   └── config.toml                                # Warm HR Ledger Streamlit theme config
├── Dockerfile                                     # Multi-stage build (Node 22 + Python 3.12 + FastAPI)
├── PROJECT_OVERVIEW.md                            # (Generated for audit) This technical overview
├── README.md
├── app.py                                         # Streamlit dashboard (4-page parity/fallback UI)
├── render.yaml                                    # Render.com Docker blueprint
├── requirements.txt                               # Python dependencies
├── start_app.ps1                                  # Windows launcher for FastAPI + built React SPA
├── vercel.json                                    # SPA rewrite config
├── backend/
│   ├── __init__.py
│   ├── server.py                                  # FastAPI REST API + static React SPA host
│   └── store.py                                   # SQLite schema & CRUD (actions, notes, saved views)
├── data/
│   └── Palo Alto Networks.csv                     # Baseline anonymized HR dataset (1,470 × 31)
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx                                # React Router shell & global filter state
│       ├── api.ts                                 # Typed REST client
│       ├── index.css                              # Tailwind v4 styles
│       ├── main.tsx                               # Entry point
│       ├── types.ts                               # TypeScript interfaces
│       ├── components/
│       │   ├── AppShell.tsx
│       │   ├── CommandPalette.tsx
│       │   ├── DataViz.tsx
│       │   ├── EmployeeDossierDrawer.tsx
│       │   └── LedgerUI.tsx
│       └── pages/
│           ├── CareerPathsPage.tsx
│           ├── OverviewPage.tsx
│           ├── PromotionGapsPage.tsx
│           ├── RetentionPage.tsx
│           ├── SettingsMethodologyPage.tsx
│           └── TeamsPage.tsx
├── notebooks/
│   └── eda.ipynb                                  # Executed EDA & visual verification notebook
├── reports/
│   ├── Career_Progression_Research_Paper.docx
│   ├── Executive_Summary_Government_Stakeholders.docx
│   └── figures/
│       ├── fig1_eda_attrition.png
│       ├── fig2_eda_ratios.png
│       ├── fig3_correlation_heatmap.png
│       ├── fig4_clustering_validation.png
│       ├── fig5_manager_and_retention.png
│       └── fig6_career_bottlenecks.png
├── src/
│   ├── __init__.py
│   ├── clustering.py                              # K-Means, Ward ARI, PCA, adaptive cluster naming
│   ├── features.py                                # Progression ratios, team key, training need, manager tiers
│   ├── preprocess.py                              # Schema normalization, encoding fallback, Tukey outliers, imputer
│   ├── reporting.py                               # Dynamic matplotlib charts & Word (.docx) generator
│   └── scoring.py                                 # Promotion Gap, OOF LogReg, ROI, Action rules, run_full_pipeline
└── tests/
    ├── test_api.py                                # FastAPI + SQLite + export + upload + SPA serving tests
    ├── test_backend.py                            # Ingestion, normalization, outlier, imputation, feature tests
    ├── test_frontend.py                           # Streamlit AppTest, notebook, DOCX verification tests
    └── test_models.py                             # Clustering, ARI, OOF risk, ROI gates, reporting tests
```

---

## 3. Technology Stack

- **Backend / API:** Python 3.12, FastAPI (`>=0.115.0`), Uvicorn (`>=0.32.0`), Pydantic, `python-multipart`
- **Database:** SQLite (`sqlite3` stdlib), initialized automatically by `backend/store.py`
- **ML & Data Pipeline:** `pandas`, `numpy`, `scikit-learn` (`StandardScaler`, `SimpleImputer`, `OneHotEncoder`, `KMeans`, `AgglomerativeClustering`, `PCA`, `LogisticRegression`, `StratifiedKFold`), `scipy` (`spearmanr`)
- **Primary Frontend:** React 19, TypeScript 5.8, Vite 6, React Router 7, Tailwind CSS v4, `lucide-react`
- **Secondary / Parity Frontend:** Streamlit (`>=1.50.0`) with Plotly (`>=5.22.0`)
- **Reporting & Notebooks:** `matplotlib`, `python-docx`, `nbformat`, `nbclient`, `ipykernel`
- **Testing:** `pytest`, `httpx` (FastAPI `TestClient`), `streamlit.testing.v1.AppTest`
- **Container / Deployment:** Docker (`node:22-alpine` + `python:3.12-slim`), `render.yaml`, `vercel.json`

---

## 4. Application Entry Points

- **Primary Web App (FastAPI + React SPA):** `backend/server.py` (`backend.server:app`)
- **React Frontend Entry:** `frontend/src/main.tsx` → `frontend/src/App.tsx`
- **Streamlit Fallback Dashboard:** `app.py`
- **End-to-End ML Pipeline Function:** `src.scoring.run_full_pipeline()`
- **CLI Report Generator:** `python -m src.reporting`
- **Windows Launcher Script:** `start_app.ps1`

---

## 5. Installation Instructions

### Python Environment
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Frontend (React SPA)
```powershell
cd frontend
npm install
npm run build
cd ..
```

---

## 6. Execution Commands

```powershell
# Run unified FastAPI + React SPA on http://127.0.0.1:8000
uvicorn backend.server:app --host 127.0.0.1 --port 8000

# Run Streamlit fallback dashboard
streamlit run app.py

# Run test suite (requires frontend/dist/ to exist for test_spa_production_serving_and_api_404)
pytest -v

# Regenerate DOCX reports & figures
python -m src.reporting

# Run individual pipeline modules
python -m src.preprocess
python -m src.features
python -m src.clustering
python -m src.scoring
```

---

## 7. Dataset Description & Schema

### Baseline Dataset: `data/Palo Alto Networks.csv`
- **Rows:** `1,470` (`1,233` active `Attrition=0`, `237` exited `Attrition=1`, `16.12%` attrition rate)
- **Columns:** `31` canonical columns (no missing values, no duplicate rows)
- **Privacy / PII:** Contains **no** employee names, emails, phone numbers, SSNs, addresses, or personal identifiers. `EmployeeID` is generated as 1-based row indices (`1..1470`) if absent from CSV.
- **Departments:** `Research & Development` (`961`), `Sales` (`446`), `Human Resources` (`63`)
- **Job Roles (9):** `Sales Executive`, `Research Scientist`, `Laboratory Technician`, `Manufacturing Director`, `Healthcare Representative`, `Manager`, `Sales Representative`, `Research Director`, `Human Resources`
- **Outliers:** `27` extreme late-career rows (`1.84%`) exceeding both Tukey upper fences (`TotalWorkingYears > 28.5` AND `YearsAtCompany > 18.0`) are excluded from model fitting and scored post-fit.

### SQLite Schema (`backend/store.py`, auto-created at `data/progtrack.db`)
- `employee_actions(dataset_name, employee_id, status, owner, notes, updated_at, PRIMARY KEY (dataset_name, employee_id))`
- `saved_views(id INTEGER PRIMARY KEY AUTOINCREMENT, name, page, filters_json, role_scope, created_at)`

*(Note: The original local `data/progtrack.db` had 0 rows in all tables and was excluded as runtime state.)*

---

## 8. Machine Learning Algorithms Implemented

No pre-trained `.pkl` / `.joblib` model files exist. All models are fitted dynamically on pipeline startup or CSV upload and cached in memory (`_PipelineRegistry` in `backend/server.py` and Streamlit cache in `app.py`).

1. **Preprocessing (`src/preprocess.py`):**
   - `ColumnTransformer` with `SimpleImputer(strategy="median")` + `StandardScaler` for numeric features and `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(drop="first", sparse_output=False, handle_unknown="ignore")` for categoricals. Fit on inliers only.
2. **Career Path Clustering (`src/clustering.py`):**
   - Features: `PromotionGapRatio`, `RoleStagnationIndex`, `TrainingIntensity`, `ManagerStability`, `YearsAtCompany` (explicitly excludes `Attrition`, `Gender`, `Age`, `MaritalStatus`).
   - Evaluates `k = 2..8` with `KMeans(n_init=20, random_state=42)` using inertia and Silhouette score; selects best `k >= 3` by Silhouette (`k = 4`, Silhouette `0.3649` on baseline).
   - Validates stability against `AgglomerativeClustering(linkage="ward")` via Adjusted Rand Index (`ARI = 0.8456` on baseline).
   - Uses 2-component `PCA` for 2D projection and centroid-based adaptive cluster naming.
3. **Attrition Risk Filter (`src/scoring.py`):**
   - 5-fold `StratifiedKFold` out-of-fold `LogisticRegression(max_iter=2000, random_state=42)` trained on inliers within each fold.
   - Reported baseline metrics: `ROC-AUC = 0.8338` (`0.8442` inliers), `Precision = 0.7203`, `Recall = 0.4346` at cutoff `0.50`.
   - Full inlier refit extracts standardized feature coefficients for career driver analysis.

---

## 9. Existing Dashboard & UI Modules

### React SPA (`frontend/src/pages/`)
- `/` — `OverviewPage.tsx` (executive KPIs, segments, workflow progress)
- `/career-paths` — `CareerPathsPage.tsx` (PCA/cluster exploration & profiles)
- `/promotion-gaps` — `PromotionGapsPage.tsx` (gap score bands, thresholds, action queue)
- `/retention` — `RetentionPage.tsx` (eligible priority candidates, ROI sliders)
- `/teams` — `TeamsPage.tsx` (Department × JobRole team summary & manager stability)
- `/settings` — `SettingsMethodologyPage.tsx` (dataset switch/upload, methodology & viva metrics)
- Shared overlays: `EmployeeDossierDrawer.tsx` (edit/persist status, owner, notes), `CommandPalette.tsx` (`Ctrl+K` / `Cmd+K`)

### FastAPI Endpoints (`backend/server.py`)
- `GET /api/health`
- `GET /api/datasets`, `POST /api/datasets/select`, `POST /api/datasets/upload`
- `GET /api/workspace`
- `GET /api/employees`, `GET /api/employees/{employee_id}`, `PATCH /api/employees/{employee_id}/action`
- `GET /api/saved-views`, `POST /api/saved-views`, `DELETE /api/saved-views/{view_id}`
- `GET /api/methodology`
- `GET /api/export/retention.csv`, `GET /api/export/workforce.csv`, `GET /api/export/report/{kind}`
- `GET /{full_path:path}` (SPA catch-all)

### Streamlit Fallback (`app.py`)
Four pages: Career Path Clustering, Promotion Gap Monitor, Retention Opportunity, Managerial Insights, plus sidebar dataset upload/selection, filters, Reset Filters, and live Word report generation.

---

## 10. Feature Engineering & Scoring Formulas

With `denom = max(YearsAtCompany, 1)`:
- `PromotionGapRatio = YearsSinceLastPromotion / denom`
- `RoleStagnationIndex = YearsInCurrentRole / denom`
- `TrainingIntensity = TrainingTimesLastYear / denom`
- `ManagerStability = YearsWithCurrManager / denom`
- `EngagementAvg = mean(JobSatisfaction, EnvironmentSatisfaction, JobInvolvement, WorkLifeBalance)` (default `2.5` if missing)
- `EngagementNorm = clip((EngagementAvg - 1.0) / 3.0, 0, 1)`
- `TrainingNeedScore = 100 * (0.40 * (1 - clip(TrainingTimesLastYear / 4, 0, 1)) + 0.30 * (1 - clip(TrainingIntensity / 1, 0, 1)) + 0.30 * (0.5 * clip(PromotionGapRatio, 0, 1) + 0.5 * clip(RoleStagnationIndex, 0, 1)))`
- `ClusterStagnationWeight = cluster_mean(PromotionGapRatio) / max(cluster_mean(PromotionGapRatio))`
- `PromotionGapScore = 100 * (0.40 * clip(PromotionGapRatio, 0, 1) + 0.25 * clip(RoleStagnationIndex, 0, 1) + 0.15 * (1 - clip(TrainingIntensity / 2, 0, 1)) + 0.20 * clip(ClusterStagnationWeight, 0, 1))`
- `RetentionEligible = (Attrition == 0) & (AttritionRisk < risk_cutoff) & (EngagementAvg >= min_engagement) & (PromotionGapScore >= max(35, high_gap_threshold - 20)) & (YearsAtCompany >= 2) & ((PromotionGapRatio >= 0.35) | (RoleStagnationIndex >= 0.55))`
- `RetentionOpportunityIndex = eligible ? 100 * (0.30 * clip(1 - AttritionRisk, 0, 1) + 0.30 * EngagementNorm + 0.40 * (0.40 * clip(PromotionGapRatio, 0, 1) + 0.30 * clip(RoleStagnationIndex, 0, 1) + 0.30 * clip(YearsSinceLastPromotion / 7, 0, 1))) : 0`

---

## 11. Known Bugs, Limitations & Incomplete Features (Audit Notes)

1. **CORS Configuration (`backend/server.py`):** `allow_origins=["*"]` is combined with `allow_credentials=True`.
2. **No Authentication / Server-Side RBAC:** `role_scope` (e.g. `hr_leadership`, `department_lead`) is passed as a client query parameter rather than enforced by auth/session tokens.
3. **Ephemeral CSV Uploads:** Uploaded datasets are stored in memory inside `_PipelineRegistry.uploaded` (`backend/server.py`) and lost on server restart.
4. **No Persisted Model Artifacts:** Models are re-trained dynamically at startup / dataset load; there is no model versioning or registry on disk.
5. **Cross-Sectional Data Caveat:** No longitudinal promotion/transfer history exists in standard HR CSVs, so ratios are cross-sectional estimates.
6. **Hardcoded Local Path in `start_app.ps1`:** References `C:\Dev\envs\conda\ml\python.exe` before falling back to `python`.
7. **Test Dependency on Built Frontend:** `tests/test_api.py::test_spa_production_serving_and_api_404` asserts `health["spaBuilt"] is True`, which requires `frontend/dist/index.html` (excluded here as a build artifact). Run `cd frontend && npm install && npm run build` before running that test.
8. **No CI/CD or Pre-commit Config:** No GitHub Actions workflow, linter config (`ruff`, `eslint`), or migration tool (e.g., Alembic) is present.

---

## 12. External Dependencies

See `requirements.txt` (Python) and `frontend/package.json` / `frontend/package-lock.json` (Node.js). No external paid APIs, cloud databases, or LLM API keys are used by the application runtime.

---

## 13. Files Excluded from This Archive & Reasons

Total original files in `C:\Projects\PROGTRACK`: **6,890**  
Original files included: **53** (plus **2** generated audit files: `PROJECT_OVERVIEW.md`, `.env.example` = **55** files in ZIP)  
Files excluded: **6,837**

| Excluded Path / Pattern | File Count | Reason |
|---|---:|---|
| `frontend/node_modules/` | 6,660 | Installed npm packages (reproducible via `npm install` / `package-lock.json`) |
| `.git/` | 139 | Git repository metadata and history |
| `.agent/` | 18 | IDE/agent prompt workflow markdown files (listed in `.gitignore`) |
| `backend/__pycache__/`, `src/__pycache__/` | 9 | Python bytecode caches (`.pyc`) |
| `.pytest_cache/` | 5 | Pytest runtime cache |
| `frontend/dist/` | 3 | Compiled Vite production bundle (listed in `.gitignore`; rebuilt via `npm run build`) |
| `frontend/tsconfig.tsbuildinfo` | 1 | TypeScript incremental build cache |
| `.vscode/settings.json` | 1 | IDE-specific config containing a local Windows interpreter path |
| `data/progtrack.db` | 1 | Empty runtime-generated SQLite DB (0 rows; schema recreated automatically by `backend/store.py`) |
