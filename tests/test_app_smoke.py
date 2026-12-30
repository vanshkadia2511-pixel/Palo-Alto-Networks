"""Integration smoke tests for the Streamlit dashboard via AppTest."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.data_loader import load_raw_dataframe

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_renders_all_tabs_without_exception() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.metric) >= 5
    assert len(at.tabs) == 5
    # Verify top-level KPI values match verified dataset calculations
    assert at.metric[0].value == "57.4 / 100"
    assert at.metric[1].value == "34.8 / 100"
    assert at.metric[2].value == "2.76 / 4.0"
    assert at.metric[3].value == "45.3 / 100"
    assert at.metric[4].value == "38.7 / 100"
    assert any("Per-Dimension Mann-Whitney U Tests" in m.value for m in at.markdown)


def test_app_all_sidebar_filters_and_reset() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception

    # 1. Overtime toggle
    ot_radio = [r for r in at.radio if r.label == "Overtime Filter"][0]
    ot_radio.set_value("Yes (Overtime Only)").run()
    assert not at.exception
    assert "126 High Risk" in at.metric[1].delta

    # 2. Department filter (cascading JobRole update on full Sales department = 446)
    ot_radio = [r for r in at.radio if r.label == "Overtime Filter"][0]
    ot_radio.set_value("All").run()
    dept_ms = [m for m in at.multiselect if m.label == "Department"][0]
    dept_ms.set_value(["Sales"]).run()
    assert not at.exception
    assert "446 employees" in at.caption[0].value
    role_ms = [m for m in at.multiselect if m.label == "Job Role"][0]
    assert "Research Scientist" not in role_ms.value
    assert "Research Scientist" not in role_ms.options
    assert "Sales Executive" in role_ms.value

    # 3. Engagement threshold slider
    eng_slider = [s for s in at.slider if "Engagement Alert Threshold" in s.label][0]
    eng_slider.set_value(60.0).run()
    assert not at.exception

    # 4. Tenure range slider
    ten_slider = [s for s in at.slider if "Company Tenure Range" in s.label][0]
    ten_slider.set_value((0, 5)).run()
    assert not at.exception

    # 5. Reset filters button restores full 1,470 cohort
    reset_btn = [b for b in at.button if b.label == "Reset Filters"][0]
    reset_btn.click().run()
    assert not at.exception
    assert at.metric[0].value == "57.4 / 100"


def test_app_empty_filter_warning_and_non_overtime_slice() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception

    # Switch to Non-Overtime Only -> High Burnout count drops to 0
    ot_radio = [r for r in at.radio if r.label == "Overtime Filter"][0]
    ot_radio.set_value("No (Non-Overtime Only)").run()
    assert not at.exception
    assert "0 High Risk" in at.metric[1].delta

    # Empty Department selection triggers warning gracefully without crash
    dept_ms = [m for m in at.multiselect if m.label == "Department"][0]
    dept_ms.set_value([]).run()
    assert not at.exception
    assert len(at.warning) >= 1


def test_app_constant_tenure_and_custom_department_guard() -> None:
    """Verify uploaded CSV with constant YearsAtCompany, unseen Department, clear, and bad schema."""
    sample = load_raw_dataframe().head(5).copy()
    sample["YearsAtCompany"] = 4
    sample["Department"] = "Unknown"
    sample.loc[sample.index[0], "OverTime"] = "Maybe"
    sample.loc[sample.index[0], "JobSatisfaction"] = None
    csv_bytes = sample.to_csv(index=False).encode("utf-8")

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception
    assert "1,470 employees" in at.caption[0].value

    at.file_uploader[0].set_value(("custom_cohort.csv", csv_bytes, "text/csv")).run()
    assert not at.exception
    assert "5 employees" in at.caption[0].value
    assert any("constant across loaded cohort" in c.value for c in at.caption)
    assert any("unexpected categorical values" in w.value for w in at.warning)
    assert any("Imputed 1 missing value" in i.value for i in at.info)

    # Clearing uploaded CSV restores the default 1,470 cohort cleanly
    at.file_uploader[0].clear().run()
    assert not at.exception
    assert "1,470 employees" in at.caption[0].value

    # Invalid-schema CSV surfaces st.error without crashing, and clearing recovers
    bad_bytes = pd.DataFrame({"Age": [30], "Department": ["Sales"]}).to_csv(index=False).encode("utf-8")
    at.file_uploader[0].set_value(("bad.csv", bad_bytes, "text/csv")).run()
    assert not at.exception
    assert any("Unable to load dataset" in e.value for e in at.error)

    at.file_uploader[0].clear().run()
    assert not at.exception
    assert "1,470 employees" in at.caption[0].value
