"""PROGTRACK — Career Progression & Retention Optimization Workspace."""

from __future__ import annotations

import hashlib
import io
import math
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.features import (
    CAREER_STAGE_ORDER,
    compute_career_problem_impact,
    compute_manager_stability_summary,
)
from src.preprocess import DEFAULT_DATA_PATH, discover_csv_files
from src.reporting import generate_reports_bytes
from src.scoring import (
    assign_suggested_actions,
    classify_promotion_gap,
    compute_retention_opportunity_index,
    run_full_pipeline,
)

# ── HR Workspace Palette (Lattice / Rippling Light Inspiration) ─────────────────
BG_CANVAS = "#F8FAFC"
SURFACE = "#FFFFFF"
SURFACE_SUBTLE = "#F1F5F9"
BORDER_SUBTLE = "#E2E8F0"
BORDER_STRONG = "#CBD5E1"

TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#475569"
TEXT_MUTED = "#64748B"

BRAND_INDIGO = "#4F46E5"
BRAND_INDIGO_SOFT = "#EEF2FF"
BRAND_INDIGO_TEXT = "#3730A3"

HEALTH_TEAL = "#0D9488"
HEALTH_TEAL_SOFT = "#F0FDFA"

CAUTION_AMBER = "#D97706"
CAUTION_AMBER_SOFT = "#FFFBEB"

ALERT_ROSE = "#E11D48"
ALERT_ROSE_SOFT = "#FFF1F2"

SLATE_BLUE = "#3B82F6"
SLATE_MID = "#94A3B8"

CLUSTER_PALETTE = {
    "Early-Tenure Explorers": SLATE_BLUE,
    "Steady Contributors": HEALTH_TEAL,
    "Promotion-Stalled Stagnation": ALERT_ROSE,
    "Long-Tenure Senior Veterans": "#6366F1",
    "Fast-Track Risers": "#10B981",
    "High-Risk Stagnation": "#BE123C",
    "Active Mid-Career": "#0EA5E9",
}

ACTION_PALETTE = {
    "Promotion Review": BRAND_INDIGO,
    "Role Rotation": HEALTH_TEAL,
    "Training": CAUTION_AMBER,
    "Manager Check-in": ALERT_ROSE,
    "Maintain Current Path": SLATE_MID,
}

GAP_PALETTE = {
    "Low": HEALTH_TEAL,
    "Medium": CAUTION_AMBER,
    "High": ALERT_ROSE,
}

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}

PAGE_OPTIONS = [
    "Career Path Clustering",
    "Promotion Gap Monitor",
    "Retention Opportunity",
    "Managerial Insights",
]

STEP_NAV_LABELS = {
    "Career Path Clustering": "1 · Why Staff Leave",
    "Promotion Gap Monitor": "2 · Promotion Delays",
    "Retention Opportunity": "3 · Who to Retain",
    "Managerial Insights": "4 · Manager & Teams",
}

CLUSTER_DESCRIPTIONS = {
    "Early-Tenure Explorers": "Newer hires (~<1 yr tenure) experiencing onboarding turnover risk",
    "Promotion-Stalled Stagnation": "Mid-tenure staff waiting years without promotion despite loyalty",
    "Steady Contributors": "Balanced tenure, recent progression, and healthy manager continuity",
    "Long-Tenure Senior Veterans": "Senior company veterans with high experience and low exit rates",
    "Fast-Track Risers": "High-level staff advancing quickly with active training",
    "High-Risk Stagnation": "Stalled career progression paired with elevated exit risk",
}

DRIVER_LABELS = {
    "OverTime_Yes": "Frequent Overtime (Yes)",
    "OverTime_No": "No Overtime",
    "YearsSinceLastPromotion": "Years Since Last Promotion",
    "YearsInCurrentRole": "Years in Current Role",
    "YearsWithCurrManager": "Years With Current Manager",
    "YearsAtCompany": "Total Company Tenure",
    "TrainingTimesLastYear": "Training Sessions Last Year",
    "PromotionGapRatio": "Promotion Gap Ratio",
    "RoleStagnationIndex": "Role Stagnation Index",
    "TrainingIntensity": "Training Intensity",
    "ManagerStability": "Manager Continuity Ratio",
    "JobLevel": "Job Level",
    "JobSatisfaction": "Job Satisfaction",
    "EnvironmentSatisfaction": "Environment Satisfaction",
    "JobInvolvement": "Job Involvement",
    "WorkLifeBalance": "Work-Life Balance",
    "TotalWorkingYears": "Total Career Experience",
    "DistanceFromHome": "Commute Distance",
    "BusinessTravel_Travel_Frequently": "Frequent Business Travel",
    "BusinessTravel_Non-Travel": "No Business Travel",
}

st.set_page_config(
    page_title="PROGTRACK · Career Progression & Retention",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _format_driver_label(raw_name: str) -> str:
    if raw_name in DRIVER_LABELS:
        return DRIVER_LABELS[raw_name]
    return raw_name.replace("_", ": ")


def inject_design_system() -> None:
    """Apply clean Light HR workspace styles across native Streamlit widgets and cards."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: {TEXT_PRIMARY};
        }}

        .stApp {{
            background-color: {BG_CANVAS};
        }}

        /* Main block spacing */
        .main .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }}

        /* Sidebar clean HR rail */
        [data-testid="stSidebar"] {{
            background-color: {SURFACE};
            border-right: 1px solid {BORDER_SUBTLE};
        }}
        [data-testid="stSidebar"] .block-container {{
            padding-top: 1.25rem;
        }}

        /* Eliminate jarring default red multiselect tags -> soft indigo HR pills */
        span[data-baseweb="tag"] {{
            background-color: {BRAND_INDIGO_SOFT} !important;
            color: {BRAND_INDIGO_TEXT} !important;
            border: 1px solid #C7D2FE !important;
            border-radius: 6px !important;
            font-weight: 500 !important;
            font-size: 0.78rem !important;
        }}
        span[data-baseweb="tag"] svg {{
            fill: {BRAND_INDIGO_TEXT} !important;
        }}

        /* Clean inputs, selectboxes, expanders */
        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div {{
            background-color: {SURFACE} !important;
            border-color: {BORDER_STRONG} !important;
            border-radius: 8px !important;
        }}

        /* Tactile buttons */
        .stButton > button,
        .stDownloadButton > button {{
            border-radius: 8px !important;
            border: 1px solid {BORDER_STRONG} !important;
            background-color: {SURFACE} !important;
            color: {TEXT_PRIMARY} !important;
            font-weight: 500 !important;
            font-size: 0.85rem !important;
            padding: 0.42rem 0.9rem !important;
            transition: background-color 0.12s ease, border-color 0.12s ease;
        }}
        .stButton > button:hover,
        .stDownloadButton > button:hover {{
            background-color: {SURFACE_SUBTLE} !important;
            border-color: {BRAND_INDIGO} !important;
            color: {BRAND_INDIGO_TEXT} !important;
        }}
        .stButton > button[kind="primary"],
        .stButton > button[data-testid="baseButton-primary"] {{
            background-color: {BRAND_INDIGO} !important;
            border-color: {BRAND_INDIGO} !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}
        .stButton > button[kind="primary"]:hover,
        .stButton > button[data-testid="baseButton-primary"]:hover {{
            background-color: {BRAND_INDIGO_TEXT} !important;
            border-color: {BRAND_INDIGO_TEXT} !important;
            color: #FFFFFF !important;
        }}

        /* Subtle chart takeaway caption */
        .hr-takeaway {{
            background-color: {SURFACE_SUBTLE};
            border-radius: 8px;
            padding: 0.52rem 0.8rem;
            font-size: 0.82rem;
            color: {TEXT_SECONDARY};
            margin-top: -0.25rem;
            margin-bottom: 0.95rem;
            line-height: 1.42;
        }}
        .hr-takeaway strong {{
            color: {TEXT_PRIMARY};
        }}

        /* Expander polish */
        [data-testid="stExpander"] {{
            background-color: {SURFACE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 10px;
        }}

        /* Dataframe border polish */
        [data-testid="stDataFrame"] {{
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 10px;
            overflow: hidden;
            background-color: {SURFACE};
        }}

        /* Sidebar radio clean nav look */
        [data-testid="stSidebar"] [role="radiogroup"] label {{
            padding: 6px 10px;
            border-radius: 8px;
            margin-bottom: 2px;
            transition: background-color 0.12s ease;
        }}
        [data-testid="stSidebar"] [role="radiogroup"] label:hover {{
            background-color: {SURFACE_SUBTLE};
        }}

        /* Brand mark */
        .hr-brand {{
            padding-bottom: 0.85rem;
            border-bottom: 1px solid {BORDER_SUBTLE};
            margin-bottom: 1rem;
        }}
        .hr-brand-title {{
            font-size: 1.15rem;
            font-weight: 700;
            color: {TEXT_PRIMARY};
            letter-spacing: -0.02em;
            margin: 0;
        }}
        .hr-brand-sub {{
            font-size: 0.78rem;
            color: {TEXT_MUTED};
            margin-top: 2px;
        }}

        /* Section headers inside sidebar */
        .hr-rail-label {{
            font-size: 0.74rem;
            font-weight: 600;
            color: {TEXT_SECONDARY};
            margin: 0.85rem 0 0.35rem 0;
        }}

        /* Workspace Page Header Card */
        .hr-page-header {{
            background: {SURFACE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 12px;
            padding: 1.15rem 1.35rem;
            margin-bottom: 1rem;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: flex-start;
            gap: 0.75rem;
        }}
        .hr-page-title {{
            font-size: 1.38rem;
            font-weight: 700;
            color: {TEXT_PRIMARY};
            letter-spacing: -0.02em;
            margin: 0;
        }}
        .hr-page-desc {{
            font-size: 0.9rem;
            color: {TEXT_SECONDARY};
            margin-top: 0.25rem;
            max-width: 780px;
            line-height: 1.45;
        }}
        .hr-scope-chip {{
            background: {BRAND_INDIGO_SOFT};
            color: {BRAND_INDIGO_TEXT};
            border: 1px solid #C7D2FE;
            border-radius: 999px;
            padding: 0.28rem 0.75rem;
            font-size: 0.78rem;
            font-weight: 600;
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
        }}

        /* KPI Cards Grid */
        .hr-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.9rem;
            margin-bottom: 1rem;
        }}
        @media (max-width: 980px) {{
            .hr-kpi-grid {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
        }}
        .hr-kpi-card {{
            background: {SURFACE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 12px;
            padding: 1rem 1.1rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
        }}
        .hr-kpi-body {{
            min-width: 0;
        }}
        .hr-kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            color: {TEXT_SECONDARY};
            margin-bottom: 0.25rem;
        }}
        .hr-kpi-value {{
            font-size: 1.55rem;
            font-weight: 700;
            color: {TEXT_PRIMARY};
            line-height: 1.15;
            font-variant-numeric: tabular-nums;
        }}
        .hr-kpi-note {{
            font-size: 0.76rem;
            color: {TEXT_MUTED};
            margin-top: 0.3rem;
            line-height: 1.35;
        }}

        /* Insight / Notice strip */
        .hr-callout {{
            background: {SURFACE};
            border: 1px solid {BORDER_SUBTLE};
            border-left: 3px solid {BRAND_INDIGO};
            border-radius: 10px;
            padding: 0.85rem 1.05rem;
            margin: 0.5rem 0 1rem 0;
            font-size: 0.86rem;
            color: {TEXT_SECONDARY};
            line-height: 1.48;
        }}
        .hr-callout strong {{
            color: {TEXT_PRIMARY};
        }}

        /* Definition Pill Grid */
        .hr-def-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.65rem;
            margin-top: 0.25rem;
        }}
        @media (max-width: 820px) {{
            .hr-def-grid {{
                grid-template-columns: 1fr;
            }}
        }}
        .hr-def-item {{
            background: {BG_CANVAS};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 8px;
            padding: 0.65rem 0.8rem;
            font-size: 0.82rem;
            color: {TEXT_SECONDARY};
            line-height: 1.4;
        }}
        .hr-def-item strong {{
            color: {TEXT_PRIMARY};
            display: block;
            margin-bottom: 2px;
        }}

        /* Employee Action Card */
        .hr-emp-card {{
            background: {SURFACE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 12px;
            padding: 1rem 1.15rem;
            margin-top: 0.5rem;
        }}
        .hr-emp-top {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            padding-bottom: 0.65rem;
            border-bottom: 1px solid {BORDER_SUBTLE};
            margin-bottom: 0.65rem;
        }}
        .hr-badge {{
            display: inline-block;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
        }}
        .hr-emp-metrics {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.6rem;
            margin-bottom: 0.65rem;
        }}
        .hr-emp-metric-cell {{
            background: {BG_CANVAS};
            border-radius: 8px;
            padding: 0.45rem 0.6rem;
        }}
        .hr-emp-metric-cell span {{
            display: block;
            font-size: 0.72rem;
            color: {TEXT_MUTED};
        }}
        .hr-emp-metric-cell strong {{
            font-size: 0.92rem;
            color: {TEXT_PRIMARY};
            font-variant-numeric: tabular-nums;
        }}

        .hr-section-title {{
            font-size: 1.02rem;
            font-weight: 600;
            color: {TEXT_PRIMARY};
            margin: 1rem 0 0.2rem 0;
        }}
        .hr-section-sub {{
            font-size: 0.83rem;
            color: {TEXT_MUTED};
            margin-bottom: 0.6rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _svg_progress_ring(pct: float, color: str) -> str:
    """Return a clean retina circular SVG progress ring (0-100%)."""
    bounded = max(0.0, min(100.0, float(pct)))
    radius = 18
    circumference = 2 * math.pi * radius
    offset = circumference * (1.0 - bounded / 100.0)
    return (
        f'<svg width="48" height="48" viewBox="0 0 48 48" aria-hidden="true" style="flex-shrink:0;">'
        f'<circle cx="24" cy="24" r="{radius}" fill="none" stroke="{BORDER_SUBTLE}" stroke-width="5"/>'
        f'<circle cx="24" cy="24" r="{radius}" fill="none" stroke="{color}" stroke-width="5" '
        f'stroke-linecap="round" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{offset:.2f}" '
        f'transform="rotate(-90 24 24)"/>'
        f'<text x="24" y="27.5" text-anchor="middle" font-size="10.5" font-weight="600" '
        f'fill="{TEXT_PRIMARY}">{bounded:.0f}%</text>'
        f'</svg>'
    )


def render_kpi_cards(cards: list[dict[str, Any]]) -> None:
    """Render 4 crisp HR KPI cards with optional circular progress rings."""
    html_parts = ['<div class="hr-kpi-grid">']
    for c in cards:
        ring_html = ""
        if c.get("ring_pct") is not None:
            ring_html = _svg_progress_ring(c["ring_pct"], c.get("ring_color", BRAND_INDIGO))
        html_parts.append(
            f'<div class="hr-kpi-card">'
            f'<div class="hr-kpi-body">'
            f'<div class="hr-kpi-label">{c["label"]}</div>'
            f'<div class="hr-kpi-value">{c["value"]}</div>'
            f'<div class="hr-kpi-note">{c["note"]}</div>'
            f'</div>'
            f'{ring_html}'
            f'</div>'
        )
    html_parts.append("</div>")
    st.markdown("".join(html_parts), unsafe_allow_html=True)


def render_page_header(title: str, description: str, scope_label: str) -> None:
    """Render unified HR workspace header card."""
    st.markdown(
        f"""
        <div class="hr-page-header">
          <div>
            <h1 class="hr-page-title">{title}</h1>
            <div class="hr-page-desc">{description}</div>
          </div>
          <div class="hr-scope-chip">{scope_label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _set_nav_page(target: str) -> None:
    st.session_state["nav_page"] = target


def render_top_workflow_bar(current_page: str) -> None:
    """Render 4-step clickable workspace switcher synced with the sidebar."""
    cols = st.columns(4)
    for col, opt in zip(cols, PAGE_OPTIONS):
        with col:
            st.button(
                STEP_NAV_LABELS[opt],
                key=f"top_nav_{opt}",
                type="primary" if opt == current_page else "secondary",
                on_click=_set_nav_page,
                args=(opt,),
                width="stretch",
            )


def render_chart_takeaway(text: str) -> None:
    """Render plain-English 1-line summary beneath a visualization."""
    st.markdown(
        f'<div class="hr-takeaway"><strong>Takeaway:</strong> {text}</div>',
        unsafe_allow_html=True,
    )


def render_next_step_footer(current_page: str) -> None:
    """Render previous/next guided step buttons at the bottom of each view."""
    idx = PAGE_OPTIONS.index(current_page)
    st.divider()
    c_prev, c_mid, c_next = st.columns([1.1, 1.8, 1.1])
    with c_prev:
        if idx > 0:
            prev_p = PAGE_OPTIONS[idx - 1]
            st.button(
                f"← Back: {STEP_NAV_LABELS[prev_p]}",
                key=f"foot_prev_{current_page}",
                on_click=_set_nav_page,
                args=(prev_p,),
                width="stretch",
            )
    with c_mid:
        st.caption(f"Step {idx + 1} of {len(PAGE_OPTIONS)} · All charts and tables respond live to sidebar filters.")
    with c_next:
        if idx < len(PAGE_OPTIONS) - 1:
            next_p = PAGE_OPTIONS[idx + 1]
            st.button(
                f"Next: {STEP_NAV_LABELS[next_p]} →",
                key=f"foot_next_{current_page}",
                type="primary",
                on_click=_set_nav_page,
                args=(next_p,),
                width="stretch",
            )


def style_plotly(
    fig: go.Figure,
    *,
    height: int = 360,
    show_legend: bool = True,
    bottom_margin: int | None = None,
) -> go.Figure:
    """Apply uniform clean Light styling with overlap-free bottom legend spacing."""
    b_margin = bottom_margin if bottom_margin is not None else (76 if show_legend else 44)
    fig.update_layout(
        height=height,
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(
            family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif",
            color=TEXT_PRIMARY,
            size=12,
        ),
        margin=dict(l=18, r=18, t=58, b=b_margin),
        title=dict(
            x=0.0,
            xanchor="left",
            y=0.96,
            yanchor="top",
            font=dict(size=14, color=TEXT_PRIMARY),
        ),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.20,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=11, color=TEXT_SECONDARY),
            title_text="",
        ),
        hoverlabel=dict(
            bgcolor=SURFACE,
            bordercolor=BORDER_STRONG,
            font=dict(color=TEXT_PRIMARY, size=12),
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=BORDER_STRONG,
        tickfont=dict(size=11, color=TEXT_SECONDARY),
        title_font=dict(size=12, color=TEXT_SECONDARY),
    )
    fig.update_yaxes(
        gridcolor=BORDER_SUBTLE,
        zerolinecolor=BORDER_SUBTLE,
        linecolor=BORDER_SUBTLE,
        tickfont=dict(size=11, color=TEXT_SECONDARY),
        title_font=dict(size=12, color=TEXT_SECONDARY),
    )
    return fig


@st.cache_data(show_spinner="Running career progression & retention analysis...")
def load_pipeline_cached(
    csv_bytes: bytes | None,
    file_path_str: str | None,
    dataset_name: str,
    cache_key: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Cache pipeline run per dataset content hash."""
    del cache_key
    source: Any = io.BytesIO(csv_bytes) if csv_bytes is not None else file_path_str
    return run_full_pipeline(csv_source=source, dataset_name=dataset_name)


@st.cache_data(show_spinner="Generating Word documents...")
def build_reports_cached(df: pd.DataFrame, _meta: dict[str, Any], dataset_tag: str) -> dict[str, bytes]:
    """Cache generated .docx binary payloads per loaded dataset."""
    del dataset_tag
    return generate_reports_bytes(df, _meta)


def _reset_filter_state() -> None:
    for key in (
        "flt_dept",
        "flt_role",
        "flt_stage",
        "flt_gap_thresh",
        "flt_risk_cutoff",
        "p1_search",
        "p2_search",
        "p2_action_filter",
    ):
        st.session_state.pop(key, None)


def render_sidebar_source_and_nav() -> tuple[pd.DataFrame | None, dict[str, Any] | None, str]:
    """Render sidebar branding, navigation, and dataset selector."""
    with st.sidebar:
        st.markdown(
            """
            <div class="hr-brand">
              <div class="hr-brand-title">PROGTRACK</div>
              <div class="hr-brand-sub">Career Progression & Retention Tracker</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="hr-rail-label">Workspace Views</div>', unsafe_allow_html=True)
        if "nav_page" not in st.session_state:
            st.session_state["nav_page"] = PAGE_OPTIONS[0]
        page = st.radio(
            "Workspace Views",
            options=PAGE_OPTIONS,
            key="nav_page",
            label_visibility="collapsed",
        )

        st.markdown('<div class="hr-rail-label">Workforce Data</div>', unsafe_allow_html=True)
        local_files = discover_csv_files()
        file_map = {p.name: p for p in local_files}
        default_name = DEFAULT_DATA_PATH.name if DEFAULT_DATA_PATH.name in file_map else (
            list(file_map.keys())[0] if file_map else "Upload CSV"
        )
        source_choices = list(file_map.keys()) + ["Upload custom CSV"]
        default_idx = source_choices.index(default_name) if default_name in source_choices else 0
        selected_source = st.selectbox(
            "Dataset",
            options=source_choices,
            index=default_idx,
            label_visibility="collapsed",
        )

        csv_bytes: bytes | None = None
        file_path_str: str | None = None
        dataset_name = "HR_Workforce"
        cache_key = "default"

        if selected_source == "Upload custom CSV":
            uploaded = st.file_uploader("Upload HR CSV file", type=["csv"])
            if uploaded is None:
                st.info("Upload a CSV with employee tenure, promotion, role, training, and attrition columns.")
                return None, None, page
            csv_bytes = uploaded.getvalue()
            dataset_name = uploaded.name.rsplit(".", 1)[0]
            cache_key = hashlib.md5(csv_bytes).hexdigest()
        else:
            chosen_path = file_map[selected_source]
            file_path_str = str(chosen_path)
            dataset_name = chosen_path.stem
            stat = chosen_path.stat()
            cache_key = f"{chosen_path.name}:{stat.st_size}:{stat.st_mtime_ns}"

        try:
            df, meta = load_pipeline_cached(csv_bytes, file_path_str, dataset_name, cache_key)
        except Exception as exc:
            st.error(f"Could not read dataset: {exc}")
            return None, None, page

        val = meta["validation"]
        st.caption(
            f"{val['n_rows']:,} employees · {val['n_raw_columns']} fields · "
            f"{val['missing_values_total']} nulls"
        )
        return df, meta, page


def apply_sidebar_filters(df: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Render sidebar cohort filters and re-threshold Promotion Gap dynamically."""
    with st.sidebar:
        st.markdown('<div class="hr-rail-label">Workforce Filters</div>', unsafe_allow_html=True)

        depts = sorted(df["Department"].astype(str).unique().tolist())
        sel_depts = st.multiselect("Department", options=depts, default=[], key="flt_dept")

        role_pool = df[df["Department"].isin(sel_depts)] if sel_depts else df
        roles = sorted(role_pool["JobRole"].astype(str).unique().tolist())
        sel_roles = st.multiselect("Job Role", options=roles, default=[], key="flt_role")

        avail_stages = [s for s in CAREER_STAGE_ORDER if s in set(df["CareerStage"].astype(str))]
        extra_stages = sorted(set(df["CareerStage"].astype(str)) - set(avail_stages))
        stages = avail_stages + extra_stages
        sel_stages = st.multiselect("Career Stage", options=stages, default=[], key="flt_stage")

        gap_threshold = float(
            st.slider(
                "High Promotion Gap Threshold",
                min_value=45,
                max_value=85,
                value=65,
                step=5,
                key="flt_gap_thresh",
                help="Minimum Promotion Gap Score (0-100) to flag an employee as High Promotion Gap.",
            )
        )

        st.button("Reset Filters", on_click=_reset_filter_state, width="stretch")

    filtered = df.copy()
    if sel_depts:
        filtered = filtered[filtered["Department"].isin(sel_depts)]
    if sel_roles:
        filtered = filtered[filtered["JobRole"].isin(sel_roles)]
    if sel_stages:
        filtered = filtered[filtered["CareerStage"].isin(sel_stages)]

    if not filtered.empty:
        filtered["PromotionGapLevel"] = classify_promotion_gap(
            filtered["PromotionGapScore"],
            high_threshold=gap_threshold,
            medium_threshold=35.0,
        )
        filtered = assign_suggested_actions(filtered, high_gap_threshold=gap_threshold)

    return filtered, gap_threshold


def render_sidebar_reports(df: pd.DataFrame, meta: dict[str, Any]) -> None:
    """Render sidebar Word Report export tool."""
    with st.sidebar:
        st.markdown('<div class="hr-rail-label">Stakeholder Reports</div>', unsafe_allow_html=True)
        with st.expander("Word Reports (.docx)", expanded=False):
            st.caption("Generates a research paper and a 2-page plain-language executive summary using live numbers.")
            if st.button("Generate Word Reports", width="stretch"):
                tag = f"{meta['validation']['dataset_name']}:{len(df)}"
                docs = build_reports_cached(df, meta, tag)
                st.session_state["generated_reports"] = docs
            if "generated_reports" in st.session_state:
                docs = st.session_state["generated_reports"]
                st.download_button(
                    "Download Research Paper (.docx)",
                    data=docs["research_paper.docx"],
                    file_name="Career_Progression_Research_Paper.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    width="stretch",
                )
                st.download_button(
                    "Download Executive Summary (.docx)",
                    data=docs["executive_summary.docx"],
                    file_name="Executive_Summary_Government_Stakeholders.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    width="stretch",
                )


def render_workspace_definitions_drawer(meta: dict[str, Any]) -> None:
    """Provide clear HR metric definitions and data caveats on demand."""
    val = meta["validation"]
    if val["missing_expected_columns"] or val["duplicate_rows"] > 0:
        notes = []
        if val["duplicate_rows"] > 0:
            notes.append(f"{val['duplicate_rows']} exact duplicate row(s) removed")
        if val["missing_expected_columns"]:
            notes.append(f"optional columns absent: {', '.join(val['missing_expected_columns'])}")
        st.info("Data check notice: " + " · ".join(notes))

    with st.expander("Metric Definitions & Data Notes (How Career Bottlenecks Are Defined)", expanded=False):
        team_note = (
            "Grouped directly by ManagerID."
            if val["has_manager_id"]
            else "No ManagerID column exists in this CSV, so teams are grouped as Department × JobRole."
        )
        id_note = (
            "1-based row number assigned as EmployeeID (no ID column in CSV)."
            if val["employee_id_created_from_row"]
            else "Original EmployeeID preserved."
        )
        st.markdown(
            f"""
            <div class="hr-def-grid">
              <div class="hr-def-item">
                <strong>Promotion Gap Ratio</strong>
                Years Since Last Promotion ÷ max(Years at Company, 1). Measures how much of an employee's tenure passed without promotion.
              </div>
              <div class="hr-def-item">
                <strong>Role Stagnation Index</strong>
                Years in Current Role ÷ max(Years at Company, 1). Shows how locked an employee has remained in a single seat.
              </div>
              <div class="hr-def-item">
                <strong>Training Intensity & Need</strong>
                Training Times Last Year ÷ max(Years at Company, 1). Combined with promotion & role stagnation into Training Need (0–100).
              </div>
              <div class="hr-def-item">
                <strong>Manager Continuity (Stability)</strong>
                Years With Current Manager ÷ max(Years at Company, 1). Separates onboarding risk (&lt;0.25) from healthy continuity (0.25–0.65) and immobility (&gt;0.65).
              </div>
              <div class="hr-def-item">
                <strong>Retention Opportunity Index (0–100)</strong>
                Prioritizes active staff (Attrition = 0) with low exit risk, healthy engagement (&ge; 2.0/4), and clear stagnation so managers act before disengagement.
              </div>
              <div class="hr-def-item">
                <strong>Data Scope & Cross-Sectional Caveat</strong>
                {id_note} {team_note} Because there is no promotion history log, promotion pace and role movement are cross-sectional estimates.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_clustering_page(df: pd.DataFrame, meta: dict[str, Any], total_n: int) -> None:
    """Page 1: Career Path Segments & Bottleneck Root Causes."""
    ds_name = meta["validation"]["dataset_name"]
    render_page_header(
        title="Career Path Profiles & Bottlenecks",
        description=(
            "Groups employees by real career progression behavior — promotion wait, role movement, training pace, "
            "and manager continuity — to reveal which structural bottlenecks push staff toward leaving."
        ),
        scope_label=f"{ds_name} · Showing {len(df):,} of {total_n:,} employees",
    )
    render_workspace_definitions_drawer(meta)

    attr_rate = float(df["Attrition"].mean()) * 100.0
    high_gap_pct = float((df["PromotionGapLevel"] == "High").mean()) * 100.0
    mean_prom_gap = float(df["PromotionGapRatio"].mean()) * 100.0
    high_train_need_pct = float((df["TrainingNeedLevel"] == "High").mean()) * 100.0

    # Top segment by attrition within filtered set
    seg_attr = df.groupby("ClusterName", observed=False)["Attrition"].mean()
    top_risk_seg = str(seg_attr.idxmax()) if not seg_attr.empty else "N/A"
    top_risk_seg_rate = float(seg_attr.max() * 100.0) if not seg_attr.empty else 0.0

    render_kpi_cards(
        [
            {
                "label": "Workforce in Scope",
                "value": f"{len(df):,}",
                "note": f"{int((df['Attrition'] == 0).sum()):,} current · {int((df['Attrition'] == 1).sum()):,} departed",
                "ring_pct": (len(df) / max(1, total_n)) * 100.0,
                "ring_color": BRAND_INDIGO,
            },
            {
                "label": "Turnover Rate",
                "value": f"{attr_rate:.1f}%",
                "note": f"Highest segment: {top_risk_seg} ({top_risk_seg_rate:.1f}%)",
                "ring_pct": attr_rate,
                "ring_color": ALERT_ROSE,
            },
            {
                "label": "Avg Promotion Wait",
                "value": f"{mean_prom_gap:.1f}%",
                "note": f"{int((df['PromotionGapLevel'] == 'High').sum()):,} staff flagged High Promotion Gap",
                "ring_pct": high_gap_pct,
                "ring_color": CAUTION_AMBER,
            },
            {
                "label": "High Training Need",
                "value": f"{high_train_need_pct:.1f}%",
                "note": "Share scoring High on skill-refresh & progression urgency",
                "ring_pct": high_train_need_pct,
                "ring_color": HEALTH_TEAL,
            },
        ]
    )

    # Core Question Answer: Which Career Problems Push Employees Out?
    impact = compute_career_problem_impact(df)
    tenured_df = impact["tenured_over_2yrs"]
    tenured_n = impact["tenured_count"]
    early_n = impact["early_tenure_count"]
    tenured_attr_pct = impact["tenured_attrition"] * 100.0
    early_attr_pct = impact["early_tenure_attrition"] * 100.0

    if not tenured_df.empty:
        prom_row = tenured_df.loc[tenured_df["Column"] == "PromotionGapRatio"]
        p_stay = float(prom_row["ActiveMean"].iloc[0]) * 100.0 if not prom_row.empty else 0.0
        p_left = float(prom_row["LeaverMean"].iloc[0]) * 100.0 if not prom_row.empty else 0.0
        st.markdown(
            f"""
            <div class="hr-callout">
              <strong>Key Diagnosis — Why Employees Leave in This Cohort:</strong>
              Among tenured staff (&gt; 2 years at company, <strong>{tenured_n:,} employees</strong>,
              {tenured_attr_pct:.1f}% turnover), leavers spent <strong>{p_left:.1f}%</strong> of their tenure
              without a promotion vs <strong>{p_stay:.1f}%</strong> for colleagues who stayed. Meanwhile, newer hires
              (&le; 2 years, <strong>{early_n:,} employees</strong>) face onboarding vulnerability with
              <strong>{early_attr_pct:.1f}%</strong> turnover.
            </div>
            """,
            unsafe_allow_html=True,
        )

    col_left, col_right = st.columns(2)

    with col_left:
        # Career Segment Distribution & Attrition Rate
        seg_df = (
            df.groupby("ClusterName", observed=False)
            .agg(
                Employees=("EmployeeID", "count"),
                AttritionRate=("Attrition", "mean"),
                AvgPromGap=("PromotionGapRatio", "mean"),
                AvgRoleStag=("RoleStagnationIndex", "mean"),
            )
            .reset_index()
            .sort_values("Employees", ascending=True)
        )
        seg_df["AttritionPct"] = seg_df["AttritionRate"] * 100.0
        fig_seg = go.Figure()
        fig_seg.add_trace(
            go.Bar(
                y=seg_df["ClusterName"],
                x=seg_df["Employees"],
                orientation="h",
                marker_color=[CLUSTER_PALETTE.get(c, BRAND_INDIGO) for c in seg_df["ClusterName"]],
                text=[f"{n:,} ({r:.1f}% left)" for n, r in zip(seg_df["Employees"], seg_df["AttritionPct"])],
                textposition="outside",
                cliponaxis=False,
                hovertemplate=(
                    "<b>%{y}</b><br>Headcount: %{x:,}<br>"
                    "Turnover Rate: %{customdata[0]:.1f}%<br>"
                    "Avg Promotion Wait: %{customdata[1]:.1f}%<extra></extra>"
                ),
                customdata=np.column_stack([seg_df["AttritionPct"], seg_df["AvgPromGap"] * 100.0]),
            )
        )
        max_emp = max(10, int(seg_df["Employees"].max())) if not seg_df.empty else 10
        fig_seg.update_layout(
            title="Career Segments: Size & Turnover Rate",
            xaxis=dict(title="Employees", range=[0, max_emp * 1.28]),
            yaxis=dict(title=""),
        )
        style_plotly(fig_seg, height=340, show_legend=False)
        st.plotly_chart(fig_seg, width="stretch", config=PLOTLY_CONFIG)
        if not seg_df.empty:
            top_seg = seg_df.sort_values("AttritionPct", ascending=False).iloc[0]
            render_chart_takeaway(
                f"<strong>{top_seg['ClusterName']}</strong> shows the highest turnover at "
                f"<strong>{top_seg['AttritionPct']:.1f}%</strong> ({int(top_seg['Employees']):,} staff)."
            )

    with col_right:
        # Tenured Career Bottlenecks Comparison (100% Uniform Percentage Scale)
        tenured_sub = df[df["YearsAtCompany"] > 2]
        if not tenured_sub.empty:
            stayed_sub = tenured_sub[tenured_sub["Attrition"] == 0]
            left_sub = tenured_sub[tenured_sub["Attrition"] == 1]

            def _pct(frame: pd.DataFrame, col: str, is_ratio: bool) -> float:
                if frame.empty:
                    return 0.0
                if is_ratio:
                    return float(frame[col].mean()) * 100.0
                return float((frame[col] == "High").mean()) * 100.0

            sig_specs = [
                ("Promotion Wait", "PromotionGapRatio", True),
                ("Same-Role Time", "RoleStagnationIndex", True),
                ("Same-Manager Time", "ManagerStability", True),
                ("High Training Need", "TrainingNeedLevel", False),
            ]
            metrics_lbl = [s[0] for s in sig_specs]
            stay_vals = [_pct(stayed_sub, c, r) for _, c, r in sig_specs]
            left_vals = [_pct(left_sub, c, r) for _, c, r in sig_specs]

            fig_imp = go.Figure()
            fig_imp.add_trace(
                go.Bar(
                    name="Stayed (Active)",
                    x=metrics_lbl,
                    y=stay_vals,
                    marker_color=HEALTH_TEAL,
                    text=[f"{v:.1f}%" for v in stay_vals],
                    textposition="outside",
                )
            )
            fig_imp.add_trace(
                go.Bar(
                    name="Departed (Left)",
                    x=metrics_lbl,
                    y=left_vals,
                    marker_color=ALERT_ROSE,
                    text=[f"{v:.1f}%" for v in left_vals],
                    textposition="outside",
                )
            )
            max_y = max(25.0, max(stay_vals + left_vals) * 1.24)
            fig_imp.update_layout(
                title="Tenured Staff (>2 yrs): Stayed vs Left (%)",
                barmode="group",
                xaxis_title="",
                yaxis=dict(title="Percentage (%)", range=[0, max_y]),
            )
            style_plotly(fig_imp, height=340, show_legend=True)
            st.plotly_chart(fig_imp, width="stretch", config=PLOTLY_CONFIG)
            if left_sub.empty:
                render_chart_takeaway("Zero departed employees with >2 yrs tenure match the active filters.")
            else:
                render_chart_takeaway(
                    f"Among staff with >2 yrs tenure, leavers waited <strong>{left_vals[0]:.1f}%</strong> of tenure "
                    f"since promotion vs <strong>{stay_vals[0]:.1f}%</strong> for colleagues who stayed."
                )
        else:
            st.info("No tenured (>2 years) records match the current sidebar filters.")

    # Segment Profiles Summary Table
    st.markdown('<div class="hr-section-title">Career Segment Profiles Summary</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="hr-section-sub">Understand what each employee segment looks like and where turnover concentrates</div>',
        unsafe_allow_html=True,
    )
    prof_tbl = (
        df.groupby("ClusterName", observed=False)
        .agg(
            Employees=("EmployeeID", "count"),
            SharePct=("EmployeeID", lambda s: len(s) / max(1, len(df)) * 100.0),
            AttritionPct=("Attrition", lambda s: s.mean() * 100.0),
            YearsAtCompany=("YearsAtCompany", "mean"),
            YearsSinceLastPromotion=("YearsSinceLastPromotion", "mean"),
            PromotionWaitPct=("PromotionGapRatio", lambda s: s.mean() * 100.0),
            RoleStagnationPct=("RoleStagnationIndex", lambda s: s.mean() * 100.0),
            TrainingTimesLastYear=("TrainingTimesLastYear", "mean"),
            ManagerContinuityPct=("ManagerStability", lambda s: s.mean() * 100.0),
        )
        .reset_index()
        .sort_values("AttritionPct", ascending=False)
    )
    prof_tbl["Typical Profile"] = prof_tbl["ClusterName"].map(
        lambda x: CLUSTER_DESCRIPTIONS.get(x, "Distinct workforce career pattern")
    )
    prof_tbl = prof_tbl.rename(
        columns={
            "ClusterName": "Career Segment",
            "SharePct": "Workforce Share (%)",
            "AttritionPct": "Turnover Rate (%)",
            "YearsAtCompany": "Avg Tenure (Yrs)",
            "YearsSinceLastPromotion": "Avg Yrs Since Promo",
            "PromotionWaitPct": "Avg Promotion Wait (%)",
            "RoleStagnationPct": "Avg Role Stagnation (%)",
            "TrainingTimesLastYear": "Avg Trainings/Yr",
            "ManagerContinuityPct": "Avg Manager Continuity (%)",
        }
    )
    for c in prof_tbl.columns:
        if c not in ("Career Segment", "Typical Profile", "Employees"):
            prof_tbl[c] = prof_tbl[c].round(1)
    ordered_prof_cols = [
        "Career Segment",
        "Typical Profile",
        "Employees",
        "Turnover Rate (%)",
        "Avg Promotion Wait (%)",
        "Avg Tenure (Yrs)",
        "Avg Yrs Since Promo",
        "Avg Trainings/Yr",
        "Avg Manager Continuity (%)",
    ]
    st.dataframe(
        prof_tbl[ordered_prof_cols],
        width="stretch",
        hide_index=True,
        column_config={
            "Turnover Rate (%)": st.column_config.ProgressColumn(
                "Turnover Rate (%)", min_value=0, max_value=100, format="%.1f%%"
            ),
            "Avg Promotion Wait (%)": st.column_config.ProgressColumn(
                "Avg Promotion Wait (%)", min_value=0, max_value=100, format="%.1f%%"
            ),
        },
    )

    # Cluster Explorer
    st.markdown('<div class="hr-section-title">Segment Employee Explorer</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="hr-section-sub">Inspect individuals inside any career segment and see their recommended next step</div>',
        unsafe_allow_html=True,
    )
    cluster_names = prof_tbl["Career Segment"].tolist() if not prof_tbl.empty else sorted(df["ClusterName"].unique().tolist())
    default_cluster_idx = (
        cluster_names.index("Promotion-Stalled Stagnation")
        if "Promotion-Stalled Stagnation" in cluster_names
        else 0
    )

    exp_col1, exp_col2 = st.columns([1.2, 2.0])
    with exp_col1:
        selected_cluster = st.selectbox(
            "Select Career Segment",
            options=cluster_names,
            index=default_cluster_idx,
            key="p1_cluster_select",
        )
    with exp_col2:
        search_txt = st.text_input(
            "Search by Employee ID, Department, Role, or Action",
            value="",
            placeholder="e.g. Sales or Promotion Review",
            key="p1_search",
        )

    seg_rows = df[df["ClusterName"] == selected_cluster].copy()
    if search_txt.strip():
        q = search_txt.strip().lower()
        mask = (
            seg_rows["EmployeeID"].astype(str).str.lower().str.contains(q, regex=False)
            | seg_rows["Department"].astype(str).str.lower().str.contains(q, regex=False)
            | seg_rows["JobRole"].astype(str).str.lower().str.contains(q, regex=False)
            | seg_rows["SuggestedAction"].astype(str).str.lower().str.contains(q, regex=False)
        )
        seg_rows = seg_rows[mask]

    show_cols = [
        "EmployeeID",
        "Department",
        "JobRole",
        "CareerStage",
        "YearsAtCompany",
        "YearsSinceLastPromotion",
        "YearsInCurrentRole",
        "PromotionGapScore",
        "PromotionGapLevel",
        "TrainingNeedLevel",
        "SuggestedAction",
        "Attrition",
    ]
    seg_display = seg_rows[show_cols].sort_values("PromotionGapScore", ascending=False).copy()
    seg_display["PromotionGapScore"] = seg_display["PromotionGapScore"].round(1)
    st.dataframe(
        seg_display,
        width="stretch",
        hide_index=True,
        height=300,
        column_config={
            "PromotionGapScore": st.column_config.ProgressColumn(
                "Promotion Gap Score", min_value=0, max_value=100, format="%.1f"
            ),
        },
    )

    # Collapsible Model Diagnostics & Viva Metrics Drawer
    cinfo = meta["clustering"]
    oinfo = meta["outliers"]
    with st.expander("Model Validation & Viva Diagnostics (Clustering Technical Metrics)", expanded=False):
        st.markdown(
            f"**Clustering Method:** K-Means (`k = {cinfo['chosen_k']}`, Silhouette = `{cinfo['silhouette_inliers']:.4f}`) "
            f"validated against Ward Hierarchical Clustering (**Adjusted Rand Index = {cinfo['ari_vs_hierarchical']:.4f}**). "
            f"**Sensitive Columns Excluded:** `Attrition`, `Gender`, `Age`, `MaritalStatus`. "
            f"**Outlier Handling:** `{oinfo['n_outliers']}` late-career outliers (`TotalWorkingYears > {oinfo['total_working_years_fence']:.1f}` or "
            f"`YearsAtCompany > {oinfo['years_at_company_fence']:.1f}`) were excluded during model fitting and scored afterward."
        )
        diag_c1, diag_c2 = st.columns(2)
        with diag_c1:
            k_eval = cinfo["k_evaluation"]
            fig_k = make_subplots(specs=[[{"secondary_y": True}]])
            fig_k.add_trace(
                go.Scatter(
                    x=k_eval["k"],
                    y=k_eval["silhouette"],
                    mode="lines+markers",
                    name="Silhouette Score",
                    line=dict(color=BRAND_INDIGO, width=2.5),
                    marker=dict(size=7),
                ),
                secondary_y=False,
            )
            fig_k.add_trace(
                go.Scatter(
                    x=k_eval["k"],
                    y=k_eval["inertia"],
                    mode="lines+markers",
                    name="Inertia (Elbow)",
                    line=dict(color=CAUTION_AMBER, width=2, dash="dot"),
                    marker=dict(size=6),
                ),
                secondary_y=True,
            )
            fig_k.add_vline(x=cinfo["chosen_k"], line_dash="dash", line_color=HEALTH_TEAL)
            fig_k.update_layout(title="K Selection: Silhouette & Elbow Curves", xaxis_title="Number of Clusters (k)")
            fig_k.update_yaxes(title_text="Silhouette", secondary_y=False)
            fig_k.update_yaxes(title_text="Inertia", secondary_y=True, showgrid=False)
            style_plotly(fig_k, height=300, show_legend=True)
            st.plotly_chart(fig_k, width="stretch", config=PLOTLY_CONFIG)

        with diag_c2:
            pca_var = cinfo["pca_explained_variance"]
            fig_pca = px.scatter(
                df,
                x="PC1",
                y="PC2",
                color="ClusterName",
                color_discrete_map=CLUSTER_PALETTE,
                hover_data=["EmployeeID", "Department", "JobRole", "YearsAtCompany", "YearsSinceLastPromotion"],
                opacity=0.72,
                title=f"2D Career Space (PCA: {pca_var[0]*100:.1f}% + {pca_var[1]*100:.1f}% variance)",
            )
            style_plotly(fig_pca, height=300, show_legend=True)
            st.plotly_chart(fig_pca, width="stretch", config=PLOTLY_CONFIG)


def render_promotion_gap_page(df: pd.DataFrame, gap_threshold: float, ds_name: str, total_n: int) -> None:
    """Page 2: Promotion Delay & Role Stagnation Monitor."""
    render_page_header(
        title="Promotion Delay & Role Stagnation Monitor",
        description=(
            "Pinpoints teams, job roles, and individual employees stalled without upward mobility or recent training, "
            "and rules each person into a clear HR intervention."
        ),
        scope_label=f"{ds_name} · High-Gap Cutoff {gap_threshold:.0f}/100 · {len(df):,}/{total_n:,} staff",
    )

    high_df = df[df["PromotionGapLevel"] == "High"]
    med_df = df[df["PromotionGapLevel"] == "Medium"]
    high_pct = (len(high_df) / max(1, len(df))) * 100.0
    mean_score = float(df["PromotionGapScore"].mean())
    role_stag_pct = float(df["RoleStagnationIndex"].mean()) * 100.0
    train_high_pct = float((df["TrainingNeedLevel"] == "High").mean()) * 100.0

    render_kpi_cards(
        [
            {
                "label": f"High Promotion Gap (>={gap_threshold:.0f})",
                "value": f"{len(high_df):,}",
                "note": f"{len(med_df):,} additional employees in Medium watch tier (35–{gap_threshold:.0f})",
                "ring_pct": high_pct,
                "ring_color": ALERT_ROSE,
            },
            {
                "label": "Avg Promotion Gap Score",
                "value": f"{mean_score:.1f} / 100",
                "note": "Combines promotion wait, same-role stay, segment baseline & training need",
                "ring_pct": mean_score,
                "ring_color": BRAND_INDIGO,
            },
            {
                "label": "Avg Time in Same Role",
                "value": f"{role_stag_pct:.1f}%",
                "note": f"Mean {df['YearsInCurrentRole'].mean():.1f} yrs in current role across scope",
                "ring_pct": role_stag_pct,
                "ring_color": CAUTION_AMBER,
            },
            {
                "label": "Training Needed Urgently",
                "value": f"{int((df['TrainingNeedLevel'] == 'High').sum()):,}",
                "note": "Staff needing skill refresh to unlock role progression",
                "ring_pct": train_high_pct,
                "ring_color": HEALTH_TEAL,
            },
        ]
    )

    # Role-Level Bottleneck Analysis
    role_df = (
        df.groupby(["Department", "JobRole"], observed=False)
        .agg(
            Employees=("EmployeeID", "count"),
            HighGapCount=("PromotionGapLevel", lambda s: int((s == "High").sum())),
            AvgPromotionGapScore=("PromotionGapScore", "mean"),
            AvgRoleStagnationPct=("RoleStagnationIndex", lambda s: s.mean() * 100.0),
            AvgYearsSincePromotion=("YearsSinceLastPromotion", "mean"),
            AttritionPct=("Attrition", lambda s: s.mean() * 100.0),
        )
        .reset_index()
        .sort_values("AvgPromotionGapScore", ascending=False)
    )

    col_r1, col_r2 = st.columns([1.3, 1.0])

    with col_r1:
        top_roles = role_df.head(10).sort_values("AvgPromotionGapScore", ascending=True)
        fig_role = go.Figure()
        fig_role.add_trace(
            go.Bar(
                y=top_roles["JobRole"] + " (" + top_roles["Department"] + ")",
                x=top_roles["AvgPromotionGapScore"],
                orientation="h",
                marker_color=[
                    ALERT_ROSE if s >= gap_threshold else (CAUTION_AMBER if s >= 45 else HEALTH_TEAL)
                    for s in top_roles["AvgPromotionGapScore"]
                ],
                text=[f"{s:.1f} ({hc} high)" for s, hc in zip(top_roles["AvgPromotionGapScore"], top_roles["HighGapCount"])],
                textposition="outside",
                cliponaxis=False,
            )
        )
        fig_role.add_vline(
            x=gap_threshold,
            line_dash="dash",
            line_color=BRAND_INDIGO,
            annotation_text=f"Cutoff: {gap_threshold:.0f}",
            annotation_position="top right",
            annotation_font=dict(size=11, color=BRAND_INDIGO_TEXT),
        )
        fig_role.update_layout(
            title="Highest Promotion Gap Score by Role",
            xaxis=dict(title="Average Promotion Gap Score (0–100)", range=[0, 112]),
            yaxis=dict(title=""),
        )
        style_plotly(fig_role, height=350, show_legend=False)
        st.plotly_chart(fig_role, width="stretch", config=PLOTLY_CONFIG)
        if not role_df.empty:
            r_top = role_df.iloc[0]
            render_chart_takeaway(
                f"<strong>{r_top['JobRole']}</strong> ({r_top['Department']}) leads backlog severity with avg score "
                f"<strong>{r_top['AvgPromotionGapScore']:.1f}</strong> and <strong>{int(r_top['HighGapCount'])}</strong> high-gap staff."
            )

    with col_r2:
        act_counts = (
            df["SuggestedAction"]
            .value_counts()
            .rename_axis("SuggestedAction")
            .reset_index(name="Employees")
            .sort_values("Employees", ascending=True)
        )
        fig_act = go.Figure()
        fig_act.add_trace(
            go.Bar(
                y=act_counts["SuggestedAction"],
                x=act_counts["Employees"],
                orientation="h",
                marker_color=[ACTION_PALETTE.get(a, BRAND_INDIGO) for a in act_counts["SuggestedAction"]],
                text=[f"{n:,} ({n / max(1, len(df)) * 100:.1f}%)" for n in act_counts["Employees"]],
                textposition="outside",
                cliponaxis=False,
            )
        )
        max_a = max(5, int(act_counts["Employees"].max())) if not act_counts.empty else 5
        fig_act.update_layout(
            title="Recommended HR Actions Across Cohort",
            xaxis=dict(title="Employees", range=[0, max_a * 1.32]),
            yaxis=dict(title=""),
        )
        style_plotly(fig_act, height=350, show_legend=False)
        st.plotly_chart(fig_act, width="stretch", config=PLOTLY_CONFIG)
        if not act_counts.empty:
            a_top = act_counts.iloc[-1]
            render_chart_takeaway(
                f"Most frequent next step is <strong>{a_top['SuggestedAction']}</strong> "
                f"({int(a_top['Employees']):,} staff — {int(a_top['Employees'])/max(1,len(df))*100:.1f}% of scope)."
            )

    st.markdown('<div class="hr-section-title">Role-Level Promotion & Stagnation Table</div>', unsafe_allow_html=True)
    role_disp = role_df.copy()
    for col in ["AvgPromotionGapScore", "AvgRoleStagnationPct", "AvgYearsSincePromotion", "AttritionPct"]:
        role_disp[col] = role_disp[col].round(1)
    role_disp = role_disp.rename(
        columns={
            "HighGapCount": "High-Gap Staff",
            "AvgPromotionGapScore": "Avg Gap Score",
            "AvgRoleStagnationPct": "Role Stagnation (%)",
            "AvgYearsSincePromotion": "Avg Yrs Since Promo",
            "AttritionPct": "Turnover Rate (%)",
        }
    )
    st.dataframe(
        role_disp,
        width="stretch",
        hide_index=True,
        height=250,
        column_config={
            "Avg Gap Score": st.column_config.ProgressColumn(
                "Avg Gap Score", min_value=0, max_value=100, format="%.1f"
            ),
            "Turnover Rate (%)": st.column_config.ProgressColumn(
                "Turnover Rate (%)", min_value=0, max_value=100, format="%.1f%%"
            ),
        },
    )

    # High-Gap Employee Queue
    st.markdown(
        f'<div class="hr-section-title">Flagged High-Gap Employees (Score &ge; {gap_threshold:.0f})</div>',
        unsafe_allow_html=True,
    )
    queue_df = high_df if not high_df.empty else df.sort_values("PromotionGapScore", ascending=False).head(50)
    if high_df.empty:
        st.info(f"No employees exceed threshold {gap_threshold:.0f} under current filters; displaying top 50 highest scores instead.")

    q_filt1, q_filt2 = st.columns([2.0, 1.1])
    with q_filt1:
        search_q = st.text_input(
            "Filter Queue by Employee ID, Department, Role, or Action",
            value="",
            placeholder="Type Employee ID (e.g. 1362) or role name",
            key="p2_search",
        )
    with q_filt2:
        action_opts = ["All Actions"] + sorted(queue_df["SuggestedAction"].unique().tolist())
        sel_action = st.selectbox(
            "Filter by Recommended Action",
            options=action_opts,
            index=0,
            key="p2_action_filter",
        )

    if sel_action != "All Actions":
        queue_df = queue_df[queue_df["SuggestedAction"] == sel_action]

    if search_q.strip():
        q = search_q.strip().lower()
        mask = (
            queue_df["EmployeeID"].astype(str).str.lower().str.contains(q, regex=False)
            | queue_df["Department"].astype(str).str.lower().str.contains(q, regex=False)
            | queue_df["JobRole"].astype(str).str.lower().str.contains(q, regex=False)
            | queue_df["SuggestedAction"].astype(str).str.lower().str.contains(q, regex=False)
        )
        queue_df = queue_df[mask]

    q_cols = [
        "EmployeeID",
        "Department",
        "JobRole",
        "YearsAtCompany",
        "YearsSinceLastPromotion",
        "YearsInCurrentRole",
        "PromotionGapScore",
        "PromotionGapLevel",
        "TrainingNeedLevel",
        "SuggestedAction",
        "ActionRationale",
    ]
    q_disp = queue_df[q_cols].sort_values("PromotionGapScore", ascending=False).copy()
    q_disp["PromotionGapScore"] = q_disp["PromotionGapScore"].round(1)
    st.dataframe(
        q_disp,
        width="stretch",
        hide_index=True,
        height=320,
        column_config={
            "PromotionGapScore": st.column_config.ProgressColumn(
                "Promotion Gap Score", min_value=0, max_value=100, format="%.1f"
            ),
        },
    )

    with st.expander("How Promotion Gap Score & Suggested Actions Are Calculated (Viva Reference)", expanded=False):
        st.markdown(
            f"""
            - **Promotion Gap Score (0–100):** `100 × (0.40 × clip(PromotionGapRatio, 0, 1) + 0.25 × clip(RoleStagnationIndex, 0, 1) + 0.15 × (1 - clip(TrainingIntensity / 2, 0, 1)) + 0.20 × ClusterStagnationWeight)`
            - **Tiers:** Low (`< 35`), Medium (`35 to < {gap_threshold:.0f}`), High (`>= {gap_threshold:.0f}`).
            - **Readable Action Rules (exact evaluation order):**
              1. **Promotion Review:** High Promotion Gap (`>= {gap_threshold:.0f}`) with `YearsSinceLastPromotion >= 3` and `PerformanceRating >= 3`, OR `PromotionGapRatio >= 0.55` with `YearsSinceLastPromotion >= 2`.
              2. **Role Rotation:** Prolonged seat stagnation (`RoleStagnationIndex >= 0.65` with `YearsInCurrentRole >= 3`), OR High Promotion Gap (`>= {gap_threshold:.0f}`) with `RoleStagnationIndex >= 0.50`.
              3. **Manager Check-in:** Low manager stability (`< 0.25` at `>= 1` yr tenure), `YearsWithCurrManager <= 1` with `RelationshipSatisfaction <= 2`, OR `ManagerStability < 0.40` with `PromotionGapScore >= 50`.
              4. **Training:** High Training Need (`High`), `<= 1` session last year, OR `PromotionGapScore >= 45`.
              5. **Maintain Current Path:** Progression and continuity currently balanced.
            """
        )


def render_retention_page(df: pd.DataFrame, meta: dict[str, Any], gap_threshold: float, total_n: int) -> None:
    """Page 3: Retention Opportunity Panel — Who to Help Before They Disengage."""
    ds_name = meta["validation"]["dataset_name"]
    render_page_header(
        title="Retention Opportunity Panel",
        description=(
            "Finds current employees (Attrition = 0) who still have healthy engagement and manageable exit risk, "
            "yet face career stagnation — giving HR an early window to retain them before they disengage."
        ),
        scope_label=f"{ds_name} · {len(df):,}/{total_n:,} employees",
    )

    # Interactive control panel cleanly housed inside bordered white controls
    with st.container(border=True):
        ctrl1, ctrl2, ctrl3 = st.columns([1.3, 1.5, 1.2])
        with ctrl1:
            eligible_only = st.checkbox(
                "Show only Retention-Eligible priority staff",
                value=True,
                key="p3_eligible_only",
                help="Filters strictly to active employees with Flight Risk below cutoff, Engagement >= 2.0/4, and clear stagnation.",
            )
        with ctrl2:
            risk_cutoff = float(
                st.slider(
                    "Max Flight-Risk Cutoff (Logistic Regression Filter)",
                    min_value=0.15,
                    max_value=0.60,
                    value=0.35,
                    step=0.05,
                    key="flt_risk_cutoff",
                    help="Employees below this predicted exit probability are prioritized for proactive retention before disengagement.",
                )
            )
        with ctrl3:
            st.caption("Minimum Engagement Gate")
            st.markdown("**Job Satisfaction & Involvement Avg ≥ 2.0 / 4.0**")

    # Live recomputation for filtered cohort using exact risk_cutoff + gap_threshold
    scored_df, _ = compute_retention_opportunity_index(
        df,
        high_gap_threshold=gap_threshold,
        risk_cutoff=risk_cutoff,
        min_engagement=2.0,
    )
    scored_df = assign_suggested_actions(scored_df, high_gap_threshold=gap_threshold)

    active_df = scored_df[scored_df["Attrition"] == 0].copy()
    elig_df = scored_df[scored_df["RetentionEligible"]].sort_values(
        "RetentionOpportunityIndex", ascending=False
    ).copy()

    elig_share_active = (len(elig_df) / max(1, len(active_df))) * 100.0
    mean_ret_score = float(elig_df["RetentionOpportunityIndex"].mean()) if not elig_df.empty else 0.0
    promo_ready = int((elig_df["SuggestedAction"] == "Promotion Review").sum()) if not elig_df.empty else 0

    render_kpi_cards(
        [
            {
                "label": "Current Active Staff",
                "value": f"{len(active_df):,}",
                "note": f"{int((scored_df['Attrition'] == 1).sum()):,} already departed excluded",
                "ring_pct": (len(active_df) / max(1, len(scored_df))) * 100.0,
                "ring_color": SLATE_BLUE,
            },
            {
                "label": "Priority Retainable Staff",
                "value": f"{len(elig_df):,}",
                "note": f"{elig_share_active:.1f}% of current workforce fits proactive window",
                "ring_pct": elig_share_active,
                "ring_color": HEALTH_TEAL,
            },
            {
                "label": "Avg Opportunity Score",
                "value": f"{mean_ret_score:.1f} / 100",
                "note": "Higher = stronger engagement + lower risk + clearer stagnation fix",
                "ring_pct": mean_ret_score,
                "ring_color": BRAND_INDIGO,
            },
            {
                "label": "Immediate Promotion Reviews",
                "value": f"{promo_ready:,}",
                "note": f"{int((elig_df['SuggestedAction'] == 'Role Rotation').sum()):,} recommended for Role Rotation",
                "ring_pct": (promo_ready / max(1, len(elig_df))) * 100.0 if len(elig_df) else 0.0,
                "ring_color": CAUTION_AMBER,
            },
        ]
    )

    col_funnel, col_drivers = st.columns(2)

    with col_funnel:
        status_counts = (
            scored_df["RetentionStatus"]
            .value_counts()
            .rename_axis("Status")
            .reset_index(name="Employees")
            .sort_values("Employees", ascending=True)
        )
        status_colors = {
            "Eligible Priority": HEALTH_TEAL,
            "Excluded: Low Stagnation": SLATE_MID,
            "Excluded: High Flight Risk": ALERT_ROSE,
            "Excluded: Low Engagement": CAUTION_AMBER,
            "Exited (Attrition=1)": BORDER_STRONG,
        }
        status_labels = {
            "Eligible Priority": "Priority Retainable",
            "Excluded: Low Stagnation": "Skipped: Balanced Growth",
            "Excluded: High Flight Risk": "Skipped: High Exit Risk",
            "Excluded: Low Engagement": "Skipped: Low Engagement",
            "Exited (Attrition=1)": "Already Departed",
        }
        status_counts["DisplayStatus"] = status_counts["Status"].map(lambda s: status_labels.get(s, s))
        fig_status = go.Figure()
        fig_status.add_trace(
            go.Bar(
                y=status_counts["DisplayStatus"],
                x=status_counts["Employees"],
                orientation="h",
                marker_color=[status_colors.get(s, BRAND_INDIGO) for s in status_counts["Status"]],
                text=[f"{n:,} ({n / max(1, len(scored_df)) * 100:.1f}%)" for n in status_counts["Employees"]],
                textposition="outside",
                cliponaxis=False,
            )
        )
        max_s = max(5, int(status_counts["Employees"].max())) if not status_counts.empty else 5
        fig_status.update_layout(
            title="How Priority Retainable Staff Are Screened",
            xaxis=dict(title="Employees", range=[0, max_s * 1.34]),
            yaxis=dict(title=""),
        )
        style_plotly(fig_status, height=340, show_legend=False)
        st.plotly_chart(fig_status, width="stretch", config=PLOTLY_CONFIG)
        render_chart_takeaway(
            f"<strong>{len(elig_df):,}</strong> current employees ({elig_share_active:.1f}% of active staff) pass all gates: "
            f"healthy engagement, exit risk &lt; {risk_cutoff:.2f}, and clear progression stagnation."
        )

    with col_drivers:
        coef_list = meta["attrition_model"].get("career_driver_coefficients", [])
        if coef_list:
            cdf = pd.DataFrame(coef_list)
            cdf["AbsCoef"] = cdf["Coefficient"].abs()
            top_c = cdf.sort_values("AbsCoef", ascending=False).head(8).sort_values("Coefficient")
            top_c["DisplayLabel"] = top_c["Feature"].map(_format_driver_label)
            fig_drv = go.Figure()
            fig_drv.add_trace(
                go.Bar(
                    y=top_c["DisplayLabel"],
                    x=top_c["Coefficient"],
                    orientation="h",
                    marker_color=[ALERT_ROSE if v > 0 else HEALTH_TEAL for v in top_c["Coefficient"]],
                    text=[f"{v:+.2f}" for v in top_c["Coefficient"]],
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{y}</b><br>Model Influence: %{x:+.3f}<extra></extra>",
                )
            )
            fig_drv.add_vline(x=0, line_color=BORDER_STRONG, line_width=1.2)
            max_abs = max(0.5, float(top_c["AbsCoef"].max()) * 1.30)
            fig_drv.update_layout(
                title="Top Factors Pushing Staff Out vs Keeping Them",
                xaxis=dict(
                    title="← Supports Retention  |  Increases Exit Risk →",
                    range=[-max_abs, max_abs],
                ),
                yaxis=dict(title=""),
            )
            style_plotly(fig_drv, height=340, show_legend=False)
            st.plotly_chart(fig_drv, width="stretch", config=PLOTLY_CONFIG)
            pos_row = top_c[top_c["Coefficient"] > 0].sort_values("Coefficient", ascending=False)
            neg_row = top_c[top_c["Coefficient"] < 0].sort_values("Coefficient", ascending=True)
            pos_txt = pos_row.iloc[0]["DisplayLabel"] if not pos_row.empty else "Overtime / Promotion Delay"
            neg_txt = neg_row.iloc[0]["DisplayLabel"] if not neg_row.empty else "Training / Tenure"
            render_chart_takeaway(
                f"<strong>{pos_txt}</strong> raises turnover pressure most strongly, while "
                f"<strong>{neg_txt}</strong> is the top protective factor."
            )
        else:
            st.info("Driver weights unavailable when dataset has only a single attrition class.")

    # Ranked Retention Table + Downloads
    display_pool = elig_df if eligible_only else active_df.sort_values("RetentionOpportunityIndex", ascending=False)
    list_title = (
        f"Ranked Retention Priority Queue ({len(display_pool):,} Eligible Staff)"
        if eligible_only
        else f"All Current Active Employees Ranked ({len(display_pool):,} Active Staff)"
    )

    head_col, dl_col1, dl_col2 = st.columns([2.2, 1.0, 1.0])
    with head_col:
        st.markdown(f'<div class="hr-section-title">{list_title}</div>', unsafe_allow_html=True)
    with dl_col1:
        st.download_button(
            "Download Priority List (CSV)",
            data=elig_df.to_csv(index=False).encode("utf-8"),
            file_name="retention_priority_candidates.csv",
            mime="text/csv",
            width="stretch",
        )
    with dl_col2:
        st.download_button(
            "Download Full Scored CSV",
            data=scored_df.to_csv(index=False).encode("utf-8"),
            file_name="workforce_full_scored.csv",
            mime="text/csv",
            width="stretch",
        )

    ret_cols = [
        "EmployeeID",
        "Department",
        "JobRole",
        "ClusterName",
        "RetentionOpportunityIndex",
        "RetentionStatus",
        "PromotionGapScore",
        "AttritionRisk",
        "EngagementAvg",
        "SuggestedAction",
        "ActionRationale",
    ]
    tbl_view = display_pool[ret_cols].copy()
    tbl_view["RetentionOpportunityIndex"] = tbl_view["RetentionOpportunityIndex"].round(1)
    tbl_view["PromotionGapScore"] = tbl_view["PromotionGapScore"].round(1)
    tbl_view["AttritionRisk"] = (tbl_view["AttritionRisk"] * 100.0).round(1)
    tbl_view["EngagementAvg"] = tbl_view["EngagementAvg"].round(2)
    tbl_view = tbl_view.rename(
        columns={
            "RetentionOpportunityIndex": "Opportunity Score",
            "AttritionRisk": "Flight Risk (%)",
            "EngagementAvg": "Engagement (1-4)",
        }
    )
    st.dataframe(
        tbl_view,
        width="stretch",
        hide_index=True,
        height=300,
        column_config={
            "Opportunity Score": st.column_config.ProgressColumn(
                "Opportunity Score", min_value=0, max_value=100, format="%.1f"
            ),
            "PromotionGapScore": st.column_config.ProgressColumn(
                "Promotion Gap Score", min_value=0, max_value=100, format="%.1f"
            ),
            "Flight Risk (%)": st.column_config.ProgressColumn(
                "Flight Risk (%)", min_value=0, max_value=100, format="%.1f%%"
            ),
        },
    )

    # Employee Action Card Inspector
    st.markdown('<div class="hr-section-title">Individual Retention Action Card</div>', unsafe_allow_html=True)
    inspect_source = display_pool if not display_pool.empty else active_df
    if not inspect_source.empty:
        top_inspect = inspect_source.head(150)
        labels = [
            f"ID {int(r.EmployeeID)} · {r.JobRole} ({r.Department}) — {r.SuggestedAction}"
            for r in top_inspect.itertuples()
        ]
        chosen_label = st.selectbox(
            "Inspect Employee Action Plan",
            options=labels,
            index=0,
            key="p3_emp_inspector",
        )
        chosen_idx = labels.index(chosen_label)
        emp = top_inspect.iloc[chosen_idx]
        act_color = ACTION_PALETTE.get(str(emp["SuggestedAction"]), BRAND_INDIGO)
        st.markdown(
            f"""
            <div class="hr-emp-card">
              <div class="hr-emp-top">
                <div>
                  <strong style="font-size:1rem;color:{TEXT_PRIMARY};">Employee #{int(emp['EmployeeID'])} — {emp['JobRole']}</strong>
                  <div style="font-size:0.8rem;color:{TEXT_MUTED};">{emp['Department']} · {emp['CareerStage']} · {emp['ClusterName']}</div>
                </div>
                <span class="hr-badge" style="background:{BRAND_INDIGO_SOFT};color:{act_color};border:1px solid #C7D2FE;">
                  Recommended: {emp['SuggestedAction']}
                </span>
              </div>
              <div class="hr-emp-metrics">
                <div class="hr-emp-metric-cell"><span>Opportunity Score</span><strong>{emp['RetentionOpportunityIndex']:.1f} / 100</strong></div>
                <div class="hr-emp-metric-cell"><span>Promotion Gap Score</span><strong>{emp['PromotionGapScore']:.1f} / 100</strong></div>
                <div class="hr-emp-metric-cell"><span>Predicted Flight Risk</span><strong>{emp['AttritionRisk']*100:.1f}%</strong></div>
                <div class="hr-emp-metric-cell"><span>Engagement Avg</span><strong>{emp['EngagementAvg']:.2f} / 4.0</strong></div>
              </div>
              <div style="font-size:0.85rem;color:{TEXT_SECONDARY};">
                <strong style="color:{TEXT_PRIMARY};">Manager Guidance:</strong> {emp['ActionRationale']}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.info("No active employees match the current filter selection.")

    # Collapsible Viva & Model Diagnostics Drawer
    lr = meta["attrition_model"]
    cm = lr["confusion_matrix"]
    with st.expander("Flight-Risk Filter & Retention Formula (Model Validation & Viva Metrics)", expanded=False):
        st_floor = max(35.0, float(gap_threshold) - 20.0)
        st.markdown(
            f"""
            - **Out-of-Fold Flight-Risk Filter (Stratified {lr['n_splits_used']}-Fold Logistic Regression):**
              Overall ROC-AUC = `{lr['roc_auc_all']:.4f}` (Inliers = `{lr['roc_auc_inliers']:.4f}`),
              Precision = `{lr['precision_all']:.4f}`, Recall = `{lr['recall_all']:.4f}`.
              Confusion Matrix (TN/FP/FN/TP): `{cm['tn']} / {cm['fp']} / {cm['fn']} / {cm['tp']}`.
              *(Used strictly to separate still-retainable active staff from imminent departures — never as a standalone black-box score.)*
            - **Retention Opportunity Index (0–100):** `100 × (0.30 × (1 - AttritionRisk) + 0.30 × EngagementNorm + 0.40 × StagnationSignal)`,
              where `StagnationSignal = 0.40 × clip(PromotionGapRatio, 0, 1) + 0.30 × clip(RoleStagnationIndex, 0, 1) + 0.30 × clip(YearsSinceLastPromotion / 7, 0, 1)`.
            - **Eligibility Gates:** `Attrition == 0`, `AttritionRisk < {risk_cutoff:.2f}`, `EngagementAvg >= 2.0`, `YearsAtCompany >= 2`, `PromotionGapScore >= {st_floor:.0f}`, and `(PromotionGapRatio >= 0.35 or RoleStagnationIndex >= 0.55)`.
            """
        )


def render_managerial_page(df: pd.DataFrame, meta: dict[str, Any], total_n: int) -> None:
    """Page 4: Manager Tenure vs Career Growth & Team-Level Signals."""
    ds_name = meta["validation"]["dataset_name"]
    render_page_header(
        title="Manager Continuity & Team Insights",
        description=(
            "Evaluates how manager stability affects career progression: separating early onboarding turnover risk "
            "from long same-manager stagnation across teams."
        ),
        scope_label=f"{ds_name} · {len(df):,}/{total_n:,} employees",
    )

    mgr_sum = compute_manager_stability_summary(df)
    team_df = mgr_sum["team_summary"]
    growth_df = mgr_sum["tenure_growth_summary"]
    tier_df = mgr_sum["tier_summary"]
    team_def = mgr_sum["team_definition"]
    corrs = mgr_sum["correlations"]

    healthy_n = int((df["ManagerStabilityImpact"] == "Healthy Continuity Window").sum())
    early_vuln_n = int((df["ManagerStabilityImpact"] == "Early-Tenure Vulnerability").sum())
    stagnant_mgr_n = int((df["ManagerStabilityImpact"] == "Extended Same-Manager Stagnation").sum())

    render_kpi_cards(
        [
            {
                "label": "Teams Evaluated",
                "value": f"{len(team_df):,}",
                "note": "Active functional groups within current filters",
                "ring_pct": 100.0 if len(team_df) else 0.0,
                "ring_color": BRAND_INDIGO,
            },
            {
                "label": "Healthy Continuity (25–65%)",
                "value": f"{healthy_n:,}",
                "note": "Balanced manager continuity supporting growth",
                "ring_pct": (healthy_n / max(1, len(df))) * 100.0,
                "ring_color": HEALTH_TEAL,
            },
            {
                "label": "Early Onboarding Risk",
                "value": f"{early_vuln_n:,}",
                "note": "Low manager stability & <= 2 yrs tenure — needs 1:1 support",
                "ring_pct": (early_vuln_n / max(1, len(df))) * 100.0,
                "ring_color": ALERT_ROSE,
            },
            {
                "label": "Long Same-Manager Stagnation",
                "value": f"{stagnant_mgr_n:,}",
                "note": "Over 65% of tenure with same manager — rotation review",
                "ring_pct": (stagnant_mgr_n / max(1, len(df))) * 100.0,
                "ring_color": CAUTION_AMBER,
            },
        ]
    )

    st.markdown(
        f"""
        <div class="hr-callout">
          <strong>Team Definition Note:</strong> {team_def}.
          Across the active cohort, longer manager continuity correlates with lower turnover
          (Spearman r = <strong>{corrs['manager_stability_vs_attrition_r']:+.3f}</strong>),
          yet correlates positively with extended time in the same role
          (r = <strong>{corrs['manager_stability_vs_role_stagnation_r']:+.3f}</strong>).
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Crisp Side-by-Side Single-Metric Manager Tenure Charts (Zero Dual-Axis Confusion)
    bands = growth_df["ManagerTenureBand"].astype(str).tolist()
    col_g1, col_g2 = st.columns(2)

    with col_g1:
        attr_vals = (growth_df["AttritionRate"] * 100.0).tolist()
        fig_m_attr = go.Figure()
        fig_m_attr.add_trace(
            go.Bar(
                x=bands,
                y=attr_vals,
                marker_color=[ALERT_ROSE if v >= 20.0 else (CAUTION_AMBER if v >= 13.0 else HEALTH_TEAL) for v in attr_vals],
                text=[f"{v:.1f}%" for v in attr_vals],
                textposition="outside",
                cliponaxis=False,
            )
        )
        max_attr_y = max(15.0, max(attr_vals) * 1.25) if attr_vals else 15.0
        fig_m_attr.update_layout(
            title="Turnover Rate (%) by Years With Manager",
            xaxis_title="Years With Current Manager",
            yaxis=dict(title="Turnover Rate (%)", range=[0, max_attr_y]),
        )
        style_plotly(fig_m_attr, height=320, show_legend=False)
        st.plotly_chart(fig_m_attr, width="stretch", config=PLOTLY_CONFIG)
        if attr_vals:
            render_chart_takeaway(
                f"Turnover peaks during onboarding (<strong>{bands[0]}</strong>: <strong>{attr_vals[0]:.1f}%</strong>) "
                f"and declines to <strong>{attr_vals[-1]:.1f}%</strong> at <strong>{bands[-1]}</strong>."
            )

    with col_g2:
        prom_vals = growth_df["AvgYearsSinceLastPromotion"].tolist()
        fig_m_prom = go.Figure()
        fig_m_prom.add_trace(
            go.Bar(
                x=bands,
                y=prom_vals,
                marker_color=BRAND_INDIGO,
                text=[f"{v:.1f} yrs" for v in prom_vals],
                textposition="outside",
                cliponaxis=False,
            )
        )
        max_prom_y = max(3.0, max(prom_vals) * 1.25) if prom_vals else 3.0
        fig_m_prom.update_layout(
            title="Average Years Since Last Promotion by Manager Tenure",
            xaxis_title="Years With Current Manager",
            yaxis=dict(title="Avg Years Without Promotion", range=[0, max_prom_y]),
        )
        style_plotly(fig_m_prom, height=320, show_legend=False)
        st.plotly_chart(fig_m_prom, width="stretch", config=PLOTLY_CONFIG)
        if prom_vals:
            render_chart_takeaway(
                f"Wait since promotion rises from <strong>{prom_vals[0]:.1f} yrs</strong> ({bands[0]}) "
                f"to <strong>{prom_vals[-1]:.1f} yrs</strong> under managers for <strong>{bands[-1]}</strong>."
            )

    col_sig, col_tier = st.columns([1.2, 1.0])

    with col_sig:
        # Manager Stability Impact Bar Breakdown
        imp_df = (
            df.groupby("ManagerStabilityImpact", observed=False)
            .agg(
                Employees=("EmployeeID", "count"),
                AttritionPct=("Attrition", lambda s: s.mean() * 100.0),
            )
            .reset_index()
            .sort_values("AttritionPct", ascending=True)
        )
        imp_colors = {
            "Early-Tenure Vulnerability": ALERT_ROSE,
            "Manager Disruption Risk": CAUTION_AMBER,
            "Extended Same-Manager Stagnation": BRAND_INDIGO,
            "Healthy Continuity Window": HEALTH_TEAL,
        }
        fig_imp = go.Figure()
        fig_imp.add_trace(
            go.Bar(
                y=imp_df["ManagerStabilityImpact"],
                x=imp_df["Employees"],
                orientation="h",
                marker_color=[imp_colors.get(n, SLATE_MID) for n in imp_df["ManagerStabilityImpact"]],
                text=[f"{n:,} ({r:.1f}% left)" for n, r in zip(imp_df["Employees"], imp_df["AttritionPct"])],
                textposition="outside",
                cliponaxis=False,
            )
        )
        max_imp = max(5, int(imp_df["Employees"].max())) if not imp_df.empty else 5
        fig_imp.update_layout(
            title="Workforce by Manager Continuity Signal",
            xaxis=dict(title="Employees", range=[0, max_imp * 1.35]),
            yaxis=dict(title=""),
        )
        style_plotly(fig_imp, height=265, show_legend=False, bottom_margin=44)
        st.plotly_chart(fig_imp, width="stretch", config=PLOTLY_CONFIG)

    with col_tier:
        st.markdown('<div class="hr-section-title">Continuity Tiers Summary</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="hr-section-sub">Turnover vs stagnation across manager stability bands</div>',
            unsafe_allow_html=True,
        )
        if not tier_df.empty:
            t_disp = tier_df[["ManagerStabilityTier", "Employees", "AttritionRate", "AvgPromotionGapRatio", "AvgRoleStagnationIndex"]].copy()
            t_disp["AttritionRate"] = (t_disp["AttritionRate"] * 100.0).round(1)
            t_disp["AvgPromotionGapRatio"] = (t_disp["AvgPromotionGapRatio"] * 100.0).round(1)
            t_disp["AvgRoleStagnationIndex"] = (t_disp["AvgRoleStagnationIndex"] * 100.0).round(1)
            t_disp = t_disp.rename(
                columns={
                    "ManagerStabilityTier": "Continuity Tier",
                    "AttritionRate": "Turnover %",
                    "AvgPromotionGapRatio": "Promo Wait %",
                    "AvgRoleStagnationIndex": "Role Stag %",
                }
            )
            st.dataframe(
                t_disp,
                width="stretch",
                hide_index=True,
                height=190,
                column_config={
                    "Turnover %": st.column_config.ProgressColumn(
                        "Turnover %", min_value=0, max_value=100, format="%.1f%%"
                    ),
                },
            )

    # Team Signals Scatter + Team Breakdown Table
    if not team_df.empty:
        avg_mgr_stab = float(team_df["AvgManagerStability"].mean()) * 100.0
        avg_prom_gap = float(team_df["AvgPromotionGapRatio"].mean()) * 100.0
        fig_team = px.scatter(
            team_df,
            x=team_df["AvgManagerStability"] * 100.0,
            y=team_df["AvgPromotionGapRatio"] * 100.0,
            size="Headcount",
            color=team_df["AttritionRate"] * 100.0,
            hover_name="Team",
            color_continuous_scale=[[0.0, HEALTH_TEAL], [0.5, CAUTION_AMBER], [1.0, ALERT_ROSE]],
            title=f"Team Map ({len(team_df)} Teams): Manager Continuity vs Promotion Wait",
        )
        fig_team.add_vline(x=avg_mgr_stab, line_dash="dot", line_color=BORDER_STRONG)
        fig_team.add_hline(y=avg_prom_gap, line_dash="dot", line_color=BORDER_STRONG)
        fig_team.update_layout(
            xaxis_title="Avg Manager Continuity (%)  [dashed = team average]",
            yaxis_title="Avg Promotion Wait (%)",
            coloraxis_colorbar=dict(title="Turnover %"),
        )
        style_plotly(fig_team, height=340, show_legend=False)
        st.plotly_chart(fig_team, width="stretch", config=PLOTLY_CONFIG)
        worst_team = team_df.sort_values("AttritionRate", ascending=False).iloc[0]
        render_chart_takeaway(
            f"Top-right quadrant teams face long waits even under steady managers; "
            f"<strong>{worst_team['Team']}</strong> has the highest team turnover at <strong>{worst_team['AttritionRate']*100:.1f}%</strong>."
        )

        st.markdown(f'<div class="hr-section-title">Team-Level Breakdown ({team_def})</div>', unsafe_allow_html=True)
        team_disp = team_df.copy()
        team_disp["AttritionRate"] = (team_disp["AttritionRate"] * 100.0).round(1)
        team_disp["AvgPromotionGapRatio"] = (team_disp["AvgPromotionGapRatio"] * 100.0).round(1)
        team_disp["AvgRoleStagnationIndex"] = (team_disp["AvgRoleStagnationIndex"] * 100.0).round(1)
        team_disp["AvgManagerStability"] = (team_disp["AvgManagerStability"] * 100.0).round(1)
        team_disp["AvgYearsAtCompany"] = team_disp["AvgYearsAtCompany"].round(1)
        team_disp["AvgYearsSinceLastPromotion"] = team_disp["AvgYearsSinceLastPromotion"].round(1)
        team_disp["AvgTrainingIntensity"] = team_disp["AvgTrainingIntensity"].round(2)
        team_disp = team_disp.rename(
            columns={
                "AttritionCount": "Departed",
                "AttritionRate": "Turnover %",
                "AvgYearsAtCompany": "Avg Tenure (Yrs)",
                "AvgYearsSinceLastPromotion": "Avg Yrs Since Promo",
                "AvgPromotionGapRatio": "Promo Wait %",
                "AvgRoleStagnationIndex": "Role Stag %",
                "AvgManagerStability": "Mgr Continuity %",
                "AvgTrainingIntensity": "Trainings/Yr/Tenure",
            }
        )
        st.dataframe(team_disp, width="stretch", hide_index=True)


def main() -> None:
    inject_design_system()
    df, meta, page = render_sidebar_source_and_nav()
    if df is None or meta is None:
        return

    total_n = len(df)
    filtered_df, gap_threshold = apply_sidebar_filters(df)
    render_sidebar_reports(df, meta)

    render_top_workflow_bar(page)

    if filtered_df.empty:
        st.warning("No employees match the current sidebar filters. Reset or widen filters to inspect cohorts.")
        return

    if page == "Career Path Clustering":
        render_clustering_page(filtered_df, meta, total_n)
    elif page == "Promotion Gap Monitor":
        render_promotion_gap_page(filtered_df, gap_threshold, meta["validation"]["dataset_name"], total_n)
    elif page == "Retention Opportunity":
        render_retention_page(filtered_df, meta, gap_threshold, total_n)
    else:
        render_managerial_page(filtered_df, meta, total_n)

    render_next_step_footer(page)


if __name__ == "__main__":
    main()
