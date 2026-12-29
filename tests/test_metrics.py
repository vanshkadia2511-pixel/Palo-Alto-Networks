"""Unit tests for all 5 KPIs, burnout rules, segment aggregations, and edge cases."""

from __future__ import annotations

import pandas as pd
import pytest

from src.data_loader import load_and_prepare_dataset
from src.metrics import (
    build_flagged_employees_table,
    build_priority_action_table,
    compute_kpis,
    compute_overtime_wlb_matrix,
    compute_secondary_statistical_tests,
    compute_segment_summary,
    compute_statistical_tests,
    enrich_diagnostic_metrics,
)


@pytest.fixture(scope="module")
def full_df() -> pd.DataFrame:
    df, _ = load_and_prepare_dataset()
    return enrich_diagnostic_metrics(df)


def test_kpis_on_full_dataset(full_df: pd.DataFrame) -> None:
    kpis = compute_kpis(full_df, engagement_threshold=45.0)
    assert kpis["headcount"] == 1470
    assert 57.4 <= kpis["engagement_index"] <= 57.5
    assert 2.72 <= kpis["engagement_raw_mean"] <= 2.73
    assert kpis["high_burnout_count"] == 126
    assert pytest.approx(kpis["high_burnout_pct"], abs=0.05) == 8.57
    assert pytest.approx(kpis["work_life_balance_index"], abs=0.01) == 2.76
    assert 0.0 <= kpis["burnout_risk_score"] <= 100.0
    assert 0.0 <= kpis["satisfaction_stability_score"] <= 100.0
    assert 0.0 <= kpis["workload_stress_indicator"] <= 100.0
    assert kpis["contextual_attrition_count"] == 237


def test_burnout_tier_and_score_alignment(full_df: pd.DataFrame) -> None:
    high_mask = (full_df["OverTime"] == "Yes") & (full_df["WorkLifeBalance"] <= 2)
    low_mask = (full_df["OverTime"] == "No") & (full_df["WorkLifeBalance"] >= 3)
    assert (full_df.loc[high_mask, "Burnout_Risk_Level"] == "High").all()
    assert (full_df.loc[low_mask, "Burnout_Risk_Level"] == "Low").all()
    assert (full_df.loc[high_mask, "Burnout_Risk_Score"] >= 83.0).all()
    assert (full_df.loc[low_mask, "Burnout_Risk_Score"] <= 17.0).all()


def test_satisfaction_stability_extreme_bounds(full_df: pd.DataFrame) -> None:
    sample = full_df.head(2).copy()
    # Uniform ratings -> stability = 100.0
    for col in ["JobInvolvement", "JobSatisfaction", "EnvironmentSatisfaction", "RelationshipSatisfaction"]:
        sample.loc[sample.index[0], col] = 3
    # Maximally polarized (1, 1, 4, 4) -> pstdev = 1.5 -> stability = 0.0
    sample.loc[sample.index[1], ["JobInvolvement", "JobSatisfaction"]] = 1
    sample.loc[sample.index[1], ["EnvironmentSatisfaction", "RelationshipSatisfaction"]] = 4
    recomputed = enrich_diagnostic_metrics(sample)
    assert pytest.approx(recomputed.iloc[0]["Satisfaction_Stability_Score"], abs=1e-6) == 100.0
    assert pytest.approx(recomputed.iloc[1]["Satisfaction_Stability_Score"], abs=1e-6) == 0.0


def test_empty_dataframe_guards(full_df: pd.DataFrame) -> None:
    empty = full_df.iloc[0:0].copy()
    kpis = compute_kpis(empty)
    assert kpis["headcount"] == 0
    assert kpis["engagement_index"] == 0.0
    assert compute_segment_summary(empty, "Department").empty
    assert compute_overtime_wlb_matrix(empty).empty
    assert compute_statistical_tests(empty) == []
    assert build_priority_action_table(empty).empty
    assert build_flagged_employees_table(empty).empty


def test_statistical_tests_and_action_tables(full_df: pd.DataFrame) -> None:
    tests = compute_statistical_tests(full_df)
    assert len(tests) == 5
    # Stayed vs Left engagement and Burnout Risk vs Attrition should both be statistically significant (p < 0.05)
    by_name = {t["Comparison"]: t for t in tests}
    assert by_name["Engagement Index: Stayed vs. Left"]["Significant_05"] is True
    assert by_name["Burnout Risk Tier vs. Contextual Attrition"]["Significant_05"] is True

    flagged = build_flagged_employees_table(full_df, engagement_threshold=45.0)
    assert not flagged.empty
    assert "P1 - Critical (Burnout + Low Eng.)" in flagged["Alert_Tier"].values


def test_secondary_dimensions_and_boundary_edges(full_df: pd.DataFrame) -> None:
    # Full dataset enriches all secondary bands without nulls
    for col in [
        "Commute_Band",
        "Manager_Tenure_Band",
        "Training_Band",
        "Stock_Option_Label",
        "Education_Label",
        "Income_Quartile",
        "Stagnation_Status",
        "Performance_Label",
    ]:
        assert full_df[col].isna().sum() == 0

    # Zero-distance & constant-income tiny subset must not produce NaN or qcut ValueError
    tiny = full_df.head(2).copy()
    tiny["DistanceFromHome"] = 0
    tiny["MonthlyIncome"] = 5000
    recomputed = enrich_diagnostic_metrics(tiny)
    assert (recomputed["Commute_Band"] == "Short (1-5)").all()
    assert recomputed["Income_Quartile"].isna().sum() == 0

    # Secondary statistical checks and grammar of priority table
    sec_tests = compute_secondary_statistical_tests(full_df)
    assert len(sec_tests) == 3
    sec_by_name = {t["Comparison"]: t for t in sec_tests}
    assert sec_by_name["New Manager (0 yrs) vs. Established (1+ yrs) Attrition"]["Significant_05"] is True
    assert sec_by_name["Stock Options (0 vs. 1+) vs. Contextual Attrition"]["Significant_05"] is True
    assert sec_by_name["Satisfaction Stability: Non-Stagnant vs. Stagnant"]["Significant_05"] is False

    priority = build_priority_action_table(full_df, engagement_threshold=45.0)
    assert not priority.empty
    assert not priority["Recommended_HR_Focus"].str.contains("Involvement satisfaction").any()
    assert priority["Intervention_Priority_Score"].is_monotonic_decreasing


def test_performance_label_maps_all_valid_ratings(full_df: pd.DataFrame) -> None:
    sample = full_df.head(4).copy()
    sample["PerformanceRating"] = [1, 2, 3, 4]
    recomputed = enrich_diagnostic_metrics(sample)
    assert recomputed["Performance_Label"].tolist() == [
        "1 (Low)",
        "2 (Good)",
        "3 (Exceeds Expectations)",
        "4 (Outstanding)",
    ]
