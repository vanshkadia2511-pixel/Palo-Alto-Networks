"""Unit tests for all Plotly chart builders including empty DataFrame guards."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import pytest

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
from src.data_loader import load_and_prepare_dataset
from src.metrics import (
    build_flagged_employees_table,
    build_priority_action_table,
    compute_overtime_wlb_matrix,
    compute_segment_summary,
    enrich_diagnostic_metrics,
)


@pytest.fixture(scope="module")
def full_df() -> pd.DataFrame:
    df, _ = load_and_prepare_dataset()
    return enrich_diagnostic_metrics(df)


def test_all_chart_builders_return_valid_figures(full_df: pd.DataFrame) -> None:
    threshold = 45.0
    figs: list[go.Figure] = [
        chart_engagement_distribution(full_df, threshold),
        chart_dimension_ratings_stacked(full_df),
        chart_stability_vs_engagement(full_df, threshold),
        chart_burnout_tier_donut(full_df),
        chart_overtime_wlb_heatmap(compute_overtime_wlb_matrix(full_df)),
        chart_overtime_comparison(compute_segment_summary(full_df, "OverTime", threshold)),
        chart_workload_stress_gradient(compute_segment_summary(full_df, "Workload_Stress_Indicator", threshold)),
        chart_workload_stress_drivers(compute_segment_summary(full_df, "Travel_Label", threshold)),
        chart_commute_stress(compute_segment_summary(full_df, "Commute_Band", threshold)),
        chart_role_burnout_engagement(compute_segment_summary(full_df, "JobRole", threshold)),
        *chart_career_stage_trends(
            compute_segment_summary(full_df, "JobLevel", threshold),
            compute_segment_summary(full_df, "Tenure_Band", threshold),
        ),
        *chart_stagnation_diagnostics(
            compute_segment_summary(full_df, "Role_Tenure_Band", threshold),
            compute_segment_summary(full_df, "Promotion_Gap_Band", threshold),
            compute_segment_summary(full_df, "Stagnation_Status", threshold),
        ),
        *chart_secondary_context(
            compute_segment_summary(full_df, "Manager_Tenure_Band", threshold),
            compute_segment_summary(full_df, "Training_Band", threshold),
            compute_segment_summary(full_df, "Stock_Option_Label", threshold),
            compute_segment_summary(full_df, "Income_Quartile", threshold),
        ),
        chart_priority_hotspots(build_priority_action_table(full_df, threshold)),
        chart_alert_gap_breakdown(build_flagged_employees_table(full_df, threshold)),
        chart_stayed_vs_left_dimensions(full_df),
    ]
    assert len(figs) == 22
    assert all(isinstance(fig, go.Figure) and len(fig.data) >= 1 for fig in figs)


def test_chart_builders_handle_empty_inputs(full_df: pd.DataFrame) -> None:
    empty = full_df.iloc[0:0].copy()
    empty_seg = pd.DataFrame()
    figs: list[go.Figure] = [
        chart_engagement_distribution(empty, 45.0),
        chart_dimension_ratings_stacked(empty),
        chart_stability_vs_engagement(empty, 45.0),
        chart_burnout_tier_donut(empty),
        chart_overtime_wlb_heatmap(empty_seg),
        chart_overtime_comparison(empty_seg),
        chart_workload_stress_gradient(empty_seg),
        chart_workload_stress_drivers(empty_seg),
        chart_commute_stress(empty_seg),
        chart_role_burnout_engagement(empty_seg),
        *chart_career_stage_trends(empty_seg, empty_seg),
        *chart_stagnation_diagnostics(empty_seg, empty_seg, empty_seg),
        *chart_secondary_context(empty_seg, empty_seg, empty_seg, empty_seg),
        chart_priority_hotspots(empty_seg),
        chart_alert_gap_breakdown(empty_seg),
        chart_stayed_vs_left_dimensions(empty),
    ]
    assert all(isinstance(fig, go.Figure) for fig in figs)


def test_overtime_wlb_heatmap_preserves_2x4_grid_on_filtered_slice(full_df: pd.DataFrame) -> None:
    ot_only = full_df.loc[full_df["OverTime"] == "Yes"].copy()
    fig = chart_overtime_wlb_heatmap(compute_overtime_wlb_matrix(ot_only))
    trace = fig.data[0]
    assert list(trace.y) == ["OverTime: No", "OverTime: Yes"]
    assert list(trace.x) == ["WLB 1", "WLB 2", "WLB 3", "WLB 4"]
    assert all(cell == "n=0" for cell in trace.text[0])
