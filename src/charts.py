"""Reusable Plotly visualization builders for the Streamlit diagnostic modules."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.config import (
    ALERT_TIER_P1,
    ALERT_TIER_P2,
    ALERT_TIER_P3,
    BURNOUT_COLORS,
    BURNOUT_RISK_ORDER,
    DIMENSION_LABELS,
    ENGAGEMENT_DIMENSIONS,
    PALETTE,
)

_BASE_LAYOUT = {
    "paper_bgcolor": "rgba(0,0,0,0)",
    "plot_bgcolor": "rgba(22,27,34,0.65)",
    "font": {"color": "#F0F6FC", "size": 12},
    "margin": {"l": 24, "r": 24, "t": 92, "b": 36},
    "legend": {
        "orientation": "h",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "left",
        "x": 0.0,
        "title": {"text": ""},
    },
}


def _padded_upper_limit(
    series_list: list[pd.Series],
    min_upper: float,
    pad: float = 1.22,
) -> float:
    """Compute a data-driven y-axis ceiling with headroom to prevent label clipping."""
    max_val = 0.0
    for series in series_list:
        if not series.empty:
            candidate = float(series.max())
            if pd.notna(candidate) and candidate > max_val:
                max_val = candidate
    return max(min_upper, max_val * pad)


def _apply_theme(fig: go.Figure, title: str, height: int = 400) -> go.Figure:
    fig.update_layout(
        **_BASE_LAYOUT,
        title={"text": title, "font": {"size": 14.5}, "x": 0.0, "xanchor": "left", "y": 0.96, "yanchor": "top"},
        height=height,
    )
    fig.update_xaxes(gridcolor="rgba(148,163,184,0.14)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.14)", zeroline=False)
    return fig


def _build_dual_axis_bar_line_chart(
    df: pd.DataFrame,
    *,
    x_labels: list[str],
    bar_col: str,
    bar_name: str,
    bar_color: str,
    line_col: str,
    line_name: str,
    line_color: str,
    title: str,
    height: int,
    y2_title: str,
    y2_range: list[float | int],
    y1_title: str = "Engagement Index (0-100)",
    y1_range: list[float | int] | None = None,
    line_marker: dict[str, int] | None = None,
) -> go.Figure:
    """Build a themed dual-axis single-bar + single-line Plotly figure."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    if not df.empty:
        fig.add_trace(
            go.Bar(
                name=bar_name,
                x=x_labels,
                y=df[bar_col],
                marker_color=bar_color,
                text=df[bar_col].round(1),
                textposition="inside",
                insidetextanchor="start",
                textfont={"color": "#0E1117", "size": 10},
            ),
            secondary_y=False,
        )
        scatter_kwargs: dict[str, object] = {
            "name": line_name,
            "x": x_labels,
            "y": df[line_col],
            "mode": "lines+markers+text",
            "text": df[line_col].round(1).astype(str) + "%",
            "textposition": "top center",
            "line": {"color": line_color, "width": 3},
        }
        if line_marker is not None:
            scatter_kwargs["marker"] = line_marker
        fig.add_trace(go.Scatter(**scatter_kwargs), secondary_y=True)
    fig = _apply_theme(fig, title, height=height)
    fig.update_yaxes(title_text=y1_title, range=y1_range or [0, 100], secondary_y=False)
    fig.update_yaxes(title_text=y2_title, range=y2_range, secondary_y=True, showgrid=False)
    return fig


def chart_engagement_distribution(df: pd.DataFrame, threshold: float) -> go.Figure:
    """Histogram of Engagement Index (0-100) with dynamic threshold and cohort mean lines."""
    if df.empty:
        return _apply_theme(go.Figure(), "Engagement Index Distribution by Burnout Tier", height=390)
    fig = px.histogram(
        df,
        x="Engagement_Index",
        nbins=20,
        color="Burnout_Risk_Level",
        color_discrete_map=BURNOUT_COLORS,
        labels={"Engagement_Index": "Engagement Index (0-100)", "Burnout_Risk_Level": "Burnout Tier"},
    )
    mean_val = float(df["Engagement_Index"].mean())
    thresh_pos = "top left" if threshold <= mean_val else "top right"
    mean_pos = "top right" if threshold <= mean_val else "top left"
    fig.add_vline(
        x=threshold,
        line_dash="dash",
        line_color=PALETTE["red"],
        annotation_text=f"Alert Threshold ({threshold:.0f})",
        annotation_position=thresh_pos,
        annotation_yshift=8,
    )
    fig.add_vline(
        x=mean_val,
        line_dash="dot",
        line_color=PALETTE["blue"],
        annotation_text=f"Cohort Mean ({mean_val:.1f})",
        annotation_position=mean_pos,
        annotation_yshift=8,
    )
    fig.update_layout(barmode="stack")
    return _apply_theme(fig, "Engagement Index Distribution by Burnout Tier", height=390)


def chart_dimension_ratings_stacked(df: pd.DataFrame) -> go.Figure:
    """Horizontal 100% stacked distribution across all 4 engagement scales + Work-Life Balance."""
    if df.empty:
        return _apply_theme(
            go.Figure(),
            "Ordinal Rating Breakdown Across Engagement & Balance Scales",
            height=390,
        )
    cols = [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]
    records: list[dict[str, object]] = []
    scale_names = {1: "1 (Low / Poor)", 2: "2 (Moderate)", 3: "3 (High)", 4: "4 (Very High / Excellent)"}
    scale_colors = {
        "1 (Low / Poor)": "#F87171",
        "2 (Moderate)": "#FBBF24",
        "3 (High)": "#38BDF8",
        "4 (Very High / Excellent)": "#34D399",
    }

    total = len(df)
    for col in cols:
        counts = df[col].value_counts().to_dict()
        for level in [1, 2, 3, 4]:
            cnt = int(counts.get(level, 0))
            records.append(
                {
                    "Dimension": DIMENSION_LABELS[col],
                    "Rating": scale_names[level],
                    "Percent": (100.0 * cnt / total) if total else 0.0,
                    "Count": cnt,
                }
            )
    plot_df = pd.DataFrame(records)
    fig = px.bar(
        plot_df,
        y="Dimension",
        x="Percent",
        color="Rating",
        orientation="h",
        color_discrete_map=scale_colors,
        custom_data=["Count"],
        labels={"Percent": "Share of Employees (%)", "Dimension": ""},
    )
    fig.update_traces(
        hovertemplate="%{y}<br>%{fullData.name}: %{x:.1f}% (n=%{customdata[0]})<extra></extra>"
    )
    fig.update_layout(barmode="stack")
    return _apply_theme(fig, "Ordinal Rating Breakdown Across Engagement & Balance Scales", height=390)


def chart_stability_vs_engagement(df: pd.DataFrame, threshold: float) -> go.Figure:
    """Scatter plot contrasting Engagement Index vs Satisfaction Stability Score."""
    if df.empty:
        return _apply_theme(
            go.Figure(),
            "Engagement Level vs. Cross-Dimension Satisfaction Stability",
            height=400,
        )
    fig = px.scatter(
        df,
        x="Engagement_Index",
        y="Satisfaction_Stability_Score",
        color="Burnout_Risk_Level",
        symbol="Burnout_Risk_Level",
        color_discrete_map=BURNOUT_COLORS,
        symbol_map={"Low": "circle", "Medium": "square", "High": "diamond"},
        category_orders={"Burnout_Risk_Level": BURNOUT_RISK_ORDER},
        opacity=0.72,
        hover_data=["Employee_ID", "Department", "JobRole", "WorkLifeBalance", "OverTime", "Primary_Gap_Dimension"],
        labels={
            "Engagement_Index": "Engagement Index (0-100)",
            "Satisfaction_Stability_Score": "Satisfaction Stability Score (0-100)",
            "Burnout_Risk_Level": "Burnout Tier",
        },
    )
    fig.add_vline(x=threshold, line_dash="dash", line_color=PALETTE["red"])
    fig.add_hline(y=60.0, line_dash="dot", line_color=PALETTE["muted"])
    return _apply_theme(fig, "Engagement Level vs. Cross-Dimension Satisfaction Stability", height=400)


def chart_burnout_tier_donut(df: pd.DataFrame) -> go.Figure:
    """Donut chart summarizing Low / Medium / High Burnout Risk tiers."""
    if df.empty:
        return _apply_theme(go.Figure(), "Burnout Risk Tier Composition", height=370)
    counts = (
        df["Burnout_Risk_Level"]
        .value_counts()
        .reindex(["Low", "Medium", "High"], fill_value=0)
        .reset_index()
    )
    counts.columns = ["Tier", "Headcount"]
    fig = px.pie(
        counts,
        names="Tier",
        values="Headcount",
        hole=0.58,
        color="Tier",
        color_discrete_map=BURNOUT_COLORS,
    )
    fig.update_traces(textposition="inside", textinfo="percent+value")
    return _apply_theme(fig, "Burnout Risk Tier Composition", height=370)


def chart_overtime_wlb_heatmap(matrix_df: pd.DataFrame) -> go.Figure:
    """2x4 heatmap of OverTime x WorkLifeBalance showing contextual attrition % and headcount."""
    if matrix_df.empty:
        return _apply_theme(
            go.Figure(),
            "OverTime × Work-Life Balance Risk Matrix (Contextual Attrition %)",
            height=370,
        )
    pivot_attr_raw = matrix_df.pivot(
        index="OverTime", columns="WorkLifeBalance", values="Contextual_Attrition_Pct"
    )
    row_order = ["No", "Yes"] + [v for v in pivot_attr_raw.index.tolist() if v not in ("No", "Yes")]
    col_order = [1, 2, 3, 4] + [v for v in pivot_attr_raw.columns.tolist() if v not in (1, 2, 3, 4)]
    pivot_attr = pivot_attr_raw.reindex(index=row_order, columns=col_order)
    pivot_n = (
        matrix_df.pivot(index="OverTime", columns="WorkLifeBalance", values="Headcount")
        .reindex(index=row_order, columns=col_order, fill_value=0)
        .fillna(0)
    )

    z_vals: list[list[float | None]] = []
    text_labels: list[list[str]] = []
    for i in range(pivot_attr.shape[0]):
        z_row: list[float | None] = []
        t_row: list[str] = []
        for j in range(pivot_attr.shape[1]):
            n_val = int(pivot_n.iloc[i, j])
            attr_val = pivot_attr.iloc[i, j]
            if n_val == 0 or pd.isna(attr_val):
                z_row.append(None)
                t_row.append("n=0")
            else:
                z_row.append(float(attr_val))
                t_row.append(f"Attr: {float(attr_val):.1f}%<br>n={n_val}")
        z_vals.append(z_row)
        text_labels.append(t_row)

    fig = go.Figure(
        data=go.Heatmap(
            z=z_vals,
            x=[f"WLB {col}" for col in pivot_attr.columns],
            y=[f"OverTime: {idx}" for idx in pivot_attr.index],
            text=text_labels,
            texttemplate="%{text}",
            colorscale=[[0.0, "#1E293B"], [0.45, "#FBBF24"], [1.0, "#EF4444"]],
            colorbar={"title": "Attrition %"},
            hovertemplate="%{y} | %{x}<br>%{text}<extra></extra>",
        )
    )
    return _apply_theme(fig, "OverTime × Work-Life Balance Risk Matrix (Contextual Attrition %)", height=370)


def chart_overtime_comparison(ot_df: pd.DataFrame) -> go.Figure:
    """Explicit OverTime = Yes vs No diagnostic comparison across engagement, stress, and attrition."""
    fig = go.Figure()
    if not ot_df.empty:
        metrics = [
            ("Engagement Index (0-100)", "Engagement_Index", PALETTE["teal"]),
            ("Burnout Risk Score (0-100)", "Burnout_Risk_Score", PALETTE["amber"]),
            ("Workload Stress (0-100)", "Workload_Stress", PALETTE["accent"]),
            ("Contextual Attrition (%)", "Contextual_Attrition_Pct", PALETTE["red"]),
        ]
        x_labels = [
            f"OverTime: {row['OverTime']} (n={int(row['Headcount'])})"
            for _, row in ot_df.iterrows()
        ]
        for label, col, color in metrics:
            fig.add_trace(
                go.Bar(
                    name=label,
                    x=x_labels,
                    y=ot_df[col],
                    marker_color=color,
                    text=ot_df[col].round(1),
                    textposition="outside",
                )
            )
    y_upper = (
        _padded_upper_limit(
            [
                ot_df["Engagement_Index"],
                ot_df["Burnout_Risk_Score"],
                ot_df["Workload_Stress"],
                ot_df["Contextual_Attrition_Pct"],
            ],
            min_upper=100.0,
            pad=1.18,
        )
        if not ot_df.empty
        else 100.0
    )
    fig.update_layout(barmode="group", yaxis_title="Score / Rate (%)")
    fig.update_yaxes(range=[0, y_upper])
    return _apply_theme(fig, "OverTime vs. Non-Overtime: Engagement, Strain & Contextual Attrition", height=380)


def chart_workload_stress_gradient(stress_df: pd.DataFrame) -> go.Figure:
    """Dual-axis view across the 6 Workload Stress Indicator tiers (0 to 100)."""
    x_labels = (
        [f"Stress {int(v)} (n={int(n)})" for v, n in zip(stress_df["Workload_Stress_Indicator"], stress_df["Headcount"], strict=True)]
        if not stress_df.empty
        else []
    )
    y2_upper = (
        _padded_upper_limit([stress_df["Contextual_Attrition_Pct"]], min_upper=52.0)
        if not stress_df.empty
        else 52.0
    )
    return _build_dual_axis_bar_line_chart(
        stress_df,
        x_labels=x_labels,
        bar_col="Engagement_Index",
        bar_name="Engagement Index (0-100)",
        bar_color=PALETTE["teal"],
        line_col="Contextual_Attrition_Pct",
        line_name="Contextual Attrition (%)",
        line_color=PALETTE["red"],
        title="Workload Stress (0–100): Engagement vs. Attrition",
        height=380,
        y2_title="Contextual Attrition (%)",
        y2_range=[0, y2_upper],
        line_marker={"size": 8},
    )


def chart_workload_stress_drivers(travel_df: pd.DataFrame) -> go.Figure:
    """Compare Engagement Index, High Burnout %, and Contextual Attrition across Business Travel tiers."""
    fig = go.Figure()
    if not travel_df.empty:
        x_labels = [f"{lbl} (n={int(n)})" for lbl, n in zip(travel_df["Travel_Label"], travel_df["Headcount"], strict=True)]
        fig.add_trace(
            go.Bar(
                name="Engagement Index (0-100)",
                x=x_labels,
                y=travel_df["Engagement_Index"],
                marker_color=PALETTE["teal"],
                text=travel_df["Engagement_Index"].round(1),
                textposition="outside",
            )
        )
        fig.add_trace(
            go.Bar(
                name="High Burnout (%)",
                x=x_labels,
                y=travel_df["High_Burnout_Pct"],
                marker_color=PALETTE["accent"],
                text=travel_df["High_Burnout_Pct"].round(1).astype(str) + "%",
                textposition="outside",
            )
        )
        fig.add_trace(
            go.Bar(
                name="Contextual Attrition (%)",
                x=x_labels,
                y=travel_df["Contextual_Attrition_Pct"],
                marker_color=PALETTE["blue"],
                text=travel_df["Contextual_Attrition_Pct"].round(1).astype(str) + "%",
                textposition="outside",
            )
        )
    y_upper = (
        _padded_upper_limit(
            [
                travel_df["Engagement_Index"],
                travel_df["High_Burnout_Pct"],
                travel_df["Contextual_Attrition_Pct"],
            ],
            min_upper=72.0,
        )
        if not travel_df.empty
        else 72.0
    )
    fig.update_layout(barmode="group", yaxis_title="Score (0-100) / Share (%)")
    fig.update_yaxes(range=[0, y_upper])
    return _apply_theme(fig, "Business Travel Frequency: Engagement, Burnout & Contextual Attrition", height=380)


def chart_commute_stress(commute_df: pd.DataFrame) -> go.Figure:
    """Compare Engagement Index, High Burnout %, and Contextual Attrition across commute distance bands."""
    fig = go.Figure()
    if not commute_df.empty:
        x_labels = [f"{lbl} (n={int(n)})" for lbl, n in zip(commute_df["Commute_Band"], commute_df["Headcount"], strict=True)]
        fig.add_trace(
            go.Bar(
                name="Engagement Index (0-100)",
                x=x_labels,
                y=commute_df["Engagement_Index"],
                marker_color=PALETTE["teal"],
                text=commute_df["Engagement_Index"].round(1),
                textposition="outside",
                customdata=commute_df["WLB_Index"].round(2),
                hovertemplate="%{x}<br>Engagement: %{y:.1f}<br>Mean WLB: %{customdata}/4<extra></extra>",
            )
        )
        fig.add_trace(
            go.Bar(
                name="High Burnout (%)",
                x=x_labels,
                y=commute_df["High_Burnout_Pct"],
                marker_color=PALETTE["amber"],
                text=commute_df["High_Burnout_Pct"].round(1).astype(str) + "%",
                textposition="outside",
            )
        )
        fig.add_trace(
            go.Bar(
                name="Contextual Attrition (%)",
                x=x_labels,
                y=commute_df["Contextual_Attrition_Pct"],
                marker_color=PALETTE["red"],
                text=commute_df["Contextual_Attrition_Pct"].round(1).astype(str) + "%",
                textposition="outside",
            )
        )
    y_upper = (
        _padded_upper_limit(
            [
                commute_df["Engagement_Index"],
                commute_df["High_Burnout_Pct"],
                commute_df["Contextual_Attrition_Pct"],
            ],
            min_upper=72.0,
        )
        if not commute_df.empty
        else 72.0
    )
    fig.update_layout(barmode="group", yaxis_title="Score (0-100) / Share (%)")
    fig.update_yaxes(range=[0, y_upper])
    return _apply_theme(fig, "Commute Distance Impact on Engagement, Burnout & Attrition", height=380)


def chart_role_burnout_engagement(role_df: pd.DataFrame) -> go.Figure:
    """Bubble scatter across JobRoles: Engagement Index vs High Burnout %, sized by Headcount."""
    if role_df.empty:
        return _apply_theme(
            go.Figure(),
            "Job Role Diagnostic Quadrant: Engagement vs. High Burnout Exposure",
            height=430,
        )
    fig = px.scatter(
        role_df,
        x="Engagement_Index",
        y="High_Burnout_Pct",
        size="Headcount",
        color="Burnout_Risk_Score",
        text="JobRole",
        color_continuous_scale="YlOrRd",
        hover_data=["Headcount", "OverTime_Pct", "WLB_Index", "Stagnation_Pct", "Contextual_Attrition_Pct"],
        labels={
            "Engagement_Index": "Mean Engagement Index (0-100)",
            "High_Burnout_Pct": "High Burnout Risk Share (%)",
            "Burnout_Risk_Score": "Burnout Score",
        },
    )
    fig.update_traces(textposition="top center", textfont={"size": 10})
    return _apply_theme(fig, "Job Role Diagnostic Quadrant: Engagement vs. High Burnout Exposure", height=430)


def chart_career_stage_trends(level_df: pd.DataFrame, tenure_df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    """Return dual-axis charts for JobLevel seniority and Company Tenure diagnostics."""
    x_lvl = (
        [f"Level {int(v)} (n={int(n)})" for v, n in zip(level_df["JobLevel"], level_df["Headcount"], strict=True)]
        if not level_df.empty
        else []
    )
    y2_lvl_upper = (
        _padded_upper_limit([level_df["Contextual_Attrition_Pct"]], min_upper=40.0)
        if not level_df.empty
        else 40.0
    )
    fig_lvl = _build_dual_axis_bar_line_chart(
        level_df,
        x_labels=x_lvl,
        bar_col="Engagement_Index",
        bar_name="Engagement Index",
        bar_color=PALETTE["blue"],
        line_col="Contextual_Attrition_Pct",
        line_name="Contextual Attrition (%)",
        line_color=PALETTE["accent"],
        title="Engagement & Contextual Attrition by Job Seniority Level",
        height=380,
        y2_title="Contextual Attrition (%)",
        y2_range=[0, y2_lvl_upper],
    )

    x_ten = (
        [f"{lbl} (n={int(n)})" for lbl, n in zip(tenure_df["Tenure_Band"], tenure_df["Headcount"], strict=True)]
        if not tenure_df.empty
        else []
    )
    y2_ten_upper = (
        _padded_upper_limit([tenure_df["Stagnation_Pct"]], min_upper=92.0)
        if not tenure_df.empty
        else 92.0
    )
    fig_ten = _build_dual_axis_bar_line_chart(
        tenure_df,
        x_labels=x_ten,
        bar_col="Engagement_Index",
        bar_name="Engagement Index",
        bar_color=PALETTE["teal"],
        line_col="Stagnation_Pct",
        line_name="Career Stagnation (%)",
        line_color=PALETTE["amber"],
        title="Company Tenure: Engagement Index vs. Career Stagnation (%)",
        height=380,
        y2_title="Career Stagnation (%)",
        y2_range=[0, y2_ten_upper],
    )
    return fig_lvl, fig_ten


def chart_stagnation_diagnostics(
    role_ten_df: pd.DataFrame,
    promo_df: pd.DataFrame,
    stag_df: pd.DataFrame,
) -> tuple[go.Figure, go.Figure, go.Figure]:
    """Return charts for Role Tenure, Promotion Lag stability dip, and Stagnant vs Non-Stagnant comparison."""
    x_rt = (
        [f"{lbl} (n={int(n)})" for lbl, n in zip(role_ten_df["Role_Tenure_Band"], role_ten_df["Headcount"], strict=True)]
        if not role_ten_df.empty
        else []
    )
    y2_rt_upper = (
        _padded_upper_limit([role_ten_df["Contextual_Attrition_Pct"]], min_upper=42.0)
        if not role_ten_df.empty
        else 42.0
    )
    fig_role_ten = _build_dual_axis_bar_line_chart(
        role_ten_df,
        x_labels=x_rt,
        bar_col="Engagement_Index",
        bar_name="Engagement Index",
        bar_color=PALETTE["blue"],
        line_col="Contextual_Attrition_Pct",
        line_name="Contextual Attrition (%)",
        line_color=PALETTE["red"],
        title="Years in Current Role: Engagement & Contextual Attrition",
        height=370,
        y2_title="Contextual Attrition (%)",
        y2_range=[0, y2_rt_upper],
    )

    fig_promo = make_subplots(specs=[[{"secondary_y": True}]])
    if not promo_df.empty:
        x_pr = [f"{lbl} (n={int(n)})" for lbl, n in zip(promo_df["Promotion_Gap_Band"], promo_df["Headcount"], strict=True)]
        fig_promo.add_trace(
            go.Bar(
                x=x_pr,
                y=promo_df["Engagement_Index"],
                name="Engagement Index",
                marker_color=PALETTE["teal"],
                text=promo_df["Engagement_Index"].round(1),
                textposition="inside",
                insidetextanchor="start",
                textfont={"color": "#0E1117", "size": 10},
            ),
            secondary_y=False,
        )
        fig_promo.add_trace(
            go.Bar(
                x=x_pr,
                y=promo_df["Stability_Score"],
                name="Stability Score",
                marker_color=PALETTE["purple"],
                text=promo_df["Stability_Score"].round(1),
                textposition="inside",
                insidetextanchor="start",
                textfont={"color": "#0E1117", "size": 10},
            ),
            secondary_y=False,
        )
        fig_promo.add_trace(
            go.Scatter(
                x=x_pr,
                y=promo_df["Stagnation_Pct"],
                name="Stagnation Flag (%)",
                mode="lines+markers+text",
                text=promo_df["Stagnation_Pct"].round(1).astype(str) + "%",
                textposition="top center",
                line={"color": PALETTE["amber"], "width": 3},
            ),
            secondary_y=True,
        )
    fig_promo.update_layout(barmode="group")
    fig_promo = _apply_theme(fig_promo, "Promotion Lag: Stability Erosion & Stagnation Surge", height=370)
    y2_promo_upper = (
        _padded_upper_limit([promo_df["Stagnation_Pct"]], min_upper=110.0)
        if not promo_df.empty
        else 110.0
    )
    fig_promo.update_yaxes(title_text="Score (0-100)", range=[0, 100], secondary_y=False)
    fig_promo.update_yaxes(
        title_text="Stagnation Flag (%)", range=[0, y2_promo_upper], secondary_y=True, showgrid=False
    )

    fig_stag = go.Figure()
    if not stag_df.empty:
        x_s = [f"{lbl} (n={int(n)})" for lbl, n in zip(stag_df["Stagnation_Status"], stag_df["Headcount"], strict=True)]
        for name, col, color in [
            ("Engagement Index", "Engagement_Index", PALETTE["teal"]),
            ("Satisfaction Stability", "Stability_Score", PALETTE["purple"]),
            ("Below Threshold (%)", "Below_Threshold_Pct", PALETTE["amber"]),
            ("High Burnout (%)", "High_Burnout_Pct", PALETTE["red"]),
        ]:
            fig_stag.add_trace(
                go.Bar(
                    name=name,
                    x=x_s,
                    y=stag_df[col],
                    marker_color=color,
                    text=stag_df[col].round(1),
                    textposition="outside",
                )
            )
    y_stag_upper = (
        _padded_upper_limit(
            [
                stag_df["Engagement_Index"],
                stag_df["Stability_Score"],
                stag_df["Below_Threshold_Pct"],
                stag_df["High_Burnout_Pct"],
            ],
            min_upper=75.0,
        )
        if not stag_df.empty
        else 75.0
    )
    fig_stag.update_layout(barmode="group", yaxis_title="Score / Percentage")
    fig_stag.update_yaxes(range=[0, y_stag_upper])
    fig_stag = _apply_theme(fig_stag, "Stagnation-Linked Disengagement Profile (Role >=4y & Promo >=3y)", height=360)
    return fig_role_ten, fig_promo, fig_stag


def chart_secondary_context(
    mgr_df: pd.DataFrame,
    train_df: pd.DataFrame,
    stock_df: pd.DataFrame,
    income_df: pd.DataFrame,
) -> tuple[go.Figure, go.Figure, go.Figure, go.Figure]:
    """Charts covering Manager Tenure, Training Frequency, Stock Options & Income Quartiles."""
    x_m = (
        [f"{lbl} (n={int(n)})" for lbl, n in zip(mgr_df["Manager_Tenure_Band"], mgr_df["Headcount"], strict=True)]
        if not mgr_df.empty
        else []
    )
    y2_mgr_upper = (
        _padded_upper_limit([mgr_df["Contextual_Attrition_Pct"]], min_upper=44.0)
        if not mgr_df.empty
        else 44.0
    )
    fig_mgr = _build_dual_axis_bar_line_chart(
        mgr_df,
        x_labels=x_m,
        bar_col="Engagement_Index",
        bar_name="Engagement Index",
        bar_color=PALETTE["teal"],
        line_col="Contextual_Attrition_Pct",
        line_name="Contextual Attrition (%)",
        line_color=PALETTE["red"],
        title="Manager Tenure Stability: New-Manager Transition Spike",
        height=360,
        y2_title="Contextual Attrition (%)",
        y2_range=[0, y2_mgr_upper],
    )

    fig_train = go.Figure()
    if not train_df.empty:
        x_t = [f"{lbl} (n={int(n)})" for lbl, n in zip(train_df["Training_Band"], train_df["Headcount"], strict=True)]
        for name, col, color in [
            ("Engagement Index", "Engagement_Index", PALETTE["blue"]),
            ("High Burnout (%)", "High_Burnout_Pct", PALETTE["accent"]),
            ("Contextual Attrition (%)", "Contextual_Attrition_Pct", PALETTE["red"]),
        ]:
            fig_train.add_trace(
                go.Bar(
                    name=name,
                    x=x_t,
                    y=train_df[col],
                    marker_color=color,
                    text=train_df[col].round(1),
                    textposition="outside",
                )
            )
    y_train_upper = (
        _padded_upper_limit(
            [
                train_df["Engagement_Index"],
                train_df["High_Burnout_Pct"],
                train_df["Contextual_Attrition_Pct"],
            ],
            min_upper=75.0,
        )
        if not train_df.empty
        else 75.0
    )
    fig_train.update_layout(barmode="group", yaxis_title="Score / Percentage")
    fig_train.update_yaxes(range=[0, y_train_upper])
    fig_train = _apply_theme(fig_train, "Training Exposure: Engagement, Burnout & Contextual Attrition", height=360)

    fig_stock = go.Figure()
    if not stock_df.empty:
        x_st = [f"{lbl} (n={int(n)})" for lbl, n in zip(stock_df["Stock_Option_Label"], stock_df["Headcount"], strict=True)]
        for name, col, color in [
            ("Engagement Index", "Engagement_Index", PALETTE["teal"]),
            ("High Burnout (%)", "High_Burnout_Pct", PALETTE["amber"]),
            ("Contextual Attrition (%)", "Contextual_Attrition_Pct", PALETTE["red"]),
        ]:
            fig_stock.add_trace(
                go.Bar(
                    name=name,
                    x=x_st,
                    y=stock_df[col],
                    marker_color=color,
                    text=stock_df[col].round(1),
                    textposition="outside",
                )
            )
    y_stock_upper = (
        _padded_upper_limit(
            [
                stock_df["Engagement_Index"],
                stock_df["High_Burnout_Pct"],
                stock_df["Contextual_Attrition_Pct"],
            ],
            min_upper=72.0,
        )
        if not stock_df.empty
        else 72.0
    )
    fig_stock.update_layout(barmode="group", yaxis_title="Score / Percentage")
    fig_stock.update_yaxes(range=[0, y_stock_upper])
    fig_stock = _apply_theme(fig_stock, "Equity Context (Stock Option Level): Engagement & Retention", height=360)

    fig_inc = make_subplots(specs=[[{"secondary_y": True}]])
    if not income_df.empty:
        x_inc = [f"{lbl} (n={int(n)})" for lbl, n in zip(income_df["Income_Quartile"], income_df["Headcount"], strict=True)]
        fig_inc.add_trace(
            go.Bar(
                x=x_inc,
                y=income_df["Engagement_Index"],
                name="Engagement Index",
                marker_color=PALETTE["blue"],
                text=income_df["Engagement_Index"].round(1),
                textposition="inside",
                insidetextanchor="start",
                textfont={"color": "#0E1117", "size": 10},
            ),
            secondary_y=False,
        )
        stag_vals = income_df["Stagnation_Pct"].tolist()
        attr_vals = income_df["Contextual_Attrition_Pct"].tolist()
        stag_textpos = [
            "top center" if s >= a else "bottom center"
            for s, a in zip(stag_vals, attr_vals, strict=True)
        ]
        attr_textpos = [
            "bottom center" if s >= a else "top center"
            for s, a in zip(stag_vals, attr_vals, strict=True)
        ]
        fig_inc.add_trace(
            go.Scatter(
                x=x_inc,
                y=income_df["Stagnation_Pct"],
                name="Career Stagnation (%)",
                mode="lines+markers+text",
                text=income_df["Stagnation_Pct"].round(1).astype(str) + "%",
                textposition=stag_textpos,
                line={"color": PALETTE["amber"], "width": 3},
            ),
            secondary_y=True,
        )
        fig_inc.add_trace(
            go.Scatter(
                x=x_inc,
                y=income_df["Contextual_Attrition_Pct"],
                name="Contextual Attrition (%)",
                mode="lines+markers+text",
                text=income_df["Contextual_Attrition_Pct"].round(1).astype(str) + "%",
                textposition=attr_textpos,
                line={"color": PALETTE["red"], "width": 3},
            ),
            secondary_y=True,
        )
    y2_inc_upper = (
        _padded_upper_limit(
            [income_df["Stagnation_Pct"], income_df["Contextual_Attrition_Pct"]],
            min_upper=56.0,
        )
        if not income_df.empty
        else 56.0
    )
    fig_inc = _apply_theme(fig_inc, "Monthly Income Quartiles: Engagement, Stagnation & Attrition", height=360)
    fig_inc.update_yaxes(title_text="Engagement Index (0-100)", range=[0, 100], secondary_y=False)
    fig_inc.update_yaxes(title_text="Share (%)", range=[0, y2_inc_upper], secondary_y=True, showgrid=False)
    return fig_mgr, fig_train, fig_stock, fig_inc


def chart_priority_hotspots(priority_df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of top Department x JobRole Intervention Priority Scores."""
    fig = go.Figure()
    if not priority_df.empty:
        top = priority_df.head(10).sort_values("Intervention_Priority_Score", ascending=True)
        y_labels = [f"{r['Department'].replace('Research & Development', 'R&D')} — {r['JobRole']} (n={int(r['Headcount'])})" for _, r in top.iterrows()]
        text_labels = [
            f"{r['Intervention_Priority_Score']:.1f} (HB {r['High_Burnout_Pct']:.0f}%)"
            for _, r in top.iterrows()
        ]
        fig.add_trace(
            go.Bar(
                y=y_labels,
                x=top["Intervention_Priority_Score"],
                orientation="h",
                marker_color=PALETTE["accent"],
                text=text_labels,
                textposition="outside",
                customdata=list(zip(top["High_Burnout_Pct"], top["Below_Threshold_Pct"], strict=True)),
                hovertemplate="%{y}<br>Priority Score: %{x:.1f}<br>High Burnout: %{customdata[0]:.1f}%<br>Below Threshold: %{customdata[1]:.1f}%<extra></extra>",
            )
        )
        max_x = max(float(top["Intervention_Priority_Score"].max()) * 1.55, 38.0)
        fig.update_xaxes(range=[0, max_x], title_text="Intervention Priority Score (0-100)")
    return _apply_theme(fig, "Top Segment Intervention Priority Ranking", height=390)


def chart_alert_gap_breakdown(flagged_df: pd.DataFrame) -> go.Figure:
    """Stacked bar chart showing Primary Gap Dimensions across P1/P2/P3 Alert Tiers."""
    if flagged_df.empty:
        return _apply_theme(go.Figure(), "Flagged Alert Root-Cause Breakdown by Tier", height=390)
    top_gaps = flagged_df["Primary_Gap_Dimension"].value_counts().head(6).index.tolist()
    sub = flagged_df.copy()
    sub["Gap_Group"] = sub["Primary_Gap_Dimension"].where(
        sub["Primary_Gap_Dimension"].isin(top_gaps),
        "Other Tied Gaps",
    )
    grouped = (
        sub.groupby(["Gap_Group", "Alert_Tier"], observed=True)
        .size()
        .reset_index(name="Count")
    )
    tier_colors = {
        ALERT_TIER_P1: PALETTE["red"],
        ALERT_TIER_P2: PALETTE["accent"],
        ALERT_TIER_P3: PALETTE["amber"],
    }
    fig = px.bar(
        grouped,
        y="Gap_Group",
        x="Count",
        color="Alert_Tier",
        orientation="h",
        color_discrete_map=tier_colors,
        labels={"Count": "Flagged Employees", "Gap_Group": "", "Alert_Tier": "Alert Tier"},
    )
    fig.update_layout(barmode="stack", yaxis={"categoryorder": "total ascending"})
    fig = _apply_theme(fig, "Primary Dissatisfaction Gap Among Flagged Alerts", height=420)
    fig.update_layout(
        margin={"l": 24, "r": 24, "t": 54, "b": 96},
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.18,
            "xanchor": "left",
            "x": 0.0,
            "title": {"text": ""},
        },
    )
    return fig


def chart_stayed_vs_left_dimensions(df: pd.DataFrame) -> go.Figure:
    """Contextual comparison of all 4 engagement dims + WLB between Stayed and Left cohorts."""
    if df.empty:
        return _apply_theme(go.Figure(), "Contextual Validation: Dimension Means (Stayed vs. Left)", height=390)
    cols = [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]
    rows: list[dict[str, object]] = []
    for status in ["Stayed", "Left"]:
        sub = df[df["Attrition_Status"] == status]
        if sub.empty:
            continue
        for col in cols:
            rows.append(
                {
                    "Dimension": DIMENSION_LABELS[col],
                    "Mean_Score": float(sub[col].mean()),
                    "Status": status,
                }
            )
    plot_df = pd.DataFrame(rows)
    if plot_df.empty:
        return _apply_theme(go.Figure(), "Contextual Validation: Dimension Means (Stayed vs. Left)", height=390)
    fig = px.bar(
        plot_df,
        x="Dimension",
        y="Mean_Score",
        color="Status",
        barmode="group",
        text=plot_df["Mean_Score"].round(2),
        color_discrete_map={"Stayed": PALETTE["teal"], "Left": PALETTE["red"]},
        labels={"Mean_Score": "Mean Score (1-4 Scale)", "Dimension": ""},
    )
    y_upper = _padded_upper_limit([plot_df["Mean_Score"]], min_upper=3.6)
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, y_upper])
    return _apply_theme(fig, "Contextual Validation: Dimension Means (Stayed vs. Left)", height=390)
