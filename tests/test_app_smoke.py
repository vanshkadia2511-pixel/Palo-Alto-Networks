"""Integration smoke tests for the Streamlit dashboard via AppTest."""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.data_loader import load_raw_dataframe

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_PATH = str(PROJECT_ROOT / "app.py")
VERIFIED_SUMMARY_PATH = PROJECT_ROOT / "assets" / "verified_metrics_summary.json"


class _KpiCardParser(HTMLParser):
    """Extract pan-kpi-card attributes and inner text from rendered HTML blocks."""

    def __init__(self) -> None:
        super().__init__()
        self.cards: list[dict[str, str]] = []
        self._depth = 0
        self._current: dict[str, str] | None = None
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        if self._current is None and attr_map.get("data-testid") == "pan-kpi-card":
            self._current = {
                "label": attr_map.get("data-kpi-label", ""),
                "value": attr_map.get("data-kpi-value", ""),
                "sublabel": attr_map.get("data-kpi-sublabel", ""),
            }
            self._depth = 1
            self._text_parts = []
        elif self._current is not None:
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if self._current is not None:
            self._depth -= 1
            if self._depth <= 0:
                self._current["text"] = " ".join("".join(self._text_parts).split())
                self.cards.append(self._current)
                self._current = None
                self._depth = 0
                self._text_parts = []

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._text_parts.append(data)


def _extract_kpi_cards(at: AppTest) -> list[dict[str, str]]:
    cards: list[dict[str, str]] = []
    for md in at.markdown:
        if 'data-testid="pan-kpi-card"' in md.value or "data-testid='pan-kpi-card'" in md.value:
            parser = _KpiCardParser()
            parser.feed(md.value)
            cards.extend(parser.cards)
    return cards


def _assert_no_snake_case_dataframe_headers(at: AppTest) -> None:
    assert len(at.dataframe) >= 1
    for idx, df_widget in enumerate(at.dataframe):
        col_cfg = json.loads(df_widget.proto.columns) if df_widget.proto.columns else {}
        assert col_cfg.get("_index", {}).get("hidden") is True, f"DataFrame {idx} did not hide index"
        visible_cols = list(df_widget.proto.column_order) or list(df_widget.value.columns)
        for col_key in visible_cols:
            displayed_label = str(col_cfg.get(col_key, {}).get("label") or col_key)
            assert "_" not in displayed_label, (
                f"DataFrame {idx} exposed raw snake_case header {displayed_label!r} for {col_key!r}"
            )


def _load_verified_summary() -> dict[str, object]:
    return json.loads(VERIFIED_SUMMARY_PATH.read_text(encoding="utf-8"))


def test_app_renders_all_tabs_and_reconciles_verified_metrics() -> None:
    summary = _load_verified_summary()
    kpis = summary["overall_kpis"]
    alert_counts = summary["alert_tier_counts"]
    val_report = summary["validation_report"]

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.tabs) == 5
    assert len(at.metric) == 0  # Replaced st.metric with _render_kpi_card

    cards = _extract_kpi_cards(at)
    assert len(cards) >= 13  # 5 top KPIs + 4 Tab 4 KPIs + 4 Tab 5 Audit cards

    # Verify zero upward/downward fake delta arrows on any KPI card
    for card in cards:
        combined = f"{card['label']} {card['value']} {card['sublabel']} {card['text']}"
        assert "↑" not in combined and "↓" not in combined, f"Arrow found on KPI card: {card}"

    # Verify top 5 KPI cards reconcile exactly to verified_metrics_summary.json
    assert cards[0]["value"] == f"{kpis['engagement_index']:.1f} / 100"
    assert cards[1]["value"] == f"{kpis['burnout_risk_score']:.1f} / 100"
    assert f"{kpis['high_burnout_count']:,} High Risk" in cards[1]["sublabel"]
    assert cards[2]["value"] == f"{kpis['work_life_balance_index']:.2f} / 4.0"
    assert cards[3]["value"] == f"{kpis['satisfaction_stability_score']:.1f} / 100"
    assert cards[4]["value"] == f"{kpis['workload_stress_indicator']:.1f} / 100"

    # Verify Tab 4 alert tier KPI cards & Tab 5 audit cards reconcile
    card_values = [c["value"] for c in cards]
    assert f"{alert_counts['P1 - Critical (Burnout + Low Eng.)']:,}" in card_values
    assert f"{alert_counts['P2 - High Priority']:,}" in card_values
    assert f"{alert_counts['P3 - Preventive Watch']:,}" in card_values
    assert f"{val_report['total_rows']:,}" in card_values
    assert str(val_report["total_columns"]) in card_values

    # Verify compact status bar & Data Scope popover + Tab 5 heading + de-identified heading
    assert any(f"Cohort: {kpis['headcount']:,}" in c.value for c in at.caption)
    assert any("Data Scope" in m.value or "Cross-sectional snapshot" in m.value for m in at.markdown)
    assert any("Per-Dimension Mann-Whitney U Tests" in m.value for m in at.markdown)
    heading_and_md = [*at.markdown, *at.subheader, *at.header]
    assert not any("Employee_ID" in el.value for el in heading_and_md), (
        "Raw 'Employee_ID' appeared in visible markdown/subheading"
    )
    assert any("PAN IDs" in el.value for el in heading_and_md), (
        "Expected 'PAN IDs' in visible Tab 4 alert roster heading"
    )

    _assert_no_snake_case_dataframe_headers(at)


def test_app_segmented_control_subview_switching() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.segmented_control) >= 2

    tab2_sc = [s for s in at.segmented_control if "Travel & Commute" in s.options][0]
    tab2_sc.set_value("Travel & Commute").run()
    assert not at.exception
    _assert_no_snake_case_dataframe_headers(at)

    tab2_sc = [s for s in at.segmented_control if "Travel & Commute" in s.options][0]
    tab2_sc.set_value("Overtime & Stress").run()
    assert not at.exception

    tab3_sc = [s for s in at.segmented_control if "Promotion & Stagnation" in s.options][0]
    for subview in ("Promotion & Stagnation", "Manager, Training & Pay", "Roles & Seniority"):
        tab3_sc = [s for s in at.segmented_control if "Promotion & Stagnation" in s.options][0]
        tab3_sc.set_value(subview).run()
        assert not at.exception
        _assert_no_snake_case_dataframe_headers(at)


def test_app_all_sidebar_filters_and_reset() -> None:
    summary = _load_verified_summary()
    ot_yes = next(r for r in summary["overtime_split"] if r["OverTime"] == "Yes")

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception

    # 1. Overtime toggle
    ot_radio = [r for r in at.radio if r.label == "Overtime Filter"][0]
    ot_radio.set_value("Yes (Overtime Only)").run()
    assert not at.exception
    cards = _extract_kpi_cards(at)
    assert cards[1]["value"] == f"{ot_yes['Burnout_Risk_Score']:.1f} / 100"
    assert "126 High Risk" in cards[1]["sublabel"]

    # 2. Department filter (cascading JobRole update on full Sales department = 446)
    ot_radio = [r for r in at.radio if r.label == "Overtime Filter"][0]
    ot_radio.set_value("All").run()
    dept_ms = [m for m in at.multiselect if m.label == "Department"][0]
    dept_ms.set_value(["Sales"]).run()
    assert not at.exception
    assert any("Cohort: 446" in c.value for c in at.caption)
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
    assert any("Cohort: 1,470" in c.value for c in at.caption)
    cards = _extract_kpi_cards(at)
    assert cards[0]["value"] == "57.4 / 100"


def test_app_empty_filter_warning_reset_and_non_overtime_slice() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception

    # Switch to Non-Overtime Only -> High Burnout count drops to 0
    ot_radio = [r for r in at.radio if r.label == "Overtime Filter"][0]
    ot_radio.set_value("No (Non-Overtime Only)").run()
    assert not at.exception
    cards = _extract_kpi_cards(at)
    assert "0 High Risk" in cards[1]["sublabel"]

    # Empty Department selection triggers Reset Filters guidance without crash
    dept_ms = [m for m in at.multiselect if m.label == "Department"][0]
    dept_ms.set_value([]).run()
    assert not at.exception
    assert any("Reset Filters" in w.value for w in at.warning)

    # Inline or sidebar Reset Filters button restores the full cohort
    reset_btns = [b for b in at.button if b.label == "Reset Filters"]
    assert len(reset_btns) >= 1
    reset_btns[-1].click().run()
    assert not at.exception
    assert any("Cohort: 1,470" in c.value for c in at.caption)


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
    assert any("Cohort: 1,470" in c.value for c in at.caption)

    at.file_uploader[0].set_value(("custom_cohort.csv", csv_bytes, "text/csv")).run()
    assert not at.exception
    assert any("Cohort: 5" in c.value for c in at.caption)
    assert any("constant across loaded cohort" in c.value for c in at.caption)
    assert any("unexpected categorical values" in w.value for w in at.warning)
    assert any("Imputed 1 missing value" in i.value for i in at.info)

    # Clearing uploaded CSV restores the default 1,470 cohort cleanly
    at.file_uploader[0].clear().run()
    assert not at.exception
    assert any("Cohort: 1,470" in c.value for c in at.caption)

    # Invalid-schema CSV surfaces st.error without crashing, and clearing recovers
    bad_bytes = pd.DataFrame({"Age": [30], "Department": ["Sales"]}).to_csv(index=False).encode("utf-8")
    at.file_uploader[0].set_value(("bad.csv", bad_bytes, "text/csv")).run()
    assert not at.exception
    assert any("Unable to load dataset" in e.value for e in at.error)

    at.file_uploader[0].clear().run()
    assert not at.exception
    assert any("Cohort: 1,470" in c.value for c in at.caption)
