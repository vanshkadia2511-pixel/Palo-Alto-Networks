"""Streamlit entrypoint: Employee Engagement, Satisfaction & Burnout Diagnostic App."""

from __future__ import annotations

import hashlib
from io import BytesIO
from typing import Any

import pandas as pd
import streamlit as st

from src.config import DEFAULT_ENGAGEMENT_THRESHOLD
from src.dashboard_sections import (
    render_burnout_dashboard,
    render_contextual_audit_tab,
    render_engagement_overview,
    render_kpi_banner,
    render_manager_action_panel,
    render_role_career_stage,
)
from src.data_loader import DataValidationReport, load_and_prepare_dataset
from src.metrics import compute_kpis, enrich_diagnostic_metrics

st.set_page_config(
    page_title="Palo Alto Networks | Engagement & Burnout Diagnostics",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
div[data-testid="stMetric"] {
    background-color: #161B22;
    border: 1px solid #30363D;
    border-radius: 10px;
    padding: 12px 10px;
}
[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] * {
    font-size: 0.74rem !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    line-height: 1.25 !important;
    max-width: none !important;
}
div[data-testid="stMetricValue"] {
    font-size: 1.75rem !important;
}
div[data-testid="stMetricDelta"] {
    font-size: 0.75rem !important;
}
.hero-banner {
    background: linear-gradient(120deg, rgba(250, 88, 45, 0.14), rgba(56, 189, 248, 0.10));
    border: 1px solid #30363D;
    border-radius: 12px;
    padding: 16px 20px;
    margin-bottom: 16px;
}
</style>
"""


@st.cache_data(show_spinner=False, max_entries=4, ttl=3600)
def get_prepared_data(file_bytes: bytes | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load, validate, normalize, and enrich dataset with caching."""
    if file_bytes is None:
        df_norm, report = load_and_prepare_dataset()
    else:
        df_norm, report = load_and_prepare_dataset(BytesIO(file_bytes))
    enriched = enrich_diagnostic_metrics(df_norm)
    return enriched, report.to_dict()


def _reset_filters(all_depts: list[str], min_tenure: int, max_tenure: int) -> None:
    st.session_state["selected_depts"] = all_depts
    st.session_state.pop("selected_roles", None)
    st.session_state.pop("_prev_depts", None)
    st.session_state["overtime_mode"] = "All"
    st.session_state["engagement_threshold"] = DEFAULT_ENGAGEMENT_THRESHOLD
    st.session_state["tenure_range"] = (min_tenure, max_tenure)


def main() -> None:
    """Render sidebar filters, KPI header, and all diagnostic dashboard modules."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    st.markdown(
        """
        <div class="hero-banner">
            <h2 style="margin:0;">🛡️ Palo Alto Networks — Preventive Employee Experience Diagnostics</h2>
            <p style="margin:6px 0 0 0; color:#94A3B8;">
                Early-warning visibility into workforce engagement, satisfaction stability, overtime strain, and burnout risk.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("Diagnostic Filters")
        uploaded = st.file_uploader(
            "Optional: Upload HR CSV Snapshot",
            type=["csv"],
            help="Defaults to Palo Alto Networks.csv if omitted.",
        )

    try:
        raw_bytes = uploaded.getvalue() if uploaded is not None else None
        df, report_dict = get_prepared_data(raw_bytes)
    except ValueError as exc:
        st.error(f"Unable to load dataset: {exc}")
        st.stop()
    except FileNotFoundError:
        st.error("Unable to load dataset: the default dataset file could not be found.")
        st.stop()
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
        st.error(
            "Unable to load dataset: the uploaded file is empty, malformed, or not UTF-8 encoded."
        )
        st.stop()
    except Exception:  # noqa: BLE001
        st.error(
            "Unable to load dataset due to an unexpected parsing error. "
            "Verify the CSV format and try again."
        )
        st.stop()

    report = DataValidationReport(**report_dict)
    if uploaded is None:
        dataset_sig = "default"
    else:
        file_id = getattr(uploaded, "file_id", None)
        dataset_sig = (
            f"upload:{file_id}"
            if file_id
            else hashlib.sha256(raw_bytes or b"").hexdigest()
        )
    if not report.is_valid:
        st.warning(
            "Uploaded dataset contains unexpected categorical values. "
            "Check Tab 5 (Contextual Attrition & Data Audit) for full schema diagnostics."
        )
    elif sum(report.imputed_values_by_col.values()) > 0:
        st.info(
            f"Imputed {sum(report.imputed_values_by_col.values())} missing value(s) during validation. "
            "See Tab 5 for column-level audit details."
        )

    all_depts = sorted(df["Department"].dropna().unique().tolist())
    min_tenure = int(df["YearsAtCompany"].min())
    max_tenure = int(df["YearsAtCompany"].max())

    if st.session_state.get("_dataset_signature") != dataset_sig:
        st.session_state["_dataset_signature"] = dataset_sig
        st.session_state["selected_depts"] = all_depts
        st.session_state.pop("selected_roles", None)
        st.session_state.pop("_prev_depts", None)
        st.session_state["tenure_range"] = (min_tenure, max_tenure)

    if "selected_depts" not in st.session_state:
        st.session_state["selected_depts"] = all_depts
    else:
        kept_depts = [d for d in st.session_state["selected_depts"] if d in all_depts]
        if len(kept_depts) != len(st.session_state["selected_depts"]):
            st.session_state["selected_depts"] = kept_depts or all_depts
    if "overtime_mode" not in st.session_state:
        st.session_state["overtime_mode"] = "All"
    if "engagement_threshold" not in st.session_state:
        st.session_state["engagement_threshold"] = DEFAULT_ENGAGEMENT_THRESHOLD
    if "tenure_range" not in st.session_state:
        st.session_state["tenure_range"] = (min_tenure, max_tenure)

    with st.sidebar:
        selected_depts = st.multiselect(
            "Department",
            options=all_depts,
            key="selected_depts",
        )

        available_roles = sorted(
            df.loc[df["Department"].isin(selected_depts), "JobRole"].dropna().unique().tolist()
        )
        prev_depts = st.session_state.get("_prev_depts")
        if "selected_roles" not in st.session_state:
            st.session_state["selected_roles"] = available_roles
            st.session_state["_prev_depts"] = list(selected_depts)
        elif prev_depts != selected_depts:
            added_depts = set(selected_depts) - set(prev_depts or [])
            added_roles = set(
                df.loc[df["Department"].isin(added_depts), "JobRole"].dropna().unique().tolist()
            )
            kept_roles = [r for r in st.session_state["selected_roles"] if r in available_roles]
            st.session_state["selected_roles"] = sorted(set(kept_roles) | added_roles) or available_roles
            st.session_state["_prev_depts"] = list(selected_depts)

        selected_roles = st.multiselect(
            "Job Role",
            options=available_roles,
            key="selected_roles",
        )

        overtime_mode = st.radio(
            "Overtime Filter",
            options=["All", "Yes (Overtime Only)", "No (Non-Overtime Only)"],
            key="overtime_mode",
        )

        engagement_threshold = st.slider(
            "Engagement Alert Threshold (0–100)",
            min_value=0.0,
            max_value=100.0,
            step=1.0,
            key="engagement_threshold",
        )

        if min_tenure < max_tenure:
            lo_t, hi_t = st.session_state.get("tenure_range", (min_tenure, max_tenure))
            clamped_range = (max(min_tenure, lo_t), min(max_tenure, hi_t))
            if clamped_range[0] > clamped_range[1]:
                clamped_range = (min_tenure, max_tenure)
            st.session_state["tenure_range"] = clamped_range
            tenure_range = st.slider(
                "Company Tenure Range (Years)",
                min_value=min_tenure,
                max_value=max_tenure,
                key="tenure_range",
            )
        else:
            tenure_range = (min_tenure, max_tenure)
            st.caption(f"Company Tenure: {min_tenure} yr(s) (constant across loaded cohort)")

        st.button(
            "Reset Filters",
            on_click=_reset_filters,
            args=(all_depts, min_tenure, max_tenure),
            width="stretch",
        )

    mask = (
        df["Department"].isin(selected_depts)
        & df["JobRole"].isin(selected_roles)
        & df["YearsAtCompany"].between(tenure_range[0], tenure_range[1])
    )
    if overtime_mode.startswith("Yes"):
        mask &= df["OverTime"] == "Yes"
    elif overtime_mode.startswith("No"):
        mask &= df["OverTime"] == "No"

    filtered_df = df.loc[mask].copy()
    if filtered_df.empty:
        st.warning("No employee records match the active filter combination. Adjust or reset filters in the sidebar.")
        st.stop()

    kpis = compute_kpis(filtered_df, engagement_threshold=engagement_threshold)
    render_kpi_banner(kpis, engagement_threshold)

    tabs = st.tabs(
        [
            "Engagement Health Overview",
            "Burnout Risk Dashboard",
            "Role & Career Stage Analysis",
            "Manager Action Panel",
            "Contextual Attrition & Data Audit",
        ]
    )
    with tabs[0]:
        render_engagement_overview(filtered_df, engagement_threshold)
    with tabs[1]:
        render_burnout_dashboard(filtered_df, engagement_threshold)
    with tabs[2]:
        render_role_career_stage(filtered_df, engagement_threshold)
    with tabs[3]:
        render_manager_action_panel(filtered_df, engagement_threshold)
    with tabs[4]:
        render_contextual_audit_tab(filtered_df, report, engagement_threshold)


if __name__ == "__main__":
    main()
