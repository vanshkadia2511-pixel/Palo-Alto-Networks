"""Diagnostic KPI engine, burnout classification, segment aggregations, and statistical tests."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.config import (
    ALERT_TIER_P1,
    ALERT_TIER_P2,
    ALERT_TIER_P3,
    BURNOUT_RISK_ORDER,
    COMMUTE_BAND_LABELS,
    DEFAULT_ENGAGEMENT_THRESHOLD,
    DIMENSION_LABELS,
    EDUCATION_LABELS,
    ENGAGEMENT_DIMENSIONS,
    INCOME_QUARTILE_LABELS,
    LOW_WLB_CUTOFF,
    MANAGER_TENURE_LABELS,
    PERFORMANCE_LABELS,
    PROMOTION_GAP_LABELS,
    ROLE_TENURE_LABELS,
    STOCK_OPTION_LABELS,
    TENURE_BAND_LABELS,
    TRAINING_BAND_LABELS,
    TRAVEL_LABELS,
    TRAVEL_WEIGHTS,
)


def _categorize_burnout_level(overtime_yes: pd.Series, low_wlb: pd.Series) -> pd.Series:
    """Assign Low / Medium / High burnout risk per OverTime and WorkLifeBalance <= 2 rules."""
    conditions = [
        overtime_yes & low_wlb,
        overtime_yes ^ low_wlb,
    ]
    choices = ["High", "Medium"]
    return pd.Series(
        np.select(conditions, choices, default="Low"),
        index=overtime_yes.index,
        dtype="object",
    )


def _identify_primary_gap_dimension(df: pd.DataFrame) -> pd.Series:
    """Identify each employee's lowest-scoring engagement dimension for manager triage."""
    dim_values = df[ENGAGEMENT_DIMENSIONS].to_numpy(dtype=float)
    min_vals = dim_values.min(axis=1, keepdims=True)
    is_min = dim_values == min_vals
    short_names = [DIMENSION_LABELS[c].replace(" Satisfaction", " Sat.") for c in ENGAGEMENT_DIMENSIONS]

    results: list[str] = []
    for row_idx in range(len(df)):
        if min_vals[row_idx, 0] >= 4.0:
            results.append("None (All 4/4)")
            continue
        tied = [short_names[j] for j in range(len(ENGAGEMENT_DIMENSIONS)) if is_min[row_idx, j]]
        results.append(tied[0] if len(tied) == 1 else f"{tied[0]} (+{len(tied) - 1} tied)")
    return pd.Series(results, index=df.index, dtype="object")


def enrich_diagnostic_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Construct all 5 KPIs, burnout flags, and career/workload segmentation bands."""
    out = df.copy()
    norm_cols = [f"{col}_Norm" for col in ENGAGEMENT_DIMENSIONS]
    z_cols = [f"{col}_Z" for col in ENGAGEMENT_DIMENSIONS]

    # KPI 1: Engagement Index (0-100), raw mean (1-4), and mean Z-score
    out["Engagement_Raw_Mean"] = out[ENGAGEMENT_DIMENSIONS].mean(axis=1)
    out["Engagement_Index"] = out[norm_cols].mean(axis=1)
    out["Engagement_Z_Score"] = out[z_cols].mean(axis=1)

    # KPI 2: Burnout Risk Flagging & Score (0-100)
    ot_flag = out["OverTime"].eq("Yes")
    low_wlb_flag = out["WorkLifeBalance"] <= LOW_WLB_CUTOFF
    out["OverTime_Flag"] = ot_flag
    out["Low_WLB_Flag"] = low_wlb_flag
    out["Burnout_Risk_Level"] = pd.Categorical(
        _categorize_burnout_level(ot_flag, low_wlb_flag),
        categories=BURNOUT_RISK_ORDER,
        ordered=True,
    )
    out["Burnout_Risk_Score"] = (
        50.0 * ot_flag.astype(float)
        + 50.0 * ((4.0 - out["WorkLifeBalance"].astype(float)) / 3.0)
    ).clip(0.0, 100.0)

    # KPI 3: WorkLifeBalance Index fields already present as WorkLifeBalance (1-4) and WorkLifeBalance_Norm (0-100)

    # KPI 4: Satisfaction Stability Score (0-100); max possible 4-item pstdev on [1, 4] is 1.5
    dim_std = out[ENGAGEMENT_DIMENSIONS].std(axis=1, ddof=0)
    out["Engagement_Dim_Std"] = dim_std
    out["Satisfaction_Stability_Score"] = ((1.0 - (dim_std / 1.5)) * 100.0).clip(0.0, 100.0)
    out["Primary_Gap_Dimension"] = _identify_primary_gap_dimension(out)

    # KPI 5: Workload Stress Indicator (0-100) combining OverTime (60%) + BusinessTravel (40%)
    # Unknown/unexpected BusinessTravel labels default to neutral 0.5 weight (audited in report).
    travel_factor = out["BusinessTravel"].map(TRAVEL_WEIGHTS).fillna(0.5)
    out["Travel_Factor"] = travel_factor
    out["Workload_Stress_Indicator"] = (
        (0.60 * ot_flag.astype(float) + 0.40 * travel_factor) * 100.0
    ).clip(0.0, 100.0)

    # Readable analytical bands for Step 4 (Workload), Step 5 (Career Stage) & Context Dimensions
    out["Travel_Label"] = out["BusinessTravel"].map(TRAVEL_LABELS).fillna(out["BusinessTravel"])
    out["Commute_Band"] = pd.cut(
        out["DistanceFromHome"],
        bins=[-np.inf, 5, 15, np.inf],
        labels=COMMUTE_BAND_LABELS,
        right=True,
    )
    out["Tenure_Band"] = pd.cut(
        out["YearsAtCompany"],
        bins=[-1, 2, 5, 10, np.inf],
        labels=TENURE_BAND_LABELS,
        right=True,
    )
    out["Role_Tenure_Band"] = pd.cut(
        out["YearsInCurrentRole"],
        bins=[-1, 1, 4, 7, np.inf],
        labels=ROLE_TENURE_LABELS,
        right=True,
    )
    out["Promotion_Gap_Band"] = pd.cut(
        out["YearsSinceLastPromotion"],
        bins=[-1, 1, 4, np.inf],
        labels=PROMOTION_GAP_LABELS,
        right=True,
    )
    out["Manager_Tenure_Band"] = pd.cut(
        out["YearsWithCurrManager"],
        bins=[-1, 0, 2, 5, np.inf],
        labels=MANAGER_TENURE_LABELS,
        right=True,
    )
    out["Training_Band"] = pd.cut(
        out["TrainingTimesLastYear"],
        bins=[-1, 0, 2, 4, np.inf],
        labels=TRAINING_BAND_LABELS,
        right=True,
    )
    out["Stock_Option_Label"] = (
        out["StockOptionLevel"]
        .map(STOCK_OPTION_LABELS)
        .fillna(out["StockOptionLevel"].astype(str))
    )
    out["Education_Label"] = (
        out["Education"]
        .map(EDUCATION_LABELS)
        .fillna(out["Education"].astype(str))
    )
    if out.empty:
        out["Income_Quartile"] = pd.Categorical([], categories=INCOME_QUARTILE_LABELS, ordered=True)
    else:
        try:
            out["Income_Quartile"] = pd.qcut(
                out["MonthlyIncome"],
                q=4,
                labels=INCOME_QUARTILE_LABELS,
            )
        except ValueError:
            out["Income_Quartile"] = pd.cut(
                out["MonthlyIncome"].rank(method="first", pct=True),
                bins=[0.0, 0.25, 0.50, 0.75, 1.0],
                labels=INCOME_QUARTILE_LABELS,
                include_lowest=True,
            )
    out["Career_Stagnation_Flag"] = (out["YearsInCurrentRole"] >= 4) & (
        out["YearsSinceLastPromotion"] >= 3
    )
    out["Stagnation_Status"] = pd.Categorical(
        np.where(out["Career_Stagnation_Flag"], "Stagnant", "Non-Stagnant"),
        categories=["Non-Stagnant", "Stagnant"],
        ordered=True,
    )
    out["Performance_Label"] = (
        out["PerformanceRating"]
        .map(PERFORMANCE_LABELS)
        .fillna(out["PerformanceRating"].astype(str))
    )
    out["Attrition_Status"] = np.where(out["Attrition"] == 1, "Left", "Stayed")
    return out


def compute_kpis(
    df: pd.DataFrame,
    engagement_threshold: float = DEFAULT_ENGAGEMENT_THRESHOLD,
) -> dict[str, Any]:
    """Compute all 5 diagnostic KPIs and key cohort summary counts."""
    n = int(len(df))
    if n == 0:
        return {
            "headcount": 0,
            "engagement_index": 0.0,
            "engagement_raw_mean": 0.0,
            "burnout_risk_score": 0.0,
            "work_life_balance_index": 0.0,
            "work_life_balance_norm": 0.0,
            "satisfaction_stability_score": 0.0,
            "workload_stress_indicator": 0.0,
            "high_burnout_count": 0,
            "high_burnout_pct": 0.0,
            "medium_burnout_count": 0,
            "medium_burnout_pct": 0.0,
            "overtime_count": 0,
            "overtime_pct": 0.0,
            "below_threshold_count": 0,
            "below_threshold_pct": 0.0,
            "stagnation_count": 0,
            "stagnation_pct": 0.0,
            "contextual_attrition_count": 0,
            "contextual_attrition_rate": 0.0,
        }

    high_burnout_count = int((df["Burnout_Risk_Level"] == "High").sum())
    medium_burnout_count = int((df["Burnout_Risk_Level"] == "Medium").sum())
    overtime_count = int(df["OverTime_Flag"].sum())
    below_threshold_count = int((df["Engagement_Index"] < engagement_threshold).sum())
    stagnation_count = int(df["Career_Stagnation_Flag"].sum())
    attrition_count = int(df["Attrition"].sum())

    return {
        "headcount": n,
        "engagement_index": float(df["Engagement_Index"].mean()),
        "engagement_raw_mean": float(df["Engagement_Raw_Mean"].mean()),
        "burnout_risk_score": float(df["Burnout_Risk_Score"].mean()),
        "work_life_balance_index": float(df["WorkLifeBalance"].mean()),
        "work_life_balance_norm": float(df["WorkLifeBalance_Norm"].mean()),
        "satisfaction_stability_score": float(df["Satisfaction_Stability_Score"].mean()),
        "workload_stress_indicator": float(df["Workload_Stress_Indicator"].mean()),
        "high_burnout_count": high_burnout_count,
        "high_burnout_pct": 100.0 * high_burnout_count / n,
        "medium_burnout_count": medium_burnout_count,
        "medium_burnout_pct": 100.0 * medium_burnout_count / n,
        "overtime_count": overtime_count,
        "overtime_pct": 100.0 * overtime_count / n,
        "below_threshold_count": below_threshold_count,
        "below_threshold_pct": 100.0 * below_threshold_count / n,
        "stagnation_count": stagnation_count,
        "stagnation_pct": 100.0 * stagnation_count / n,
        "contextual_attrition_count": attrition_count,
        "contextual_attrition_rate": 100.0 * attrition_count / n,
    }


def compute_dimension_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize distributions across all five 1-4 engagement and balance scales."""
    if df.empty:
        return pd.DataFrame(
            columns=[
                "Column",
                "Dimension",
                "Mean_1_to_4",
                "Median_1_to_4",
                "Normalized_0_to_100",
                "Low_Rating_Pct",
                "High_Rating_Pct",
            ]
        )

    rows: list[dict[str, Any]] = []
    for col in [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]:
        vals = df[col]
        rows.append(
            {
                "Column": col,
                "Dimension": DIMENSION_LABELS[col],
                "Mean_1_to_4": float(vals.mean()),
                "Median_1_to_4": float(vals.median()),
                "Normalized_0_to_100": float(df[f"{col}_Norm"].mean()),
                "Low_Rating_Pct": float(100.0 * (vals <= 2).mean()),
                "High_Rating_Pct": float(100.0 * (vals >= 3).mean()),
            }
        )
    return pd.DataFrame(rows)


def compute_segment_summary(
    df: pd.DataFrame,
    group_col: str,
    engagement_threshold: float = DEFAULT_ENGAGEMENT_THRESHOLD,
    sort_by: str | None = None,
    ascending: bool = False,
) -> pd.DataFrame:
    """Aggregate KPIs and contextual metrics across any categorical/banded column."""
    if df.empty:
        return pd.DataFrame()

    grouped = (
        df.assign(
            _high_burnout=(df["Burnout_Risk_Level"] == "High").astype(float) * 100.0,
            _below_thresh=(df["Engagement_Index"] < engagement_threshold).astype(float) * 100.0,
            _ot_pct=df["OverTime_Flag"].astype(float) * 100.0,
            _attr_pct=df["Attrition"].astype(float) * 100.0,
            _stag_pct=df["Career_Stagnation_Flag"].astype(float) * 100.0,
        )
        .groupby(group_col, observed=False)
        .agg(
            Headcount=("Employee_ID", "count"),
            Engagement_Index=("Engagement_Index", "mean"),
            Burnout_Risk_Score=("Burnout_Risk_Score", "mean"),
            WLB_Index=("WorkLifeBalance", "mean"),
            Stability_Score=("Satisfaction_Stability_Score", "mean"),
            Workload_Stress=("Workload_Stress_Indicator", "mean"),
            OverTime_Pct=("_ot_pct", "mean"),
            High_Burnout_Pct=("_high_burnout", "mean"),
            Below_Threshold_Pct=("_below_thresh", "mean"),
            Stagnation_Pct=("_stag_pct", "mean"),
            Contextual_Attrition_Pct=("_attr_pct", "mean"),
            Median_Income=("MonthlyIncome", "median"),
        )
        .reset_index()
    )
    grouped = grouped[grouped["Headcount"] > 0].copy()
    if sort_by and sort_by in grouped.columns:
        grouped = grouped.sort_values(sort_by, ascending=ascending)
    return grouped.reset_index(drop=True)


def compute_overtime_wlb_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Compute headcount, engagement, and contextual attrition across OverTime x WorkLifeBalance."""
    if df.empty:
        return pd.DataFrame()
    return (
        df.groupby(["OverTime", "WorkLifeBalance"], observed=False)
        .agg(
            Headcount=("Employee_ID", "count"),
            Engagement_Index=("Engagement_Index", "mean"),
            Burnout_Risk_Score=("Burnout_Risk_Score", "mean"),
            Contextual_Attrition_Pct=("Attrition", lambda s: float(s.mean() * 100.0)),
        )
        .reset_index()
    )


def compute_statistical_tests(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Run non-parametric and contingency hypothesis tests with sample-size guards."""
    results: list[dict[str, Any]] = []
    if df.empty:
        return results

    # 1. Stayed vs Left on Engagement Index (Mann-Whitney U)
    stayed = df.loc[df["Attrition"] == 0, "Engagement_Index"]
    left = df.loc[df["Attrition"] == 1, "Engagement_Index"]
    if len(stayed) >= 5 and len(left) >= 5:
        stat, p_val = stats.mannwhitneyu(stayed, left, alternative="two-sided")
        results.append(
            {
                "Comparison": "Engagement Index: Stayed vs. Left",
                "Test": "Mann-Whitney U",
                "Group_A": f"Stayed (n={len(stayed)}, mean={stayed.mean():.2f})",
                "Group_B": f"Left (n={len(left)}, mean={left.mean():.2f})",
                "Statistic": float(stat),
                "p_value": float(p_val),
                "Significant_05": bool(p_val < 0.05),
            }
        )

    # 2. Stayed vs Left on Burnout Risk Score (Mann-Whitney U)
    stayed_b = df.loc[df["Attrition"] == 0, "Burnout_Risk_Score"]
    left_b = df.loc[df["Attrition"] == 1, "Burnout_Risk_Score"]
    if len(stayed_b) >= 5 and len(left_b) >= 5:
        stat, p_val = stats.mannwhitneyu(stayed_b, left_b, alternative="two-sided")
        results.append(
            {
                "Comparison": "Burnout Risk Score: Stayed vs. Left",
                "Test": "Mann-Whitney U",
                "Group_A": f"Stayed (n={len(stayed_b)}, mean={stayed_b.mean():.2f})",
                "Group_B": f"Left (n={len(left_b)}, mean={left_b.mean():.2f})",
                "Statistic": float(stat),
                "p_value": float(p_val),
                "Significant_05": bool(p_val < 0.05),
            }
        )

    # 3. Burnout Risk Tier vs Contextual Attrition (Chi-Square)
    ct_burnout = pd.crosstab(df["Burnout_Risk_Level"], df["Attrition"])
    if ct_burnout.shape[0] >= 2 and ct_burnout.shape[1] >= 2:
        chi2, p_val, _, _ = stats.chi2_contingency(ct_burnout)
        results.append(
            {
                "Comparison": "Burnout Risk Tier vs. Contextual Attrition",
                "Test": "Chi-Square Independence",
                "Group_A": f"{ct_burnout.shape[0]} tiers",
                "Group_B": f"Total n={len(df)}",
                "Statistic": float(chi2),
                "p_value": float(p_val),
                "Significant_05": bool(p_val < 0.05),
            }
        )

    # 4. OverTime vs Contextual Attrition (Chi-Square)
    ct_ot = pd.crosstab(df["OverTime"], df["Attrition"])
    if ct_ot.shape[0] >= 2 and ct_ot.shape[1] >= 2:
        chi2, p_val, _, _ = stats.chi2_contingency(ct_ot)
        if ct_ot.shape[0] == 2 and set(ct_ot.index.astype(str)) == {"No", "Yes"}:
            group_a = f"No OT (n={int((df['OverTime']=='No').sum())})"
            group_b = f"Yes OT (n={int((df['OverTime']=='Yes').sum())})"
        else:
            group_a = f"{ct_ot.shape[0]} OverTime categories"
            group_b = f"Total n={len(df)}"
        results.append(
            {
                "Comparison": "OverTime Status vs. Contextual Attrition",
                "Test": "Chi-Square Independence",
                "Group_A": group_a,
                "Group_B": group_b,
                "Statistic": float(chi2),
                "p_value": float(p_val),
                "Significant_05": bool(p_val < 0.05),
            }
        )

    # 5. BusinessTravel vs Contextual Attrition (Chi-Square)
    ct_travel = pd.crosstab(df["BusinessTravel"], df["Attrition"])
    if ct_travel.shape[0] >= 2 and ct_travel.shape[1] >= 2:
        chi2, p_val, _, _ = stats.chi2_contingency(ct_travel)
        results.append(
            {
                "Comparison": "Business Travel Frequency vs. Contextual Attrition",
                "Test": "Chi-Square Independence",
                "Group_A": f"{ct_travel.shape[0]} travel groups",
                "Group_B": f"Total n={len(df)}",
                "Statistic": float(chi2),
                "p_value": float(p_val),
                "Significant_05": bool(p_val < 0.05),
            }
        )

    return results


def compute_secondary_statistical_tests(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Run secondary statistical checks on manager transitions, stagnation, and enablement."""
    results: list[dict[str, Any]] = []
    if df.empty:
        return results

    # 1. New Manager (0 yrs) vs Established Manager (1+ yrs) Attrition (Chi-Square)
    new_mgr = df["YearsWithCurrManager"] == 0
    if int(new_mgr.sum()) >= 5 and int((~new_mgr).sum()) >= 5:
        ct_mgr = pd.crosstab(new_mgr, df["Attrition"])
        if ct_mgr.shape == (2, 2):
            chi2, p_val, _, _ = stats.chi2_contingency(ct_mgr)
            results.append(
                {
                    "Comparison": "New Manager (0 yrs) vs. Established (1+ yrs) Attrition",
                    "Test": "Chi-Square Independence",
                    "Group_A": f"0 yrs (n={int(new_mgr.sum())}, attr={100.0 * df.loc[new_mgr, 'Attrition'].mean():.1f}%)",
                    "Group_B": f"1+ yrs (n={int((~new_mgr).sum())}, attr={100.0 * df.loc[~new_mgr, 'Attrition'].mean():.1f}%)",
                    "Statistic": float(chi2),
                    "p_value": float(p_val),
                    "Significant_05": bool(p_val < 0.05),
                }
            )

    # 2. Career Stagnation vs Satisfaction Stability (Mann-Whitney U)
    stag = df.loc[df["Career_Stagnation_Flag"], "Satisfaction_Stability_Score"]
    non_stag = df.loc[~df["Career_Stagnation_Flag"], "Satisfaction_Stability_Score"]
    if len(stag) >= 5 and len(non_stag) >= 5:
        stat, p_val = stats.mannwhitneyu(non_stag, stag, alternative="two-sided")
        results.append(
            {
                "Comparison": "Satisfaction Stability: Non-Stagnant vs. Stagnant",
                "Test": "Mann-Whitney U",
                "Group_A": f"Non-Stagnant (n={len(non_stag)}, mean={non_stag.mean():.2f})",
                "Group_B": f"Stagnant (n={len(stag)}, mean={stag.mean():.2f})",
                "Statistic": float(stat),
                "p_value": float(p_val),
                "Significant_05": bool(p_val < 0.05),
            }
        )

    # 3. Stock Options (0 vs 1+) vs Contextual Attrition (Chi-Square)
    no_stock = df["StockOptionLevel"] == 0
    if int(no_stock.sum()) >= 5 and int((~no_stock).sum()) >= 5:
        ct_stock = pd.crosstab(no_stock, df["Attrition"])
        if ct_stock.shape == (2, 2):
            chi2, p_val, _, _ = stats.chi2_contingency(ct_stock)
            results.append(
                {
                    "Comparison": "Stock Options (0 vs. 1+) vs. Contextual Attrition",
                    "Test": "Chi-Square Independence",
                    "Group_A": f"Level 0 (n={int(no_stock.sum())}, attr={100.0 * df.loc[no_stock, 'Attrition'].mean():.1f}%)",
                    "Group_B": f"Level 1+ (n={int((~no_stock).sum())}, attr={100.0 * df.loc[~no_stock, 'Attrition'].mean():.1f}%)",
                    "Statistic": float(chi2),
                    "p_value": float(p_val),
                    "Significant_05": bool(p_val < 0.05),
                }
            )

    return results


def compute_dimension_statistical_tests(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Run Mann-Whitney U tests (Stayed vs. Left) on all 1-4 engagement & WLB dimensions.

    Reports the two-sided Mann-Whitney U statistic, rank-biserial correlation
    (``r = 2*U / (n_stayed * n_left) - 1``, positive when Stayed scores higher),
    group means, mean delta (``Stayed - Left``), and p-value.
    """
    results: list[dict[str, Any]] = []
    if df.empty:
        return results

    stayed_df = df.loc[df["Attrition"] == 0]
    left_df = df.loc[df["Attrition"] == 1]
    if len(stayed_df) < 5 or len(left_df) < 5:
        return results

    for col in [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]:
        stayed_vals = stayed_df[col].dropna()
        left_vals = left_df[col].dropna()
        if len(stayed_vals) < 5 or len(left_vals) < 5:
            continue
        stat, p_val = stats.mannwhitneyu(stayed_vals, left_vals, alternative="two-sided")
        u_val = float(stat)
        rank_biserial_r = (2.0 * u_val) / (len(stayed_vals) * len(left_vals)) - 1.0
        stayed_mean = float(stayed_vals.mean())
        left_mean = float(left_vals.mean())
        results.append(
            {
                "Column": col,
                "Dimension": DIMENSION_LABELS[col],
                "Comparison": f"{DIMENSION_LABELS[col]}: Stayed vs. Left",
                "Test": "Mann-Whitney U",
                "Group_A": f"Stayed (n={len(stayed_vals)}, mean={stayed_mean:.2f})",
                "Group_B": f"Left (n={len(left_vals)}, mean={left_mean:.2f})",
                "Stayed_Mean": stayed_mean,
                "Left_Mean": left_mean,
                "Mean_Delta": stayed_mean - left_mean,
                "Statistic": u_val,
                "Rank_Biserial_r": float(rank_biserial_r),
                "p_value": float(p_val),
                "Significant_05": bool(p_val < 0.05),
            }
        )

    return results


def build_priority_action_table(
    df: pd.DataFrame,
    engagement_threshold: float = DEFAULT_ENGAGEMENT_THRESHOLD,
) -> pd.DataFrame:
    """Rank Department x JobRole segments by intervention priority and diagnose primary driver."""
    if df.empty:
        return pd.DataFrame()

    seg = (
        df.assign(
            _high_burn=(df["Burnout_Risk_Level"] == "High").astype(float) * 100.0,
            _below_eng=(df["Engagement_Index"] < engagement_threshold).astype(float) * 100.0,
            _ot=(df["OverTime_Flag"]).astype(float) * 100.0,
            _stag=(df["Career_Stagnation_Flag"]).astype(float) * 100.0,
        )
        .groupby(["Department", "JobRole"], observed=True)
        .agg(
            Headcount=("Employee_ID", "count"),
            Engagement_Index=("Engagement_Index", "mean"),
            Burnout_Risk_Score=("Burnout_Risk_Score", "mean"),
            High_Burnout_Pct=("_high_burn", "mean"),
            Below_Threshold_Pct=("_below_eng", "mean"),
            OverTime_Pct=("_ot", "mean"),
            WLB_Index=("WorkLifeBalance", "mean"),
            Stagnation_Pct=("_stag", "mean"),
            JobInv=("JobInvolvement", "mean"),
            JobSat=("JobSatisfaction", "mean"),
            EnvSat=("EnvironmentSatisfaction", "mean"),
            RelSat=("RelationshipSatisfaction", "mean"),
        )
        .reset_index()
    )

    # Composite Priority Index (0-100): weighs high burnout exposure, low-engagement share, and burnout score
    seg["Intervention_Priority_Score"] = (
        0.40 * seg["High_Burnout_Pct"]
        + 0.35 * seg["Below_Threshold_Pct"]
        + 0.25 * seg["Burnout_Risk_Score"]
    ).round(1)

    def _recommend_action(row: pd.Series) -> str:
        drivers: list[str] = []
        if row["High_Burnout_Pct"] >= 10.0 or row["OverTime_Pct"] >= 30.0:
            drivers.append("Redistribute overtime & enforce recovery windows")
        if row["WLB_Index"] < 2.75:
            drivers.append("Audit workload / shift flexibility")
        dim_scores = {
            "Environment Satisfaction": row["EnvSat"],
            "Job Satisfaction": row["JobSat"],
            "Relationship Satisfaction": row["RelSat"],
            "Job Involvement": row["JobInv"],
        }
        weakest = min(dim_scores, key=lambda k: dim_scores[k])
        if dim_scores[weakest] < 2.70:
            drivers.append(f"Targeted pulse check on {weakest}")
        if row["Stagnation_Pct"] >= 20.0:
            drivers.append("Career progression / skill-path review")
        return "; ".join(drivers) if drivers else "Maintain preventive pulse monitoring"

    seg["Recommended_HR_Focus"] = seg.apply(_recommend_action, axis=1)
    return seg.sort_values("Intervention_Priority_Score", ascending=False).reset_index(drop=True)


def build_flagged_employees_table(
    df: pd.DataFrame,
    engagement_threshold: float = DEFAULT_ENGAGEMENT_THRESHOLD,
) -> pd.DataFrame:
    """Return prioritized employee-level diagnostic alerts for Manager Action Panel."""
    if df.empty:
        return pd.DataFrame()

    below_eng = df["Engagement_Index"] < engagement_threshold
    high_burn = df["Burnout_Risk_Level"] == "High"
    med_burn = df["Burnout_Risk_Level"] == "Medium"
    flagged = df[below_eng | high_burn | (med_burn & df["Career_Stagnation_Flag"])].copy()
    if flagged.empty:
        return pd.DataFrame()

    tier_conditions = [
        high_burn.loc[flagged.index] & below_eng.loc[flagged.index],
        high_burn.loc[flagged.index] | below_eng.loc[flagged.index],
    ]
    flagged["Alert_Tier"] = np.select(
        tier_conditions,
        [ALERT_TIER_P1, ALERT_TIER_P2],
        default=ALERT_TIER_P3,
    )

    reasons: list[str] = []
    for _, row in flagged.iterrows():
        tags: list[str] = []
        if row["Burnout_Risk_Level"] == "High":
            tags.append("OverTime + Low WLB (<=2)")
        elif row["OverTime_Flag"]:
            tags.append("OverTime Strain")
        elif row["Low_WLB_Flag"]:
            tags.append("Low WLB (<=2)")
        if row["Engagement_Index"] < engagement_threshold:
            tags.append(f"Engagement < {engagement_threshold:.0f}")
        if row["Career_Stagnation_Flag"]:
            tags.append("Role/Promo Stagnation")
        reasons.append(" | ".join(tags))
    flagged["Alert_Triggers"] = reasons

    tier_rank = {
        ALERT_TIER_P1: 0,
        ALERT_TIER_P2: 1,
        ALERT_TIER_P3: 2,
    }
    flagged["_rank"] = flagged["Alert_Tier"].map(tier_rank)
    flagged = flagged.sort_values(
        ["_rank", "Burnout_Risk_Score", "Engagement_Index"],
        ascending=[True, False, True],
    )

    display_cols = [
        "Employee_ID",
        "Alert_Tier",
        "Department",
        "JobRole",
        "JobLevel",
        "Engagement_Index",
        "Burnout_Risk_Level",
        "Burnout_Risk_Score",
        "WorkLifeBalance",
        "OverTime",
        "Satisfaction_Stability_Score",
        "Primary_Gap_Dimension",
        "YearsAtCompany",
        "YearsSinceLastPromotion",
        "Alert_Triggers",
    ]
    return flagged[display_cols].reset_index(drop=True)
