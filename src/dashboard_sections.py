"""Modular Streamlit UI section renderers for the 4 core modules + contextual audit tab."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import (
    chart_alert_gap_breakdown,
    chart_burnout_tier_donut,
    chart_career_stage_trends,
    chart_commute_stress,
    chart_dimension_ratings_stacked,
    chart_engagement_distribution,
    chart_overtime_comparison,
    chart_overtime_wlb_heatmap,
    chart_priority_hotspots,
    chart_role_burnout_engagement,
    chart_secondary_context,
    chart_stability_vs_engagement,
    chart_stagnation_diagnostics,
    chart_stayed_vs_left_dimensions,
    chart_workload_stress_drivers,
    chart_workload_stress_gradient,
)
from src.config import ALERT_TIER_P1, ALERT_TIER_P2, ALERT_TIER_P3
from src.data_loader import DataValidationReport
from src.metrics import (
    build_flagged_employees_table,
    build_priority_action_table,
    compute_dimension_statistical_tests,
    compute_dimension_summary,
    compute_kpis,
    compute_overtime_wlb_matrix,
    compute_secondary_statistical_tests,
    compute_segment_summary,
    compute_statistical_tests,
)

_SEGMENT_COLUMN_FORMATS: dict[str, str] = {
    "Engagement_Index": "{:.1f}",
    "Burnout_Risk_Score": "{:.1f}",
    "Stability_Score": "{:.1f}",
    "Workload_Stress": "{:.1f}",
    "WLB_Index": "{:.2f}",
    "High_Burnout_Pct": "{:.1f}%",
    "OverTime_Pct": "{:.1f}%",
    "Below_Threshold_Pct": "{:.1f}%",
    "Stagnation_Pct": "{:.1f}%",
    "Contextual_Attrition_Pct": "{:.1f}%",
    "Intervention_Priority_Score": "{:.1f}",
}

_STAT_TEST_FORMAT: dict[str, str] = {
    "Statistic": "{:.2f}",
    "p_value": "{:.3e}",
}


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def _escape_csv_cell(val: object) -> object:
    """Neutralize leading spreadsheet formula characters in string values."""
    if isinstance(val, str) and (
        val.startswith(_FORMULA_PREFIXES)
        or val.lstrip(" \t\r\n").startswith(("=", "+", "-", "@"))
    ):
        return f"'{val}"
    return val


def _sanitize_csv_for_export(df: pd.DataFrame) -> pd.DataFrame:
    """Prefix formula-triggering string cells with ``'`` to mitigate CSV injection (CWE-1236)."""
    sanitized = df.copy()
    for col in sanitized.columns:
        dtype = sanitized[col].dtype
        if pd.api.types.is_object_dtype(dtype) or pd.api.types.is_string_dtype(dtype):
            sanitized[col] = sanitized[col].map(_escape_csv_cell)
        elif isinstance(dtype, pd.CategoricalDtype) and any(
            isinstance(cat, str) and cat.startswith(_FORMULA_PREFIXES)
            for cat in dtype.categories
        ):
            sanitized[col] = sanitized[col].astype("object").map(_escape_csv_cell)
    return sanitized


def _segment_formats(cols: list[str]) -> dict[str, str]:
    """Return display format strings only for the requested columns."""
    return {col: _SEGMENT_COLUMN_FORMATS[col] for col in cols if col in _SEGMENT_COLUMN_FORMATS}


def render_kpi_banner(kpis: dict[str, float | int], threshold: float) -> None:
    """Render top-level 5 KPI cards plus contextual attrition reference."""
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(
        "Engagement Index",
        f"{kpis['engagement_index']:.1f} / 100",
        delta=f"Raw {kpis['engagement_raw_mean']:.2f} / 4.0",
        help="Composite normalized average across Job Involvement, Job, Environment, and Relationship Satisfaction.",
    )
    c2.metric(
        "Burnout Risk Score",
        f"{kpis['burnout_risk_score']:.1f} / 100",
        delta=f"{kpis['high_burnout_count']} High Risk ({kpis['high_burnout_pct']:.1f}%)",
        delta_color="inverse",
        help="Combines OverTime burden (50 pts) and Work-Life Balance deficit below 4 (50 pts).",
    )
    c3.metric(
        "Work-Life Balance Index",
        f"{kpis['work_life_balance_index']:.2f} / 4.0",
        delta=f"{kpis['work_life_balance_norm']:.1f} / 100",
        help="Mean WorkLifeBalance rating across selected workforce.",
    )
    c4.metric(
        "Satisfaction Stability",
        f"{kpis['satisfaction_stability_score']:.1f} / 100",
        delta="4-domain balance",
        help="100 indicates uniform satisfaction across all 4 domains; lower values reflect localized pain points.",
    )
    c5.metric(
        "Workload Stress Indicator",
        f"{kpis['workload_stress_indicator']:.1f} / 100",
        delta=f"OverTime {kpis['overtime_pct']:.1f}%",
        delta_color="inverse",
        help="Weighted intensity combining OverTime (60%) and BusinessTravel frequency (40%).",
    )

    st.caption(
        f"Filtered Cohort: **{kpis['headcount']:,} employees** | "
        f"Below Engagement Threshold (< {threshold:.0f}): **{kpis['below_threshold_count']} ({kpis['below_threshold_pct']:.1f}%)** | "
        f"Career Stagnation Flag: **{kpis['stagnation_count']} ({kpis['stagnation_pct']:.1f}%)** | "
        f"Contextual Attrition (Historical Reference): **{kpis['contextual_attrition_rate']:.1f}% ({kpis['contextual_attrition_count']})**"
    )


def render_engagement_overview(df: pd.DataFrame, threshold: float) -> None:
    """Module 1: Engagement Health Overview."""
    st.subheader("1. Engagement Health Overview")
    col_l, col_r = st.columns(2)
    with col_l:
        st.plotly_chart(chart_engagement_distribution(df, threshold), width="stretch")
    with col_r:
        st.plotly_chart(chart_dimension_ratings_stacked(df), width="stretch")

    col_b1, col_b2 = st.columns([1.35, 1.0])
    with col_b1:
        st.plotly_chart(chart_stability_vs_engagement(df, threshold), width="stretch")
    with col_b2:
        st.markdown("**Dimension Health Scorecard**")
        dim_df = compute_dimension_summary(df)
        st.dataframe(
            dim_df.style.format(
                {
                    "Mean_1_to_4": "{:.2f}",
                    "Median_1_to_4": "{:.1f}",
                    "Normalized_0_to_100": "{:.1f}",
                    "Low_Rating_Pct": "{:.1f}%",
                    "High_Rating_Pct": "{:.1f}%",
                }
            ),
            width="stretch",
            hide_index=True,
        )
        st.info(
            "Low Stability + Moderate Engagement reveals employees with acute localized dissatisfaction "
            "(e.g., strong job interest paired with poor environment or manager relationship) before overall scores collapse."
        )


def render_burnout_dashboard(df: pd.DataFrame, threshold: float) -> None:
    """Module 2: Burnout Risk & Workload Stress Diagnostics."""
    st.subheader("2. Burnout Risk & Workload Stress Diagnostics")
    c1, c2 = st.columns([0.9, 1.25])
    with c1:
        st.plotly_chart(chart_burnout_tier_donut(df), width="stretch")
    with c2:
        matrix_df = compute_overtime_wlb_matrix(df)
        st.plotly_chart(chart_overtime_wlb_heatmap(matrix_df), width="stretch")

    ot_df = compute_segment_summary(df, "OverTime", threshold)
    stress_df = compute_segment_summary(df, "Workload_Stress_Indicator", threshold)
    c_ot, c_stress = st.columns(2)
    with c_ot:
        st.plotly_chart(chart_overtime_comparison(ot_df), width="stretch")
    with c_stress:
        st.plotly_chart(chart_workload_stress_gradient(stress_df), width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        travel_df = compute_segment_summary(df, "Travel_Label", threshold)
        st.plotly_chart(chart_workload_stress_drivers(travel_df), width="stretch")
    with c4:
        commute_df = compute_segment_summary(df, "Commute_Band", threshold)
        st.plotly_chart(chart_commute_stress(commute_df), width="stretch")

    dept_cols = [
        "Department",
        "Headcount",
        "Engagement_Index",
        "Burnout_Risk_Score",
        "High_Burnout_Pct",
        "OverTime_Pct",
        "WLB_Index",
        "Workload_Stress",
        "Below_Threshold_Pct",
        "Contextual_Attrition_Pct",
    ]
    dept_df = compute_segment_summary(df, "Department", threshold, sort_by="Burnout_Risk_Score")
    st.markdown("**Department Risk & Workload Summary**")
    st.dataframe(
        dept_df[dept_cols].style.format(_segment_formats(dept_cols)),
        width="stretch",
        hide_index=True,
    )


def render_role_career_stage(df: pd.DataFrame, threshold: float) -> None:
    """Module 3: Role, Career Stage, Stagnation & Secondary Workforce Context."""
    st.subheader("3. Role, Seniority & Career Stagnation Analysis")
    role_df = compute_segment_summary(df, "JobRole", threshold, sort_by="High_Burnout_Pct")
    st.plotly_chart(chart_role_burnout_engagement(role_df), width="stretch")

    level_df = compute_segment_summary(df, "JobLevel", threshold)
    tenure_df = compute_segment_summary(df, "Tenure_Band", threshold)
    fig_lvl, fig_ten = chart_career_stage_trends(level_df, tenure_df)
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(fig_lvl, width="stretch")
    with c2:
        st.plotly_chart(fig_ten, width="stretch")

    role_ten_df = compute_segment_summary(df, "Role_Tenure_Band", threshold)
    promo_df = compute_segment_summary(df, "Promotion_Gap_Band", threshold)
    stag_df = compute_segment_summary(df, "Stagnation_Status", threshold)
    fig_rt, fig_promo, fig_stag = chart_stagnation_diagnostics(role_ten_df, promo_df, stag_df)

    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(fig_rt, width="stretch")
    with c4:
        st.plotly_chart(fig_promo, width="stretch")

    st.plotly_chart(fig_stag, width="stretch")

    c_t1, c_t2 = st.columns(2)
    with c_t1:
        st.markdown("**Role Tenure (`YearsInCurrentRole`) Breakdown**")
        role_ten_cols = [
            "Role_Tenure_Band",
            "Headcount",
            "Engagement_Index",
            "Stability_Score",
            "Burnout_Risk_Score",
            "Contextual_Attrition_Pct",
        ]
        st.dataframe(
            role_ten_df[role_ten_cols].style.format(_segment_formats(role_ten_cols)),
            width="stretch",
            hide_index=True,
        )
    with c_t2:
        st.markdown("**Promotion Lag (`YearsSinceLastPromotion`) Breakdown**")
        promo_cols = [
            "Promotion_Gap_Band",
            "Headcount",
            "Engagement_Index",
            "Stability_Score",
            "Stagnation_Pct",
            "Contextual_Attrition_Pct",
        ]
        st.dataframe(
            promo_df[promo_cols].style.format(_segment_formats(promo_cols)),
            width="stretch",
            hide_index=True,
        )

    st.divider()
    st.markdown("### Additional Workforce Context: Manager Tenure, Training, Equity & Income")
    mgr_df = compute_segment_summary(df, "Manager_Tenure_Band", threshold)
    train_df = compute_segment_summary(df, "Training_Band", threshold)
    stock_df = compute_segment_summary(df, "Stock_Option_Label", threshold)
    income_df = compute_segment_summary(df, "Income_Quartile", threshold)
    fig_mgr, fig_train, fig_stock, fig_inc = chart_secondary_context(mgr_df, train_df, stock_df, income_df)

    s1, s2 = st.columns(2)
    with s1:
        st.plotly_chart(fig_mgr, width="stretch")
    with s2:
        st.plotly_chart(fig_train, width="stretch")

    s3, s4 = st.columns(2)
    with s3:
        st.plotly_chart(fig_stock, width="stretch")
    with s4:
        st.plotly_chart(fig_inc, width="stretch")

    with st.expander("Demographic, Education & Performance Rating Context Tables"):
        d1, d2, d3 = st.columns(3)
        with d1:
            st.markdown("**Gender**")
            g_cols = [
                "Gender",
                "Headcount",
                "Engagement_Index",
                "OverTime_Pct",
                "Burnout_Risk_Score",
                "Contextual_Attrition_Pct",
            ]
            g_df = compute_segment_summary(df, "Gender", threshold)
            st.dataframe(
                g_df[g_cols].style.format(_segment_formats(g_cols)),
                width="stretch",
                hide_index=True,
            )
        with d2:
            st.markdown("**Performance Rating**")
            p_cols = [
                "Performance_Label",
                "Headcount",
                "Engagement_Index",
                "OverTime_Pct",
                "Burnout_Risk_Score",
                "Contextual_Attrition_Pct",
            ]
            p_df = compute_segment_summary(df, "Performance_Label", threshold)
            st.dataframe(
                p_df[p_cols].style.format(_segment_formats(p_cols)),
                width="stretch",
                hide_index=True,
            )
        with d3:
            st.markdown("**Education Level**")
            e_cols = [
                "Education_Label",
                "Headcount",
                "Engagement_Index",
                "High_Burnout_Pct",
                "Contextual_Attrition_Pct",
            ]
            e_df = compute_segment_summary(df, "Education_Label", threshold)
            st.dataframe(
                e_df[e_cols].style.format(_segment_formats(e_cols)),
                width="stretch",
                hide_index=True,
            )


def render_manager_action_panel(df: pd.DataFrame, threshold: float) -> None:
    """Module 4: Manager Action Panel."""
    st.subheader("4. Manager Action Panel & Priority Interventions")
    priority_df = build_priority_action_table(df, threshold)
    flagged_df = build_flagged_employees_table(df, threshold)

    kpis = compute_kpis(df, threshold)
    p1_cnt = int((flagged_df["Alert_Tier"] == ALERT_TIER_P1).sum()) if not flagged_df.empty else 0
    p2_cnt = int((flagged_df["Alert_Tier"] == ALERT_TIER_P2).sum()) if not flagged_df.empty else 0
    p3_cnt = int((flagged_df["Alert_Tier"] == ALERT_TIER_P3).sum()) if not flagged_df.empty else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("P1 Critical Alerts", f"{p1_cnt}", delta="Burnout + Low Engagement", delta_color="inverse")
    m2.metric("P2 High Priority", f"{p2_cnt}", delta="High Burnout OR Below Threshold")
    m3.metric("P3 Preventive Watch", f"{p3_cnt}", delta="Medium Burnout + Stagnation")
    m4.metric("Active Threshold", f"< {threshold:.0f} / 100", delta=f"{kpis['below_threshold_count']} below cutoff")

    v1, v2 = st.columns(2)
    with v1:
        st.plotly_chart(chart_priority_hotspots(priority_df), width="stretch")
    with v2:
        st.plotly_chart(chart_alert_gap_breakdown(flagged_df), width="stretch")

    st.markdown("**Priority Department × Role Intervention Hotspots**")
    priority_cols = [
        "Department",
        "JobRole",
        "Headcount",
        "Intervention_Priority_Score",
        "High_Burnout_Pct",
        "Below_Threshold_Pct",
        "OverTime_Pct",
        "Engagement_Index",
        "Recommended_HR_Focus",
    ]
    st.dataframe(
        priority_df[priority_cols].style.format(_segment_formats(priority_cols)),
        width="stretch",
        hide_index=True,
    )

    st.markdown("**Individual Early-Warning Alert Roster (De-identified `Employee_ID`)**")
    if flagged_df.empty:
        st.success("No employees in the filtered cohort match current alert rules.")
    else:
        tier_filter = st.multiselect(
            "Filter Alert Tiers",
            options=flagged_df["Alert_Tier"].unique().tolist(),
            default=flagged_df["Alert_Tier"].unique().tolist(),
        )
        view_df = flagged_df[flagged_df["Alert_Tier"].isin(tier_filter)]
        if view_df.empty:
            st.info("Select at least one alert tier to view and export individual records.")
        else:
            st.dataframe(
                view_df.style.format(
                    {
                        "Engagement_Index": "{:.1f}",
                        "Burnout_Risk_Score": "{:.1f}",
                        "Satisfaction_Stability_Score": "{:.1f}",
                    }
                ),
                width="stretch",
                hide_index=True,
                height=340,
            )
        csv_bytes = _sanitize_csv_for_export(view_df).to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Action Roster (CSV)",
            data=csv_bytes,
            file_name="palo_alto_burnout_engagement_alerts.csv",
            mime="text/csv",
            disabled=view_df.empty,
        )


def render_contextual_audit_tab(
    df: pd.DataFrame,
    report: DataValidationReport,
    threshold: float,
) -> None:
    """Module 5: Step 6 Contextual Attrition Validation & Step 1 Data Audit."""
    st.subheader("5. Contextual Attrition Validation & Data Quality Audit")
    st.info(
        "Attrition is analyzed strictly as historical context (Step 6) to validate whether preventive engagement "
        "and burnout diagnostics track real departure patterns—this tool is designed for early experience triage, "
        "not automated individual termination or profiling."
    )

    c1, c2 = st.columns([1.2, 1.0])
    with c1:
        st.plotly_chart(chart_stayed_vs_left_dimensions(df), width="stretch")
    with c2:
        st.markdown("**Stayed vs. Left Summary Metrics**")
        attr_df = compute_segment_summary(df, "Attrition_Status", threshold)
        st.dataframe(
            attr_df[
                [
                    "Attrition_Status",
                    "Headcount",
                    "Engagement_Index",
                    "Burnout_Risk_Score",
                    "WLB_Index",
                    "OverTime_Pct",
                    "High_Burnout_Pct",
                    "Workload_Stress",
                ]
            ].style.format(
                {
                    "Engagement_Index": "{:.2f}",
                    "Burnout_Risk_Score": "{:.2f}",
                    "WLB_Index": "{:.2f}",
                    "OverTime_Pct": "{:.1f}%",
                    "High_Burnout_Pct": "{:.1f}%",
                    "Workload_Stress": "{:.1f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    st.markdown("**Statistical Hypothesis Tests — Core Contextual Validation (Filtered Cohort)**")
    stats_rows = compute_statistical_tests(df)
    if stats_rows:
        st.dataframe(
            pd.DataFrame(stats_rows).style.format(_STAT_TEST_FORMAT),
            width="stretch",
            hide_index=True,
        )
    else:
        st.warning("Filtered cohort is too small for statistical hypothesis testing (need >= 5 stayed and left).")

    sec_rows = compute_secondary_statistical_tests(df)
    if sec_rows:
        st.markdown("**Additional Contextual Checks (Manager Transition, Stagnation & Equity)**")
        st.dataframe(
            pd.DataFrame(sec_rows).style.format(_STAT_TEST_FORMAT),
            width="stretch",
            hide_index=True,
        )

    dim_stat_rows = compute_dimension_statistical_tests(df)
    if dim_stat_rows:
        st.markdown("**Per-Dimension Mann-Whitney U Tests (Stayed vs. Left, 1–4 Scale)**")
        dim_stat_cols = [
            "Dimension",
            "Stayed_Mean",
            "Left_Mean",
            "Mean_Delta",
            "Statistic",
            "Rank_Biserial_r",
            "p_value",
            "Significant_05",
        ]
        st.dataframe(
            pd.DataFrame(dim_stat_rows)[dim_stat_cols].style.format(
                {
                    "Stayed_Mean": "{:.2f}",
                    "Left_Mean": "{:.2f}",
                    "Mean_Delta": "{:+.2f}",
                    "Statistic": "{:.1f}",
                    "Rank_Biserial_r": "{:+.3f}",
                    "p_value": "{:.3e}",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    st.markdown("**Step 1: Data Validation & Normalization Audit**")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Source Records", f"{report.total_rows:,}")
    a2.metric("Source Columns", f"{report.total_columns}")
    a3.metric("Duplicate Rows", f"{report.duplicate_rows}")
    a4.metric("Missing Values Found", f"{sum(report.missing_values_by_col.values())}")

    if report.warnings:
        for warn in report.warnings:
            st.warning(f"Audit Note: {warn}")
