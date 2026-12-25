# PROGTRACK | Internship verification

The source was PROGTRACK_AUDIT.zip. ORIGINAL_AUDIT_CONTEXT.md describes the incoming archive only. This release preserves the uploaded data, notebook, React client and Python analysis. The prebuilt React bundle is included in this ZIP and ignored by Git.

## Requirement coverage

| Internship requirement | Implementation and check |
|---|---|
| EDA and preparation | data/Palo Alto Networks.csv has 1,470 rows and 31 expected fields. src/preprocess.py handles labels, encoding and scaling. Twenty-seven extreme records are excluded from model fitting and scored afterward. |
| Four career metrics | src/features.py divides promotion gap, role tenure, annual training and manager tenure by company years floored at one. This convention distorts new-hire ratios. The annual training ratio mechanically declines with tenure. |
| Segmentation | src/clustering.py uses five standardized career variables. Department and role enter the categorical risk pipeline. Among feasible k from 3 to 8, the highest silhouette selects 4. k=2 is also shown. Ward agreement is 0.846 and silhouette is 0.365, so boundaries overlap. |
| Five KPIs | Cluster, low/medium/high gap, opportunity score, training need and manager stability appear across app.py, src/features.py and src/scoring.py. |
| Interactive dashboard | app.py covers career patterns, promotion gaps, retention and management. Department, role, stage, gap slider and cluster explorer are available. tests/test_frontend.py exercises navigation, export controls and filtering. |
| Retention and interventions | 386 of 1,233 active records qualify at defaults. Among these, 245 receive promotion review suggestions, 105 rotation, 32 training and 4 manager check-ins. These are rules for discussion. |
| Research and government brief | Both DOCX files and six figures were regenerated from the included CSV. The original executed EDA notebook is retained. |

## What changed

The original SPA test required compiled assets. The release includes a clean npm build. START.bat launches the redesigned React dashboard, START_STREAMLIT.bat launches Streamlit and start_app.ps1 uses the local environment for the optional React app. Unknown datasets no longer silently return the baseline. API uploads cannot replace the bundled dataset by name. CORS is limited to local Vite origins. File serving is confined to the compiled frontend.

Missing outcomes and ambiguous IDs now trigger errors. A missing risk model, fewer than two valid engagement ratings or incomplete/inconsistent career measurements prevent priority selection. On single-class uploads risk numbers represent the dataset base rate only. Use the complete supplied dataset for reports. Streamlit clears previous report links when data changes. Reports use full-data defaults regardless of dashboard filters.

## What a reviewer should know

The file name identifies the case study. The employer origin of these records is unverified. No promotion event history, manager ID or follow-up outcomes are present. Department × role is a proxy for teams. Historical association cannot establish cause. The 302 high-gap records include departed staff. The 386-person review group uses a separate stagnation floor of 45 plus engagement, risk, tenure and ratio gates.

Five-fold historical ROC-AUC is 0.834. Recall at 0.50 is 43.5%, a different cutoff from the 0.35 screening rule. Preprocessing includes global outlier fences. Validate on later cohorts and check calibration and subgroup performance before operational use. The risk model includes demographics. Avoid automated personnel decisions.

Use locally with case-study data. Role selection is a display filter. There is no authenticated access control. API uploads are process-local and disappear on restart. SQLite workflow notes persist, so avoid reusing dataset names or row IDs for different cohorts. No public deployment was performed.
