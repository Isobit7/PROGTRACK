"""PROGTRACK: Dataset-Agnostic Career Progression & Promotion Gap Streamlit Dashboard."""

from __future__ import annotations

import hashlib
import html
import io

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.features import (
    CAREER_STAGE_ORDER,
    compute_career_problem_impact,
    compute_manager_stability_summary,
)
from src.preprocess import DATA_DIR, discover_csv_files
from src.reporting import generate_reports_bytes
from src.scoring import (
    assign_suggested_actions,
    classify_promotion_gap,
    compute_retention_opportunity_index,
    run_full_pipeline,
)

st.set_page_config(
    page_title="PROGTRACK · Career Progression & Retention",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Dark Graphite Instrumentation Palette (unslop tokens)
BG_DEEP = "#0f0f10"
BG_CANVAS = "#141415"
BG_CARD = "#19191b"
BG_RAISED = "#232325"
TEXT_PRIMARY = "#ededed"
TEXT_SECONDARY = "#a1a1a6"
TEXT_MUTED = "#85858b"
HAIRLINE = "rgba(237, 237, 237, 0.08)"
GRID_LINE = "rgba(237, 237, 237, 0.06)"

ACCENT_EMBER = "#e05a36"
SEMANTIC_GREEN = "#4cc38a"
SEMANTIC_RED = "#e5484d"
NEUTRAL_MID = "#71717a"
NEUTRAL_DIM = "#52525b"
NEUTRAL_LIGHT = "#a1a1aa"

FALLBACK_CLUSTER_PALETTE = [ACCENT_EMBER, SEMANTIC_RED, SEMANTIC_GREEN, NEUTRAL_LIGHT, NEUTRAL_MID, NEUTRAL_DIM]
PLOTLY_CONFIG = {"displayModeBar": False}

PAGES = [
    "Career Path Clustering",
    "Promotion Gap Monitor",
    "Retention Opportunity",
    "Managerial Insights",
]


def build_cluster_color_map(cluster_df: pd.DataFrame) -> dict[str, str]:
    """Assign cluster colors dynamically from each cluster's observed traits."""
    color_map: dict[str, str] = {}
    used: set[str] = set()
    ordered = cluster_df.sort_values("AttritionPct", ascending=False) if "AttritionPct" in cluster_df.columns else cluster_df

    for idx, (_, row) in enumerate(ordered.iterrows()):
        cname = str(row["ClusterName"])
        lower = cname.lower()
        if ("stalled" in lower or "high-risk" in lower or "stagnation" in lower) and ACCENT_EMBER not in used:
            col = ACCENT_EMBER
        elif ("early" in lower or "elevated" in lower) and SEMANTIC_RED not in used:
            col = SEMANTIC_RED
        elif ("steady" in lower or "fast-track" in lower or "stable" in lower) and SEMANTIC_GREEN not in used:
            col = SEMANTIC_GREEN
        elif ("senior" in lower or "veteran" in lower) and NEUTRAL_LIGHT not in used:
            col = NEUTRAL_LIGHT
        else:
            remaining = [c for c in FALLBACK_CLUSTER_PALETTE if c not in used]
            col = remaining[0] if remaining else FALLBACK_CLUSTER_PALETTE[idx % len(FALLBACK_CLUSTER_PALETTE)]
        used.add(col)
        color_map[cname] = col
    return color_map


def inject_design_system() -> None:
    """Apply Graphite surface hierarchy, 4px spacing scale, typography, and card styling."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap');

        :root {
            --bg-deep: #0f0f10;
            --bg-canvas: #141415;
            --bg-card: #19191b;
            --bg-raised: #232325;
            --text-primary: #ededed;
            --text-secondary: #a1a1a6;
            --text-muted: #85858b;
            --hairline: rgba(237, 237, 237, 0.08);
            --hairline-strong: rgba(237, 237, 237, 0.14);
            --accent: #e05a36;
            --green: #4cc38a;
            --red: #e5484d;
        }

        html, body, [class*="css"], .stApp {
            font-family: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            background-color: var(--bg-canvas);
            color: var(--text-primary);
            font-variant-numeric: tabular-nums;
        }

        .main .block-container {
            max-width: 1480px;
            padding: 24px 32px 40px 32px;
        }

        section[data-testid="stSidebar"] {
            background-color: var(--bg-deep);
            border-right: 1px solid var(--hairline);
            width: 272px !important;
        }
        section[data-testid="stSidebar"] > div {
            padding: 20px 16px 24px 16px;
        }
        section[data-testid="stSidebar"] [data-testid="stRadio"] label {
            padding: 8px 12px;
            border-radius: 8px;
            margin-bottom: 4px;
            border: 1px solid transparent;
            transition: background-color 150ms cubic-bezier(0.22, 1, 0.36, 1), border-color 150ms cubic-bezier(0.22, 1, 0.36, 1);
        }
        section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
            background-color: rgba(255, 255, 255, 0.03);
        }
        section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
            background-color: var(--bg-raised);
            border-color: var(--hairline-strong);
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
        }

        h1, h2, h3 {
            font-family: 'IBM Plex Sans', sans-serif !important;
            font-weight: 500 !important;
            color: var(--text-primary) !important;
            letter-spacing: -0.01em;
        }

        .pt-brand {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 4px 4px 16px 4px;
            border-bottom: 1px solid var(--hairline);
            margin-bottom: 16px;
        }
        .pt-brand-name {
            font-size: 15px;
            font-weight: 600;
            letter-spacing: 0.02em;
            color: var(--text-primary);
            line-height: 1.2;
        }
        .pt-brand-sub {
            font-size: 12px;
            color: var(--text-muted);
            line-height: 1.3;
        }

        .pt-nav-label {
            font-size: 12px;
            color: var(--text-muted);
            font-weight: 500;
            margin: 16px 0 8px 4px;
        }

        .pt-page-head {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 16px;
            padding-bottom: 16px;
            border-bottom: 1px solid var(--hairline);
            margin-bottom: 20px;
        }
        .pt-page-kicker {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 12px;
            color: var(--text-secondary);
            margin-bottom: 4px;
        }
        .pt-rung-dot {
            width: 8px;
            height: 8px;
            border-radius: 2px;
            background-color: var(--accent);
            display: inline-block;
        }
        .pt-page-title {
            font-size: 28px;
            font-weight: 500;
            line-height: 1.15;
            color: var(--text-primary);
            margin: 0;
        }
        .pt-page-meta {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 12px;
            color: var(--text-muted);
            text-align: right;
            white-space: nowrap;
        }

        .pt-kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }
        .pt-kpi-card {
            background-color: var(--bg-card);
            border: 1px solid var(--hairline);
            border-radius: 12px;
            padding: 16px 20px;
        }
        .pt-kpi-label {
            font-size: 12px;
            color: var(--text-secondary);
            margin-bottom: 8px;
        }
        .pt-kpi-value {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 28px;
            font-weight: 500;
            line-height: 1.05;
            color: var(--text-primary);
            font-variant-numeric: tabular-nums;
            margin-bottom: 8px;
        }
        .pt-kpi-delta {
            font-size: 12px;
            color: var(--text-muted);
            font-variant-numeric: tabular-nums;
        }
        .pt-kpi-delta.accent { color: var(--accent); }
        .pt-kpi-delta.good { color: var(--green); }
        .pt-kpi-delta.bad { color: var(--red); }

        .pt-panel {
            background-color: var(--bg-card);
            border: 1px solid var(--hairline);
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 16px;
        }
        .pt-panel-title {
            font-size: 14px;
            font-weight: 500;
            color: var(--text-primary);
            margin-bottom: 4px;
        }
        .pt-panel-sub {
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 16px;
        }
        .pt-ledger-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 10px 0;
            border-top: 1px solid var(--hairline);
        }
        .pt-ledger-row:first-of-type {
            border-top: none;
            padding-top: 2px;
        }
        .pt-ledger-left {
            display: flex;
            align-items: center;
            gap: 8px;
            min-width: 0;
        }
        .pt-swatch {
            width: 8px;
            height: 8px;
            border-radius: 2px;
            flex-shrink: 0;
        }
        .pt-ledger-name {
            font-size: 13px;
            font-weight: 500;
            color: var(--text-primary);
        }
        .pt-ledger-note {
            font-size: 12px;
            color: var(--text-muted);
        }
        .pt-ledger-nums {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 12px;
            color: var(--text-secondary);
            text-align: right;
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
        }
        .pt-bar-track {
            height: 4px;
            width: 100%;
            background-color: rgba(237, 237, 237, 0.08);
            border-radius: 2px;
            margin-top: 6px;
            overflow: hidden;
        }
        .pt-bar-fill {
            height: 100%;
            border-radius: 2px;
        }

        .pt-note-strip {
            background-color: var(--bg-card);
            border: 1px solid var(--hairline);
            border-left: 4px solid var(--accent);
            border-radius: 8px;
            padding: 12px 16px;
            font-size: 13px;
            color: var(--text-secondary);
            margin-bottom: 20px;
            line-height: 1.45;
        }

        .pt-inspector-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 12px;
            margin-top: 12px;
            margin-bottom: 12px;
        }
        .pt-mini-stat {
            background-color: var(--bg-raised);
            border: 1px solid var(--hairline);
            border-radius: 8px;
            padding: 10px 12px;
        }
        .pt-mini-k {
            font-size: 11px;
            color: var(--text-muted);
            margin-bottom: 4px;
        }
        .pt-mini-v {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 16px;
            font-weight: 500;
            color: var(--text-primary);
        }

        .pt-sidebar-meta {
            background-color: var(--bg-card);
            border: 1px solid var(--hairline);
            border-radius: 8px;
            padding: 12px;
            margin-top: 16px;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 12px;
            color: var(--text-secondary);
            line-height: 1.55;
        }

        div[data-testid="stDownloadButton"] button {
            background-color: var(--bg-raised);
            color: var(--text-primary);
            border: 1px solid var(--hairline-strong);
            border-radius: 8px;
            padding: 8px 16px;
            font-size: 13px;
            font-weight: 500;
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
            transition: background-color 150ms cubic-bezier(0.22, 1, 0.36, 1), border-color 150ms cubic-bezier(0.22, 1, 0.36, 1);
        }
        div[data-testid="stDownloadButton"] button:hover {
            background-color: var(--accent);
            border-color: var(--accent);
            color: #ffffff;
        }

        #MainMenu { visibility: hidden; }
        footer { visibility: hidden; }

        @media (max-width: 960px) {
            .pt-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .pt-inspector-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .pt-page-head { flex-direction: column; align-items: flex-start; }
            .pt-page-meta { text-align: left; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_plotly(fig: go.Figure, height: int = 340, show_legend: bool = True) -> go.Figure:
    """Apply consistent quiet dark graphite styling and mono tabular ticks to Plotly figures."""
    fig.update_layout(
        height=height,
        paper_bgcolor=BG_CARD,
        plot_bgcolor=BG_CARD,
        font=dict(family="IBM Plex Sans, sans-serif", size=12, color=TEXT_SECONDARY),
        title=dict(
            font=dict(family="IBM Plex Sans, sans-serif", size=14, color=TEXT_PRIMARY),
            x=0.02,
            xanchor="left",
            y=0.95,
        ),
        margin=dict(l=48, r=20, t=48, b=40),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=11, color=TEXT_SECONDARY),
            bgcolor="rgba(0,0,0,0)",
        ),
        hoverlabel=dict(
            bgcolor=BG_RAISED,
            bordercolor=HAIRLINE,
            font=dict(family="IBM Plex Mono, monospace", size=12, color=TEXT_PRIMARY),
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor=HAIRLINE,
        tickfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_MUTED),
        title_font=dict(size=12, color=TEXT_SECONDARY),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=GRID_LINE,
        zeroline=False,
        linecolor=HAIRLINE,
        tickfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_MUTED),
        title_font=dict(size=12, color=TEXT_SECONDARY),
    )
    return fig


def render_kpi_row(cards: list[tuple[str, str, str, str]]) -> None:
    """Render 4 unified KPI cards: (label, value, comparison_text, tone_class)."""
    items_html = []
    for label, value, delta, tone in cards:
        tone_cls = f" {tone}" if tone else ""
        items_html.append(
            f'<div class="pt-kpi-card">'
            f'<div class="pt-kpi-label">{html.escape(label)}</div>'
            f'<div class="pt-kpi-value">{html.escape(value)}</div>'
            f'<div class="pt-kpi-delta{tone_cls}">{html.escape(delta)}</div>'
            f"</div>"
        )
    st.markdown(f'<div class="pt-kpi-grid">{"".join(items_html)}</div>', unsafe_allow_html=True)


def render_page_header(kicker: str, title: str, right_meta: str) -> None:
    """Render clean editorial page header with signature career-rung dot."""
    st.markdown(
        f'<div class="pt-page-head">'
        f'<div>'
        f'<div class="pt-page-kicker"><span class="pt-rung-dot"></span>{html.escape(kicker)}</div>'
        f'<h1 class="pt-page-title">{html.escape(title)}</h1>'
        f"</div>"
        f'<div class="pt-page-meta">{html.escape(right_meta)}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def render_ledger_panel(title: str, subtitle: str, rows: list[dict]) -> None:
    """Render a compact ranked ledger with progress tracks inside a card surface."""
    parts = [
        '<div class="pt-panel">',
        f'<div class="pt-panel-title">{html.escape(title)}</div>',
        f'<div class="pt-panel-sub">{html.escape(subtitle)}</div>',
    ]
    for r in rows:
        pct = max(0.0, min(100.0, float(r.get("bar_pct", 0.0))))
        color = r.get("color", NEUTRAL_MID)
        note = r.get("note", "")
        note_html = f'<div class="pt-ledger-note">{html.escape(note)}</div>' if note else ""
        parts.append(
            '<div class="pt-ledger-row">'
            '<div style="flex:1;min-width:0;">'
            '<div class="pt-ledger-left">'
            f'<span class="pt-swatch" style="background:{color};"></span>'
            f'<span class="pt-ledger-name">{html.escape(str(r["name"]))}</span>'
            "</div>"
            f"{note_html}"
            '<div class="pt-bar-track">'
            f'<div class="pt-bar-fill" style="width:{pct:.1f}%;background:{color};"></div>'
            "</div>"
            "</div>"
            f'<div class="pt-ledger-nums">{html.escape(str(r["value"]))}</div>'
            "</div>"
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


@st.cache_data(show_spinner="Running career progression pipeline...")
def load_pipeline_cached(
    file_bytes: bytes | None,
    file_path_str: str | None,
    dataset_label: str,
    content_hash: str,
) -> tuple[pd.DataFrame, dict]:
    """Load and cache pipeline outputs keyed by content hash or file path."""
    _ = content_hash
    if file_bytes is not None:
        return run_full_pipeline(io.BytesIO(file_bytes), dataset_name=dataset_label)
    return run_full_pipeline(file_path_str, dataset_name=dataset_label)


def render_sidebar_source_and_nav() -> tuple[pd.DataFrame | None, dict | None, str]:
    """Render sidebar branding, dataset picker/uploader, and page navigation."""
    csv_files = discover_csv_files(DATA_DIR)
    csv_map = {p.name: p for p in csv_files}

    uploaded = st.sidebar.file_uploader(
        "Upload HR CSV (optional)",
        type=["csv"],
        help="Analyze any compatible HR progression CSV or pick one from data/",
    )

    selected_name = None
    if csv_map:
        options = list(csv_map.keys())
        default_idx = options.index("Palo Alto Networks.csv") if "Palo Alto Networks.csv" in options else 0
        selected_name = st.sidebar.selectbox("Dataset in data/", options=options, index=default_idx)

    if uploaded is not None:
        raw_bytes = uploaded.getvalue()
        content_hash = hashlib.md5(raw_bytes).hexdigest()
        dataset_label = uploaded.name.rsplit(".", 1)[0]
        file_path_str = None
    elif selected_name is not None:
        p = csv_map[selected_name]
        raw_bytes = None
        content_hash = f"{p}:{p.stat().st_mtime_ns}"
        dataset_label = p.stem
        file_path_str = str(p)
    else:
        st.sidebar.error("No CSV found in data/. Please upload an HR CSV above.")
        return None, None, PAGES[0]

    st.sidebar.markdown(
        f"""
        <div class="pt-brand">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="3" y="15" width="4" height="6" rx="1" stroke="#85858b" stroke-width="1.5"/>
            <rect x="10" y="10" width="4" height="11" rx="1" stroke="#85858b" stroke-width="1.5"/>
            <rect x="17" y="4" width="4" height="17" rx="1" fill="#e05a36"/>
          </svg>
          <div>
            <div class="pt-brand-name">PROGTRACK</div>
            <div class="pt-brand-sub">{html.escape(dataset_label)} · Mobility</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.markdown('<div class="pt-nav-label">Navigation</div>', unsafe_allow_html=True)
    page = st.sidebar.radio("Navigation", options=PAGES, label_visibility="collapsed")

    try:
        df, meta = load_pipeline_cached(raw_bytes, file_path_str, dataset_label, content_hash)
    except Exception as exc:
        st.error(f"Could not process CSV '{dataset_label}': {exc}")
        return None, None, page

    return df, meta, page


def _reset_filter_state() -> None:
    """Clear sidebar filter keys so widgets restore defaults cleanly."""
    for key in ("flt_dept", "flt_role", "flt_stage", "flt_gap_thresh", "flt_risk_cutoff", "p1_search", "p2_search"):
        st.session_state.pop(key, None)


def apply_sidebar_filters(df: pd.DataFrame) -> tuple[pd.DataFrame, float, dict]:
    """Render dynamic cohort filters and re-score slider-dependent outputs."""
    st.sidebar.markdown('<div class="pt-nav-label">Cohort Filters</div>', unsafe_allow_html=True)

    departments = sorted(df["Department"].astype(str).unique().tolist())
    selected_depts = st.sidebar.multiselect("Department", options=departments, default=departments, key="flt_dept")
    if not selected_depts:
        selected_depts = departments

    available_roles = sorted(
        df.loc[df["Department"].astype(str).isin(selected_depts), "JobRole"].astype(str).unique().tolist()
    )
    selected_roles = st.sidebar.multiselect("Job Role", options=available_roles, default=available_roles, key="flt_role")
    if not selected_roles:
        selected_roles = available_roles

    available_stages = [s for s in CAREER_STAGE_ORDER if s in df["CareerStage"].unique().tolist()]
    if not available_stages:
        available_stages = sorted(df["CareerStage"].unique().tolist())
    selected_stages = st.sidebar.multiselect(
        "Career Stage (Total Working Years)",
        options=available_stages,
        default=available_stages,
        key="flt_stage",
    )
    if not selected_stages:
        selected_stages = available_stages

    gap_threshold = float(
        st.sidebar.slider(
            "High Promotion Gap Threshold",
            min_value=50,
            max_value=85,
            value=65,
            step=5,
            key="flt_gap_thresh",
            help="Dynamically updates High Promotion Gap classification, Retention Eligibility floor, and Suggested Actions",
        )
    )

    st.sidebar.button("Reset Filters", on_click=_reset_filter_state, width="stretch")

    filtered = df[
        df["Department"].astype(str).isin(selected_depts)
        & df["JobRole"].astype(str).isin(selected_roles)
        & df["CareerStage"].isin(selected_stages)
    ].copy()

    filtered["PromotionGapLevel"] = classify_promotion_gap(
        filtered["PromotionGapScore"], high_threshold=gap_threshold
    )
    filtered, live_roi_meta = compute_retention_opportunity_index(
        filtered, high_gap_threshold=gap_threshold
    )
    filtered = assign_suggested_actions(filtered, high_gap_threshold=gap_threshold)

    st.sidebar.markdown(
        f'<div class="pt-sidebar-meta">'
        f"Active view: {len(filtered):,} / {len(df):,} staff<br>"
        f"Flagged outliers: {int(filtered['IsExtremeOutlier'].sum())} scored post-fit<br>"
        f"High-gap cutoff: {gap_threshold:.0f} · ROI floor {live_roi_meta['stagnation_score_floor']:.0f}"
        f"</div>",
        unsafe_allow_html=True,
    )
    return filtered, gap_threshold, live_roi_meta


def render_sidebar_reports(df: pd.DataFrame, meta: dict) -> None:
    """Allow on-demand generation and download of live .docx reports for any dataset."""
    dname = meta["validation"]["dataset_name"]
    cache_key = f"docx_bytes::{dname}::{len(df)}"
    with st.sidebar.expander("Word Reports (.docx)", expanded=False):
        st.caption("Build live Research Paper & 2-page Executive Summary for the active dataset.")
        if st.button("Generate Word Reports", key="btn_gen_docx", width="stretch"):
            with st.spinner("Generating .docx reports..."):
                st.session_state[cache_key] = generate_reports_bytes(df, meta)
        if cache_key in st.session_state:
            docs = st.session_state[cache_key]
            safe_slug = dname.replace(" ", "_")
            st.download_button(
                label="Download Research Paper (.docx)",
                data=docs["research_paper.docx"],
                file_name=f"{safe_slug}_Research_Paper.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                width="stretch",
            )
            st.download_button(
                label="Download Executive Summary (.docx)",
                data=docs["executive_summary.docx"],
                file_name=f"{safe_slug}_Executive_Summary.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                width="stretch",
            )


def render_schema_audit_banner(meta: dict) -> None:
    """Display compact live schema & data-quality audit for any loaded dataset."""
    v = meta["validation"]
    o = meta["outliers"]
    mismatches = (
        len(v["missing_expected_columns"])
        + len(v["extra_columns"])
        + len(v["normalized_columns"])
        + (1 if v["missing_values_total"] > 0 else 0)
        + (1 if v["duplicate_rows"] > 0 else 0)
    )
    label = (
        f"Data Audit · {v['dataset_name']} ({v['n_rows']:,} rows × {v['n_raw_columns']} cols · "
        f"{mismatches} schema/quality adjustments)"
    )
    with st.expander(label, expanded=mismatches > 0):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Rows / Duplicates", f"{v['n_rows']:,}", f"{v['duplicate_rows']} dupes removed")
        c2.metric("Missing Cells", f"{v['missing_values_total']:,}", "Imputed cleanly" if v["missing_values_total"] else "Clean data")
        c3.metric("Employee ID Source", "Row # (1..N)" if v["employee_id_created_from_row"] else "From CSV", "ID assigned")
        c4.metric("Outliers Flagged", f"{o['n_outliers']:,}", "Guard skipped" if o["outlier_guard_triggered"] else "Excluded from fit, scored")

        notes = []
        if v["normalized_columns"]:
            notes.append(f"Normalized column names: {v['normalized_columns']}")
        if v["missing_expected_columns"]:
            notes.append(f"Missing expected columns ({len(v['missing_expected_columns'])}): {', '.join(v['missing_expected_columns'])}")
        if v["extra_columns"]:
            notes.append(f"Extra columns in CSV ({len(v['extra_columns'])}): {', '.join(v['extra_columns'])}")
        if v["fallback_filled_columns"]:
            notes.append(f"Fallback defaults applied for missing required columns: {', '.join(v['fallback_filled_columns'])}")
        if v["attrition_converted"]:
            notes.append(f"Converted Attrition values {v['attrition_values_raw']} to binary 0/1.")
        if notes:
            st.caption(" · ".join(notes))


def render_clustering_page(df: pd.DataFrame, meta: dict) -> None:
    """Page 1: Career Bottleneck Drivers & Career Path Clustering."""
    cinfo = meta["clustering"]
    outliers = meta["outliers"]
    lr = meta["attrition_model"]
    impact = compute_career_problem_impact(df)

    cluster_dist = (
        df.groupby("ClusterName", as_index=False)
        .agg(
            Employees=("EmployeeID", "count"),
            AttritionPct=("Attrition", lambda x: float(x.mean()) * 100),
            PromGap=("PromotionGapRatio", "mean"),
            RoleStag=("RoleStagnationIndex", "mean"),
            MgrStab=("ManagerStability", "mean"),
            AvgTenure=("YearsAtCompany", "mean"),
        )
        .sort_values("AttritionPct", ascending=False)
    )
    cluster_colors = build_cluster_color_map(cluster_dist)

    render_page_header(
        kicker=f"Workforce Diagnosis · {meta['validation']['dataset_name']} · K-Means (k={cinfo['chosen_k']})",
        title="Career Path Clustering",
        right_meta=f"Selection: {len(df):,} staff · Attrition {df['Attrition'].mean()*100:.1f}%",
    )

    if len(cluster_dist) >= 2:
        top_cl = cluster_dist.iloc[0]
        bot_cl = cluster_dist.iloc[-1]
        spread_delta = f"+{top_cl['AttritionPct'] - bot_cl['AttritionPct']:.1f} pts: {top_cl['ClusterName']}"
    else:
        spread_delta = "Single cluster in current filter"

    render_kpi_row(
        [
            ("Career Clusters", f"{cinfo['chosen_k']}", f"Inlier silhouette {cinfo['silhouette_inliers']:.3f}", ""),
            ("Ward Validation ARI", f"{cinfo['ari_vs_hierarchical']:.3f}", "Hierarchical agreement (inliers)", "good"),
            ("Late-Career Outliers", f"{int(df['IsExtremeOutlier'].sum())}", f"Of {outliers['n_outliers']} total scored post-fit", ""),
            ("Filtered Attrition", f"{df['Attrition'].mean()*100:.1f}%", spread_delta, "accent"),
        ]
    )

    # Requirement-First Diagnostic: Explain WHICH career problems push employees toward leaving
    st.subheader("Why Employees Leave: Career Bottleneck Diagnostic")
    col_drv, col_stage = st.columns([1.55, 1])

    with col_drv:
        drv_raw = lr.get("career_driver_coefficients", [])
        if drv_raw:
            drv_df = pd.DataFrame(drv_raw).sort_values("Coefficient", ascending=True)
            drv_colors = [
                ACCENT_EMBER if v > 0.1 else (SEMANTIC_GREEN if v < -0.15 else NEUTRAL_DIM)
                for v in drv_df["Coefficient"]
            ]
            fig_drv = go.Figure(
                go.Bar(
                    x=drv_df["Coefficient"],
                    y=drv_df["Feature"],
                    orientation="h",
                    marker_color=drv_colors,
                    text=drv_df["Coefficient"].map(lambda v: f"{v:+.2f}"),
                    textposition="outside",
                    textfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_SECONDARY),
                )
            )
            fig_drv.add_vline(x=0, line_color=TEXT_MUTED, line_width=1)
            x_min = min(-0.6, float(drv_df["Coefficient"].min()) * 1.25)
            x_max = max(0.6, float(drv_df["Coefficient"].max()) * 1.25)
            fig_drv.update_layout(
                title="Career Bottleneck Weights in Attrition Model (Standardized Log-Odds)",
                xaxis_title="← Protective (Lowers Attrition)   |   Risk Driver (Pushes Exit) →",
                yaxis_title="",
                xaxis=dict(range=[x_min, x_max]),
            )
            style_plotly(fig_drv, height=340, show_legend=False)
            st.plotly_chart(fig_drv, width="stretch", config=PLOTLY_CONFIG)
        else:
            st.info(lr.get("model_note") or "Insufficient variation to fit Logistic Regression drivers on this subset.")

    with col_stage:
        tenured_tbl = impact["tenured_over_2yrs"]
        prom_row = tenured_tbl.loc[tenured_tbl["Column"] == "PromotionGapRatio"].iloc[0]
        train_row = tenured_tbl.loc[tenured_tbl["Column"] == "TrainingNeedScore"].iloc[0]
        early_pct = impact["early_tenure_attrition"] * 100
        ten_pct = impact["tenured_attrition"] * 100

        # Live protective summary from actual Logistic Regression coefficients
        coef_lookup = {d["Feature"]: d["Coefficient"] for d in lr.get("career_driver_coefficients", [])}
        prot_parts = []
        for feat_key, short_lbl in [("TrainingTimesLastYear", "Training"), ("ManagerStability", "ManagerStability"), ("JobSatisfaction", "JobSatisfaction")]:
            if feat_key in coef_lookup:
                prot_parts.append(f"{short_lbl} ({coef_lookup[feat_key]:+.2f})")
        prot_note = "Model weights: " + ", ".join(prot_parts) if prot_parts else "No regression weights available"

        diag_rows = [
            {
                "name": "1. Early-Tenure Onboarding Shock",
                "note": f"<=2 yrs tenure (n={impact['early_tenure_count']:,}) · onboarding continuity exposure",
                "value": f"{early_pct:.1f}% attr",
                "bar_pct": min(100.0, early_pct * 2.2),
                "color": SEMANTIC_RED,
            },
            {
                "name": "2. Tenured Promotion Lag",
                "note": f">2 yrs tenure (n={impact['tenured_count']:,}) · leaver PromGap {prom_row['LeaverMean']:.2f} vs {prom_row['ActiveMean']:.2f}",
                "value": f"{ten_pct:.1f}% attr",
                "bar_pct": min(100.0, prom_row["LeaverMean"] * 100),
                "color": ACCENT_EMBER,
            },
            {
                "name": "3. Training Need Gap Among Leavers",
                "note": f">2 yrs tenure · training need {train_row['LeaverMean']:.1f} vs {train_row['ActiveMean']:.1f}",
                "value": f"{train_row['Diff']:+.1f} pts",
                "bar_pct": min(100.0, train_row["LeaverMean"]),
                "color": NEUTRAL_LIGHT,
            },
            {
                "name": "4. Observed Protective Shields",
                "note": prot_note,
                "value": "Live weights",
                "bar_pct": 60.0,
                "color": SEMANTIC_GREEN,
            },
        ]
        render_ledger_panel(
            title="Two-Pathway Attrition Mechanism",
            subtitle="Separates early-tenure shock from mid-tenure stagnation",
            rows=diag_rows,
        )

    st.subheader("Career Path Segments")
    col_main, col_side = st.columns([1.65, 1])

    with col_main:
        fig_prof = go.Figure()
        metrics_map = [
            ("PromotionGapRatio", "PromGap", ACCENT_EMBER),
            ("RoleStagnationIndex", "RoleStag", NEUTRAL_LIGHT),
            ("ManagerStability", "MgrStab", NEUTRAL_DIM),
        ]
        for label, col_name, color in metrics_map:
            fig_prof.add_trace(
                go.Bar(
                    name=label,
                    x=cluster_dist["ClusterName"],
                    y=cluster_dist[col_name],
                    marker_color=color,
                    text=cluster_dist[col_name].map(lambda v: f"{v:.2f}"),
                    textposition="outside",
                    textfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_SECONDARY),
                )
            )
        fig_prof.update_layout(
            barmode="group",
            title="Career Progression Ratios by Cluster",
            yaxis_title="Mean Ratio (0–1)",
            yaxis=dict(range=[0, 1.12]),
        )
        style_plotly(fig_prof, height=340, show_legend=True)
        st.plotly_chart(fig_prof, width="stretch", config=PLOTLY_CONFIG)

    with col_side:
        total_n = max(1, len(df))
        ledger_rows = []
        for _, r in cluster_dist.iterrows():
            cname = r["ClusterName"]
            share = (r["Employees"] / total_n) * 100
            ledger_rows.append(
                {
                    "name": cname,
                    "note": f"{r['AvgTenure']:.1f} yrs avg tenure · {r['AttritionPct']:.1f}% attrition",
                    "value": f"{int(r['Employees'])} ({share:.1f}%)",
                    "bar_pct": share,
                    "color": cluster_colors.get(cname, NEUTRAL_MID),
                }
            )
        render_ledger_panel(
            title="Cluster Distribution Ledger",
            subtitle="Sorted by attrition rate across filtered staff",
            rows=ledger_rows,
        )

    col_pca, col_k = st.columns([1.45, 1])
    with col_pca:
        fig_pca = px.scatter(
            df,
            x="PC1",
            y="PC2",
            color="ClusterName",
            symbol="IsExtremeOutlier",
            color_discrete_map=cluster_colors,
            symbol_map={False: "circle", True: "diamond-open"},
            hover_data=["EmployeeID", "Department", "JobRole", "YearsAtCompany", "PromotionGapScore"],
            title="2D PCA Projection of Career Clusters (Diamonds = Scored Outliers)",
            opacity=0.80,
        )
        fig_pca.update_traces(marker=dict(size=6))
        style_plotly(fig_pca, height=320, show_legend=True)
        st.plotly_chart(fig_pca, width="stretch", config=PLOTLY_CONFIG)

    with col_k:
        k_df = cinfo["k_evaluation"]
        fig_k = go.Figure()
        fig_k.add_trace(
            go.Scatter(
                x=k_df["k"],
                y=k_df["inertia"],
                name="Inertia (Elbow)",
                mode="lines+markers",
                line=dict(color=NEUTRAL_LIGHT, width=2),
                yaxis="y1",
            )
        )
        fig_k.add_trace(
            go.Scatter(
                x=k_df["k"],
                y=k_df["silhouette"],
                name="Silhouette",
                mode="lines+markers",
                line=dict(color=ACCENT_EMBER, width=2),
                yaxis="y2",
            )
        )
        fig_k.add_vline(x=cinfo["chosen_k"], line_dash="dash", line_color=TEXT_MUTED)
        fig_k.update_layout(
            title=f"Elbow & Silhouette Selection (k = {int(k_df['k'].min())}..{int(k_df['k'].max())})",
            xaxis_title="Clusters (k)",
            yaxis=dict(title="Inertia"),
            yaxis2=dict(
                title="Silhouette",
                overlaying="y",
                side="right",
                showgrid=False,
                tickfont=dict(family="IBM Plex Mono, monospace", size=11, color=ACCENT_EMBER),
            ),
        )
        style_plotly(fig_k, height=320, show_legend=True)
        st.plotly_chart(fig_k, width="stretch", config=PLOTLY_CONFIG)

    st.subheader("Cluster Profiles Summary")
    prof_agg = (
        df.groupby("ClusterName", as_index=False)
        .agg(
            Employees=("EmployeeID", "count"),
            OutliersScored=("IsExtremeOutlier", "sum"),
            AttritionPct=("Attrition", lambda s: round(float(s.mean()) * 100, 1)),
            YearsAtCompany=("YearsAtCompany", lambda s: round(float(s.mean()), 2)),
            YearsSinceLastPromotion=("YearsSinceLastPromotion", lambda s: round(float(s.mean()), 2)),
            YearsInCurrentRole=("YearsInCurrentRole", lambda s: round(float(s.mean()), 2)),
            PromotionGapRatio=("PromotionGapRatio", lambda s: round(float(s.mean()), 3)),
            RoleStagnationIndex=("RoleStagnationIndex", lambda s: round(float(s.mean()), 3)),
            TrainingIntensity=("TrainingIntensity", lambda s: round(float(s.mean()), 3)),
            ManagerStability=("ManagerStability", lambda s: round(float(s.mean()), 3)),
        )
        .sort_values("AttritionPct", ascending=False)
    )
    st.dataframe(prof_agg, width="stretch", hide_index=True)

    st.subheader("Cluster Explorer")
    col_c1, col_c2 = st.columns([1.2, 1])
    cluster_options = sorted(df["ClusterName"].unique().tolist())
    with col_c1:
        selected_cluster = st.selectbox("Inspect Cluster Cohort", options=cluster_options)
    with col_c2:
        p1_search = st.text_input("Filter by EmployeeID or JobRole", value="", key="p1_search")
    exp_df = df[df["ClusterName"] == selected_cluster].copy()
    if p1_search.strip():
        q = p1_search.strip().lower()
        exp_df = exp_df[
            exp_df["EmployeeID"].astype(str).str.lower().str.contains(q, regex=False)
            | exp_df["JobRole"].astype(str).str.lower().str.contains(q, regex=False)
        ]

    display_cols = [
        c
        for c in [
            "EmployeeID",
            "Department",
            "JobRole",
            "CareerStage",
            "YearsAtCompany",
            "YearsSinceLastPromotion",
            "YearsInCurrentRole",
            "PromotionGapScore",
            "TrainingNeedLevel",
            "AttritionRisk",
            "IsExtremeOutlier",
            "Attrition",
        ]
        if c in exp_df.columns
    ]
    st.dataframe(
        exp_df[display_cols].sort_values("PromotionGapScore", ascending=False),
        width="stretch",
        hide_index=True,
        column_config={
            "PromotionGapScore": st.column_config.NumberColumn("Prom. Gap Score", format="%.1f"),
            "AttritionRisk": st.column_config.NumberColumn("OOF Risk", format="%.3f"),
        },
    )


def render_promotion_gap_page(df: pd.DataFrame, gap_threshold: float, dataset_name: str) -> None:
    """Page 2: Promotion Gap Monitor & Training Need Diagnostics."""
    render_page_header(
        kicker=f"Stagnation & Training Monitor · {dataset_name} · Cutoff >= {gap_threshold:.0f}",
        title="Promotion Gap Monitor",
        right_meta="Cross-sectional tenure estimate · No promotion log",
    )

    high_df = df[df["PromotionGapLevel"] == "High"].copy()
    high_pct = (len(high_df) / max(1, len(df))) * 100
    mean_gap = df["PromotionGapScore"].mean()
    high_train = int((df["TrainingNeedLevel"] == "High").sum())

    render_kpi_row(
        [
            ("High-Gap Staff", f"{len(high_df):,}", f"{high_pct:.1f}% of filtered view", "accent"),
            ("Mean Gap Score", f"{mean_gap:.1f}", f"Threshold set at {gap_threshold:.0f} / 100", ""),
            ("Mean Promotion Wait", f"{df['YearsSinceLastPromotion'].mean():.2f} yrs", "Tenure-based cross-section", ""),
            ("High Training Need", f"{high_train:,}", f"{high_train / max(1, len(df))*100:.1f}% need upskilling", ""),
        ]
    )

    with st.expander("Promotion Gap Score Formula & Thresholds", expanded=False):
        st.markdown(
            f"**Formula (`0–100`):** `100 × (0.40 × PromotionGapRatio + 0.25 × RoleStagnationIndex + "
            f"0.15 × (1 − TrainingIntensity / 2.0) + 0.20 × ClusterStagnationWeight)`\n\n"
            f"**Thresholds:** `Low < 35` · `Medium 35–{gap_threshold - 1:.0f}` · `High >= {gap_threshold:.0f}` "
            f"(controlled live by the sidebar slider)."
        )

    role_stag = (
        df.groupby("JobRole", as_index=False)
        .agg(
            Employees=("EmployeeID", "count"),
            HighGapPct=("PromotionGapLevel", lambda s: float((s == "High").mean()) * 100),
            AvgGapScore=("PromotionGapScore", "mean"),
            AvgRoleStag=("RoleStagnationIndex", "mean"),
            AttritionPct=("Attrition", lambda s: float(s.mean()) * 100),
        )
        .sort_values("HighGapPct", ascending=True)
    )

    col_main, col_side = st.columns([1.65, 1])

    with col_main:
        top_cutoff = role_stag["HighGapPct"].quantile(0.75) if len(role_stag) >= 4 else 0
        bar_colors = [
            ACCENT_EMBER if v >= top_cutoff and v > 0 else NEUTRAL_DIM
            for v in role_stag["HighGapPct"]
        ]
        fig_role = go.Figure(
            go.Bar(
                x=role_stag["HighGapPct"],
                y=role_stag["JobRole"],
                orientation="h",
                marker_color=bar_colors,
                text=role_stag["HighGapPct"].map(lambda v: f"{v:.1f}%"),
                textposition="outside",
                textfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_SECONDARY),
                customdata=role_stag[["Employees", "AvgGapScore", "AttritionPct"]],
                hovertemplate="%{y}<br>High Gap: %{x:.1f}%<br>Staff: %{customdata[0]}<br>Mean Score: %{customdata[1]:.1f}<extra></extra>",
            )
        )
        fig_role.update_layout(
            title="Role-Level Stagnation: Share in High Promotion Gap (%)",
            xaxis_title="High-Gap Employees (%)",
            yaxis_title="",
            xaxis=dict(range=[0, max(35.0, float(role_stag["HighGapPct"].max()) * 1.2)]),
        )
        style_plotly(fig_role, height=360, show_legend=False)
        st.plotly_chart(fig_role, width="stretch", config=PLOTLY_CONFIG)

    with col_side:
        band_counts = df["PromotionGapLevel"].value_counts()
        band_defs = [
            ("High", f"Score >= {gap_threshold:.0f}", ACCENT_EMBER),
            ("Medium", f"Score 35–{gap_threshold-1:.0f}", NEUTRAL_LIGHT),
            ("Low", "Score < 35", SEMANTIC_GREEN),
        ]
        total_n = max(1, len(df))
        band_rows = []
        for bname, bnote, bcol in band_defs:
            cnt = int(band_counts.get(bname, 0))
            pct = (cnt / total_n) * 100
            attr_b = df.loc[df["PromotionGapLevel"] == bname, "Attrition"].mean()
            attr_str = f" · {attr_b*100:.1f}% attrition" if pd.notna(attr_b) else ""
            band_rows.append(
                {
                    "name": f"{bname} Gap",
                    "note": bnote + attr_str,
                    "value": f"{cnt:,} ({pct:.1f}%)",
                    "bar_pct": pct,
                    "color": bcol,
                }
            )
        render_ledger_panel(
            title="Promotion Gap Tiers",
            subtitle="Live breakdown synced to sidebar slider",
            rows=band_rows,
        )

        fig_hist = go.Figure(
            go.Histogram(
                x=df["PromotionGapScore"],
                nbinsx=20,
                marker_color=NEUTRAL_DIM,
                marker_line_color=BG_CARD,
                marker_line_width=1,
            )
        )
        fig_hist.add_vline(x=gap_threshold, line_dash="dash", line_color=ACCENT_EMBER)
        fig_hist.update_layout(
            title="Score Distribution",
            xaxis_title="Promotion Gap Score",
            yaxis_title="Staff",
            margin=dict(l=40, r=16, t=40, b=36),
        )
        style_plotly(fig_hist, height=195, show_legend=False)
        st.plotly_chart(fig_hist, width="stretch", config=PLOTLY_CONFIG)

    st.subheader("Training Need Indicator vs Career Stagnation")
    col_tr_chart, col_tr_ledger = st.columns([1.45, 1])

    with col_tr_chart:
        tr_cluster = (
            df.groupby(["ClusterName", "TrainingNeedLevel"], as_index=False)
            .size()
            .rename(columns={"size": "Count"})
        )
        tr_totals = tr_cluster.groupby("ClusterName")["Count"].transform("sum")
        tr_cluster["SharePct"] = (tr_cluster["Count"] / tr_totals) * 100
        tr_colors = {"High": ACCENT_EMBER, "Moderate": NEUTRAL_LIGHT, "Low": SEMANTIC_GREEN}

        fig_tr = px.bar(
            tr_cluster,
            x="ClusterName",
            y="SharePct",
            color="TrainingNeedLevel",
            category_orders={"TrainingNeedLevel": ["Low", "Moderate", "High"]},
            color_discrete_map=tr_colors,
            title="Training Need Composition (%) Across Career Clusters",
        )
        fig_tr.update_layout(barmode="stack", xaxis_title="", yaxis_title="Share of Cluster (%)")
        style_plotly(fig_tr, height=300, show_legend=True)
        st.plotly_chart(fig_tr, width="stretch", config=PLOTLY_CONFIG)

    with col_tr_ledger:
        tr_summary = df.groupby("TrainingNeedLevel", as_index=False).agg(
            Employees=("EmployeeID", "count"),
            AvgGap=("PromotionGapScore", "mean"),
            AttrPct=("Attrition", lambda s: float(s.mean()) * 100),
        )
        tr_order = [("High", ACCENT_EMBER), ("Moderate", NEUTRAL_LIGHT), ("Low", SEMANTIC_GREEN)]
        tr_rows = []
        tot_tr = max(1, len(df))
        for lvl, col_hex in tr_order:
            sub = tr_summary[tr_summary["TrainingNeedLevel"] == lvl]
            if sub.empty:
                continue
            r0 = sub.iloc[0]
            pct = (r0["Employees"] / tot_tr) * 100
            tr_rows.append(
                {
                    "name": f"{lvl} Training Need",
                    "note": f"Mean gap {r0['AvgGap']:.1f} · {r0['AttrPct']:.1f}% attrition",
                    "value": f"{int(r0['Employees']):,} ({pct:.1f}%)",
                    "bar_pct": pct,
                    "color": col_hex,
                }
            )
        render_ledger_panel(
            title="Training Need Tiers",
            subtitle="Combines recent sessions, intensity & stagnation",
            rows=tr_rows,
        )

    st.subheader("Role-Level Stagnation Summary")
    role_table = role_stag.sort_values("HighGapPct", ascending=False).copy()
    for col in ("HighGapPct", "AvgGapScore", "AttritionPct"):
        role_table[col] = role_table[col].round(1)
    role_table["AvgRoleStag"] = role_table["AvgRoleStag"].round(3)
    st.dataframe(role_table, width="stretch", hide_index=True)

    st.subheader(f"High-Gap Employees (Score >= {gap_threshold:.0f})")
    p2_search = st.text_input("Search High-Gap EmployeeID or JobRole", value="", key="p2_search")
    if p2_search.strip():
        q2 = p2_search.strip().lower()
        high_df = high_df[
            high_df["EmployeeID"].astype(str).str.lower().str.contains(q2, regex=False)
            | high_df["JobRole"].astype(str).str.lower().str.contains(q2, regex=False)
        ]
    cols = [
        c
        for c in [
            "EmployeeID",
            "Department",
            "JobRole",
            "ClusterName",
            "YearsAtCompany",
            "YearsSinceLastPromotion",
            "YearsInCurrentRole",
            "PromotionGapScore",
            "TrainingNeedLevel",
            "AttritionRisk",
            "SuggestedAction",
            "ActionRationale",
        ]
        if c in high_df.columns
    ]
    st.dataframe(
        high_df[cols].sort_values("PromotionGapScore", ascending=False),
        width="stretch",
        hide_index=True,
        column_config={
            "PromotionGapScore": st.column_config.NumberColumn("Gap Score", format="%.1f"),
            "AttritionRisk": st.column_config.NumberColumn("OOF Risk", format="%.3f"),
        },
    )


def render_retention_page(
    df: pd.DataFrame,
    meta: dict,
    gap_threshold: float,
) -> None:
    """Page 3: Retention Opportunity Panel & Employee Action Rationale."""
    lr = meta["attrition_model"]

    col_opt1, col_opt2 = st.columns([1.1, 1])
    with col_opt1:
        only_eligible = st.checkbox("Show Retention-Eligible Active Employees Only", value=True)
    with col_opt2:
        risk_cutoff = float(
            st.slider(
                "Max OOF Flight-Risk Cutoff",
                min_value=0.20,
                max_value=0.50,
                value=0.35,
                step=0.05,
                key="flt_risk_cutoff",
                help="Active employees below this OOF Logistic Regression probability qualify for proactive retention",
            )
        )

    df_scored, live_roi_meta = compute_retention_opportunity_index(
        df, high_gap_threshold=gap_threshold, risk_cutoff=risk_cutoff
    )
    floor = live_roi_meta["stagnation_score_floor"]

    render_page_header(
        kicker=f"OOF Filter · {meta['validation']['dataset_name']} · ROC-AUC {lr['roc_auc_all']:.3f} · Prec {lr['precision_all']:.3f} · Rec {lr['recall_all']:.3f}",
        title="Retention Opportunity",
        right_meta=f"Active (0) · Risk < {risk_cutoff:.2f} · Engagement >= 2.0 · Gap >= {floor:.0f}",
    )

    panel_df = df_scored[df_scored["RetentionEligible"]].copy() if only_eligible else df_scored[df_scored["Attrition"] == 0].copy()
    panel_df = panel_df.sort_values("RetentionOpportunityIndex", ascending=False)

    eligible_sub = df_scored[df_scored["RetentionEligible"]]
    avg_roi = eligible_sub["RetentionOpportunityIndex"].mean() if not eligible_sub.empty else 0.0
    prom_rev = int((panel_df["SuggestedAction"] == "Promotion Review").sum())
    role_rot = int((panel_df["SuggestedAction"] == "Role Rotation").sum())

    render_kpi_row(
        [
            ("Eligible Priority Cohort", f"{len(eligible_sub):,}", f"Of {int((df_scored['Attrition']==0).sum()):,} active staff", "good"),
            ("Mean Eligible ROI", f"{avg_roi:.1f} / 100", "Safety (30%) + Engage (30%) + Stag (40%)", ""),
            ("Promotion Reviews", f"{prom_rev:,}", "3+ yrs stalled, solid rating", "accent"),
            ("Role Rotations", f"{role_rot:,}", "High role-stagnation tenure", ""),
        ]
    )

    with st.expander("Retention Opportunity Index Definition & Gates", expanded=False):
        st.markdown(
            f"**Formula (`0–100` for eligible active employees):** `100 × (0.30 × (1 − AttritionRisk) + "
            f"0.30 × EngagementNorm + 0.40 × StagnationComponent)`, where `StagnationComponent = 0.40 × PromotionGapRatio + "
            f"0.30 × RoleStagnationIndex + 0.30 × min(YearsSinceLastPromotion / 7, 1)`.\n\n"
            f"**Eligibility Gates:** `Attrition == 0` · `AttritionRisk < {risk_cutoff:.2f}` · "
            f"`EngagementAvg >= 2.0 / 4.0` · `PromotionGapScore >= {floor:.0f}` with `YearsAtCompany >= 2`."
        )

    col_main, col_side = st.columns([1.65, 1])

    with col_main:
        action_colors = {
            "Promotion Review": ACCENT_EMBER,
            "Role Rotation": NEUTRAL_LIGHT,
            "Manager Check-in": SEMANTIC_RED,
            "Training": SEMANTIC_GREEN,
            "Maintain Current Path": NEUTRAL_DIM,
        }
        plot_src = panel_df if not panel_df.empty else df_scored[df_scored["Attrition"] == 0]
        if not plot_src.empty:
            size_col = "RetentionOpportunityIndex" if only_eligible and not panel_df.empty else "PromotionGapScore"
            fig_scat = px.scatter(
                plot_src,
                x="AttritionRisk",
                y="PromotionGapScore",
                color="SuggestedAction",
                size=size_col,
                color_discrete_map=action_colors,
                hover_data=["EmployeeID", "Department", "JobRole", "RetentionOpportunityIndex", "RetentionStatus"],
                title="Flight Risk vs Promotion Gap Score (Retention Target Zone: Left & Upper)",
                opacity=0.82,
            )
            fig_scat.add_vline(x=risk_cutoff, line_dash="dash", line_color=TEXT_MUTED)
            fig_scat.add_hline(y=floor, line_dash="dash", line_color=TEXT_MUTED)
            fig_scat.update_layout(xaxis_title="Predicted OOF Attrition Risk", yaxis_title="Promotion Gap Score")
            style_plotly(fig_scat, height=360, show_legend=True)
            st.plotly_chart(fig_scat, width="stretch", config=PLOTLY_CONFIG)
        else:
            st.info("No active employees match the current filters.")

    with col_side:
        action_order = [
            ("Promotion Review", "Delayed promotion despite solid rating", ACCENT_EMBER),
            ("Role Rotation", "RoleStagnationIndex >= 0.65", NEUTRAL_LIGHT),
            ("Training", "Low training count or High Training Need", SEMANTIC_GREEN),
            ("Manager Check-in", "Low manager stability or weak rapport", SEMANTIC_RED),
            ("Maintain Current Path", "No immediate bottleneck triggered", NEUTRAL_DIM),
        ]
        counts = panel_df["SuggestedAction"].value_counts()
        tot = max(1, len(panel_df))
        act_rows = []
        for aname, anote, acol in action_order:
            cnt = int(counts.get(aname, 0))
            if cnt == 0 and only_eligible and aname == "Maintain Current Path":
                continue
            pct = (cnt / tot) * 100
            act_rows.append(
                {
                    "name": aname,
                    "note": anote,
                    "value": f"{cnt:,} ({pct:.1f}%)",
                    "bar_pct": pct,
                    "color": acol,
                }
            )
        render_ledger_panel(
            title="Suggested Action Queue",
            subtitle="Deterministic priority rules across selected cohort",
            rows=act_rows,
        )

        status_counts = df_scored["RetentionStatus"].value_counts()
        status_defs = [
            ("Eligible Priority", SEMANTIC_GREEN),
            ("Excluded: Low Stagnation", NEUTRAL_DIM),
            ("Excluded: High Flight Risk", ACCENT_EMBER),
            ("Excluded: Low Engagement", NEUTRAL_LIGHT),
            ("Exited (Attrition=1)", SEMANTIC_RED),
        ]
        tot_all = max(1, len(df_scored))
        gate_rows = []
        for sname, scol in status_defs:
            cnt = int(status_counts.get(sname, 0))
            pct = (cnt / tot_all) * 100
            gate_rows.append(
                {
                    "name": sname,
                    "value": f"{cnt:,} ({pct:.1f}%)",
                    "bar_pct": pct,
                    "color": scol,
                }
            )
        render_ledger_panel(
            title="Retention Screening Funnel",
            subtitle="How active staff pass risk, engagement & stagnation gates",
            rows=gate_rows,
        )

    if not panel_df.empty:
        st.subheader("Employee Intervention Inspector")
        emp_ids = panel_df["EmployeeID"].tolist()
        selected_id = st.selectbox(
            "Inspect Ranked Candidate (EmployeeID)",
            options=emp_ids,
            format_func=lambda eid: (
                f"Employee #{eid} — "
                f"{panel_df.loc[panel_df['EmployeeID']==eid, 'JobRole'].iloc[0]} "
                f"(ROI {panel_df.loc[panel_df['EmployeeID']==eid, 'RetentionOpportunityIndex'].iloc[0]:.1f} · "
                f"{panel_df.loc[panel_df['EmployeeID']==eid, 'SuggestedAction'].iloc[0]})"
            ),
        )
        emp = panel_df.loc[panel_df["EmployeeID"] == selected_id].iloc[0]
        st.markdown(
            f'<div class="pt-panel">'
            f'<div class="pt-panel-title">Employee #{html.escape(str(emp["EmployeeID"]))} · {html.escape(str(emp["Department"]))} · {html.escape(str(emp["JobRole"]))}</div>'
            f'<div class="pt-panel-sub">Cluster: {html.escape(str(emp["ClusterName"]))} · Status: {html.escape(str(emp["RetentionStatus"]))} · Manager Signal: {html.escape(str(emp["ManagerStabilityImpact"]))}</div>'
            f'<div class="pt-inspector-grid">'
            f'<div class="pt-mini-stat"><div class="pt-mini-k">Promotion Gap Ratio</div><div class="pt-mini-v">{emp["PromotionGapRatio"]:.2f}</div></div>'
            f'<div class="pt-mini-stat"><div class="pt-mini-k">Role Stagnation Index</div><div class="pt-mini-v">{emp["RoleStagnationIndex"]:.2f}</div></div>'
            f'<div class="pt-mini-stat"><div class="pt-mini-k">Training Intensity</div><div class="pt-mini-v">{emp["TrainingIntensity"]:.2f}</div></div>'
            f'<div class="pt-mini-stat"><div class="pt-mini-k">Manager Stability</div><div class="pt-mini-v">{emp["ManagerStability"]:.2f}</div></div>'
            f'<div class="pt-mini-stat"><div class="pt-mini-k">OOF Flight Risk</div><div class="pt-mini-v">{emp["AttritionRisk"]:.3f}</div></div>'
            f"</div>"
            f'<div class="pt-note-strip" style="margin-bottom:0;">'
            f"<strong>Suggested Action ({html.escape(str(emp['SuggestedAction']))}):</strong> "
            f"{html.escape(str(emp['ActionRationale']))}"
            f"</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    export_cols = [
        c
        for c in [
            "EmployeeID",
            "Department",
            "JobRole",
            "ClusterName",
            "YearsAtCompany",
            "YearsSinceLastPromotion",
            "YearsInCurrentRole",
            "PromotionGapScore",
            "PromotionGapLevel",
            "AttritionRisk",
            "EngagementAvg",
            "TrainingNeedLevel",
            "ManagerStabilityImpact",
            "RetentionStatus",
            "RetentionOpportunityIndex",
            "SuggestedAction",
            "ActionRationale",
        ]
        if c in panel_df.columns
    ]
    export_df = panel_df[export_cols].copy()
    full_export_cols = [c for c in export_cols + ["Attrition", "IsExtremeOutlier"] if c in df_scored.columns]
    full_export_df = df_scored[full_export_cols].sort_values("RetentionOpportunityIndex", ascending=False)

    dl_c1, dl_c2 = st.columns(2)
    with dl_c1:
        st.download_button(
            label="Download Ranked Retention Plan (CSV)",
            data=export_df.to_csv(index=False).encode("utf-8"),
            file_name="progtrack_retention_opportunities.csv",
            mime="text/csv",
        )
    with dl_c2:
        st.download_button(
            label="Download Full Scored Workforce (CSV)",
            data=full_export_df.to_csv(index=False).encode("utf-8"),
            file_name="progtrack_full_scored_workforce.csv",
            mime="text/csv",
        )

    st.subheader("Ranked Retention Opportunity Ledger")
    st.dataframe(
        export_df,
        width="stretch",
        hide_index=True,
        column_config={
            "PromotionGapScore": st.column_config.NumberColumn("Gap Score", format="%.1f"),
            "AttritionRisk": st.column_config.NumberColumn("OOF Risk", format="%.3f"),
            "EngagementAvg": st.column_config.NumberColumn("Engagement", format="%.2f"),
            "RetentionOpportunityIndex": st.column_config.NumberColumn("ROI Index", format="%.1f"),
        },
    )


def render_managerial_page(df: pd.DataFrame, meta: dict) -> None:
    """Page 4: Managerial Insights (Manager Tenure vs Career Growth + Dynamic Team Signals)."""
    mgr = compute_manager_stability_summary(df)
    tier_df = mgr["tier_summary"].dropna(subset=["Employees"]).copy()
    growth_df = mgr["tenure_growth_summary"].copy()
    team_df = mgr["team_summary"].copy()
    corrs = mgr["correlations"]
    team_def = mgr["team_definition"]

    render_page_header(
        kicker=f"Team Signals · {meta['validation']['dataset_name']}",
        title="Managerial Insights",
        right_meta=f"{len(team_df):,} teams · {team_def}",
    )

    st.markdown(
        f'<div class="pt-note-strip">'
        f"<strong>Team definition:</strong> Teams are grouped by <strong>{html.escape(team_def)}</strong>. "
        f"Manager continuity is measured via <code>ManagerStability = YearsWithCurrManager / max(YearsAtCompany, 1)</code>."
        f"</div>",
        unsafe_allow_html=True,
    )

    low_attr = tier_df.loc[tier_df["ManagerStabilityTier"].str.startswith("Low"), "AttritionRate"]
    mod_attr = tier_df.loc[tier_df["ManagerStabilityTier"].str.startswith("Moderate"), "AttritionRate"]
    high_attr = tier_df.loc[tier_df["ManagerStabilityTier"].str.startswith("High"), "AttritionRate"]

    render_kpi_row(
        [
            ("Low Continuity (<0.25)", f"{float(low_attr.iloc[0])*100:.1f}%" if not low_attr.empty else "N/A", "Attrition rate (early transition)", "bad"),
            ("Moderate (0.25–0.65)", f"{float(mod_attr.iloc[0])*100:.1f}%" if not mod_attr.empty else "N/A", "Balanced continuity band", "good"),
            ("High Continuity (>0.65)", f"{float(high_attr.iloc[0])*100:.1f}%" if not high_attr.empty else "N/A", "Extended same-manager band", ""),
            ("Mgr vs Role Stag. r", f"{corrs['manager_stability_vs_role_stagnation_r']:.3f}", "Spearman rank correlation", "accent"),
        ]
    )

    col_main, col_side = st.columns([1.6, 1])

    with col_main:
        fig_growth = go.Figure()
        fig_growth.add_trace(
            go.Bar(
                name="Avg Years Since Last Promotion",
                x=growth_df["ManagerTenureBand"],
                y=growth_df["AvgYearsSinceLastPromotion"],
                marker_color=ACCENT_EMBER,
                text=growth_df["AvgYearsSinceLastPromotion"].map(lambda v: f"{v:.2f}y"),
                textposition="outside",
                textfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_SECONDARY),
                yaxis="y1",
            )
        )
        fig_growth.add_trace(
            go.Scatter(
                name="Avg Job Level (Career Growth)",
                x=growth_df["ManagerTenureBand"],
                y=growth_df["AvgJobLevel"],
                mode="lines+markers",
                line=dict(color=SEMANTIC_GREEN, width=2.5),
                marker=dict(size=7),
                yaxis="y2",
            )
        )
        fig_growth.add_trace(
            go.Scatter(
                name="Attrition Rate (%)",
                x=growth_df["ManagerTenureBand"],
                y=growth_df["AttritionRate"] * 100,
                mode="lines+markers",
                line=dict(color=SEMANTIC_RED, width=2, dash="dot"),
                marker=dict(size=6),
                yaxis="y3",
            )
        )
        max_prom_y = float(growth_df["AvgYearsSinceLastPromotion"].max()) if not growth_df.empty else 5.0
        max_lvl = float(growth_df["AvgJobLevel"].max()) if not growth_df.empty else 3.5
        max_attr = float((growth_df["AttritionRate"] * 100).max()) if not growth_df.empty else 40.0
        fig_growth.update_layout(
            title="Manager Tenure vs Career Growth (Promotion Wait, Job Level & Attrition)",
            xaxis_title="Years with Current Manager",
            yaxis=dict(title="Avg Years Since Promotion", range=[0, max(5.0, max_prom_y * 1.25)]),
            yaxis2=dict(
                title="Avg Job Level",
                overlaying="y",
                side="right",
                showgrid=False,
                range=[0.8, max(3.6, max_lvl * 1.2)],
                tickfont=dict(family="IBM Plex Mono, monospace", size=11, color=SEMANTIC_GREEN),
            ),
            yaxis3=dict(overlaying="y", visible=False, range=[0, max(40.0, max_attr * 1.2)]),
        )
        style_plotly(fig_growth, height=360, show_legend=True)
        st.plotly_chart(fig_growth, width="stretch", config=PLOTLY_CONFIG)

    with col_side:
        impact_counts = df["ManagerStabilityImpact"].value_counts()
        impact_defs = [
            ("Early-Tenure Vulnerability", "Stability <0.25 & tenure <=2 yrs", SEMANTIC_RED),
            ("Manager Disruption Risk", "Stability <0.25 & tenure >2 yrs", ACCENT_EMBER),
            ("Healthy Continuity Window", "Stability 0.25–0.65", SEMANTIC_GREEN),
            ("Extended Same-Manager Stagnation", "Stability >0.65", NEUTRAL_LIGHT),
        ]
        tot_n = max(1, len(df))
        imp_rows = []
        for iname, inote, icol in impact_defs:
            cnt = int(impact_counts.get(iname, 0))
            pct = (cnt / tot_n) * 100
            sub = df[df["ManagerStabilityImpact"] == iname]
            attr_s = f" · {sub['Attrition'].mean()*100:.1f}% attr" if not sub.empty else ""
            imp_rows.append(
                {
                    "name": iname,
                    "note": inote + attr_s,
                    "value": f"{cnt:,} ({pct:.1f}%)",
                    "bar_pct": pct,
                    "color": icol,
                }
            )
        render_ledger_panel(
            title="Manager Stability Impact Signals",
            subtitle="Separates onboarding transition risk from long-tenure immobility",
            rows=imp_rows,
        )

    col_team, col_tier = st.columns([1.6, 1])

    with col_team:
        fig_team = px.scatter(
            team_df,
            x="AvgManagerStability",
            y="AvgPromotionGapRatio",
            size="Headcount",
            color="AttritionRate",
            hover_name="Team",
            color_continuous_scale=[[0.0, SEMANTIC_GREEN], [0.5, NEUTRAL_LIGHT], [1.0, ACCENT_EMBER]],
            title=f"Team Signals ({len(team_df)} teams): Manager Stability vs Promotion Gap",
        )
        fig_team.update_layout(
            xaxis_title="Mean Manager Stability",
            yaxis_title="Mean Promotion Gap Ratio",
            coloraxis_colorbar=dict(title="Attrition", tickformat=".0%"),
        )
        style_plotly(fig_team, height=330, show_legend=False)
        st.plotly_chart(fig_team, width="stretch", config=PLOTLY_CONFIG)

    with col_tier:
        tier_colors = {
            "Low Continuity (<0.25)": SEMANTIC_RED,
            "Moderate Continuity (0.25-0.65)": SEMANTIC_GREEN,
            "High Continuity (>0.65)": ACCENT_EMBER,
        }
        tier_rows = []
        for _, tr in tier_df.iterrows():
            tname = tr["ManagerStabilityTier"]
            attr_pct = float(tr["AttritionRate"]) * 100
            role_pct = float(tr["AvgRoleStagnationIndex"]) * 100
            prom_pct = float(tr["AvgPromotionGapRatio"]) * 100
            tier_rows.append(
                {
                    "name": tname,
                    "note": f"Prom. gap {prom_pct:.1f}% · Role stag. {role_pct:.1f}% · n={int(tr['Employees'])}",
                    "value": f"{attr_pct:.1f}% attr",
                    "bar_pct": min(100.0, attr_pct * 2.5),
                    "color": tier_colors.get(tname, NEUTRAL_MID),
                }
            )
        render_ledger_panel(
            title="Manager Continuity Tiers",
            subtitle="Attrition and stagnation rates by stability band",
            rows=tier_rows,
        )

    st.subheader(f"Team-Level Breakdown ({team_def})")
    team_display = team_df.copy()
    team_display["AttritionRate"] = (team_display["AttritionRate"] * 100).round(1)
    for col in [
        "AvgYearsAtCompany",
        "AvgYearsSinceLastPromotion",
        "AvgPromotionGapRatio",
        "AvgRoleStagnationIndex",
        "AvgManagerStability",
        "AvgTrainingIntensity",
    ]:
        team_display[col] = team_display[col].round(3)
    team_display = team_display.rename(columns={"AttritionRate": "AttritionRate (%)"})
    st.dataframe(team_display, width="stretch", hide_index=True)


def main() -> None:
    inject_design_system()
    df, meta, page = render_sidebar_source_and_nav()
    if df is None or meta is None:
        return

    filtered_df, gap_threshold, _ = apply_sidebar_filters(df)
    render_sidebar_reports(df, meta)
    render_schema_audit_banner(meta)

    if filtered_df.empty:
        st.warning("No employees match the current sidebar filters. Widen your selection to inspect cohorts.")
        return

    if page == "Career Path Clustering":
        render_clustering_page(filtered_df, meta)
    elif page == "Promotion Gap Monitor":
        render_promotion_gap_page(filtered_df, gap_threshold, meta["validation"]["dataset_name"])
    elif page == "Retention Opportunity":
        render_retention_page(filtered_df, meta, gap_threshold)
    else:
        render_managerial_page(filtered_df, meta)


if __name__ == "__main__":
    main()
