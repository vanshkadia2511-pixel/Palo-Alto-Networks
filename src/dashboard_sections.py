"""Modular Streamlit UI section renderers for the 4 core modules + contextual audit tab."""

from __future__ import annotations

import html
import re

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
from src.config import ALERT_TIER_P1, ALERT_TIER_P2, ALERT_TIER_P3, PALETTE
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

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _validate_hex(accent_hex: str, fallback: str = "#38BDF8") -> str:
    """Validate 6-digit hex color strings before interpolating into HTML styles."""
    return accent_hex if _HEX_COLOR_RE.match(accent_hex or "") else fallback


def _render_kpi_card(
    label: str,
    value: str,
    sublabel: str,
    help_text: str,
    accent_hex: str,
) -> str:
    """Return single-line HTML for an accessible custom KPI card without directional arrows."""
    safe_label = html.escape(label, quote=True)
    safe_value = html.escape(value, quote=True)
    safe_sublabel = html.escape(sublabel, quote=True)
    safe_help = html.escape(help_text, quote=True)
    safe_accent = html.escape(_validate_hex(accent_hex), quote=True)
    return (
        f'<div class="pan-kpi-card" data-testid="pan-kpi-card" '
        f'data-kpi-label="{safe_label}" data-kpi-value="{safe_value}" '
        f'data-kpi-sublabel="{safe_sublabel}" title="{safe_help}" '
        f'style="border-top: 3px solid {safe_accent};">'
        f'<div class="pan-kpi-header">'
        f'<span class="pan-kpi-label">{safe_label}</span>'
        f'<span class="pan-kpi-info" title="{safe_help}" aria-label="{safe_help}">i</span>'
        f"</div>"
        f'<div class="pan-kpi-value">{safe_value}</div>'
        f'<div class="pan-kpi-sublabel">{safe_sublabel}</div>'
        f"</div>"
    )


def _render_kpi_grid(cards: list[str], columns: int) -> None:
    """Render equal-height KPI cards inside a single-line responsive CSS grid container."""
    safe_cols = max(1, int(columns))
    grid_html = f'<div class="pan-kpi-grid" style="--cols: {safe_cols};">' + "".join(cards) + "</div>"
    st.markdown(grid_html, unsafe_allow_html=True)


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


def _render_department_summary_table(df: pd.DataFrame, threshold: float) -> None:
    """Render scannable Department Risk & Workload Summary table."""
    dept_df = compute_segment_summary(df, "Department", threshold, sort_by="Burnout_Risk_Score")
    st.markdown("**Department Risk & Workload Summary**")
    if dept_df.empty:
        st.info("No department records available for the active filter selection.")
        return
    dept_order = [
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
    dept_config = {
        "Department": st.column_config.TextColumn("Department", width=165),
        "Headcount": st.column_config.NumberColumn("Headcount", format="%d", width=75),
        "Engagement_Index": st.column_config.NumberColumn("Engagement", format="%.1f", width=85),
        "Burnout_Risk_Score": st.column_config.NumberColumn("Burnout", format="%.1f", width=75),
        "High_Burnout_Pct": st.column_config.NumberColumn("High Burn %", format="%.1f%%", width=85),
        "OverTime_Pct": st.column_config.NumberColumn("OverTime %", format="%.1f%%", width=80),
        "WLB_Index": st.column_config.NumberColumn("WLB (1–4)", format="%.2f", width=75),
        "Workload_Stress": st.column_config.NumberColumn("Stress", format="%.1f", width=70),
        "Below_Threshold_Pct": st.column_config.NumberColumn("Low Eng %", format="%.1f%%", width=80),
        "Contextual_Attrition_Pct": st.column_config.NumberColumn("Attrition %", format="%.1f%%", width=80),
    }
    st.dataframe(
        dept_df,
        column_order=dept_order,
        column_config=dept_config,
        width="stretch",
        hide_index=True,
    )


def render_kpi_banner(kpis: dict[str, float | int], threshold: float) -> None:
    """Render compact status bar with scope popover and top-level 5 KPI cards."""
    status_col, pop_col = st.columns([4.2, 1.3], vertical_alignment="center")
    with status_col:
        st.caption(
            f"Cohort: {kpis['headcount']:,} | "
            f"Below Cutoff (< {threshold:.0f}): {kpis['below_threshold_count']} ({kpis['below_threshold_pct']:.1f}%) | "
            f"High Burnout: {kpis['high_burnout_count']} ({kpis['high_burnout_pct']:.1f}%) | "
            f"Historical Attrition Ref: {kpis['contextual_attrition_rate']:.1f}% ({kpis['contextual_attrition_count']})"
        )
    with pop_col, st.popover("Data Scope & Limitations", width="stretch"):
        st.markdown("**Snapshot & Scope Disclosures**")
        st.markdown(
            "- **Cross-sectional snapshot (`n=1,470`):** Source records contain zero date or timestamp columns; "
            "metrics describe point-in-time patterns, not longitudinal trends or causal proof."
        )
        st.markdown(
            "- **Generalized benchmark taxonomy:** `PerformanceRating` in the source dataset contains only "
            "ratings `3` and `4` (no `1` or `2` ratings present)."
        )
        st.markdown(
            "- **Preventive, non-predictive scope:** Indicators flag workload strain and engagement gaps for "
            "manager support and retention outreach—not automated individual termination or profiling."
        )
        st.markdown(
            "- **Zero fabricated KPIs:** All metrics, thresholds, and rates reconcile directly to "
            "`Palo Alto Networks.csv` (or the active uploaded CSV)."
        )

    cards = [
        _render_kpi_card(
            "Engagement Index",
            f"{kpis['engagement_index']:.1f} / 100",
            f"Raw {kpis['engagement_raw_mean']:.2f} / 4.0",
            "Composite normalized average across Job Involvement, Job, Environment, and Relationship Satisfaction.",
            PALETTE["blue"],
        ),
        _render_kpi_card(
            "Burnout Risk Score",
            f"{kpis['burnout_risk_score']:.1f} / 100",
            f"{kpis['high_burnout_count']} High Risk ({kpis['high_burnout_pct']:.1f}%)",
            "Combines OverTime burden (50 pts) and Work-Life Balance deficit below 4 (50 pts).",
            PALETTE["red"],
        ),
        _render_kpi_card(
            "Work-Life Balance Index",
            f"{kpis['work_life_balance_index']:.2f} / 4.0",
            f"Score {kpis['work_life_balance_norm']:.1f} / 100",
            "Mean WorkLifeBalance rating across selected workforce.",
            PALETTE["teal"],
        ),
        _render_kpi_card(
            "Satisfaction Stability",
            f"{kpis['satisfaction_stability_score']:.1f} / 100",
            "4-domain balance",
            "100 indicates uniform satisfaction across all 4 domains; lower values reflect localized pain points.",
            PALETTE["purple"],
        ),
        _render_kpi_card(
            "Workload Stress Indicator",
            f"{kpis['workload_stress_indicator']:.1f} / 100",
            f"OverTime {kpis['overtime_pct']:.1f}%",
            "Weighted intensity combining OverTime (60%) and BusinessTravel frequency (40%).",
            PALETTE["accent"],
        ),
    ]
    _render_kpi_grid(cards, columns=5)


def render_engagement_overview(df: pd.DataFrame, threshold: float) -> None:
    """Module 1: Engagement Health Overview."""
    st.subheader("1. Engagement Health Overview")
    col_l, col_r = st.columns(2)
    with col_l:
        st.plotly_chart(chart_engagement_distribution(df, threshold), width="stretch")
        st.caption("Employees left of the dashed alert cutoff are prioritized for proactive engagement check-ins.")
    with col_r:
        st.plotly_chart(chart_dimension_ratings_stacked(df), width="stretch")
        st.caption("Share of low (1–2) vs. high (3–4) ratings across all four engagement domains and Work-Life Balance.")

    col_b1, col_b2 = st.columns([1.35, 1.0])
    with col_b1:
        st.plotly_chart(chart_stability_vs_engagement(df, threshold), width="stretch")
        st.caption("Lower stability highlights uneven domain scores even when overall engagement looks moderate.")
    with col_b2:
        st.markdown("**Dimension Health Scorecard**")
        dim_df = compute_dimension_summary(df)
        if not dim_df.empty:
            dim_order = [
                "Dimension",
                "Mean_1_to_4",
                "Median_1_to_4",
                "Normalized_0_to_100",
                "Low_Rating_Pct",
                "High_Rating_Pct",
            ]
            dim_config = {
                "Dimension": st.column_config.TextColumn("Dimension", width="medium"),
                "Mean_1_to_4": st.column_config.NumberColumn("Mean (1–4)", format="%.2f", width="small"),
                "Median_1_to_4": st.column_config.NumberColumn("Median (1–4)", format="%.1f", width="small"),
                "Normalized_0_to_100": st.column_config.NumberColumn("Score (0–100)", format="%.1f", width="small"),
                "Low_Rating_Pct": st.column_config.NumberColumn("Low Rating (1–2) %", format="%.1f%%", width="small"),
                "High_Rating_Pct": st.column_config.NumberColumn("High Rating (3–4) %", format="%.1f%%", width="small"),
            }
            st.dataframe(
                dim_df,
                column_order=dim_order,
                column_config=dim_config,
                width="stretch",
                hide_index=True,
            )
        st.info(
            "Low Stability + Moderate Engagement reveals employees with acute localized dissatisfaction "
            "(e.g., strong job interest paired with poor environment or manager relationship) before overall scores collapse."
        )


def render_burnout_dashboard(df: pd.DataFrame, threshold: float) -> None:
    """Module 2: Burnout Risk & Workload Stress Diagnostics with progressive sub-views."""
    st.subheader("2. Burnout Risk & Workload Stress Diagnostics")
    view = (
        st.segmented_control(
            "Focus Area",
            options=["Overtime & Stress", "Travel & Commute"],
            default="Overtime & Stress",
            selection_mode="single",
            required=True,
            key="tab2_subview",
        )
        or "Overtime & Stress"
    )

    if view == "Overtime & Stress":
        c1, c2 = st.columns([0.9, 1.25])
        with c1:
            st.plotly_chart(chart_burnout_tier_donut(df), width="stretch")
            st.caption("High burnout combines OverTime = Yes with low Work-Life Balance (rating 1 or 2).")
        with c2:
            matrix_df = compute_overtime_wlb_matrix(df)
            st.plotly_chart(chart_overtime_wlb_heatmap(matrix_df), width="stretch")
            cap_col, help_col = st.columns([3.2, 1.2], vertical_alignment="center")
            with cap_col:
                st.caption("Warm cells highlight where OverTime and poor WLB compound historical departure rates.")
            with help_col, st.popover("How to read this", width="stretch"):
                st.markdown(
                    "**OverTime × Work-Life Balance Matrix**\n"
                    "- **Columns (`WLB 1`–`WLB 4`):** Self-reported Work-Life Balance from 1 (Poor) to 4 (Best).\n"
                    "- **Rows:** Non-OverTime (`No`) vs. OverTime (`Yes`).\n"
                    "- **Cells:** Historical attrition rate (`Attr: %`) and cohort size (`n`). "
                    "Cells at `OverTime: Yes` with `WLB 1–2` define the **High Burnout** tier."
                )

        ot_df = compute_segment_summary(df, "OverTime", threshold)
        stress_df = compute_segment_summary(df, "Workload_Stress_Indicator", threshold)
        c_ot, c_stress = st.columns(2)
        with c_ot:
            st.plotly_chart(chart_overtime_comparison(ot_df), width="stretch")
            st.caption("OverTime staff record higher workload strain and elevated historical attrition vs. non-overtime peers.")
        with c_stress:
            st.plotly_chart(chart_workload_stress_gradient(stress_df), width="stretch")
            st.caption("Higher Workload Stress tiers (60% OverTime + 40% Travel) align with rising historical departure rates.")
    else:
        c3, c4 = st.columns(2)
        with c3:
            travel_df = compute_segment_summary(df, "Travel_Label", threshold)
            st.plotly_chart(chart_workload_stress_drivers(travel_df), width="stretch")
            st.caption("Frequent travelers experience higher burnout exposure and departure rates than non-travelers.")
        with c4:
            commute_df = compute_segment_summary(df, "Commute_Band", threshold)
            st.plotly_chart(chart_commute_stress(commute_df), width="stretch")
            st.caption("Long commutes (16+ miles) show higher burnout share and elevated historical attrition.")

    _render_department_summary_table(df, threshold)


def render_role_career_stage(df: pd.DataFrame, threshold: float) -> None:
    """Module 3: Role, Career Stage, Stagnation & Secondary Workforce Context."""
    st.subheader("3. Role, Seniority & Career Stagnation Analysis")
    view = (
        st.segmented_control(
            "Focus Area",
            options=["Roles & Seniority", "Promotion & Stagnation", "Manager, Training & Pay"],
            default="Roles & Seniority",
            selection_mode="single",
            required=True,
            key="tab3_subview",
        )
        or "Roles & Seniority"
    )

    if view == "Roles & Seniority":
        role_df = compute_segment_summary(df, "JobRole", threshold, sort_by="High_Burnout_Pct")
        st.plotly_chart(chart_role_burnout_engagement(role_df), width="stretch")
        cap_col, help_col = st.columns([3.8, 1.0], vertical_alignment="center")
        with cap_col:
            st.caption("Bubble size reflects headcount; roles higher on the vertical axis carry greater High Burnout exposure.")
        with help_col, st.popover("How to read this", width="stretch"):
            st.markdown(
                "**Job Role Diagnostic Quadrant**\n"
                "- **X-axis:** Mean Engagement Index (0–100; further right is stronger engagement).\n"
                "- **Y-axis:** Share of employees in High Burnout (OverTime + WLB <= 2).\n"
                "- **Bubble Size & Color:** Headcount (`size`) and mean Burnout Risk Score (`color`). "
                "Roles in the upper-left combine lower engagement with high burnout exposure."
            )

        level_df = compute_segment_summary(df, "JobLevel", threshold)
        tenure_df = compute_segment_summary(df, "Tenure_Band", threshold)
        fig_lvl, fig_ten = chart_career_stage_trends(level_df, tenure_df)
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(fig_lvl, width="stretch")
            st.caption("Entry seniority (Level 1) exhibits the steepest historical attrition rate across job levels.")
        with c2:
            st.plotly_chart(fig_ten, width="stretch")
            st.caption("Career stagnation rises sharply with company tenure while early-tenure staff show higher turnover.")
    elif view == "Promotion & Stagnation":
        role_ten_df = compute_segment_summary(df, "Role_Tenure_Band", threshold)
        promo_df = compute_segment_summary(df, "Promotion_Gap_Band", threshold)
        stag_df = compute_segment_summary(df, "Stagnation_Status", threshold)
        fig_rt, fig_promo, fig_stag = chart_stagnation_diagnostics(role_ten_df, promo_df, stag_df)

        c3, c4 = st.columns(2)
        with c3:
            st.plotly_chart(fig_rt, width="stretch")
            st.caption("Early role tenure (0–1 yrs) carries the highest historical attrition rate across role bands.")
        with c4:
            st.plotly_chart(fig_promo, width="stretch")
            st.caption("Extended promotion gaps elevate stagnation risk and dampen cross-domain satisfaction stability.")

        st.plotly_chart(fig_stag, width="stretch")
        st.caption("Stagnant employees (>= 4 yrs in role & >= 3 yrs since promotion) show lower satisfaction stability.")

        st.markdown("**Role Tenure (Years in Current Role)**")
        if not role_ten_df.empty:
            role_ten_order = [
                "Role_Tenure_Band",
                "Headcount",
                "Engagement_Index",
                "Stability_Score",
                "Burnout_Risk_Score",
                "Contextual_Attrition_Pct",
            ]
            role_ten_config = {
                "Role_Tenure_Band": st.column_config.TextColumn("Role Tenure", width="medium"),
                "Headcount": st.column_config.NumberColumn("Headcount", format="%d", width="small"),
                "Engagement_Index": st.column_config.NumberColumn("Engagement", format="%.1f", width="small"),
                "Stability_Score": st.column_config.NumberColumn("Stability", format="%.1f", width="small"),
                "Burnout_Risk_Score": st.column_config.NumberColumn("Burnout Score", format="%.1f", width="small"),
                "Contextual_Attrition_Pct": st.column_config.NumberColumn("Hist. Attrition %", format="%.1f%%", width="small"),
            }
            st.dataframe(
                role_ten_df,
                column_order=role_ten_order,
                column_config=role_ten_config,
                width="stretch",
                hide_index=True,
            )

        st.markdown("**Promotion Lag (Years Since Last Promotion)**")
        if not promo_df.empty:
            promo_order = [
                "Promotion_Gap_Band",
                "Headcount",
                "Engagement_Index",
                "Stability_Score",
                "Stagnation_Pct",
                "Contextual_Attrition_Pct",
            ]
            promo_config = {
                "Promotion_Gap_Band": st.column_config.TextColumn("Promotion Lag", width="medium"),
                "Headcount": st.column_config.NumberColumn("Headcount", format="%d", width="small"),
                "Engagement_Index": st.column_config.NumberColumn("Engagement", format="%.1f", width="small"),
                "Stability_Score": st.column_config.NumberColumn("Stability", format="%.1f", width="small"),
                "Stagnation_Pct": st.column_config.NumberColumn("Stagnation %", format="%.1f%%", width="small"),
                "Contextual_Attrition_Pct": st.column_config.NumberColumn("Hist. Attrition %", format="%.1f%%", width="small"),
            }
            st.dataframe(
                promo_df,
                column_order=promo_order,
                column_config=promo_config,
                width="stretch",
                hide_index=True,
            )
    else:
        mgr_df = compute_segment_summary(df, "Manager_Tenure_Band", threshold)
        train_df = compute_segment_summary(df, "Training_Band", threshold)
        stock_df = compute_segment_summary(df, "Stock_Option_Label", threshold)
        income_df = compute_segment_summary(df, "Income_Quartile", threshold)
        fig_mgr, fig_train, fig_stock, fig_inc = chart_secondary_context(mgr_df, train_df, stock_df, income_df)

        s1, s2 = st.columns(2)
        with s1:
            st.plotly_chart(fig_mgr, width="stretch")
            st.caption("Employees in their first year with a new manager (0 yrs) show elevated historical attrition.")
        with s2:
            st.plotly_chart(fig_train, width="stretch")
            st.caption("Zero annual training sessions coincide with higher burnout and historical departure rates.")

        s3, s4 = st.columns(2)
        with s3:
            st.plotly_chart(fig_stock, width="stretch")
            st.caption("Employees without stock options (Level 0) exhibit higher historical attrition than equity holders.")
        with s4:
            st.plotly_chart(fig_inc, width="stretch")
            st.caption("Lower monthly income quartiles (Q1) show higher historical attrition at similar engagement levels.")

        with st.expander("Demographic, Education & Performance Rating Context Tables", expanded=False):
            st.markdown("**Gender**")
            g_df = compute_segment_summary(df, "Gender", threshold)
            if not g_df.empty:
                g_order = [
                    "Gender",
                    "Headcount",
                    "Engagement_Index",
                    "OverTime_Pct",
                    "Burnout_Risk_Score",
                    "Contextual_Attrition_Pct",
                ]
                g_config = {
                    "Gender": st.column_config.TextColumn("Gender", width="small"),
                    "Headcount": st.column_config.NumberColumn("Headcount", format="%d", width="small"),
                    "Engagement_Index": st.column_config.NumberColumn("Engagement", format="%.1f", width="small"),
                    "OverTime_Pct": st.column_config.NumberColumn("OverTime %", format="%.1f%%", width="small"),
                    "Burnout_Risk_Score": st.column_config.NumberColumn("Burnout Score", format="%.1f", width="small"),
                    "Contextual_Attrition_Pct": st.column_config.NumberColumn("Hist. Attrition %", format="%.1f%%", width="small"),
                }
                st.dataframe(
                    g_df,
                    column_order=g_order,
                    column_config=g_config,
                    width="stretch",
                    hide_index=True,
                )

            st.markdown("**Performance Rating**")
            p_df = compute_segment_summary(df, "Performance_Label", threshold)
            if not p_df.empty:
                p_order = [
                    "Performance_Label",
                    "Headcount",
                    "Engagement_Index",
                    "OverTime_Pct",
                    "Burnout_Risk_Score",
                    "Contextual_Attrition_Pct",
                ]
                p_config = {
                    "Performance_Label": st.column_config.TextColumn("Performance Rating", width="medium"),
                    "Headcount": st.column_config.NumberColumn("Headcount", format="%d", width="small"),
                    "Engagement_Index": st.column_config.NumberColumn("Engagement", format="%.1f", width="small"),
                    "OverTime_Pct": st.column_config.NumberColumn("OverTime %", format="%.1f%%", width="small"),
                    "Burnout_Risk_Score": st.column_config.NumberColumn("Burnout Score", format="%.1f", width="small"),
                    "Contextual_Attrition_Pct": st.column_config.NumberColumn("Hist. Attrition %", format="%.1f%%", width="small"),
                }
                st.dataframe(
                    p_df,
                    column_order=p_order,
                    column_config=p_config,
                    width="stretch",
                    hide_index=True,
                )

            st.markdown("**Education Level**")
            e_df = compute_segment_summary(df, "Education_Label", threshold)
            if not e_df.empty:
                e_order = [
                    "Education_Label",
                    "Headcount",
                    "Engagement_Index",
                    "High_Burnout_Pct",
                    "Contextual_Attrition_Pct",
                ]
                e_config = {
                    "Education_Label": st.column_config.TextColumn("Education Level", width="medium"),
                    "Headcount": st.column_config.NumberColumn("Headcount", format="%d", width="small"),
                    "Engagement_Index": st.column_config.NumberColumn("Engagement", format="%.1f", width="small"),
                    "High_Burnout_Pct": st.column_config.NumberColumn("High Burnout %", format="%.1f%%", width="small"),
                    "Contextual_Attrition_Pct": st.column_config.NumberColumn("Hist. Attrition %", format="%.1f%%", width="small"),
                }
                st.dataframe(
                    e_df,
                    column_order=e_order,
                    column_config=e_config,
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

    cards = [
        _render_kpi_card(
            "P1 Critical Alerts",
            f"{p1_cnt}",
            "Burnout + Low Engagement",
            "Employees experiencing High Burnout (OverTime + WLB <= 2) AND Engagement below threshold.",
            PALETTE["red"],
        ),
        _render_kpi_card(
            "P2 High Priority",
            f"{p2_cnt}",
            "High Burnout OR Below Cutoff",
            "Employees experiencing either High Burnout OR Engagement below active threshold.",
            PALETTE["accent"],
        ),
        _render_kpi_card(
            "P3 Preventive Watch",
            f"{p3_cnt}",
            "Medium Burnout + Stagnation",
            "Employees with Medium Burnout combined with role and promotion stagnation.",
            PALETTE["amber"],
        ),
        _render_kpi_card(
            "Active Threshold",
            f"< {threshold:.0f} / 100",
            f"{kpis['below_threshold_count']} below cutoff",
            "Engagement Index alert threshold controlled from the sidebar filter.",
            PALETTE["blue"],
        ),
    ]
    _render_kpi_grid(cards, columns=4)

    v1, v2 = st.columns(2)
    with v1:
        st.plotly_chart(chart_priority_hotspots(priority_df), width="stretch")
    with v2:
        st.plotly_chart(chart_alert_gap_breakdown(flagged_df), width="stretch")

    st.markdown("**Priority Department × Role Intervention Hotspots**")
    if not priority_df.empty:
        priority_order = [
            "Department",
            "JobRole",
            "Headcount",
            "Intervention_Priority_Score",
            "Recommended_HR_Focus",
            "High_Burnout_Pct",
            "Below_Threshold_Pct",
            "OverTime_Pct",
            "Engagement_Index",
        ]
        priority_config = {
            "Department": st.column_config.TextColumn("Department", width=155),
            "JobRole": st.column_config.TextColumn("Job Role", width=155),
            "Headcount": st.column_config.NumberColumn("Staff", format="%d", width=52),
            "Intervention_Priority_Score": st.column_config.NumberColumn("Priority", format="%.1f", width=58),
            "Recommended_HR_Focus": st.column_config.TextColumn("Recommended HR Focus", width=285),
            "High_Burnout_Pct": st.column_config.NumberColumn("Burn %", format="%.1f%%", width=62),
            "Below_Threshold_Pct": st.column_config.NumberColumn("Low Eng %", format="%.1f%%", width=72),
            "OverTime_Pct": st.column_config.NumberColumn("OT %", format="%.1f%%", width=52),
            "Engagement_Index": st.column_config.NumberColumn("Eng.", format="%.1f", width=52),
        }
        st.dataframe(
            priority_df,
            column_order=priority_order,
            column_config=priority_config,
            width="stretch",
            hide_index=True,
        )

    st.markdown("**Individual Early-Warning Alert Roster (De-identified PAN IDs)**")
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
            roster_display = view_df.assign(
                Dept_Role=view_df["Department"].astype(str) + " · " + view_df["JobRole"].astype(str)
            )
            roster_order = [
                "Employee_ID",
                "Alert_Tier",
                "Dept_Role",
                "Engagement_Index",
                "Burnout_Risk_Score",
                "Primary_Gap_Dimension",
                "Alert_Triggers",
            ]
            roster_config = {
                "Employee_ID": st.column_config.TextColumn("ID", width=85),
                "Alert_Tier": st.column_config.TextColumn("Tier", width=165),
                "Dept_Role": st.column_config.TextColumn("Dept / Role", width=195),
                "Engagement_Index": st.column_config.NumberColumn("Eng", format="%.1f", width=55),
                "Burnout_Risk_Score": st.column_config.NumberColumn("Burnout", format="%.1f", width=70),
                "Primary_Gap_Dimension": st.column_config.TextColumn("Primary Gap", width=145),
                "Alert_Triggers": st.column_config.TextColumn("Triggers", width=205),
            }
            st.dataframe(
                roster_display,
                column_order=roster_order,
                column_config=roster_config,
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

    st.plotly_chart(chart_stayed_vs_left_dimensions(df), width="stretch")
    st.markdown("**Stayed vs. Left Summary Metrics**")
    attr_df = compute_segment_summary(df, "Attrition_Status", threshold)
    if not attr_df.empty:
        attr_order = [
            "Attrition_Status",
            "Headcount",
            "Engagement_Index",
            "Burnout_Risk_Score",
            "WLB_Index",
            "OverTime_Pct",
            "High_Burnout_Pct",
            "Workload_Stress",
        ]
        attr_config = {
            "Attrition_Status": st.column_config.TextColumn("Status", width="small"),
            "Headcount": st.column_config.NumberColumn("Headcount", format="%d", width="small"),
            "Engagement_Index": st.column_config.NumberColumn("Engagement", format="%.2f", width="small"),
            "Burnout_Risk_Score": st.column_config.NumberColumn("Burnout Score", format="%.2f", width="small"),
            "WLB_Index": st.column_config.NumberColumn("WLB (1–4)", format="%.2f", width="small"),
            "OverTime_Pct": st.column_config.NumberColumn("OverTime %", format="%.1f%%", width="small"),
            "High_Burnout_Pct": st.column_config.NumberColumn("High Burnout %", format="%.1f%%", width="small"),
            "Workload_Stress": st.column_config.NumberColumn("Workload Stress", format="%.1f", width="small"),
        }
        st.dataframe(
            attr_df,
            column_order=attr_order,
            column_config=attr_config,
            width="stretch",
            hide_index=True,
        )

    stat_order = [
        "Comparison",
        "Test",
        "Group_A",
        "Group_B",
        "Statistic",
        "p_value",
        "Significant_05",
    ]
    stat_config = {
        "Comparison": st.column_config.TextColumn("Comparison", width=200),
        "Test": st.column_config.TextColumn("Test", width=130),
        "Group_A": st.column_config.TextColumn("Group A", width=185),
        "Group_B": st.column_config.TextColumn("Group B", width=185),
        "Statistic": st.column_config.NumberColumn("Statistic", format="%.2f", width=80),
        "p_value": st.column_config.NumberColumn("p-value", format="%.3e", width=85),
        "Significant_05": st.column_config.CheckboxColumn("p < 0.05", width=75),
    }

    st.markdown("**Statistical Hypothesis Tests — Core Contextual Validation (Filtered Cohort)**")
    stats_rows = compute_statistical_tests(df)
    if stats_rows:
        st.dataframe(
            pd.DataFrame(stats_rows),
            column_order=stat_order,
            column_config=stat_config,
            width="stretch",
            hide_index=True,
        )
    else:
        st.warning("Filtered cohort is too small for statistical hypothesis testing (need >= 5 stayed and left).")

    sec_rows = compute_secondary_statistical_tests(df)
    if sec_rows:
        st.markdown("**Additional Contextual Checks (Manager Transition, Stagnation & Equity)**")
        st.dataframe(
            pd.DataFrame(sec_rows),
            column_order=stat_order,
            column_config=stat_config,
            width="stretch",
            hide_index=True,
        )

    dim_stat_rows = compute_dimension_statistical_tests(df)
    if dim_stat_rows:
        st.markdown("**Per-Dimension Mann-Whitney U Tests (Stayed vs. Left, 1–4 Scale)**")
        dim_stat_order = [
            "Dimension",
            "Stayed_Mean",
            "Left_Mean",
            "Mean_Delta",
            "Statistic",
            "Rank_Biserial_r",
            "p_value",
            "Significant_05",
        ]
        dim_stat_config = {
            "Dimension": st.column_config.TextColumn("Dimension", width="medium"),
            "Stayed_Mean": st.column_config.NumberColumn("Stayed Mean", format="%.2f", width="small"),
            "Left_Mean": st.column_config.NumberColumn("Left Mean", format="%.2f", width="small"),
            "Mean_Delta": st.column_config.NumberColumn("Mean Delta", format="%+.2f", width="small"),
            "Statistic": st.column_config.NumberColumn("U Statistic", format="%.1f", width="small"),
            "Rank_Biserial_r": st.column_config.NumberColumn("Rank-Biserial r", format="%+.3f", width="small"),
            "p_value": st.column_config.NumberColumn("p-value", format="%.3e", width="small"),
            "Significant_05": st.column_config.CheckboxColumn("p < 0.05", width="small"),
        }
        st.dataframe(
            pd.DataFrame(dim_stat_rows),
            column_order=dim_stat_order,
            column_config=dim_stat_config,
            width="stretch",
            hide_index=True,
        )

    st.markdown("**Step 1: Data Validation & Normalization Audit**")
    missing_total = sum(report.missing_values_by_col.values())
    audit_cards = [
        _render_kpi_card(
            "Source Records",
            f"{report.total_rows:,}",
            "Rows loaded",
            "Total employee records parsed from the active dataset.",
            PALETTE["blue"],
        ),
        _render_kpi_card(
            "Source Columns",
            f"{report.total_columns}",
            "Schema fields",
            "Total columns validated against the required diagnostic schema.",
            PALETTE["teal"],
        ),
        _render_kpi_card(
            "Duplicate Rows",
            f"{report.duplicate_rows}",
            "Exact duplicates",
            "Number of exact duplicate rows detected during schema validation.",
            PALETTE["teal"] if report.duplicate_rows == 0 else PALETTE["amber"],
        ),
        _render_kpi_card(
            "Missing Values Found",
            f"{missing_total}",
            "Null cells audited",
            "Total missing values detected across required columns prior to imputation.",
            PALETTE["teal"] if missing_total == 0 else PALETTE["amber"],
        ),
    ]
    _render_kpi_grid(audit_cards, columns=4)

    if report.warnings:
        for warn in report.warnings:
            st.warning(f"Audit Note: {warn}")
