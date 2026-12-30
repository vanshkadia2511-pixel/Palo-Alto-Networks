"""Generate verified statistical audit JSON and publication-grade PNG charts from Palo Alto Networks.csv."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (  # noqa: E402
    BURNOUT_COLORS,
    DEFAULT_ENGAGEMENT_THRESHOLD,
    DIMENSION_LABELS,
    ENGAGEMENT_DIMENSIONS,
)
from src.data_loader import load_and_prepare_dataset  # noqa: E402
from src.metrics import (  # noqa: E402
    build_flagged_employees_table,
    build_priority_action_table,
    compute_dimension_statistical_tests,
    compute_dimension_summary,
    compute_kpis,
    compute_overtime_wlb_matrix,
    compute_secondary_statistical_tests,
    compute_segment_summary,
    compute_statistical_tests,
    enrich_diagnostic_metrics,
)

CHARTS_DIR = PROJECT_ROOT / "assets" / "charts"
SUMMARY_JSON = PROJECT_ROOT / "assets" / "verified_metrics_summary.json"


def _style_mpl() -> None:
    sns.set_theme(style="darkgrid")
    plt.rcParams.update(
        {
            "figure.facecolor": "#0E1117",
            "axes.facecolor": "#161B22",
            "axes.edgecolor": "#30363D",
            "axes.labelcolor": "#F0F6FC",
            "text.color": "#F0F6FC",
            "xtick.color": "#CBD5E1",
            "ytick.color": "#CBD5E1",
            "grid.color": "#262D38",
            "font.size": 10,
        }
    )


def save_static_charts(df: pd.DataFrame) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    _style_mpl()

    # Chart 1: Burnout Risk Matrix (OverTime x WorkLifeBalance -> Contextual Attrition %)
    matrix = compute_overtime_wlb_matrix(df)
    piv_attr = matrix.pivot(index="OverTime", columns="WorkLifeBalance", values="Contextual_Attrition_Pct")
    piv_n = matrix.pivot(index="OverTime", columns="WorkLifeBalance", values="Headcount").reindex(
        index=piv_attr.index, columns=piv_attr.columns, fill_value=0
    ).fillna(0)
    annot = piv_attr.copy().astype(object)
    for r in piv_attr.index:
        for c in piv_attr.columns:
            n_val = int(piv_n.loc[r, c]) if pd.notna(piv_n.loc[r, c]) else 0
            a_val = piv_attr.loc[r, c]
            if n_val == 0 or pd.isna(a_val):
                annot.loc[r, c] = "n=0"
            else:
                annot.loc[r, c] = f"{float(a_val):.1f}%\n(n={n_val})"

    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    sns.heatmap(
        piv_attr,
        annot=annot,
        fmt="",
        cmap="YlOrRd",
        cbar_kws={"label": "Contextual Attrition Rate (%)"},
        ax=ax,
    )
    ax.set_title("Burnout Risk Matrix: OverTime × Work-Life Balance (Contextual Attrition %)", pad=12, fontweight="bold")
    ax.set_xlabel("Work-Life Balance Rating (1 = Poor, 4 = Excellent)")
    ax.set_ylabel("OverTime Status")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_burnout_matrix_heatmap.png", dpi=180)
    plt.close(fig)

    # Chart 2: Stayed vs Left Dimension Profile
    cols = [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]
    comp_rows = []
    for status in ["Stayed", "Left"]:
        sub = df[df["Attrition_Status"] == status]
        for col in cols:
            comp_rows.append(
                {
                    "Dimension": DIMENSION_LABELS[col].replace(" Satisfaction", "\nSatisfaction"),
                    "Mean Score (1-4)": float(sub[col].mean()),
                    "Cohort": f"{status} (n={len(sub)})",
                }
            )
    comp_df = pd.DataFrame(comp_rows)
    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    sns.barplot(
        data=comp_df,
        x="Dimension",
        y="Mean Score (1-4)",
        hue="Cohort",
        palette=["#2DD4BF", "#F87171"],
        ax=ax,
    )
    ax.set_ylim(0, 3.65)
    for container in ax.containers:
        ax.bar_label(container, fmt="%.2f", padding=3, fontsize=9, color="#F0F6FC")
    ax.set_title("Contextual Validation: Engagement & Balance Dimensions (Stayed vs. Left)", pad=18, fontweight="bold")
    ax.set_xlabel("")
    ax.legend(
        frameon=True,
        facecolor="#161B22",
        edgecolor="#30363D",
        loc="upper center",
        ncol=2,
        bbox_to_anchor=(0.5, 1.02),
    )
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_stayed_vs_left_dimensions.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Chart 3: Job Role Engagement vs High Burnout Exposure
    role_df = compute_segment_summary(df, "JobRole", sort_by="High_Burnout_Pct", ascending=True)
    fig, ax1 = plt.subplots(figsize=(10.6, 5.2))
    y_pos = np.arange(len(role_df))
    bars = ax1.barh(y_pos, role_df["High_Burnout_Pct"], color="#FA582D", alpha=0.88, label="High Burnout Share (%)")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([f"{r} (n={n})" for r, n in zip(role_df["JobRole"], role_df["Headcount"], strict=True)])
    ax1.set_xlabel("High Burnout Risk Share (% with OverTime=Yes & WLB<=2)")
    ax1.set_title("Job Role Burnout Exposure & Contextual Attrition Rate", pad=12, fontweight="bold")
    for bar, attr in zip(bars, role_df["Contextual_Attrition_Pct"], strict=True):
        w = bar.get_width()
        ax1.text(w + 0.3, bar.get_y() + bar.get_height() / 2, f"{w:.1f}% burnout | {attr:.1f}% attr", va="center", fontsize=8.5)
    ax1.set_xlim(0, max(role_df["High_Burnout_Pct"].tolist(), default=0.0) + 6.5)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_jobrole_burnout_exposure.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Chart 4: Burnout Tier Distribution & Contextual Attrition
    tier_df = compute_segment_summary(df, "Burnout_Risk_Level")
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.2))
    colors = [BURNOUT_COLORS[str(t)] for t in tier_df["Burnout_Risk_Level"]]
    axes[0].bar(tier_df["Burnout_Risk_Level"].astype(str), tier_df["Headcount"], color=colors)
    for i, (cnt, eng) in enumerate(zip(tier_df["Headcount"], tier_df["Engagement_Index"], strict=True)):
        axes[0].text(i, cnt + 15, f"n={int(cnt)}\nEng {eng:.1f}", ha="center", fontsize=8.5)
    axes[0].set_ylim(0, max(tier_df["Headcount"].tolist(), default=0.0) + 150)
    axes[0].set_title("Workforce Headcount by Burnout Tier", fontweight="bold")
    axes[0].set_ylabel("Employees")

    axes[1].bar(tier_df["Burnout_Risk_Level"].astype(str), tier_df["Contextual_Attrition_Pct"], color=colors)
    for i, pct in enumerate(tier_df["Contextual_Attrition_Pct"]):
        axes[1].text(i, pct + 1.0, f"{pct:.1f}%", ha="center", fontsize=9.5, fontweight="bold")
    axes[1].set_ylim(0, max(tier_df["Contextual_Attrition_Pct"].tolist(), default=0.0) + 8)
    axes[1].set_title("Contextual Attrition Rate by Burnout Tier", fontweight="bold")
    axes[1].set_ylabel("Attrition Rate (%)")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "04_burnout_tiers_and_attrition.png", dpi=180)
    plt.close(fig)

    # Chart 5: Workload Stress Indicator Gradient & Commute Distance Impact
    stress_df = compute_segment_summary(df, "Workload_Stress_Indicator")
    commute_df = compute_segment_summary(df, "Commute_Band")
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4))

    x_s = np.arange(len(stress_df))
    b1 = axes[0].bar(
        x_s,
        stress_df["Contextual_Attrition_Pct"],
        color="#FA582D",
        alpha=0.88,
        label="Contextual Attrition (%)",
    )
    axes[0].set_xticks(x_s)
    axes[0].set_xticklabels([f"{int(v)}\n(n={int(n)})" for v, n in zip(stress_df["Workload_Stress_Indicator"], stress_df["Headcount"], strict=True)], fontsize=8.5)
    axes[0].set_ylim(0, max(stress_df["Contextual_Attrition_Pct"].tolist(), default=0.0) + 10)
    axes[0].set_title("Workload Stress (0–100) vs. Attrition Gradient", fontweight="bold")
    axes[0].set_xlabel("Workload Stress Indicator (OverTime 60% + Travel 40%)")
    axes[0].set_ylabel("Contextual Attrition (%)")
    for bar in b1:
        h = bar.get_height()
        axes[0].text(bar.get_x() + bar.get_width() / 2, h + 0.8, f"{h:.1f}%", ha="center", fontsize=8.5, fontweight="bold")

    x_c = np.arange(len(commute_df))
    w = 0.36
    c_bars1 = axes[1].bar(x_c - w / 2, commute_df["Contextual_Attrition_Pct"], width=w, color="#F87171", label="Contextual Attrition (%)")
    c_bars2 = axes[1].bar(x_c + w / 2, commute_df["High_Burnout_Pct"], width=w, color="#FBBF24", label="High Burnout Risk (%)")
    axes[1].set_xticks(x_c)
    axes[1].set_xticklabels([f"{lbl}\n(n={int(n)})" for lbl, n in zip(commute_df["Commute_Band"], commute_df["Headcount"], strict=True)], fontsize=8.5)
    axes[1].set_ylim(
        0,
        max(
            [*commute_df["Contextual_Attrition_Pct"].tolist(), *commute_df["High_Burnout_Pct"].tolist()],
            default=0.0,
        )
        + 8,
    )
    axes[1].set_title("Commute Distance vs. Burnout & Attrition", fontweight="bold")
    axes[1].set_xlabel("Distance From Home Band")
    axes[1].set_ylabel("Share (%)")
    axes[1].legend(frameon=True, facecolor="#161B22", edgecolor="#30363D", loc="upper left", fontsize=8.5)
    for bar in list(c_bars1) + list(c_bars2):
        h = bar.get_height()
        axes[1].text(bar.get_x() + bar.get_width() / 2, h + 0.5, f"{h:.1f}%", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "05_workload_stress_and_commute.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Chart 6: Promotion Lag Stability Erosion & Manager Tenure Transition Risk
    promo_df = compute_segment_summary(df, "Promotion_Gap_Band")
    mgr_df = compute_segment_summary(df, "Manager_Tenure_Band")
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4))

    x_p = np.arange(len(promo_df))
    p_b1 = axes[0].bar(x_p - w / 2, promo_df["Engagement_Index"], width=w, color="#38BDF8", label="Engagement Index")
    p_b2 = axes[0].bar(x_p + w / 2, promo_df["Stability_Score"], width=w, color="#A78BFA", label="Stability Score")
    axes[0].set_xticks(x_p)
    axes[0].set_xticklabels([f"{lbl}\n(n={int(n)})" for lbl, n in zip(promo_df["Promotion_Gap_Band"], promo_df["Headcount"], strict=True)], fontsize=8.5)
    axes[0].set_ylim(0, 74)
    axes[0].set_title("Promotion Lag: Engagement vs. Stability Erosion", fontweight="bold")
    axes[0].set_ylabel("Score (0–100)")
    axes[0].legend(frameon=True, facecolor="#161B22", edgecolor="#30363D", loc="upper right", fontsize=8.5)
    for bar in list(p_b1) + list(p_b2):
        h = bar.get_height()
        axes[0].text(bar.get_x() + bar.get_width() / 2, h + 0.9, f"{h:.1f}", ha="center", fontsize=8)

    x_m = np.arange(len(mgr_df))
    mgr_palette = ["#F87171", "#FBBF24", "#38BDF8", "#2DD4BF"]
    mgr_colors = [mgr_palette[i % len(mgr_palette)] for i in range(len(mgr_df))]
    m_b = axes[1].bar(x_m, mgr_df["Contextual_Attrition_Pct"], color=mgr_colors)
    axes[1].set_xticks(x_m)
    axes[1].set_xticklabels([f"{lbl}\n(Eng {eng:.1f})" for lbl, eng in zip(mgr_df["Manager_Tenure_Band"], mgr_df["Engagement_Index"], strict=True)], fontsize=8.5)
    axes[1].set_ylim(0, max(mgr_df["Contextual_Attrition_Pct"].tolist(), default=0.0) + 9)
    axes[1].set_title("Manager Tenure: New-Manager Transition Spike", fontweight="bold")
    axes[1].set_ylabel("Contextual Attrition (%)")
    for bar, n in zip(m_b, mgr_df["Headcount"], strict=True):
        h = bar.get_height()
        axes[1].text(bar.get_x() + bar.get_width() / 2, h + 0.8, f"{h:.1f}%\n(n={int(n)})", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "06_career_stagnation_and_manager_tenure.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def _compute_group_dimension_means(df: pd.DataFrame, group_col: str) -> list[dict[str, object]]:
    """Compute mean 1-4 engagement and WLB ratings per cohort for artifact verification."""
    cols = [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]
    grouped = (
        df.groupby(group_col, observed=False)
        .agg(
            Headcount=("Employee_ID", "count"),
            **{col: (col, "mean") for col in cols},
        )
        .reset_index()
    )
    grouped = grouped[grouped["Headcount"] > 0].copy()
    return grouped.to_dict(orient="records")


def export_verified_summary(df: pd.DataFrame, report_dict: dict) -> dict:
    threshold = DEFAULT_ENGAGEMENT_THRESHOLD
    summary = {
        "validation_report": report_dict,
        "overall_kpis": compute_kpis(df, engagement_threshold=threshold),
        "dimensions": compute_dimension_summary(df).to_dict(orient="records"),
        "burnout_tiers": compute_segment_summary(df, "Burnout_Risk_Level", threshold).to_dict(orient="records"),
        "overtime_split": compute_segment_summary(df, "OverTime", threshold).to_dict(orient="records"),
        "departments": compute_segment_summary(df, "Department", threshold).to_dict(orient="records"),
        "job_roles": compute_segment_summary(df, "JobRole", threshold, sort_by="High_Burnout_Pct").to_dict(orient="records"),
        "job_levels": compute_segment_summary(df, "JobLevel", threshold).to_dict(orient="records"),
        "travel_frequency": compute_segment_summary(df, "Travel_Label", threshold).to_dict(orient="records"),
        "commute_bands": compute_segment_summary(df, "Commute_Band", threshold).to_dict(orient="records"),
        "tenure_bands": compute_segment_summary(df, "Tenure_Band", threshold).to_dict(orient="records"),
        "role_tenure_bands": compute_segment_summary(df, "Role_Tenure_Band", threshold).to_dict(orient="records"),
        "promotion_gaps": compute_segment_summary(df, "Promotion_Gap_Band", threshold).to_dict(orient="records"),
        "career_stagnation_split": compute_segment_summary(df, "Stagnation_Status", threshold).to_dict(orient="records"),
        "manager_tenure_bands": compute_segment_summary(df, "Manager_Tenure_Band", threshold).to_dict(orient="records"),
        "training_bands": compute_segment_summary(df, "Training_Band", threshold).to_dict(orient="records"),
        "training_sessions": compute_segment_summary(df, "TrainingTimesLastYear", threshold).to_dict(orient="records"),
        "stock_option_levels": compute_segment_summary(df, "Stock_Option_Label", threshold).to_dict(orient="records"),
        "income_quartiles": compute_segment_summary(df, "Income_Quartile", threshold).to_dict(orient="records"),
        "gender_summary": compute_segment_summary(df, "Gender", threshold).to_dict(orient="records"),
        "performance_summary": compute_segment_summary(df, "Performance_Label", threshold).to_dict(orient="records"),
        "education_summary": compute_segment_summary(df, "Education_Label", threshold).to_dict(orient="records"),
        "stayed_vs_left": compute_segment_summary(df, "Attrition_Status", threshold).to_dict(orient="records"),
        "overtime_wlb_matrix": compute_overtime_wlb_matrix(df).to_dict(orient="records"),
        "statistical_tests": compute_statistical_tests(df),
        "secondary_statistical_tests": compute_secondary_statistical_tests(df),
        "dimension_statistical_tests": compute_dimension_statistical_tests(df),
        "overtime_dimension_means": _compute_group_dimension_means(df, "OverTime"),
        "manager_tenure_dimension_means": _compute_group_dimension_means(
            df, "Manager_Tenure_Band"
        ),
        "priority_hotspots_top10": build_priority_action_table(df, threshold).head(10).to_dict(orient="records"),
        "alert_tier_counts": build_flagged_employees_table(df, threshold)["Alert_Tier"].value_counts().to_dict(),
        "workload_stress_tiers": compute_segment_summary(df, "Workload_Stress_Indicator", threshold).to_dict(orient="records"),
    }
    SUMMARY_JSON.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


def main() -> None:
    df_norm, report = load_and_prepare_dataset()
    df = enrich_diagnostic_metrics(df_norm)
    save_static_charts(df)
    summary = export_verified_summary(df, report.to_dict())
    print("Generated charts in:", CHARTS_DIR)
    print("Exported verified summary to:", SUMMARY_JSON)
    print("Overall KPIs:", json.dumps(summary["overall_kpis"], indent=2))


if __name__ == "__main__":
    main()
