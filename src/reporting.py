"""Programmatic Word (.docx) research paper & 2-page executive summary generator."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from src.features import CAREER_RATIO_COLUMNS, CAREER_STAGE_ORDER
from src.preprocess import CATEGORICAL_COLUMNS, NUMERIC_CAREER_COLUMNS
from src.scoring import MODEL_NUMERIC_COLUMNS, run_full_pipeline

DEFAULT_REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"


def _set_cell_shading(cell: Any, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


def _add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    font_size: int = 9,
) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    hdr_cells = table.rows[0].cells
    for idx, text in enumerate(headers):
        hdr_cells[idx].text = text
        _set_cell_shading(hdr_cells[idx], "1F4E79")
        for p in hdr_cells[idx].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(font_size)
                r.font.color.rgb = RGBColor(255, 255, 255)

    for r_idx, row_vals in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = "F4F7FA" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            row_cells[c_idx].text = str(val)
            _set_cell_shading(row_cells[c_idx], bg)
            for p in row_cells[c_idx].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(font_size)


def _fig_to_bytes(fig: plt.Figure) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=160)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def generate_figure_bytes(df: pd.DataFrame, meta: dict[str, Any]) -> dict[str, bytes]:
    """Render all 6 analysis figures directly from live DataFrame & metadata."""
    plt.rcParams.update({"figure.dpi": 160, "axes.edgecolor": "#cccccc", "axes.linewidth": 0.8})
    figs: dict[str, bytes] = {}

    # Fig 1: Attrition across Department, Career Stage, and OverTime (or JobLevel)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    dept_attr = df.groupby("Department")["Attrition"].mean().sort_values(ascending=False) * 100
    dept_attr.plot(kind="bar", ax=axes[0], color="#2b7bba")
    axes[0].set_title("Attrition by Department (%)", fontsize=10, fontweight="bold")
    axes[0].set_ylabel("Attrition Rate (%)")
    axes[0].tick_params(axis="x", rotation=18, labelsize=8)
    for p in axes[0].patches:
        axes[0].annotate(f"{p.get_height():.1f}%", (p.get_x() + p.get_width() / 2, p.get_height()), ha="center", va="bottom", fontsize=8)

    stage_order = [s for s in CAREER_STAGE_ORDER if s in df["CareerStage"].unique()]
    stage_attr = (df.groupby("CareerStage")["Attrition"].mean().reindex(stage_order) * 100).dropna()
    stage_attr.plot(kind="bar", ax=axes[1], color="#3b7ddd")
    axes[1].set_title("Attrition by Career Stage (%)", fontsize=10, fontweight="bold")
    axes[1].tick_params(axis="x", rotation=22, labelsize=8)
    for p in axes[1].patches:
        axes[1].annotate(f"{p.get_height():.1f}%", (p.get_x() + p.get_width() / 2, p.get_height()), ha="center", va="bottom", fontsize=8)

    if "OverTime" in df.columns:
        ot_attr = df.groupby("OverTime")["Attrition"].mean() * 100
        axes[2].set_title("Attrition by OverTime (%)", fontsize=10, fontweight="bold")
        ot_attr.plot(kind="bar", ax=axes[2], color=["#2ca02c", "#d9534f"][: len(ot_attr)])
    else:
        ot_attr = df.groupby("TrainingNeedLevel")["Attrition"].mean() * 100
        axes[2].set_title("Attrition by Training Need (%)", fontsize=10, fontweight="bold")
        ot_attr.plot(kind="bar", ax=axes[2], color="#d9534f")
    axes[2].tick_params(axis="x", rotation=0, labelsize=9)
    for p in axes[2].patches:
        axes[2].annotate(f"{p.get_height():.1f}%", (p.get_x() + p.get_width() / 2, p.get_height()), ha="center", va="bottom", fontsize=8)

    plt.tight_layout()
    figs["fig1_eda_attrition.png"] = _fig_to_bytes(fig)

    # Fig 2: Engineered Career Ratios by Attrition
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.2))
    for ax, col in zip(axes.flat, CAREER_RATIO_COLUMNS):
        stayed = df.loc[df["Attrition"] == 0, col]
        left = df.loc[df["Attrition"] == 1, col]
        series_list = [s for s in (stayed, left) if not s.empty]
        labels_list = [lbl for s, lbl in ((stayed, "Active (0)"), (left, "Left (1)")) if not s.empty]
        cols_list = [c for s, c in ((stayed, "#2b7bba"), (left, "#d9534f")) if not s.empty]
        if series_list:
            ax.hist(series_list, bins=16, density=True, label=labels_list, color=cols_list, alpha=0.78)
            ax.legend(fontsize=8)
        ax.set_title(f"{col} by Attrition Status", fontsize=9.5, fontweight="bold")
    plt.tight_layout()
    figs["fig2_eda_ratios.png"] = _fig_to_bytes(fig)

    # Fig 3: Correlation Matrix
    corr_cols = [
        c
        for c in [
            "Attrition", "JobLevel", "TotalWorkingYears", "YearsAtCompany",
            "YearsInCurrentRole", "YearsSinceLastPromotion", "YearsWithCurrManager",
            "TrainingTimesLastYear", "PromotionGapRatio", "RoleStagnationIndex",
            "TrainingIntensity", "ManagerStability",
        ]
        if c in df.columns
    ]
    corr = df[corr_cols].corr().fillna(0.0)
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr_cols)))
    ax.set_yticks(range(len(corr_cols)))
    ax.set_xticklabels(corr_cols, rotation=42, ha="right", fontsize=8)
    ax.set_yticklabels(corr_cols, fontsize=8)
    ax.set_title("Correlation Matrix: Tenure Variables & Engineered Ratios", fontsize=10.5, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.045)
    plt.tight_layout()
    figs["fig3_correlation_heatmap.png"] = _fig_to_bytes(fig)

    # Fig 4: Clustering Selection & 2D PCA Clusters
    k_df = meta["clustering"]["k_evaluation"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))
    ax1_r = ax1.twinx()
    ax1.plot(k_df["k"], k_df["inertia"], marker="o", color="#1f4e79")
    ax1_r.plot(k_df["k"], k_df["silhouette"], marker="s", color="#d9534f")
    ax1.axvline(meta["clustering"]["chosen_k"], linestyle="--", color="gray", linewidth=1)
    ax1.set_title("K-Means Selection: Elbow & Silhouette", fontsize=10, fontweight="bold")
    ax1.set_xlabel("Number of Clusters (k)")
    ax1.set_ylabel("Inertia", color="#1f4e79")
    ax1_r.set_ylabel("Silhouette Score", color="#d9534f")

    pal_cycle = ["#d9534f", "#f0ad4e", "#2ca02c", "#3b7ddd", "#7f8c8d", "#8e44ad"]
    for idx, (cname, grp) in enumerate(df.groupby("ClusterName")):
        color = pal_cycle[idx % len(pal_cycle)]
        inliers = grp[~grp["IsExtremeOutlier"]]
        outliers = grp[grp["IsExtremeOutlier"]]
        ax2.scatter(inliers["PC1"], inliers["PC2"], s=14, alpha=0.65, label=cname, color=color)
        if not outliers.empty:
            ax2.scatter(outliers["PC1"], outliers["PC2"], s=45, marker="*", edgecolor="black", linewidth=0.5, color=color)
    ax2.set_title("2D PCA Projection of Career Clusters (* = Outliers)", fontsize=10, fontweight="bold")
    ax2.set_xlabel("PC1")
    ax2.set_ylabel("PC2")
    ax2.legend(fontsize=7.5, loc="best")
    plt.tight_layout()
    figs["fig4_clustering_validation.png"] = _fig_to_bytes(fig)

    # Fig 5: Manager Continuity Tiers & Retention Suggested Actions
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.0))
    tier_df = meta["manager_stability"]["tier_summary"].dropna(subset=["Employees"])
    x = np.arange(len(tier_df))
    w = 0.28
    ax1.bar(x - w, tier_df["AttritionRate"] * 100, width=w, label="Attrition %", color="#d9534f")
    ax1.bar(x, tier_df["AvgPromotionGapRatio"] * 100, width=w, label="Prom. Gap %", color="#f0ad4e")
    ax1.bar(x + w, tier_df["AvgRoleStagnationIndex"] * 100, width=w, label="Role Stag. %", color="#3b7ddd")
    ax1.set_xticks(x)
    ax1.set_xticklabels([t.split(" ")[0] + "\n" + t.split(" ")[-1] for t in tier_df["ManagerStabilityTier"]], fontsize=8.5)
    ax1.set_title("Manager Stability Tier vs Attrition & Stagnation", fontsize=10, fontweight="bold")
    ax1.set_ylabel("Percentage (%)")
    if not tier_df.empty:
        ax1.legend(fontsize=8)

    elig_mask = df["RetentionEligible"]
    act_series = df.loc[elig_mask, "SuggestedAction"].value_counts() if elig_mask.any() else df["SuggestedAction"].value_counts()
    if not act_series.empty:
        act_series.plot(kind="barh", ax=ax2, color="#1f4e79")
        for p in ax2.patches:
            ax2.annotate(f"{int(p.get_width())}", (p.get_width() + 1, p.get_y() + p.get_height() / 2), va="center", fontsize=8)
    ax2.set_title(f"Suggested Interventions (Eligible n={int(elig_mask.sum())})", fontsize=10, fontweight="bold")
    ax2.set_xlabel("Employee Count")
    plt.tight_layout()
    figs["fig5_manager_and_retention.png"] = _fig_to_bytes(fig)

    # Fig 6: Career Bottleneck Drivers & Manager Tenure vs Career Growth
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.2))
    drv_raw = meta["attrition_model"].get("career_driver_coefficients", [])
    if drv_raw:
        drv_df = pd.DataFrame(drv_raw).sort_values("Coefficient", ascending=True)
        drv_cols = ["#d9534f" if v > 0.1 else ("#2ca02c" if v < -0.15 else "#7f8c8d") for v in drv_df["Coefficient"]]
        ax1.barh(drv_df["Feature"], drv_df["Coefficient"], color=drv_cols)
        ax1.axvline(0, color="#333333", linewidth=0.9)
    else:
        ax1.text(0.5, 0.5, "Insufficient class balance for LogReg coefficients", ha="center", va="center")
    ax1.set_title("Career Bottleneck Log-Odds in Attrition Model", fontsize=10, fontweight="bold")
    ax1.set_xlabel("Coefficient (positive = higher fitted exit odds)")
    ax1.tick_params(axis="y", labelsize=8)

    growth_df = meta["manager_stability"]["tenure_growth_summary"]
    gx = np.arange(len(growth_df))
    ax2_r = ax2.twinx()
    ax2.bar(gx, growth_df["AvgYearsSinceLastPromotion"], width=0.5, color="#f0ad4e")
    ax2_r.plot(gx, growth_df["AttritionRate"] * 100, color="#d9534f", marker="o", linewidth=2)
    ax2.set_xticks(gx)
    ax2.set_xticklabels(growth_df["ManagerTenureBand"], fontsize=8.5)
    ax2.set_title("Manager Tenure vs Promotion Wait & Attrition", fontsize=10, fontweight="bold")
    ax2.set_ylabel("Avg Years Since Last Promotion")
    ax2_r.set_ylabel("Attrition Rate (%)", color="#d9534f")
    plt.tight_layout()
    figs["fig6_career_bottlenecks.png"] = _fig_to_bytes(fig)

    return figs


def _tier_lookup(tier_df: pd.DataFrame, prefix: str) -> str:
    sub = tier_df[tier_df["ManagerStabilityTier"].astype(str).str.startswith(prefix)]
    if sub.empty:
        return "N/A"
    return f"{float(sub['AttritionRate'].iloc[0]) * 100:.1f}%"


def build_research_paper_doc(
    df: pd.DataFrame,
    meta: dict[str, Any],
    figs: dict[str, bytes],
) -> Document:
    """Build Research Paper Word document strictly from live dataset & pipeline outputs."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.8)
        sec.bottom_margin = Inches(0.8)
        sec.left_margin = Inches(0.85)
        sec.right_margin = Inches(0.85)

    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Calibri"
    style_normal.font.size = Pt(10.5)

    val = meta["validation"]
    out = meta["outliers"]
    cl = meta["clustering"]
    lr = meta["attrition_model"]
    roi = meta["retention_opportunity"]
    mgr = meta["manager_stability"]
    corrs = mgr["correlations"]
    cimp = meta["career_problem_impact"]
    cprof = cl["cluster_profiles"]
    k_df = cl["k_evaluation"]

    dataset_name = val["dataset_name"]
    cluster_summary_str = "; ".join(
        f"{r['ClusterName']} (n={int(r['Employees'])}, {r['Attrition']*100:.1f}% attrition)"
        for _, r in cprof.iterrows()
    )

    title = doc.add_heading(
        f"Career Progression and Promotion Gap Analysis for Retention Optimization ({dataset_name})",
        level=0,
    )
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    subtitle = doc.add_paragraph(
        "PROGTRACK Technical Research Report | Machine Learning & Workforce Analytics"
    )
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.runs[0].italic = True

    # Abstract
    doc.add_heading("Abstract", level=1)
    doc.add_paragraph(
        f"Traditional employee attrition models focus on predicting who might leave, offering limited "
        f"visibility into the underlying career bottlenecks driving disengagement. This study investigates "
        f"career progression friction across N = {val['n_rows']:,} employee records in {dataset_name} ({val['n_raw_columns']} raw columns; "
        f"{val['attrition_count']} departures, {val['attrition_rate']*100:.2f}% attrition). Four tenure-normalized "
        f"progression metrics—PromotionGapRatio, RoleStagnationIndex, TrainingIntensity, and ManagerStability—"
        f"were engineered using max(YearsAtCompany, 1). After flagging {out['n_outliers']} extreme late-career "
        f"outliers ({out['outlier_pct']*100:.2f}%), K-Means clustering (k = {cl['chosen_k']}, silhouette = "
        f"{cl['silhouette_inliers']:.4f}, Hierarchical Ward ARI = {cl['ari_vs_hierarchical']:.4f}) uncovered "
        f"{cl['chosen_k']} distinct career segments: {cluster_summary_str}. "
        f"Out-of-fold Logistic Regression achieved ROC-AUC = {lr['roc_auc_all']:.4f} (precision = {lr['precision_all']:.4f}, "
        f"recall = {lr['recall_all']:.4f}) as a flight-risk filter. Combining stagnation and risk metrics identified "
        f"{roi['eligible_employees']} active, retainable employees (mean Retention Opportunity Index = "
        f"{roi['mean_roi_eligible']:.2f}/100) for targeted Promotion Reviews, Role Rotations, Training, and Manager Check-ins. "
        f"Note that promotion frequency and role-change speed are cross-sectional estimates because the dataset contains no promotion history log."
    )

    # 1. Introduction
    doc.add_heading("1. Introduction", level=1)
    doc.add_paragraph(
        "Binary attrition prediction models flag employees after disengagement has already escalated, often "
        "treating symptoms (such as overtime or job dissatisfaction) without isolating structural career "
        "bottlenecks. Organizations lose both institutional knowledge and recruiting investment when capable "
        "contributors stall without timely promotions, role rotation, or manager continuity."
    )
    doc.add_paragraph(
        "The PROGTRACK framework shifts workforce analytics from reactive attrition prediction to proactive "
        "retention optimization by quantifying promotion delays, role stagnation, training deficits, "
        "and manager tenure continuity; clustering employees into data-driven career segments; and ranking "
        "current, engaged, stagnant contributors whose retention probability remains high if HR intervenes early."
    )

    # 2. Data Description & Quality Audit
    doc.add_heading("2. Data Description and Quality Audit", level=1)
    id_note = (
        f"a deterministic 1-based row index (EmployeeID 1 to {val['n_rows']:,}) was assigned"
        if val["employee_id_created_from_row"]
        else "existing EmployeeID values from the CSV were retained"
    )
    doc.add_paragraph(
        f"The dataset ({dataset_name}) comprises {val['n_rows']:,} deduplicated records across {val['n_raw_columns']} "
        f"source columns. Automated schema validation detected {len(val['missing_expected_columns'])} missing expected columns, "
        f"{len(val['extra_columns'])} extra columns, {val['missing_values_total']} missing cell values, and {val['duplicate_rows']} "
        f"duplicate rows. Identifier handling — {id_note}. Importantly, because the dataset provides only "
        f"cross-sectional tenure snapshots without historical promotion dates or role-transfer logs, promotion frequency "
        f"and role-change speed represent cross-sectional estimates rather than longitudinal event counts."
    )
    doc.add_paragraph(
        f"Preprocessing uses a shared ColumnTransformer factory (build_preprocessor) with median/mode SimpleImputer "
        f"and StandardScaler/OneHotEncoder across {len([c for c in NUMERIC_CAREER_COLUMNS if c in df.columns])} core numeric career features "
        f"and {len([c for c in CATEGORICAL_COLUMNS if c in df.columns])} categorical attributes. Using Tukey upper fences (Q3 + 1.5 x IQR) "
        f"on both TotalWorkingYears (> {out['total_working_years_fence']:.1f} years) and YearsAtCompany "
        f"(> {out['years_at_company_fence']:.1f} years), {out['n_outliers']} employees ({out['outlier_pct']*100:.2f}%) "
        f"were flagged as extreme late-career outliers, excluded from model fitting, and scored post-fit."
    )

    # 3. Exploratory Data Analysis
    doc.add_heading("3. Exploratory Data Analysis", level=1)
    dept_stats = df.groupby("Department")["Attrition"].agg(["count", "mean"]).sort_values("mean", ascending=False)
    dept_str = ", ".join(
        f"{d} at {r['mean']*100:.2f}% (n={int(r['count'])})"
        for d, r in dept_stats.iterrows()
    )
    ot_text = ""
    if "OverTime" in df.columns and {"Yes", "No"}.issubset(set(df["OverTime"].dropna().unique())):
        ot_stats = df.groupby("OverTime")["Attrition"].agg(["count", "mean"])
        ot_text = (
            f" Overtime exhibits a sharp attrition gap: {ot_stats.loc['Yes','mean']*100:.2f}% among overtime workers "
            f"(n={int(ot_stats.loc['Yes','count'])}) versus {ot_stats.loc['No','mean']*100:.2f}% among non-overtime workers "
            f"(n={int(ot_stats.loc['No','count'])})."
        )
    doc.add_paragraph(
        f"Overall workforce attrition is {val['attrition_rate']*100:.2f}% ({val['attrition_count']} departures). "
        f"Departmental attrition breaks down as {dept_str}.{ot_text}"
    )

    doc.add_picture(io.BytesIO(figs["fig1_eda_attrition.png"]), width=Inches(6.4))
    doc.add_paragraph("Figure 1: Attrition rates segmented by Department, Career Stage, and OverTime / Training Need.").runs[0].italic = True

    ratio_rows = []
    for col in CAREER_RATIO_COLUMNS:
        s = df[col]
        ratio_rows.append([
            col,
            f"{s.mean():.3f}",
            f"{s.std():.3f}",
            f"{s.quantile(0.25):.3f}",
            f"{s.median():.3f}",
            f"{s.quantile(0.75):.3f}",
            f"{s.max():.3f}",
        ])
    _add_styled_table(
        doc,
        ["Engineered Feature", "Mean", "Std", "25%", "Median", "75%", "Max"],
        ratio_rows,
    )
    doc.add_paragraph(f"Table 1: Summary statistics for engineered career progression ratios (N = {val['n_rows']:,}, denominator max(YearsAtCompany, 1)).").runs[0].italic = True

    doc.add_picture(io.BytesIO(figs["fig2_eda_ratios.png"]), width=Inches(5.8))
    doc.add_paragraph("Figure 2: Distributions of the four engineered progression ratios split by Attrition (0 = Active, 1 = Left).").runs[0].italic = True
    doc.add_picture(io.BytesIO(figs["fig3_correlation_heatmap.png"]), width=Inches(5.4))
    doc.add_paragraph("Figure 3: Correlation matrix linking raw career tenure features and engineered progression ratios.").runs[0].italic = True

    # 4. Methodology
    doc.add_heading("4. Methodology", level=1)
    zero_tenured = int((df["YearsAtCompany"] == 0).sum())
    doc.add_paragraph(
        f"1) Feature Engineering: Four ratios were computed with denominator max(YearsAtCompany, 1) to handle {zero_tenured} "
        f"employees with zero completed company years safely: PromotionGapRatio, RoleStagnationIndex, TrainingIntensity, "
        f"and ManagerStability. TrainingNeedScore (0–100) and ManagerStabilityImpact flag training deficits and manager transition "
        f"exposure. Teams are defined dynamically as {mgr['team_definition']} ({len(mgr['team_summary'])} teams)."
    )
    doc.add_paragraph(
        f"2) Career Path Clustering: K-Means clustering was fit on standardized PromotionGapRatio, RoleStagnationIndex, "
        f"TrainingIntensity, ManagerStability, and YearsAtCompany across {out['n_inliers']:,} inliers, strictly excluding "
        f"Attrition, Gender, Age, and MaritalStatus. Candidate values k = {int(k_df['k'].min())}..{int(k_df['k'].max())} were "
        f"compared using inertia and silhouette. The highest silhouette among k ≥ 3 is selected when feasible. Adjusted Rand measures agreement with Ward clustering."
    )
    doc.add_paragraph(
        f"3) Promotion Gap Score & OOF Attrition Filter: The Promotion Gap Score (0–100) weights PromotionGapRatio (40%), "
        f"RoleStagnationIndex (25%), Training Deficit (15%), and Cluster Stagnation Weight (20%), categorizing staff "
        f"as Low (<35), Medium (35–{meta['promotion_gap']['high_threshold']-1:.0f}), or High (>={meta['promotion_gap']['high_threshold']:.0f}). "
        f"Separately, {lr['n_splits_used']}-fold Stratified Out-of-Fold Logistic Regression generates AttritionRisk scores used strictly as a filter."
    )
    doc.add_paragraph(
        f"4) Retention Opportunity Index (0–100) & Action Rules: Active employees (Attrition = 0) with low predicted "
        f"risk (<{roi['risk_cutoff']:.2f}), reasonable engagement (>={roi['min_engagement']:.1f}/4.0), and clear stagnation "
        f"(PromotionGapScore >= {roi['stagnation_score_floor']:.0f} and YearsAtCompany >= 2) are scored as "
        f"100 * (0.30*(1 - AttritionRisk) + 0.30*EngagementNorm + 0.40*StagnationComponent); excluded records receive 0.0."
    )

    # 5. Results
    doc.add_heading("5. Results", level=1)
    chosen_k = cl["chosen_k"]
    k_min_inertia = float(k_df.loc[k_df["k"] == int(k_df["k"].min()), "inertia"].iloc[0])
    k_chosen_inertia = float(k_df.loc[k_df["k"] == chosen_k, "inertia"].iloc[0])
    doc.add_paragraph(
        f"Evaluating k = {int(k_df['k'].min())}..{int(k_df['k'].max())} selected k = {chosen_k} (inertia dropping from "
        f"{k_min_inertia:,.1f} at k={int(k_df['k'].min())} to {k_chosen_inertia:,.1f} at k={chosen_k}) with "
        f"inlier Silhouette = {cl['silhouette_inliers']:.4f} and Ward Hierarchical ARI = {cl['ari_vs_hierarchical']:.4f}."
    )
    doc.add_picture(io.BytesIO(figs["fig4_clustering_validation.png"]), width=Inches(6.3))
    doc.add_paragraph("Figure 4: K-Means elbow/silhouette selection curve (left) and 2D PCA cluster visualization (right).").runs[0].italic = True

    cprof_rows = []
    for _, r in cprof.iterrows():
        cprof_rows.append([
            r["ClusterName"],
            f"{int(r['Employees'])} ({r['SharePct']*100:.1f}%)",
            str(int(r["OutliersScored"])),
            f"{r['YearsAtCompany']:.2f}",
            f"{r['PromotionGapRatio']:.3f}",
            f"{r['RoleStagnationIndex']:.3f}",
            f"{r['TrainingIntensity']:.3f}",
            f"{r['ManagerStability']:.3f}",
            f"{r['Attrition']*100:.1f}%",
        ])
    _add_styled_table(
        doc,
        ["Cluster Name", "Count (Share)", "Outliers", "Yrs Co.", "PromGap", "RoleStag", "TrainInt", "MgrStab", "Attrition"],
        cprof_rows,
        font_size=8.5,
    )
    doc.add_paragraph(f"Table 2: Observed career cluster profiles across all {val['n_rows']:,} scored employees.").runs[0].italic = True

    cm = lr["confusion_matrix"]
    lvl_c = meta["promotion_gap"]["level_counts"]
    doc.add_paragraph(
        f"Out-of-fold Logistic Regression attained ROC-AUC = {lr['roc_auc_all']:.4f} across all {val['n_rows']:,} employees "
        f"({lr['roc_auc_inliers']:.4f} on non-outliers), with Precision = {lr['precision_all']:.4f} and Recall = "
        f"{lr['recall_all']:.4f} at the 0.50 cutoff (TP={cm['tp']}, FP={cm['fp']}, FN={cm['fn']}, TN={cm['tn']}). "
        f"Promotion Gap categorization classified {lvl_c.get('Low', 0)} employees as Low, "
        f"{lvl_c.get('Medium', 0)} as Medium, and {lvl_c.get('High', 0)} as High. "
        f"The Retention Opportunity Index identified {roi['eligible_employees']} retainable active employees with a mean "
        f"opportunity score of {roi['mean_roi_eligible']:.2f}/100."
    )

    doc.add_picture(io.BytesIO(figs["fig5_manager_and_retention.png"]), width=Inches(6.3))
    doc.add_paragraph(f"Figure 5: Manager continuity tiers vs attrition/stagnation (left) and recommended actions for the {roi['eligible_employees']} eligible employees (right).").runs[0].italic = True

    doc.add_picture(io.BytesIO(figs["fig6_career_bottlenecks.png"]), width=Inches(6.3))
    doc.add_paragraph("Figure 6: Standardized career-bottleneck coefficients in the OOF attrition model (left) and manager tenure vs promotion wait & attrition (right).").runs[0].italic = True

    ten_prom = cimp["tenured_over_2yrs"].loc[cimp["tenured_over_2yrs"]["Column"] == "PromotionGapRatio"].iloc[0]
    ten_trn = cimp["tenured_over_2yrs"].loc[cimp["tenured_over_2yrs"]["Column"] == "TrainingNeedScore"].iloc[0]
    st_counts = roi["status_counts"]
    doc.add_paragraph(
        f"Two-stage attrition bottleneck analysis confirms why cross-sectional averages require tenure stratification: "
        f"early-tenure staff (<=2 yrs, n={cimp['early_tenure_count']}) leave at {cimp['early_tenure_attrition']*100:.1f}% "
        f"under low manager continuity, whereas among tenured staff (>2 yrs, n={cimp['tenured_count']}, "
        f"attrition {cimp['tenured_attrition']*100:.1f}%), leavers show PromotionGapRatio {ten_prom['LeaverMean']:.3f} vs "
        f"{ten_prom['ActiveMean']:.3f} and TrainingNeedScore {ten_trn['LeaverMean']:.1f} vs {ten_trn['ActiveMean']:.1f}. "
        f"The Retention Screening Funnel separated {roi['eligible_employees']} Eligible Priority employees from "
        f"{st_counts.get('Excluded: Low Stagnation', 0)} low-stagnation, {st_counts.get('Excluded: High Flight Risk', 0)} "
        f"high flight-risk, {st_counts.get('Insufficient evidence', 0)} with insufficient evidence, {st_counts.get('Excluded: Low Engagement', 0)} low-engagement, and {st_counts.get('Exited (Attrition=1)', 0)} exited staff."
    )

    team_rows = []
    for _, t in mgr["team_summary"].head(6).iterrows():
        team_rows.append([
            str(t["Team"]),
            str(int(t["Headcount"])),
            f"{t['AttritionRate']*100:.1f}%",
            f"{t['AvgYearsAtCompany']:.2f}",
            f"{t['AvgPromotionGapRatio']:.3f}",
            f"{t['AvgRoleStagnationIndex']:.3f}",
            f"{t['AvgManagerStability']:.3f}",
        ])
    _add_styled_table(
        doc,
        ["Team", "Headcount", "Attrition", "Avg Yrs Co.", "PromGap", "RoleStag", "MgrStab"],
        team_rows,
        font_size=8.5,
    )
    doc.add_paragraph(f"Table 3: Top six teams ({mgr['team_definition']}) ranked by attrition rate.").runs[0].italic = True

    # 6. Key Insights (100% live computed)
    doc.add_heading("6. Key Insights", level=1)
    top_cl = cprof.iloc[0]
    bot_cl = cprof.iloc[-1]
    role_summary = (
        df.groupby("JobRole", as_index=False)
        .agg(
            Attrition=("Attrition", "mean"),
            HighGap=("PromotionGapLevel", lambda s: float((s == "High").mean())),
            RoleStag=("RoleStagnationIndex", "mean"),
        )
        .sort_values("Attrition", ascending=False)
    )
    top_role = role_summary.iloc[0]
    top_gap_role = role_summary.sort_values("HighGap", ascending=False).iloc[0]

    tier_df = mgr["tier_summary"]
    low_t = _tier_lookup(tier_df, "Low")
    mod_t = _tier_lookup(tier_df, "Moderate")
    high_t = _tier_lookup(tier_df, "High")

    insights = [
        ("Segmented Attrition Contrast:", f"{top_cl['ClusterName']} shows the highest attrition ({top_cl['Attrition']*100:.1f}%, PromGap {top_cl['PromotionGapRatio']:.3f}, MgrStab {top_cl['ManagerStability']:.3f}), compared to {bot_cl['Attrition']*100:.1f}% in {bot_cl['ClusterName']}."),
        ("Manager Continuity Dynamics:", f"Employees with Low manager continuity (<0.25) experience {low_t} attrition versus {mod_t} for Moderate (0.25–0.65) and {high_t} for High (>0.65), with ManagerStability correlated with role stagnation (Spearman r = {corrs['manager_stability_vs_role_stagnation_r']:.3f}) and promotion lag (r = {corrs['manager_stability_vs_promotion_gap_r']:.3f})."),
        ("Role-Level Stagnation Hotspots:", f"{top_role['JobRole']} records the highest attrition ({top_role['Attrition']*100:.1f}%), while {top_gap_role['JobRole']} exhibits the highest High Promotion Gap share ({top_gap_role['HighGap']*100:.1f}%, RoleStagnationIndex {top_gap_role['RoleStag']:.3f})."),
        ("Proactive Retention Pool:", f"Across {roi['active_employees']:,} active employees, {roi['eligible_employees']} ({roi['eligible_employees']/max(1, roi['active_employees'])*100:.1f}%) are engaged, low-flight-risk, yet clearly career-stalled (mean ROI {roi['mean_roi_eligible']:.2f}/100)."),
    ]
    for head, body in insights:
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(head + " ")
        r.bold = True
        p.add_run(body)

    # 7. Recommendations
    doc.add_heading("7. Recommendations", level=1)
    act_elig = df.loc[df["RetentionEligible"], "SuggestedAction"].value_counts().to_dict()
    act_all = meta["action_counts"]
    high_train_n = int((df["TrainingNeedLevel"] == "High").sum())
    recs = [
        f"Structured Promotion Reviews ({act_all.get('Promotion Review', 0)} total; {act_elig.get('Promotion Review', 0)} retention-eligible): Prioritize promotion and level audits for stalled contributors with solid performance ratings.",
        f"Planned Role Rotations ({act_all.get('Role Rotation', 0)} total; {act_elig.get('Role Rotation', 0)} retention-eligible): Introduce lateral project rotations for staff with RoleStagnationIndex >= 0.65.",
        f"Transition & Onboarding Manager Check-ins ({act_all.get('Manager Check-in', 0)} total; {act_elig.get('Manager Check-in', 0)} retention-eligible): Stabilize mentorship where ManagerStability is <0.25.",
        f"Targeted Upskilling & Training ({act_all.get('Training', 0)} total; {act_elig.get('Training', 0)} retention-eligible): Allocate training budgets to the {high_train_n} employees flagged with High Training Need.",
    ]
    for rec in recs:
        doc.add_paragraph(rec, style="List Bullet")

    # 8. Limitations
    doc.add_heading("8. Limitations", level=1)
    lims = [
        "Case-study provenance is unverified. Scores describe historical associations, with no prospective validation. Cross-Sectional Tenure Estimates: Because the dataset lacks a historical promotion log or role-transfer timestamps, promotion frequency and role-change speed are cross-sectional estimates derived from current tenure ratios.",
        f"Team Definition Scope: Current team groupings rely on {mgr['team_definition']}.",
        f"Observational Scope & Base Rate: Cross-sectional relationships cannot prove strict causality; with a {val['attrition_rate']*100:.2f}% attrition base rate, OOF Logistic Regression at cutoff 0.50 yields Precision = {lr['precision_all']:.4f} and Recall = {lr['recall_all']:.4f}.",
    ]
    for lim in lims:
        doc.add_paragraph(lim, style="List Bullet")

    # 9. Conclusion
    doc.add_heading("9. Conclusion", level=1)
    doc.add_paragraph(
        f"By integrating interpretable progression ratios, validated K-Means career clustering (k = {cl['chosen_k']}, "
        f"ARI = {cl['ari_vs_hierarchical']:.4f}), and out-of-fold risk filtering (ROC-AUC = {lr['roc_auc_all']:.4f}), "
        f"PROGTRACK bridges predictive modeling and actionable talent management—enabling HR leaders on {dataset_name} "
        f"to engage {roi['eligible_employees']} retainable, career-stalled contributors proactively."
    )
    return doc


def build_executive_summary_doc(
    df: pd.DataFrame,
    meta: dict[str, Any],
    figs: dict[str, bytes],
) -> Document:
    """Build a balanced 2-page plain-language Executive Summary .docx from live outputs."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.65)
        sec.bottom_margin = Inches(0.65)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)

    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Calibri"
    style_normal.font.size = Pt(10)
    style_normal.paragraph_format.space_after = Pt(4)
    style_normal.paragraph_format.line_spacing = 1.12

    val = meta["validation"]
    out = meta["outliers"]
    cl = meta["clustering"]
    lr = meta["attrition_model"]
    roi = meta["retention_opportunity"]
    mgr = meta["manager_stability"]
    cprof = cl["cluster_profiles"]
    act_elig = df.loc[df["RetentionEligible"], "SuggestedAction"].value_counts().to_dict()
    act_all = meta["action_counts"]

    dataset_name = val["dataset_name"]

    h = doc.add_heading("Executive Summary: Workforce Retention & Career Mobility", level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in h.runs:
        r.font.size = Pt(15.5)

    sub = doc.add_paragraph(
        f"Plain-Language Policy Brief on {dataset_name} Workforce Progression (N = {val['n_rows']:,} Employees)"
    )
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.runs[0].italic = True
    sub.runs[0].font.size = Pt(9.5)

    def add_sec_title(text: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(11.5)
        r.font.color.rgb = RGBColor(31, 78, 121)

    add_sec_title("1. Purpose: Moving Beyond Guesswork to Root-Cause Retention")
    doc.add_paragraph(
        f"Standard turnover models only flag who may resign, often after disengagement is already severe. "
        f"This brief examines {val['n_rows']:,} employee records from {dataset_name} ({val['attrition_count']} "
        f"departures, {val['attrition_rate']*100:.1f}% attrition) to explain which structural career barriers—"
        f"delayed promotions, prolonged time in the same role, insufficient training, and unstable manager "
        f"continuity—push workers out, helping workforce planners design preventive retention programs."
    )

    add_sec_title("2. Workforce Segments Identified from Career Progression Patterns")
    doc.add_paragraph(
        f"Before fitting models, {out['n_outliers']} long-tenured late-career outliers "
        f"({out['outlier_pct']*100:.1f}%, >{out['total_working_years_fence']:.1f} total working years and >{out['years_at_company_fence']:.1f} years at company) were held out "
        f"from training so extreme tenures would not skew group boundaries, then scored afterward. Clustering on career "
        f"progression metrics alone (excluding gender, age, marital status, and attrition) found {cl['chosen_k']} segments "
        f"(Ward validation ARI = {cl['ari_vs_hierarchical']:.3f}):"
    )

    exec_rows = []
    for _, cr in cprof.iterrows():
        cname = str(cr["ClusterName"])
        summary_desc = (
            f"PromGap {cr['PromotionGapRatio']:.2f}, RoleStag {cr['RoleStagnationIndex']:.2f}, "
            f"MgrStab {cr['ManagerStability']:.2f}"
        )
        exec_rows.append([
            cname,
            f"{int(cr['Employees'])} ({cr['SharePct']*100:.1f}%)",
            f"{cr['YearsAtCompany']:.2f} yrs",
            f"{cr['Attrition']*100:.1f}%",
            summary_desc,
        ])
    _add_styled_table(
        doc,
        ["Career Group", "Employees", "Avg Tenure", "Attrition", "Observed Progression Profile"],
        exec_rows,
        font_size=8.8,
    )

    add_sec_title("3. Key Workforce Signals Requiring Policy Attention")
    top_cl = cprof.iloc[0]
    bot_cl = cprof.iloc[-1]
    tier_df = mgr["tier_summary"]
    low_t = _tier_lookup(tier_df, "Low")
    mod_t = _tier_lookup(tier_df, "Moderate")
    top_dept = df.groupby("Department")["Attrition"].mean().sort_values(ascending=False)
    top_role = df.groupby("JobRole")["Attrition"].mean().sort_values(ascending=False)

    bullets = [
        f"Segmented Turnover Risk: {top_cl['ClusterName']} exits at {top_cl['Attrition']*100:.1f}% compared to {bot_cl['Attrition']*100:.1f}% in {bot_cl['ClusterName']}.",
        f"Manager Continuity Is a Double-Edged Lever: Low manager stability (<0.25) shows {low_t} attrition versus {mod_t} under moderate continuity (0.25–0.65), while prolonged same-manager tenure (>0.65) correlates with slower role mobility (r = {mgr['correlations']['manager_stability_vs_role_stagnation_r']:.3f}).",
        f"Department & Role Concentration: {top_dept.index[0]} shows {top_dept.iloc[0]*100:.1f}% attrition, led by {top_role.index[0]} at {top_role.iloc[0]*100:.1f}%.",
    ]
    if "OverTime" in df.columns and {"Yes", "No"}.issubset(set(df["OverTime"].dropna().unique())):
        ot_s = df.groupby("OverTime")["Attrition"].mean()
        bullets.append(
            f"Overtime Workload Impact: Employees working overtime depart at {ot_s.loc['Yes']*100:.1f}% versus {ot_s.loc['No']*100:.1f}% among non-overtime staff."
        )
    for b in bullets:
        p = doc.add_paragraph(b, style="List Bullet")
        p.paragraph_format.space_after = Pt(3)

    doc.add_page_break()

    add_sec_title("4. Proactive Retention Opportunity & Targeted Interventions")
    doc.add_paragraph(
        f"Using a historical attrition screen ({lr['n_splits_used']}-fold Logistic Regression, ROC-AUC = {lr['roc_auc_all']:.3f}) "
        f"strictly as a filter, we isolated {roi['eligible_employees']} active employees ({roi['eligible_employees']/max(1, roi['active_employees'])*100:.1f}% "
        f"of active staff) who are reasonably engaged (>={roi['min_engagement']:.1f}/4.0) and low-risk (<{roi['risk_cutoff']*100:.0f}% predicted probability) "
        f"yet clearly career-stalled (mean Retention Opportunity Index = {roi['mean_roi_eligible']:.1f}/100)."
    )

    doc.add_picture(io.BytesIO(figs["fig5_manager_and_retention.png"]), width=Inches(6.2))
    cap = doc.add_paragraph(
        f"Figure: Manager continuity vs turnover & stagnation (left) and recommended actions for {roi['eligible_employees']} retainable workers (right)."
    )
    cap.runs[0].italic = True
    cap.runs[0].font.size = Pt(8.5)

    action_rows = [
        ["Promotion Review", str(act_elig.get("Promotion Review", 0)), str(act_all.get("Promotion Review", 0)), "Delayed advancement despite solid performance ratings."],
        ["Role Rotation", str(act_elig.get("Role Rotation", 0)), str(act_all.get("Role Rotation", 0)), "Extended tenure in one role (RoleStagnationIndex >= 0.65)."],
        ["Training", str(act_elig.get("Training", 0)), str(act_all.get("Training", 0)), "Scarce recent training or High Training Need score."],
        ["Manager Check-in", str(act_elig.get("Manager Check-in", 0)), str(act_all.get("Manager Check-in", 0)), "Low manager continuity (<0.25) or weak relationship score."],
    ]
    _add_styled_table(
        doc,
        ["Recommended Action", "Retention-Eligible", "All Staff", "Trigger & Workforce Rationale"],
        action_rows,
        font_size=8.8,
    )

    add_sec_title("5. Transparency, Data Scope & Next Steps for Stakeholders")
    id_phrase = "1-based row numbers serve as identifiers" if val["employee_id_created_from_row"] else "source EmployeeIDs identify records"
    doc.add_paragraph(
        f"Case-study data provenance is unverified. Scores describe historical associations and cannot predict a specific future exit. Here, {id_phrase}. Teams are grouped by "
        f"{mgr['team_definition']}. Because no historical promotion log exists, promotion frequency and role-change "
        f"speed are cross-sectional estimates derived from tenure ratios. Pairing structured promotion audits, lateral "
        f"rotations, and early manager check-ins provides an auditable blueprint for improving workforce retention."
    )
    return doc


def generate_reports_bytes(df: pd.DataFrame, meta: dict[str, Any]) -> dict[str, bytes]:
    """Generate both Word documents in memory for live Streamlit downloads."""
    figs = generate_figure_bytes(df, meta)
    paper_doc = build_research_paper_doc(df, meta, figs)
    exec_doc = build_executive_summary_doc(df, meta, figs)

    out: dict[str, bytes] = {}
    for name, d in [
        ("research_paper.docx", paper_doc),
        ("executive_summary.docx", exec_doc),
    ]:
        b = io.BytesIO()
        d.save(b)
        b.seek(0)
        out[name] = b.getvalue()
    return out


def save_reports(
    df: pd.DataFrame,
    meta: dict[str, Any],
    output_dir: Path = DEFAULT_REPORTS_DIR,
) -> tuple[Path, Path, list[Path]]:
    """Save figures and both .docx deliverables to reports/."""
    fig_dir = output_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    figs = generate_figure_bytes(df, meta)

    saved_figs: list[Path] = []
    for fname, raw in figs.items():
        fp = fig_dir / fname
        fp.write_bytes(raw)
        saved_figs.append(fp)

    paper_path = output_dir / "Career_Progression_Research_Paper.docx"
    exec_path = output_dir / "Executive_Summary_Government_Stakeholders.docx"

    build_research_paper_doc(df, meta, figs).save(paper_path)
    build_executive_summary_doc(df, meta, figs).save(exec_path)
    return paper_path, exec_path, saved_figs


if __name__ == "__main__":
    df_out, meta_out = run_full_pipeline()
    paper_p, exec_p, fig_paths = save_reports(df_out, meta_out)
    print("Saved figures:", [p.name for p in fig_paths])
    print("Saved Research Paper:", paper_p)
    print("Saved Executive Summary:", exec_p)
