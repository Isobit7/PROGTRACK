"""PROGTRACK — Warm HR Ledger for Career Progression & Retention Optimization."""

from __future__ import annotations

import hashlib
import io
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.features import CAREER_STAGE_ORDER, compute_manager_stability_summary
from src.preprocess import DEFAULT_DATA_PATH, discover_csv_files
from src.reporting import generate_reports_bytes
from src.scoring import (
    assign_suggested_actions,
    classify_promotion_gap,
    compute_retention_opportunity_index,
    run_full_pipeline,
)

# ── Warm HR Ledger Ramp (unslop Direction: Paper, Charcoal Ink, Teal + Terracotta) ──
BG_PAPER = "#F5F7F7"
SURFACE_CARD = "#FFFFFF"
SURFACE_RAISED = "#EFE9DF"
HAIRLINE = "rgba(31, 27, 22, 0.08)"
HAIRLINE_STRONG = "rgba(31, 27, 22, 0.16)"
GRID_LINE = "rgba(31, 27, 22, 0.06)"

TEXT_PRIMARY = "#193233"
TEXT_SECONDARY = "#5E554A"
TEXT_MUTED = "#7B7266"

ACCENT_TEAL = "#0F766E"
ACCENT_TEAL_INK = "#0B5550"
ACCENT_TEAL_SOFT = "#E6F2F0"

ALERT_RUST = "#C2410C"
ALERT_RUST_SOFT = "#FCEEE8"
CAUTION_AMBER = "#B45309"

NEUTRAL_STONE = "#CFC7BA"
NEUTRAL_TAUPE = "#A59B8C"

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
    "Early-Tenure Explorers": "Newer hires under 1 yr facing onboarding turnover pressure",
    "Promotion-Stalled Stagnation": "Experienced staff waiting years in the same tier without promotion",
    "Steady Contributors": "Balanced tenure, recent progression, and consistent manager support",
    "Long-Tenure Senior Veterans": "Long-tenured senior specialists with low voluntary exits",
    "Fast-Track Risers": "High-level staff advancing quickly with regular training",
    "High-Risk Stagnation": "Extended role and promotion stagnation paired with high exit risk",
}

DRIVER_LABELS = {
    "OverTime_Yes": "Frequent overtime",
    "OverTime_No": "No overtime",
    "YearsSinceLastPromotion": "Years since last promotion",
    "YearsInCurrentRole": "Years in current role",
    "YearsWithCurrManager": "Years with current manager",
    "YearsAtCompany": "Total company tenure",
    "TrainingTimesLastYear": "Training sessions last year",
    "PromotionGapRatio": "Promotion gap ratio",
    "RoleStagnationIndex": "Role stagnation index",
    "TrainingIntensity": "Training intensity",
    "ManagerStability": "Manager continuity ratio",
    "JobLevel": "Job level",
    "JobSatisfaction": "Job satisfaction",
    "EnvironmentSatisfaction": "Environment satisfaction",
    "JobInvolvement": "Job involvement",
    "WorkLifeBalance": "Work-life balance",
    "TotalWorkingYears": "Total working experience",
    "DistanceFromHome": "Commute distance",
    "BusinessTravel_Travel_Frequently": "Frequent business travel",
    "BusinessTravel_Non-Travel": "No business travel",
}

st.set_page_config(
    page_title="PROGTRACK · Career Progression & Retention",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)


def _format_driver_label(raw_name: str) -> str:
    if raw_name in DRIVER_LABELS:
        return DRIVER_LABELS[raw_name]
    return raw_name.replace("_", ": ")


def inject_design_system() -> None:
    """Apply Warm HR Ledger styling: 4px spacing scale, hairline borders, quiet typography."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@400;500;600&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {TEXT_PRIMARY};
            letter-spacing: 0;
        }}

        .stApp {{
            background-color: {BG_PAPER};
        }}

        .main .block-container {{
            padding: 24px 32px 40px 32px;
            max-width: 1440px;
        }}

        /* Sidebar rail (260-280px visual cadence, 4px rhythm) */
        [data-testid="stSidebar"] {{
            background-color: {SURFACE_CARD};
            border-right: 1px solid {HAIRLINE};
        }}
        [data-testid="stSidebar"] .block-container {{
            padding: 20px 16px 24px 16px;
        }}

        /* Quiet multiselect filter pills matching Teal tint */
        span[data-baseweb="tag"] {{
            background-color: {ACCENT_TEAL_SOFT} !important;
            color: {ACCENT_TEAL_INK} !important;
            border: 1px solid rgba(15, 118, 110, 0.22) !important;
            border-radius: 6px !important;
            font-weight: 500 !important;
            font-size: 12px !important;
            padding: 2px 6px !important;
        }}
        span[data-baseweb="tag"] svg {{
            fill: {ACCENT_TEAL_INK} !important;
        }}

        /* Controls & inputs on 8px radius */
        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div {{
            background-color: {SURFACE_CARD} !important;
            border: 1px solid {HAIRLINE_STRONG} !important;
            border-radius: 8px !important;
            min-height: 36px !important;
        }}

        /* Buttons: quiet surface & primary dark charcoal/teal */
        .stButton > button,
        .stDownloadButton > button {{
            border-radius: 8px !important;
            border: 1px solid {HAIRLINE_STRONG} !important;
            background-color: {SURFACE_CARD} !important;
            color: {TEXT_PRIMARY} !important;
            font-weight: 500 !important;
            font-size: 13px !important;
            line-height: 1.2 !important;
            min-height: 36px !important;
            padding: 8px 16px !important;
            transition: background-color 150ms cubic-bezier(0.22, 1, 0.36, 1),
                        border-color 150ms cubic-bezier(0.22, 1, 0.36, 1);
        }}
        .stButton > button:hover,
        .stDownloadButton > button:hover {{
            background-color: {SURFACE_RAISED} !important;
            border-color: {TEXT_SECONDARY} !important;
            color: {TEXT_PRIMARY} !important;
        }}
        .stButton > button[kind="primary"],
        .stButton > button[data-testid="baseButton-primary"] {{
            background-color: {ACCENT_TEAL} !important;
            border-color: {ACCENT_TEAL} !important;
            color: #FFFFFF !important;
            font-weight: 500 !important;
        }}
        .stButton > button[kind="primary"]:hover,
        .stButton > button[data-testid="baseButton-primary"]:hover {{
            background-color: {ACCENT_TEAL_INK} !important;
            border-color: {ACCENT_TEAL_INK} !important;
            color: #FFFFFF !important;
        }}

        [data-testid="stExpander"] {{
            background-color: {SURFACE_CARD};
            border: 1px solid {HAIRLINE};
            border-radius: 12px;
        }}

        [data-testid="stDataFrame"] {{
            border: 1px solid {HAIRLINE};
            border-radius: 12px;
            overflow: hidden;
            background-color: {SURFACE_CARD};
        }}

        /* Sidebar nav radio cadence */
        [data-testid="stSidebar"] [role="radiogroup"] label {{
            min-height: 32px;
            padding: 4px 8px;
            border-radius: 8px;
            margin-bottom: 4px;
            font-size: 14px;
            font-weight: 500;
            transition: background-color 140ms cubic-bezier(0.22, 1, 0.36, 1);
        }}
        [data-testid="stSidebar"] [role="radiogroup"] label:hover {{
            background-color: {SURFACE_RAISED};
        }}

        /* Brand header (flat hairline geometric mark + wordmark, no gradients) */
        .hr-brand {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding-bottom: 16px;
            border-bottom: 1px solid {HAIRLINE};
            margin-bottom: 20px;
        }}
        .hr-brand-title {{
            font-size: 16px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
            line-height: 1.1;
        }}
        .hr-brand-sub {{
            font-size: 12px;
            font-weight: 400;
            color: {TEXT_MUTED};
            margin-top: 2px;
        }}

        .hr-rail-label {{
            font-size: 12px;
            font-weight: 500;
            color: {TEXT_MUTED};
            margin: 20px 0 8px 0;
        }}

        /* Quiet page header (open on paper canvas, single hairline underline) */
        .hr-page-head {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: flex-end;
            gap: 12px;
            padding-bottom: 16px;
            border-bottom: 1px solid {HAIRLINE};
            margin: 16px 0 20px 0;
        }}
        .hr-page-title {{
            font-size: 28px;
            font-weight: 500;
            color: {TEXT_PRIMARY};
            letter-spacing: -0.015em;
            line-height: 1.15;
            margin: 0;
        }}
        .hr-page-sub {{
            font-size: 14px;
            font-weight: 400;
            color: {TEXT_SECONDARY};
            margin-top: 6px;
            max-width: 760px;
            line-height: 1.45;
        }}
        .hr-scope-meta {{
            font-family: 'IBM Plex Mono', monospace;
            font-size: 12px;
            font-weight: 400;
            color: {TEXT_MUTED};
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}

        /* 4 Compact Number-Only Stat Cards (zero rings, zero sparklines) */
        .hr-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}
        @media (max-width: 980px) {{
            .hr-kpi-grid {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
        }}
        .hr-kpi-card {{
            background: {SURFACE_CARD};
            border: 1px solid {HAIRLINE};
            border-radius: 12px;
            padding: 16px 20px;
        }}
        .hr-kpi-label {{
            font-size: 13px;
            font-weight: 400;
            color: {TEXT_SECONDARY};
            margin-bottom: 8px;
        }}
        .hr-kpi-value {{
            font-family: 'IBM Plex Mono', monospace;
            font-size: 28px;
            font-weight: 500;
            color: {TEXT_PRIMARY};
            line-height: 1;
            font-variant-numeric: tabular-nums;
        }}
        .hr-kpi-note {{
            font-size: 12px;
            font-weight: 400;
            color: {TEXT_MUTED};
            margin-top: 8px;
            line-height: 1.35;
        }}

        /* Structured 1/3 Side Ledger Card (different in kind from 2/3 primary chart) */
        .hr-ledger {{
            background: {SURFACE_CARD};
            border: 1px solid {HAIRLINE};
            border-radius: 12px;
            padding: 20px;
        }}
        .hr-ledger-title {{
            font-size: 15px;
            font-weight: 500;
            color: {TEXT_PRIMARY};
            margin-bottom: 4px;
        }}
        .hr-ledger-sub {{
            font-size: 12px;
            color: {TEXT_MUTED};
            margin-bottom: 16px;
        }}
        .hr-ledger-row {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 12px;
            padding: 10px 0;
            border-top: 1px solid {HAIRLINE};
        }}
        .hr-ledger-name {{
            font-size: 13px;
            font-weight: 500;
            color: {TEXT_PRIMARY};
        }}
        .hr-ledger-desc {{
            font-size: 12px;
            color: {TEXT_MUTED};
            margin-top: 2px;
        }}
        .hr-ledger-val {{
            font-family: 'IBM Plex Mono', monospace;
            font-size: 13px;
            font-weight: 500;
            color: {TEXT_PRIMARY};
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}

        /* Subtle 1-line chart takeaway strip */
        .hr-takeaway {{
            font-size: 13px;
            color: {TEXT_SECONDARY};
            padding: 8px 4px 16px 4px;
            line-height: 1.45;
        }}
        .hr-takeaway strong {{
            font-weight: 500;
            color: {TEXT_PRIMARY};
        }}

        .hr-section-title {{
            font-size: 16px;
            font-weight: 500;
            color: {TEXT_PRIMARY};
            margin: 24px 0 4px 0;
        }}
        .hr-section-sub {{
            font-size: 13px;
            color: {TEXT_MUTED};
            margin-bottom: 12px;
        }}

        /* Definition Grid inside Drawer */
        .hr-def-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 12px;
            margin-top: 8px;
        }}
        @media (max-width: 820px) {{
            .hr-def-grid {{
                grid-template-columns: 1fr;
            }}
        }}
        .hr-def-item {{
            background: {BG_PAPER};
            border: 1px solid {HAIRLINE};
            border-radius: 8px;
            padding: 12px 16px;
            font-size: 13px;
            color: {TEXT_SECONDARY};
            line-height: 1.45;
        }}
        .hr-def-item strong {{
            color: {TEXT_PRIMARY};
            font-weight: 500;
            display: block;
            margin-bottom: 4px;
        }}

        /* Personnel Intervention Dossier Card (Page 3) */
        .hr-dossier {{
            background: {SURFACE_CARD};
            border: 1px solid {HAIRLINE};
            border-radius: 12px;
            padding: 20px;
            margin-top: 8px;
        }}
        .hr-dossier-top {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            padding-bottom: 12px;
            border-bottom: 1px solid {HAIRLINE};
            margin-bottom: 16px;
        }}
        .hr-dossier-action {{
            font-family: 'IBM Plex Mono', monospace;
            font-size: 12px;
            font-weight: 500;
            color: {ACCENT_TEAL_INK};
            background: {ACCENT_TEAL_SOFT};
            padding: 4px 10px;
            border-radius: 6px;
        }}
        .hr-dossier-grid {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }}
        .hr-dossier-cell {{
            background: {BG_PAPER};
            border-radius: 8px;
            padding: 10px 12px;
        }}
        .hr-dossier-cell span {{
            display: block;
            font-size: 12px;
            color: {TEXT_MUTED};
            margin-bottom: 4px;
        }}
        .hr-dossier-cell strong {{
            font-family: 'IBM Plex Mono', monospace;
            font-size: 14px;
            font-weight: 500;
            color: {TEXT_PRIMARY};
            font-variant-numeric: tabular-nums;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_cards(cards: list[dict[str, Any]]) -> None:
    """Render 4 clean numeric stat cards (label, tabular figure, comparative note)."""
    parts = ['<div class="hr-kpi-grid">']
    for c in cards:
        accent_style = f' style="color:{c["accent_color"]};"' if c.get("accent_color") else ""
        parts.append(
            f'<div class="hr-kpi-card">'
            f'<div class="hr-kpi-label">{c["label"]}</div>'
            f'<div class="hr-kpi-value"{accent_style}>{c["value"]}</div>'
            f'<div class="hr-kpi-note">{c["note"]}</div>'
            f'</div>'
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_ledger_panel(title: str, subtitle: str, rows: list[dict[str, Any]]) -> None:
    """Render narrow 1/3 structured hairline ledger panel beside the primary chart."""
    row_html = []
    for r in rows:
        val_style = f' style="color:{r["color"]};"' if r.get("color") else ""
        row_html.append(
            f'<div class="hr-ledger-row">'
            f'<div><div class="hr-ledger-name">{r["name"]}</div>'
            f'<div class="hr-ledger-desc">{r["desc"]}</div></div>'
            f'<div class="hr-ledger-val"{val_style}>{r["value"]}</div>'
            f'</div>'
        )
    st.markdown(
        f'<div class="hr-ledger">'
        f'<div class="hr-ledger-title">{title}</div>'
        f'<div class="hr-ledger-sub">{subtitle}</div>'
        f'{"".join(row_html)}'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, scope_meta: str) -> None:
    """Render calm unboxed typographic page header with right-aligned mono metadata."""
    st.markdown(
        f"""
        <div class="hr-page-head">
          <div>
            <h1 class="hr-page-title">{title}</h1>
            <div class="hr-page-sub">{subtitle}</div>
          </div>
          <div class="hr-scope-meta">{scope_meta}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_chart_takeaway(text: str) -> None:
    """Render concise takeaway caption beneath the main chart."""
    st.markdown(f'<div class="hr-takeaway">{text}</div>', unsafe_allow_html=True)


def _set_nav_page(target: str) -> None:
    st.session_state["nav_page"] = target


def render_top_workflow_bar(current_page: str) -> None:
    """Render flat 4-step workflow bar synchronized with the sidebar view radio."""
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


def render_next_step_footer(current_page: str) -> None:
    """Render clean bottom step switcher."""
    idx = PAGE_OPTIONS.index(current_page)
    st.markdown(f'<hr style="border:none;border-top:1px solid {HAIRLINE};margin:24px 0 16px 0;">', unsafe_allow_html=True)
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
        st.caption(f"Step {idx + 1} of {len(PAGE_OPTIONS)} · Counts update live with sidebar filters")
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
    height: int = 340,
    show_legend: bool = True,
    bottom_margin: int | None = None,
) -> go.Figure:
    """Style Plotly charts on the Warm HR Ledger ramp with muted grid and mono ticks."""
    b_margin = bottom_margin if bottom_margin is not None else (72 if show_legend else 44)
    fig.update_layout(
        height=height,
        paper_bgcolor=SURFACE_CARD,
        plot_bgcolor=SURFACE_CARD,
        font=dict(
            family="Plus Jakarta Sans, -apple-system, BlinkMacSystemFont, sans-serif",
            color=TEXT_PRIMARY,
            size=12,
        ),
        margin=dict(l=16, r=24, t=56, b=b_margin),
        title=dict(
            x=0.0,
            xanchor="left",
            y=0.95,
            yanchor="top",
            font=dict(size=15, color=TEXT_PRIMARY),
        ),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.20,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color=TEXT_SECONDARY),
            title_text="",
        ),
        hoverlabel=dict(
            bgcolor=SURFACE_CARD,
            bordercolor=HAIRLINE_STRONG,
            font=dict(color=TEXT_PRIMARY, size=12),
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=HAIRLINE_STRONG,
        tickfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_MUTED),
        title_font=dict(size=12, color=TEXT_SECONDARY),
    )
    fig.update_yaxes(
        gridcolor=GRID_LINE,
        zerolinecolor=HAIRLINE_STRONG,
        linecolor=HAIRLINE,
        tickfont=dict(family="IBM Plex Mono, monospace", size=11, color=TEXT_MUTED),
        title_font=dict(size=12, color=TEXT_SECONDARY),
    )
    return fig


@st.cache_data(show_spinner="Analyzing career progression and retention...")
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


@st.cache_data(show_spinner="Building Word reports...")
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
    """Render sidebar flat mark, navigation radio, and dataset picker."""
    with st.sidebar:
        st.markdown(
            f"""
            <div class="hr-brand">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <rect x="2" y="10" width="3.5" height="8" rx="1" fill="{NEUTRAL_STONE}"/>
                <rect x="8.25" y="6" width="3.5" height="12" rx="1" fill="{TEXT_SECONDARY}"/>
                <rect x="14.5" y="2" width="3.5" height="16" rx="1" fill="{ACCENT_TEAL}"/>
              </svg>
              <div>
                <div class="hr-brand-title">PROGTRACK</div>
                <div class="hr-brand-sub">People analytics</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="hr-rail-label">Workspace views</div>', unsafe_allow_html=True)
        if "nav_page" not in st.session_state:
            st.session_state["nav_page"] = PAGE_OPTIONS[0]
        page = st.radio(
            "Workspace views",
            options=PAGE_OPTIONS,
            key="nav_page",
            label_visibility="collapsed",
        )

        st.markdown('<div class="hr-rail-label">Dataset</div>', unsafe_allow_html=True)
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
            uploaded = st.file_uploader("Upload HR CSV", type=["csv"])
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
        st.caption(f"{val['n_rows']:,} employees · {val['n_raw_columns']} fields · {val['missing_values_total']} nulls")
        return df, meta, page


def apply_sidebar_filters(df: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Render sidebar cohort filters and recompute Promotion Gap thresholds."""
    with st.sidebar:
        with st.expander("Workforce filters"):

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
                    "High Promotion Gap Cutoff",
                    min_value=45,
                    max_value=85,
                    value=65,
                    step=5,
                    key="flt_gap_thresh",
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
    """Render sidebar Word Report exporter."""
    with st.sidebar:
        st.markdown('<div class="hr-rail-label">Stakeholder exports</div>', unsafe_allow_html=True)
        with st.expander("Word Reports (.docx)", expanded=False):
            st.caption("Full dataset with default thresholds. Dashboard filters do not change Word reports.")
            source_key = (meta["validation"]["dataset_name"], pd.util.hash_pandas_object(df).values.tobytes())
            if st.session_state.get("report_source") != source_key:
                st.session_state.pop("generated_reports", None)
                st.session_state["report_source"] = source_key
            if st.button("Generate Word Reports", width="stretch"):
                tag = f"{meta['validation']['dataset_name']}:{len(df)}"
                docs = build_reports_cached(df, meta, tag)
                st.session_state["generated_reports"] = docs
            if "generated_reports" in st.session_state:
                docs = st.session_state["generated_reports"]
                st.download_button(
                    "Research Paper (.docx)",
                    data=docs["research_paper.docx"],
                    file_name="Career_Progression_Research_Paper.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    width="stretch",
                )
                st.download_button(
                    "Executive Summary (.docx)",
                    data=docs["executive_summary.docx"],
                    file_name="Executive_Summary_Government_Stakeholders.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    width="stretch",
                )


def render_definitions_drawer(meta: dict[str, Any]) -> None:
    """Expose clear metric definitions and data caveats on demand."""
    val = meta["validation"]
    if val["missing_expected_columns"] or val["duplicate_rows"] > 0:
        notes = []
        if val["duplicate_rows"] > 0:
            notes.append(f"{val['duplicate_rows']} exact duplicate row(s) removed")
        if val["missing_expected_columns"]:
            notes.append(f"optional columns absent: {', '.join(val['missing_expected_columns'])}")
        st.info("Data check notice: " + " · ".join(notes))

    with st.expander("Metric definitions & data notes", expanded=False):
        team_note = (
            "Grouped directly by ManagerID."
            if val["has_manager_id"]
            else "No ManagerID exists in this file, so teams are defined as Department × JobRole."
        )
        id_note = (
            "1-based row number assigned as EmployeeID."
            if val["employee_id_created_from_row"]
            else "Original EmployeeID preserved."
        )
        st.markdown(
            f"""
            <div class="hr-def-grid">
              <div class="hr-def-item">
                <strong>Promotion Gap Ratio</strong>
                Years Since Last Promotion divided by max(Years at Company, 1)
              </div>
              <div class="hr-def-item">
                <strong>Role Stagnation Index</strong>
                Years in Current Role divided by max(Years at Company, 1)
              </div>
              <div class="hr-def-item">
                <strong>Training Intensity & Need</strong>
                Training Times Last Year divided by tenure, combined with stagnation (0–100)
              </div>
              <div class="hr-def-item">
                <strong>Manager Continuity (Stability)</strong>
                Years With Current Manager divided by tenure — separating transition risk (&lt;0.25) from long continuity (&gt;0.65)
              </div>
              <div class="hr-def-item">
                <strong>Retention Opportunity Index (0–100)</strong>
                Prioritizes active employees (Attrition = 0) with low exit risk, engagement &ge; 2.0/4, and clear stagnation
              </div>
              <div class="hr-def-item">
                <strong>Cross-Sectional Caveat</strong>
                {id_note} {team_note} Because there is no historical promotion log, promotion speed and role changes are cross-sectional estimates.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_clustering_page(df: pd.DataFrame, meta: dict[str, Any], total_n: int) -> None:
    """Page 1: Career Path Segments & Why Staff Leave."""
    ds_name = meta["validation"]["dataset_name"]
    render_page_header(
        title="Career Path Profiles",
        subtitle="Compare turnover and promotion patterns across career groups.",
        scope_meta=f"{ds_name} · {len(df):,} of {total_n:,} employees",
    )
    render_definitions_drawer(meta)

    attr_rate = float(df["Attrition"].mean()) * 100.0
    mean_prom_gap = float(df["PromotionGapRatio"].mean()) * 100.0
    high_gap_n = int((df["PromotionGapLevel"] == "High").sum())
    high_train_pct = float((df["TrainingNeedLevel"] == "High").mean()) * 100.0

    seg_attr = df.groupby("ClusterName", observed=False)["Attrition"].mean()
    top_seg = str(seg_attr.idxmax()) if not seg_attr.empty else "None"
    top_seg_rate = float(seg_attr.max() * 100.0) if not seg_attr.empty else 0.0

    render_kpi_cards(
        [
            {
                "label": "Workforce in scope",
                "value": f"{len(df):,}",
                "note": f"{int((df['Attrition'] == 0).sum()):,} active · {int((df['Attrition'] == 1).sum()):,} departed",
            },
            {
                "label": "Overall turnover rate",
                "value": f"{attr_rate:.1f}%",
                "note": f"Highest in {top_seg} ({top_seg_rate:.1f}%)",
                "accent_color": ALERT_RUST,
            },
            {
                "label": "Avg promotion wait",
                "value": f"{mean_prom_gap:.1f}%",
                "note": f"{high_gap_n:,} flagged at High Promotion Gap",
            },
            {
                "label": "High training need share",
                "value": f"{high_train_pct:.1f}%",
                "note": "Share needing skill refresh before progression",
            },
        ]
    )

    # 2/3 Primary Chart + 1/3 Tenured Bottleneck Comparison Ledger
    col_main, col_side = st.columns([2, 1])

    with col_main:
        seg_df = (
            df.groupby("ClusterName", observed=False)
            .agg(
                Employees=("EmployeeID", "count"),
                AttritionRate=("Attrition", "mean"),
                AvgPromGap=("PromotionGapRatio", "mean"),
            )
            .reset_index()
            .sort_values("AttritionRate", ascending=True)
        )
        seg_df["AttritionPct"] = seg_df["AttritionRate"] * 100.0
        peak_cluster = str(seg_df.iloc[-1]["ClusterName"]) if not seg_df.empty else ""
        bar_colors = [
            ALERT_RUST if c == peak_cluster else (ACCENT_TEAL if "Stalled" in c or "High-Risk" in c else NEUTRAL_STONE)
            for c in seg_df["ClusterName"]
        ]

        fig_seg = go.Figure()
        fig_seg.add_trace(
            go.Bar(
                y=seg_df["ClusterName"],
                x=seg_df["AttritionPct"],
                orientation="h",
                marker_color=bar_colors,
                text=[f"{r:.1f}% ({n:,} staff)" for r, n in zip(seg_df["AttritionPct"], seg_df["Employees"])],
                textposition="outside",
                cliponaxis=False,
                hovertemplate=(
                    "<b>%{y}</b><br>Turnover Rate: %{x:.1f}%<br>"
                    "Employees: %{customdata[0]:,}<br>"
                    "Avg Promotion Wait: %{customdata[1]:.1f}%<extra></extra>"
                ),
                customdata=np.column_stack([seg_df["Employees"], seg_df["AvgPromGap"] * 100.0]),
            )
        )
        max_x = max(25.0, float(seg_df["AttritionPct"].max()) * 1.28) if not seg_df.empty else 25.0
        fig_seg.update_layout(
            title="Turnover rate across career segments",
            xaxis=dict(title="Turnover rate (%)", range=[0, max_x]),
            yaxis=dict(title=""),
        )
        style_plotly(fig_seg, height=340, show_legend=False)
        st.plotly_chart(fig_seg, width="stretch", config=PLOTLY_CONFIG)
        if not seg_df.empty:
            top_row = seg_df.iloc[-1]
            render_chart_takeaway(
                f"<strong>{top_row['ClusterName']}</strong> records the highest turnover at "
                f"<strong>{top_row['AttritionPct']:.1f}%</strong> ({int(top_row['Employees']):,} staff), "
                f"highlighting where exit risk concentrates vs steady cohorts."
            )

    with col_side:
        tenured_sub = df[df["YearsAtCompany"] > 2]
        stayed_sub = tenured_sub[tenured_sub["Attrition"] == 0]
        left_sub = tenured_sub[tenured_sub["Attrition"] == 1]

        def _pct(frame: pd.DataFrame, col: str, is_ratio: bool) -> float:
            if frame.empty:
                return 0.0
            return float(frame[col].mean() * 100.0) if is_ratio else float((frame[col] == "High").mean() * 100.0)

        ledger_rows = []
        for label, col, is_ratio in [
            ("Promotion wait", "PromotionGapRatio", True),
            ("Same-role time", "RoleStagnationIndex", True),
            ("Same-manager time", "ManagerStability", True),
            ("High training need", "TrainingNeedLevel", False),
        ]:
            s_val = _pct(stayed_sub, col, is_ratio)
            l_val = _pct(left_sub, col, is_ratio)
            is_worse = (not left_sub.empty) and (l_val > s_val)
            ledger_rows.append(
                {
                    "name": label,
                    "desc": f"Stayed: {s_val:.1f}%",
                    "value": f"Left: {l_val:.1f}%" if not left_sub.empty else "Left: —",
                    "color": ALERT_RUST if is_worse else TEXT_SECONDARY,
                }
            )
        render_ledger_panel(
            title="Tenured staff (>2 yrs): stayed vs left",
            subtitle=f"{len(tenured_sub):,} tenured · {len(left_sub):,} departed",
            rows=ledger_rows,
        )

    with st.expander("Compare career segments"):
        # Profiles summary table
        st.markdown('<div class="hr-section-title">Career segment profiles</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="hr-section-sub">Headcount, turnover rate, and progression averages by segment</div>',
            unsafe_allow_html=True,
        )
        prof_tbl = (
            df.groupby("ClusterName", observed=False)
            .agg(
                Employees=("EmployeeID", "count"),
                AttritionPct=("Attrition", lambda s: s.mean() * 100.0),
                YearsAtCompany=("YearsAtCompany", "mean"),
                YearsSinceLastPromotion=("YearsSinceLastPromotion", "mean"),
                PromotionWaitPct=("PromotionGapRatio", lambda s: s.mean() * 100.0),
                TrainingTimesLastYear=("TrainingTimesLastYear", "mean"),
                ManagerContinuityPct=("ManagerStability", lambda s: s.mean() * 100.0),
            )
            .reset_index()
            .sort_values("AttritionPct", ascending=False)
        )
        prof_tbl["Typical profile"] = prof_tbl["ClusterName"].map(
            lambda x: CLUSTER_DESCRIPTIONS.get(x, "Workforce career progression group")
        )
        prof_tbl = prof_tbl.rename(
            columns={
                "ClusterName": "Career Segment",
                "AttritionPct": "Turnover Rate (%)",
                "YearsAtCompany": "Avg Tenure (Yrs)",
                "YearsSinceLastPromotion": "Avg Yrs Since Promo",
                "PromotionWaitPct": "Avg Promotion Wait (%)",
                "TrainingTimesLastYear": "Avg Trainings/Yr",
                "ManagerContinuityPct": "Avg Manager Continuity (%)",
            }
        )
        for c in prof_tbl.columns:
            if c not in ("Career Segment", "Typical profile", "Employees"):
                prof_tbl[c] = prof_tbl[c].round(1)
        ordered_cols = [
            "Career Segment",
            "Typical profile",
            "Employees",
            "Turnover Rate (%)",
            "Avg Promotion Wait (%)",
            "Avg Tenure (Yrs)",
            "Avg Yrs Since Promo",
            "Avg Trainings/Yr",
            "Avg Manager Continuity (%)",
        ]
        st.dataframe(
            prof_tbl[ordered_cols],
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
    st.markdown('<div class="hr-section-title">Segment employee explorer</div>', unsafe_allow_html=True)
    cluster_names = (
        prof_tbl["Career Segment"].tolist() if not prof_tbl.empty else sorted(df["ClusterName"].unique().tolist())
    )
    default_idx = (
        cluster_names.index("Promotion-Stalled Stagnation")
        if "Promotion-Stalled Stagnation" in cluster_names
        else 0
    )

    exp_c1, exp_c2 = st.columns([1.2, 2.0])
    with exp_c1:
        selected_cluster = st.selectbox("Career segment", options=cluster_names, index=default_idx, key="p1_cluster_select")
    with exp_c2:
        search_txt = st.text_input("Search employees", value="", placeholder="Search", key="p1_search")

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

    cinfo = meta["clustering"]
    oinfo = meta["outliers"]
    with st.expander("Model validation & viva diagnostics", expanded=False):
        st.markdown(
            f"**Clustering Method:** K-Means (`k = {cinfo['chosen_k']}`, Silhouette = `{cinfo['silhouette_inliers']:.4f}`) "
            f"validated against Ward Hierarchical Clustering (**Adjusted Rand Index = {cinfo['ari_vs_hierarchical']:.4f}**). "
            f"**Sensitive Columns Excluded:** `Attrition`, `Gender`, `Age`, `MaritalStatus`. "
            f"**Outlier Handling:** `{oinfo['n_outliers']}` late-career outliers (`TotalWorkingYears > {oinfo['total_working_years_fence']:.1f}` or "
            f"`YearsAtCompany > {oinfo['years_at_company_fence']:.1f}`) were excluded during fitting and scored afterward."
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
                    line=dict(color=ACCENT_TEAL, width=2.2),
                    marker=dict(size=6),
                ),
                secondary_y=False,
            )
            fig_k.add_trace(
                go.Scatter(
                    x=k_eval["k"],
                    y=k_eval["inertia"],
                    mode="lines+markers",
                    name="Inertia (Elbow)",
                    line=dict(color=NEUTRAL_TAUPE, width=2, dash="dot"),
                    marker=dict(size=5),
                ),
                secondary_y=True,
            )
            fig_k.add_vline(x=cinfo["chosen_k"], line_dash="dash", line_color=ALERT_RUST)
            fig_k.update_layout(title="K selection: Silhouette & Elbow curves", xaxis_title="Clusters (k)")
            fig_k.update_yaxes(title_text="Silhouette", secondary_y=False)
            fig_k.update_yaxes(title_text="Inertia", secondary_y=True, showgrid=False)
            style_plotly(fig_k, height=290, show_legend=True)
            st.plotly_chart(fig_k, width="stretch", config=PLOTLY_CONFIG)

        with diag_c2:
            pca_var = cinfo["pca_explained_variance"]
            pca_palette = {
                "Early-Tenure Explorers": ALERT_RUST,
                "Promotion-Stalled Stagnation": ACCENT_TEAL,
                "Steady Contributors": NEUTRAL_TAUPE,
                "Long-Tenure Senior Veterans": "#6B6459",
            }
            fig_pca = px.scatter(
                df,
                x="PC1",
                y="PC2",
                color="ClusterName",
                color_discrete_map=pca_palette,
                hover_data=["EmployeeID", "Department", "JobRole", "YearsAtCompany", "YearsSinceLastPromotion"],
                opacity=0.68,
                title=f"2D Career Space (PCA: {pca_var[0]*100:.1f}% + {pca_var[1]*100:.1f}% variance)",
            )
            style_plotly(fig_pca, height=290, show_legend=True)
            st.plotly_chart(fig_pca, width="stretch", config=PLOTLY_CONFIG)


def render_promotion_gap_page(df: pd.DataFrame, gap_threshold: float, ds_name: str, total_n: int) -> None:
    """Page 2: Promotion Delay & Role Stagnation Monitor."""
    render_page_header(
        title="Promotion Gap Monitor",
        subtitle="Choose a role or inspect employees above the gap threshold.",
        scope_meta=f"{ds_name} · cutoff {gap_threshold:.0f}/100 · {len(df):,} of {total_n:,}",
    )

    high_df = df[df["PromotionGapLevel"] == "High"]
    med_df = df[df["PromotionGapLevel"] == "Medium"]
    mean_score = float(df["PromotionGapScore"].mean())
    role_stag_pct = float(df["RoleStagnationIndex"].mean()) * 100.0
    train_high_n = int((df["TrainingNeedLevel"] == "High").sum())

    render_kpi_cards(
        [
            {
                "label": f"High promotion gap (>={gap_threshold:.0f})",
                "value": f"{len(high_df):,}",
                "note": f"{len(med_df):,} additional employees in Medium tier",
                "accent_color": ALERT_RUST if len(high_df) > 0 else TEXT_PRIMARY,
            },
            {
                "label": "Avg promotion gap score",
                "value": f"{mean_score:.1f}",
                "note": "Scale 0–100 combining wait, role lock, training, and segment",
            },
            {
                "label": "Avg time in same role",
                "value": f"{role_stag_pct:.1f}%",
                "note": f"{df['YearsInCurrentRole'].mean():.1f} yrs mean seat duration",
            },
            {
                "label": "Urgent training flags",
                "value": f"{train_high_n:,}",
                "note": f"{(train_high_n / max(1, len(df))) * 100.0:.1f}% of scope marked High training need",
            },
        ]
    )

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

    # 2/3 Role Gap Chart + 1/3 Suggested Actions Ledger
    col_main, col_side = st.columns([2, 1])

    with col_main:
        top_roles = role_df.head(10).sort_values("AvgPromotionGapScore", ascending=True)
        fig_role = go.Figure()
        fig_role.add_trace(
            go.Bar(
                y=top_roles["JobRole"] + " (" + top_roles["Department"] + ")",
                x=top_roles["AvgPromotionGapScore"],
                orientation="h",
                marker_color=[
                    ALERT_RUST if s >= gap_threshold else (ACCENT_TEAL if s >= 45.0 else NEUTRAL_STONE)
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
            line_color=ACCENT_TEAL,
            annotation_text=f"Cutoff: {gap_threshold:.0f}",
            annotation_position="top right",
            annotation_font=dict(size=11, color=ACCENT_TEAL_INK),
        )
        fig_role.update_layout(
            title="Promotion gap score by job role",
            xaxis=dict(title="Avg promotion gap score (0–100)", range=[0, 112]),
            yaxis=dict(title=""),
        )
        style_plotly(fig_role, height=350, show_legend=False)
        st.plotly_chart(fig_role, width="stretch", config=PLOTLY_CONFIG)
        if not role_df.empty:
            r_top = role_df.iloc[0]
            render_chart_takeaway(
                f"<strong>{r_top['JobRole']}</strong> ({r_top['Department']}) records the highest backlog with avg score "
                f"<strong>{r_top['AvgPromotionGapScore']:.1f}</strong> and <strong>{int(r_top['HighGapCount'])}</strong> high-gap staff."
            )

    with col_side:
        act_counts = df["SuggestedAction"].value_counts()
        tot_n = max(1, len(df))
        act_notes = {
            "Promotion Review": "Extended wait with solid performance",
            "Role Rotation": "Long seat duration in same role",
            "Manager Check-in": "Low manager stability or early tenure",
            "Training": "Skill refresh deficit holding progression",
            "Maintain Current Path": "Balanced progression and continuity",
        }
        act_rows = []
        for aname, cnt in act_counts.items():
            share = (int(cnt) / tot_n) * 100.0
            act_rows.append(
                {
                    "name": aname,
                    "desc": act_notes.get(aname, "Targeted HR follow-up"),
                    "value": f"{int(cnt):,} ({share:.1f}%)",
                    "color": ACCENT_TEAL_INK if aname == "Promotion Review" else (ALERT_RUST if aname == "Manager Check-in" else TEXT_PRIMARY),
                }
            )
        render_ledger_panel(
            title="Recommended HR actions",
            subtitle="Rule-based next steps across active scope",
            rows=act_rows,
        )

    with st.expander("Compare promotion gaps by role"):
        st.markdown('<div class="hr-section-title">Role-level promotion and stagnation table</div>', unsafe_allow_html=True)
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
            height=240,
            column_config={
                "Avg Gap Score": st.column_config.ProgressColumn(
                    "Avg Gap Score", min_value=0, max_value=100, format="%.1f"
                ),
                "Turnover Rate (%)": st.column_config.ProgressColumn(
                    "Turnover Rate (%)", min_value=0, max_value=100, format="%.1f%%"
                ),
            },
        )

    st.markdown(
        f'<div class="hr-section-title">Flagged high-gap employees (score &ge; {gap_threshold:.0f})</div>',
        unsafe_allow_html=True,
    )
    queue_df = high_df if not high_df.empty else df.sort_values("PromotionGapScore", ascending=False).head(50)
    if high_df.empty:
        st.info(f"No employees exceed threshold {gap_threshold:.0f} under current filters; showing top 50 scores instead.")

    q_f1, q_f2 = st.columns([2.0, 1.1])
    with q_f1:
        search_q = st.text_input("Filter queue", value="", placeholder="Search", key="p2_search")
    with q_f2:
        action_opts = ["All Actions"] + sorted(queue_df["SuggestedAction"].unique().tolist())
        sel_action = st.selectbox("Action filter", options=action_opts, index=0, key="p2_action_filter")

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
        height=300,
        column_config={
            "PromotionGapScore": st.column_config.ProgressColumn(
                "Promotion Gap Score", min_value=0, max_value=100, format="%.1f"
            ),
        },
    )

    with st.expander("Promotion gap formula & action rules", expanded=False):
        st.markdown(
            f"""
            - **Promotion Gap Score (0–100):** `100 × (0.40 × clip(PromotionGapRatio, 0, 1) + 0.25 × clip(RoleStagnationIndex, 0, 1) + 0.15 × (1 - clip(TrainingIntensity / 2, 0, 1)) + 0.20 × ClusterStagnationWeight)`
            - **Bands:** Low (`< 35`), Medium (`35 to < {gap_threshold:.0f}`), High (`>= {gap_threshold:.0f}`).
            - **Action Rules (priority order):**
              1. **Promotion Review:** High Promotion Gap (`>= {gap_threshold:.0f}`) with `YearsSinceLastPromotion >= 3` and `PerformanceRating >= 3`, OR `PromotionGapRatio >= 0.55` with `YearsSinceLastPromotion >= 2`.
              2. **Role Rotation:** `RoleStagnationIndex >= 0.65` with `YearsInCurrentRole >= 3`, OR High Promotion Gap (`>= {gap_threshold:.0f}`) with `RoleStagnationIndex >= 0.50`.
              3. **Manager Check-in:** `ManagerStability < 0.25` at `>= 1` yr tenure, `YearsWithCurrManager <= 1` with `RelationshipSatisfaction <= 2`, OR `ManagerStability < 0.40` with `PromotionGapScore >= 50`.
              4. **Training:** `TrainingNeedLevel == High`, `<= 1` session last year, OR `PromotionGapScore >= 45`.
              5. **Maintain Current Path:** Metrics within balanced ranges.
            """
        )


def render_retention_page(df: pd.DataFrame, meta: dict[str, Any], gap_threshold: float, total_n: int) -> None:
    """Page 3: Retention Opportunity Panel — Who to Help Early."""
    ds_name = meta["validation"]["dataset_name"]
    render_page_header(
        title="Retention Opportunity Panel",
        subtitle="Review suggested career conversations for active employees.",
        scope_meta=f"{ds_name} · {len(df):,} of {total_n:,} employees",
    )

    with st.expander("Review criteria and risk cutoff"):
        c1, c2, c3 = st.columns([1.3, 1.5, 1.2])
        with c1:
            eligible_only = st.checkbox(
                "Priority retainable staff only",
                value=True,
                key="p3_eligible_only",
            )
        with c2:
            risk_cutoff = float(
                st.slider(
                    "Max Flight-Risk Cutoff",
                    min_value=0.15,
                    max_value=0.60,
                    value=0.35,
                    step=0.05,
                    key="flt_risk_cutoff",
                )
            )
        with c3:
            st.caption("Minimum engagement gate")
            st.markdown("Average ≥ 2/4 across job and environment satisfaction, involvement and work-life balance. At least two ratings required.")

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

    elig_share = (len(elig_df) / max(1, len(active_df))) * 100.0
    mean_roi = float(elig_df["RetentionOpportunityIndex"].mean()) if not elig_df.empty else 0.0
    promo_ready = int((elig_df["SuggestedAction"] == "Promotion Review").sum()) if not elig_df.empty else 0

    render_kpi_cards(
        [
            {
                "label": "Current active staff",
                "value": f"{len(active_df):,}",
                "note": f"{int((scored_df['Attrition'] == 1).sum()):,} already departed excluded",
            },
            {
                "label": "Priority retainable staff",
                "value": f"{len(elig_df):,}",
                "note": f"{elig_share:.1f}% of current workforce in intervention window",
                "accent_color": ACCENT_TEAL,
            },
            {
                "label": "Avg opportunity score",
                "value": f"{mean_roi:.1f}",
                "note": "Higher means engaged, low risk, and ready for growth",
            },
            {
                "label": "Immediate promotion reviews",
                "value": f"{promo_ready:,}",
                "note": f"{int((elig_df['SuggestedAction'] == 'Role Rotation').sum()):,} flagged for Role Rotation",
            },
        ]
    )

    with st.expander("Review screening and model factors"):
        # 2/3 Primary Driver Chart + 1/3 Retention Screening Funnel Ledger
        col_main, col_side = st.columns([2, 1])

        with col_main:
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
                        marker_color=[ALERT_RUST if v > 0 else ACCENT_TEAL for v in top_c["Coefficient"]],
                        text=[f"{v:+.2f}" for v in top_c["Coefficient"]],
                        textposition="outside",
                        cliponaxis=False,
                        hovertemplate="<b>%{y}</b><br>Model Weight: %{x:+.3f}<extra></extra>",
                    )
                )
                fig_drv.add_vline(x=0, line_color=HAIRLINE_STRONG, line_width=1.2)
                max_abs = max(0.5, float(top_c["AbsCoef"].max()) * 1.28)
                fig_drv.update_layout(
                    title="Top factors pushing staff out vs supporting retention",
                    xaxis=dict(title="← Supports retention   |   Increases exit risk →", range=[-max_abs, max_abs]),
                    yaxis=dict(title=""),
                )
                style_plotly(fig_drv, height=340, show_legend=False)
                st.plotly_chart(fig_drv, width="stretch", config=PLOTLY_CONFIG)
                pos_row = top_c[top_c["Coefficient"] > 0].sort_values("Coefficient", ascending=False)
                neg_row = top_c[top_c["Coefficient"] < 0].sort_values("Coefficient", ascending=True)
                pos_txt = pos_row.iloc[0]["DisplayLabel"] if not pos_row.empty else "Overtime"
                neg_txt = neg_row.iloc[0]["DisplayLabel"] if not neg_row.empty else "Training"
                render_chart_takeaway(
                    f"<strong>{pos_txt}</strong> exerts the strongest upward exit pressure, whereas "
                    f"<strong>{neg_txt}</strong> provides the strongest retention buffer."
                )
            else:
                st.info("Driver weights unavailable when dataset has only a single attrition class.")

        with col_side:
            status_counts = scored_df["RetentionStatus"].value_counts()
            tot_s = max(1, len(scored_df))
            funnel_defs = [
                ("Eligible Priority", "Priority retainable", "Low risk, engaged, stagnant", ACCENT_TEAL),
                ("Excluded: Low Stagnation", "Skipped: balanced growth", "Active with healthy progression", TEXT_PRIMARY),
                ("Excluded: High Flight Risk", "Skipped: high exit risk", f"Risk >= {risk_cutoff:.2f}", ALERT_RUST),
                ("Excluded: Low Engagement", "Skipped: low engagement", "Engagement < 2.0 / 4.0", TEXT_SECONDARY),
                ("Insufficient evidence", "Review data", "Missing ratings, career details or fitted risk model", TEXT_MUTED),
                ("Exited (Attrition=1)", "Already departed", "Historical turnover", TEXT_MUTED),
            ]
            funnel_rows = []
            for raw_key, disp_name, desc, col in funnel_defs:
                cnt = int(status_counts.get(raw_key, 0))
                funnel_rows.append(
                    {
                        "name": disp_name,
                        "desc": desc,
                        "value": f"{cnt:,} ({cnt / tot_s * 100:.1f}%)",
                        "color": col,
                    }
                )
            render_ledger_panel(
                title="Retention screening breakdown",
                subtitle=f"Gated across {tot_s:,} total employees",
                rows=funnel_rows,
            )

    display_pool = elig_df if eligible_only else active_df.sort_values("RetentionOpportunityIndex", ascending=False)
    list_title = (
        f"Ranked retention priority list ({len(display_pool):,} eligible)"
        if eligible_only
        else f"All current active staff ({len(display_pool):,})"
    )

    h_col, dl1, dl2 = st.columns([2.2, 1.0, 1.0])
    with h_col:
        st.markdown(f'<div class="hr-section-title">{list_title}</div>', unsafe_allow_html=True)
    with dl1:
        st.download_button(
            "Download Priority CSV",
            data=elig_df.to_csv(index=False).encode("utf-8"),
            file_name="retention_priority_candidates.csv",
            mime="text/csv",
            width="stretch",
        )
    with dl2:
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

    st.markdown('<div class="hr-section-title">Employee intervention dossier</div>', unsafe_allow_html=True)
    inspect_source = display_pool if not display_pool.empty else active_df
    if not inspect_source.empty:
        top_inspect = inspect_source.head(150)
        labels = [
            f"ID {int(r.EmployeeID)} · {r.JobRole} ({r.Department}) — {r.SuggestedAction}"
            for r in top_inspect.itertuples()
        ]
        chosen_label = st.selectbox("Inspect employee", options=labels, index=0, key="p3_emp_inspector")
        emp = top_inspect.iloc[labels.index(chosen_label)]
        st.markdown(
            f"""
            <div class="hr-dossier">
              <div class="hr-dossier-top">
                <div>
                  <div style="font-size:16px;font-weight:500;color:{TEXT_PRIMARY};">Employee #{int(emp['EmployeeID'])} — {emp['JobRole']}</div>
                  <div style="font-size:13px;color:{TEXT_MUTED};">{emp['Department']} · {emp['CareerStage']} · {emp['ClusterName']}</div>
                </div>
                <span class="hr-dossier-action">{emp['SuggestedAction']}</span>
              </div>
              <div class="hr-dossier-grid">
                <div class="hr-dossier-cell"><span>Opportunity score</span><strong>{emp['RetentionOpportunityIndex']:.1f} / 100</strong></div>
                <div class="hr-dossier-cell"><span>Promotion gap score</span><strong>{emp['PromotionGapScore']:.1f} / 100</strong></div>
                <div class="hr-dossier-cell"><span>Predicted flight risk</span><strong>{emp['AttritionRisk']*100:.1f}%</strong></div>
                <div class="hr-dossier-cell"><span>Engagement avg</span><strong>{emp['EngagementAvg']:.2f} / 4.0</strong></div>
              </div>
              <div style="font-size:13px;color:{TEXT_SECONDARY};">
                <strong style="color:{TEXT_PRIMARY};font-weight:500;">Rationale:</strong> {emp['ActionRationale']}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.info("No active employees match the current filter selection.")

    lr = meta["attrition_model"]
    cm = lr["confusion_matrix"]
    with st.expander("Flight-risk filter & retention index formula", expanded=False):
        st_floor = max(35.0, float(gap_threshold) - 20.0)
        st.markdown(
            f"""
            - **Out-of-Fold Flight-Risk Filter (Stratified {lr['n_splits_used']}-Fold Logistic Regression):**
              Overall ROC-AUC = `{lr['roc_auc_all']:.4f}` (Inliers = `{lr['roc_auc_inliers']:.4f}`),
              Precision = `{lr['precision_all']:.4f}`, Recall = `{lr['recall_all']:.4f}`.
              Confusion Matrix (TN/FP/FN/TP): `{cm['tn']} / {cm['fp']} / {cm['fn']} / {cm['tp']}`.
              *(Used strictly to filter out imminent departures so retention resources stay focused on savable staff.)*
            - **Retention Opportunity Index (0–100):** `100 × (0.30 × (1 - AttritionRisk) + 0.30 × EngagementNorm + 0.40 × StagnationSignal)`,
              where `StagnationSignal = 0.40 × clip(PromotionGapRatio, 0, 1) + 0.30 × clip(RoleStagnationIndex, 0, 1) + 0.30 × clip(YearsSinceLastPromotion / 7, 0, 1)`.
            - **Eligibility Gates:** `Attrition == 0`, `AttritionRisk < {risk_cutoff:.2f}`, `EngagementAvg >= 2.0`, `YearsAtCompany >= 2`, `PromotionGapScore >= {st_floor:.0f}`, and `(PromotionGapRatio >= 0.35 or RoleStagnationIndex >= 0.55)`.
            """
        )


def render_managerial_page(df: pd.DataFrame, meta: dict[str, Any], total_n: int) -> None:
    """Page 4: Manager Continuity & Team Insights."""
    ds_name = meta["validation"]["dataset_name"]
    render_page_header(
        title="Managerial Insights",
        subtitle="Compare manager tenure, turnover and promotion gaps.",
        scope_meta=f"{ds_name} · {len(df):,} of {total_n:,} employees",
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
                "label": "Teams evaluated",
                "value": f"{len(team_df):,}",
                "note": team_def,
            },
            {
                "label": "Healthy continuity (25–65%)",
                "value": f"{healthy_n:,}",
                "note": f"{(healthy_n / max(1, len(df))) * 100.0:.1f}% in balanced growth window",
                "accent_color": ACCENT_TEAL,
            },
            {
                "label": "Early onboarding risk",
                "value": f"{early_vuln_n:,}",
                "note": "Low manager stability at <= 2 yrs tenure",
                "accent_color": ALERT_RUST,
            },
            {
                "label": "Extended same-manager stay",
                "value": f"{stagnant_mgr_n:,}",
                "note": "Over 65% of tenure with same manager",
            },
        ]
    )

    # 2/3 Single-Scale Percentage Comparison + 1/3 Continuity Signals Ledger
    col_main, col_side = st.columns([2, 1])

    with col_main:
        bands = growth_df["ManagerTenureBand"].astype(str).tolist()
        attr_vals = (growth_df["AttritionRate"] * 100.0).tolist()
        prom_wait_vals = (growth_df["AvgPromotionGapRatio"] * 100.0).tolist()

        fig_mgr = go.Figure()
        fig_mgr.add_trace(
            go.Bar(
                name="Turnover rate (%)",
                x=bands,
                y=attr_vals,
                marker_color=ALERT_RUST,
                text=[f"{v:.1f}%" for v in attr_vals],
                textposition="outside",
            )
        )
        fig_mgr.add_trace(
            go.Bar(
                name="Avg promotion wait (% of tenure)",
                x=bands,
                y=prom_wait_vals,
                marker_color=ACCENT_TEAL,
                text=[f"{v:.1f}%" for v in prom_wait_vals],
                textposition="outside",
            )
        )
        max_pct = max(25.0, max(attr_vals + prom_wait_vals) * 1.24) if (attr_vals or prom_wait_vals) else 25.0
        fig_mgr.update_layout(
            title="Manager tenure vs turnover rate and promotion wait (%)",
            barmode="group",
            xaxis_title="Years with current manager",
            yaxis=dict(title="Percentage (%)", range=[0, max_pct]),
        )
        style_plotly(fig_mgr, height=340, show_legend=True)
        st.plotly_chart(fig_mgr, width="stretch", config=PLOTLY_CONFIG)
        if attr_vals and prom_wait_vals:
            render_chart_takeaway(
                f"Turnover falls from <strong>{attr_vals[0]:.1f}%</strong> ({bands[0]}) to <strong>{attr_vals[-1]:.1f}%</strong> ({bands[-1]}), "
                f"while promotion wait rises from <strong>{prom_wait_vals[0]:.1f}%</strong> to <strong>{prom_wait_vals[-1]:.1f}%</strong> "
                f"(manager continuity vs role stagnation Spearman r = {corrs['manager_stability_vs_role_stagnation_r']:+.3f})."
            )

    with col_side:
        imp_counts = df["ManagerStabilityImpact"].value_counts()
        tot_m = max(1, len(df))
        imp_defs = [
            ("Early-Tenure Vulnerability", "Stability <0.25 & tenure <=2 yrs", ALERT_RUST),
            ("Manager Disruption Risk", "Stability <0.25 & tenure >2 yrs", CAUTION_AMBER),
            ("Healthy Continuity Window", "Balanced 0.25–0.65 window", ACCENT_TEAL),
            ("Extended Same-Manager Stagnation", "Stability >0.65 tenure share", TEXT_PRIMARY),
        ]
        imp_rows = []
        for iname, inote, icol in imp_defs:
            cnt = int(imp_counts.get(iname, 0))
            sub = df[df["ManagerStabilityImpact"] == iname]
            sub_attr = f" · {sub['Attrition'].mean()*100:.1f}% left" if not sub.empty else ""
            imp_rows.append(
                {
                    "name": iname,
                    "desc": inote + sub_attr,
                    "value": f"{cnt:,} ({cnt / tot_m * 100:.1f}%)",
                    "color": icol,
                }
            )
        render_ledger_panel(
            title="Manager continuity signals",
            subtitle="Separates onboarding transition from stagnation",
            rows=imp_rows,
        )

    if not team_df.empty:
        avg_stab = float(team_df["AvgManagerStability"].mean()) * 100.0
        avg_prom = float(team_df["AvgPromotionGapRatio"].mean()) * 100.0
        fig_team = px.scatter(
            team_df,
            x=team_df["AvgManagerStability"] * 100.0,
            y=team_df["AvgPromotionGapRatio"] * 100.0,
            size="Headcount",
            color=team_df["AttritionRate"] * 100.0,
            hover_name="Team",
            color_continuous_scale=[[0.0, NEUTRAL_STONE], [0.5, ACCENT_TEAL], [1.0, ALERT_RUST]],
            title=f"Team signals ({len(team_df)} teams): manager continuity vs promotion wait",
        )
        fig_team.add_vline(x=avg_stab, line_dash="dot", line_color=HAIRLINE_STRONG)
        fig_team.add_hline(y=avg_prom, line_dash="dot", line_color=HAIRLINE_STRONG)
        fig_team.update_layout(
            xaxis_title="Avg manager continuity (%) [dotted = team avg]",
            yaxis_title="Avg promotion wait (%)",
            coloraxis_colorbar=dict(title="Turnover %"),
        )
        style_plotly(fig_team, height=320, show_legend=False)
        st.plotly_chart(fig_team, width="stretch", config=PLOTLY_CONFIG)
        worst_team = team_df.sort_values("AttritionRate", ascending=False).iloc[0]
        render_chart_takeaway(
            f"<strong>{worst_team['Team']}</strong> has the highest team turnover at <strong>{worst_team['AttritionRate']*100:.1f}%</strong> "
            f"({int(worst_team['Headcount']):,} headcount)."
        )

        st.markdown(f'<div class="hr-section-title">Team-level breakdown ({team_def})</div>', unsafe_allow_html=True)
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
        st.dataframe(
            team_disp,
            width="stretch",
            hide_index=True,
            column_config={
                "Turnover %": st.column_config.ProgressColumn(
                    "Turnover %", min_value=0, max_value=100, format="%.1f%%"
                ),
            },
        )


def main() -> None:
    inject_design_system()
    df, meta, page = render_sidebar_source_and_nav()
    if df is None or meta is None:
        return

    total_n = len(df)
    filtered_df, gap_threshold = apply_sidebar_filters(df)
    render_sidebar_reports(df, meta)

    with st.expander("Jump to another dashboard"):
        render_top_workflow_bar(page)
    if not meta["attrition_model"]["n_splits_used"]:
        st.warning("Insufficient outcome variation. Risk values show the dataset base rate only. Priority screening is disabled.")
    missing = int((filtered_df.RetentionStatus == "Insufficient evidence").sum())
    if missing:
        st.warning(f"{missing} active records lack valid career, engagement or model evidence and are excluded from priority review.")
    st.sidebar.caption("Case study · Historical associations only. Review suggested actions with a person. Teams use department and role when manager IDs are unavailable.")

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




if __name__ == "__main__":
    main()
