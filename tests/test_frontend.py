"""Frontend & deliverable tests: Streamlit AppTest (all 4 pages, controls, CSV export), notebook, DOCX."""

from __future__ import annotations

import io
from pathlib import Path

import nbformat
import pandas as pd
from docx import Document
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_PATH = PROJECT_ROOT / "app.py"


def test_streamlit_all_pages_and_controls() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception

    # Page 1: Career Path Clustering + Cluster Explorer selectbox & search
    assert len(at.main.selectbox) >= 1
    assert len(at.main.dataframe) >= 2  # Cluster Profiles Summary + Cluster Explorer
    at.main.selectbox[0].set_value("Promotion-Stalled Stagnation").run()
    assert not at.exception
    at.main.text_input[0].set_value("Sales").run()
    assert not at.exception
    at.main.text_input[0].set_value("").run()
    assert not at.exception

    # Page 2: Promotion Gap Monitor + Role Table + Search + Action Filter + Slider re-thresholding
    at.sidebar.radio[0].set_value("Promotion Gap Monitor").run()
    assert not at.exception
    assert len(at.main.dataframe) >= 2  # Role-Level Stagnation + High-Gap Employees
    if len(at.main.selectbox) >= 1 and "Promotion Review" in at.main.selectbox[0].options:
        at.main.selectbox[0].set_value("Promotion Review").run()
        assert not at.exception
        at.main.selectbox[0].set_value("All Actions").run()
        assert not at.exception
    at.main.text_input[0].set_value("1362").run()
    assert not at.exception
    at.main.text_input[0].set_value("").run()
    at.sidebar.slider[0].set_value(80).run()
    assert not at.exception
    at.sidebar.slider[0].set_value(65).run()

    # Verify top workflow navigation button also switches views cleanly
    step3_btns = [b for b in at.main.button if b.label == "3 · Who to Retain"]
    assert len(step3_btns) == 1
    step3_btns[0].click().run()
    assert not at.exception
    assert at.sidebar.radio[0].value == "Retention Opportunity"
    assert not at.exception
    assert len(at.checkbox) == 1
    assert len(at.main.slider) >= 1
    assert len(at.main.selectbox) >= 1

    # Adjust Flight-Risk Cutoff slider (0.25 vs 0.45)
    at.main.slider[0].set_value(0.25).run()
    assert not at.exception
    at.main.slider[0].set_value(0.35).run()
    assert not at.exception

    # Inspect a different top candidate
    inspector = at.main.selectbox[0]
    if len(inspector.options) > 1:
        inspector.set_value(inspector.options[1]).run()
        assert not at.exception

    # Toggle eligible-only checkbox off (shows all active 1,233 employees)
    at.checkbox[0].set_value(False).run()
    assert not at.exception
    at.checkbox[0].set_value(True).run()
    assert not at.exception

    # Page 4: Managerial Insights
    at.sidebar.radio[0].set_value("Managerial Insights").run()
    assert not at.exception

    # Sidebar Reset Filters + Live Word Reports generation
    reset_btns = [b for b in at.sidebar.button if b.label == "Reset Filters"]
    assert len(reset_btns) == 1
    reset_btns[0].click().run()
    assert not at.exception

    gen_btns = [b for b in at.sidebar.button if b.label == "Generate Word Reports"]
    assert len(gen_btns) == 1
    gen_btns[0].click().run()
    assert not at.exception


def test_streamlit_narrow_filters_and_sparse_cohorts() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception

    # Filter Department -> Sales (idx 0), CareerStage -> Early Career (idx 2)
    at.sidebar.multiselect[0].set_value(["Human Resources"]).run()
    at.sidebar.multiselect[2].set_value(["Early Career (0-5 yrs)"]).run()

    for page in [
        "Career Path Clustering",
        "Promotion Gap Monitor",
        "Retention Opportunity",
        "Managerial Insights",
    ]:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, f"Error on filtered {page}: {at.exception}"


def test_streamlit_load_pipeline_cached_with_uploaded_bytes() -> None:
    from app import load_pipeline_cached

    csv_bytes = (PROJECT_ROOT / "data" / "Palo Alto Networks.csv").read_bytes()
    df, meta = load_pipeline_cached(csv_bytes, None, "Uploaded_Test", "test-hash-1")
    assert len(df) == 1470
    assert meta["validation"]["dataset_name"] == "Uploaded_Test"


def test_notebook_executed_cleanly_and_reports_valid() -> None:
    nb = nbformat.read(PROJECT_ROOT / "notebooks" / "eda.ipynb", as_version=4)
    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    assert len(code_cells) >= 7
    for c in code_cells:
        assert c.execution_count is not None, "Expected every code cell in eda.ipynb to be executed"
        assert not any(o.get("output_type") == "error" for o in c.outputs)
    assert any(c.outputs for c in code_cells)

    paper = Document(PROJECT_ROOT / "reports" / "Career_Progression_Research_Paper.docx")
    exec_sum = Document(PROJECT_ROOT / "reports" / "Executive_Summary_Government_Stakeholders.docx")
    assert len(paper.paragraphs) >= 45 and len(paper.tables) == 3
    assert len(exec_sum.paragraphs) >= 15 and len(exec_sum.tables) == 2

    paper_text = "\n".join(p.text for p in paper.paragraphs)
    exec_text = "\n".join(p.text for p in exec_sum.paragraphs)
    assert "cross-sectional estimates" in paper_text
    assert "cross-sectional estimates" in exec_text
