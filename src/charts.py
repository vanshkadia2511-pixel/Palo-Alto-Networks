"""Reusable Plotly visualization builders for the Streamlit diagnostic modules."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.config import (
    ALERT_TIER_ORDER,
    ALERT_TIER_P1,
    ALERT_TIER_P2,
    ALERT_TIER_P3,
    ATTRITION_STATUS_ORDER,
    BURNOUT_COLORS,
    BURNOUT_RISK_ORDER,
    COMMUTE_BAND_LABELS,
    DIMENSION_LABELS,
    ENGAGEMENT_DIMENSIONS,
    HEATMAP_COLORSCALE,
    INCOME_QUARTILE_LABELS,
    MANAGER_TENURE_LABELS,
    PALETTE,
    PROMOTION_GAP_LABELS,
    RATING_ORDER,
    ROLE_TENURE_LABELS,
    STAGNATION_ORDER,
    STOCK_OPTION_LABELS,
    TENURE_BAND_LABELS,
    TRAINING_BAND_LABELS,
    TRAVEL_ORDER,
)

_BASE_LAYOUT = {
    "paper_bgcolor": "rgba(0,0,0,0)",
    "plot_bgcolor": "rgba(22,27,34,0.65)",
    "font": {"color": PALETTE["text"], "size": 12},
    "margin": {"l": 24, "r": 24, "t": 96, "b": 36},
    "legend": {
        "orientation": "h",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "left",
        "x": 0.0,
        "title": {"text": ""},
    },
}


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert a #RRGGBB hex string to an (R, G, B) integer tuple."""
    stripped = hex_color.lstrip("#")
    return (
        int(stripped[0:2], 16),
        int(stripped[2:4], 16),
        int(stripped[4:6], 16),
    )


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    """Compute WCAG 2.2 relative luminance for an sRGB (0-255) color tuple."""
    channels: list[float] = []
    for channel in rgb:
        srgb = channel / 255.0
        lin = srgb / 12.92 if srgb <= 0.04045 else ((srgb + 0.055) / 1.055) ** 2.4
        channels.append(lin)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(rgb_a: tuple[int, int, int], rgb_b: tuple[int, int, int]) -> float:
    """Compute WCAG 2.2 contrast ratio between two sRGB color tuples."""
    lum_a = _relative_luminance(rgb_a)
    lum_b = _relative_luminance(rgb_b)
    lighter = max(lum_a, lum_b)
    darker = min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def _interpolate_colorscale(t: float) -> tuple[int, int, int]:
    """Linearly interpolate an RGB color along HEATMAP_COLORSCALE for normalized t in [0, 1]."""
    clamped = max(0.0, min(1.0, t))
    stops = [(float(pos), _hex_to_rgb(str(hex_col))) for pos, hex_col in HEATMAP_COLORSCALE]
    for idx in range(len(stops) - 1):
        pos0, rgb0 = stops[idx]
        pos1, rgb1 = stops[idx + 1]
        if clamped <= pos1 or idx == len(stops) - 2:
            span = pos1 - pos0
            frac = 0.0 if span <= 0.0 else (clamped - pos0) / span
            return (
                round(rgb0[0] + frac * (rgb1[0] - rgb0[0])),
                round(rgb0[1] + frac * (rgb1[1] - rgb0[1])),
                round(rgb0[2] + frac * (rgb1[2] - rgb0[2])),
            )
    return stops[-1][1]


def _heatmap_cell_style(
    z_val: float | None,
    zmin: float,
    zmax: float,
) -> tuple[str, str | None]:
    """Select WCAG 2.2 AA (>= 4.5:1) annotation font color and optional pill backdrop."""
    if z_val is None:
        return PALETTE["text"], None
    norm = 0.0 if zmax <= zmin else (z_val - zmin) / (zmax - zmin)
    cell_rgb = _interpolate_colorscale(norm)
    dark_rgb = _hex_to_rgb(PALETTE["bg"])
    text_rgb = _hex_to_rgb(PALETTE["text"])
    white_rgb = _hex_to_rgb("#FFFFFF")

    if _contrast_ratio(cell_rgb, dark_rgb) >= 4.5:
        return PALETTE["bg"], None
    if _contrast_ratio(cell_rgb, text_rgb) >= 4.5:
        return PALETTE["text"], None
    if _contrast_ratio(cell_rgb, white_rgb) >= 4.5:
        return "#FFFFFF", None
    return PALETTE["text"], "rgba(14,17,23,0.82)"


def _order_by_category(df: pd.DataFrame, col: str, order: list[str]) -> pd.DataFrame:
    """Sort DataFrame rows by an explicit category order, keeping only existing rows."""
    if df.empty or col not in df.columns:
        return df
    rank = {val: idx for idx, val in enumerate(order)}
    ordered = df.copy()
    ordered["_cat_order"] = ordered[col].astype(str).map(rank).fillna(len(order))
    ordered = ordered.sort_values("_cat_order", kind="mergesort").drop(columns=["_cat_order"])
    return ordered.reset_index(drop=True)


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
        title={
            "text": title,
            "font": {"size": 15},
            "x": 0.0,
            "xanchor": "left",
            "y": 0.96,
            "yanchor": "top",
        },
        height=height,
    )
    fig.update_xaxes(gridcolor="rgba(148,163,184,0.14)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.14)", zeroline=False)
    return fig


_ROLE_TEXTPOS_PREFS: dict[str, str] = {
    "Research Scientist": "top center",
    "Laboratory Technician": "top left",
    "Research Director": "middle left",
    "Sales Representative": "bottom left",
    "Sales Executive": "bottom center",
    "Human Resources": "bottom center",
    "Manufacturing Director": "top right",
    "Manager": "bottom right",
    "Healthcare Representative": "bottom left",
}

_TEXTPOS_OFFSETS: dict[str, tuple[float, float]] = {
    "top center": (0.0, 0.08),
    "bottom center": (0.0, -0.08),
    "top left": (-0.08, 0.07),
    "bottom right": (0.08, -0.07),
    "top right": (0.08, 0.07),
    "bottom left": (-0.08, -0.07),
    "middle right": (0.10, 0.0),
    "middle left": (-0.10, 0.0),
}


def _assign_role_textpositions(role_df: pd.DataFrame) -> list[str]:
    """Assign non-colliding per-bubble text positions for JobRole scatter labels."""
    if role_df.empty:
        return []
    x_vals = role_df["Engagement_Index"].astype(float).tolist()
    y_vals = role_df["High_Burnout_Pct"].astype(float).tolist()
    roles = role_df["JobRole"].astype(str).tolist()
    x_span = max(max(x_vals) - min(x_vals), 6.0)
    y_span = max(max(y_vals) - min(y_vals), 6.0)

    points_norm = [((x - min(x_vals)) / x_span, (y - min(y_vals)) / y_span) for x, y in zip(x_vals, y_vals, strict=True)]
    placed_anchors: list[tuple[float, float]] = []
    assigned: list[str] = []

    for idx, role in enumerate(roles):
        px, py = points_norm[idx]
        if role in _ROLE_TEXTPOS_PREFS:
            pos = _ROLE_TEXTPOS_PREFS[role]
            dx, dy = _TEXTPOS_OFFSETS[pos]
            placed_anchors.append((px + dx, py + dy))
            assigned.append(pos)
            continue

        best_pos = "top center"
        best_score = -1.0
        for candidate, (dx, dy) in _TEXTPOS_OFFSETS.items():
            ax, ay = px + dx, py + dy
            min_pt_dist = min(
                ((ax - ox) ** 2 + (ay - oy) ** 2) ** 0.5
                for j, (ox, oy) in enumerate(points_norm)
                if j != idx
            ) if len(points_norm) > 1 else 1.0
            min_lbl_dist = min(
                ((ax - lx) ** 2 + (ay - ly) ** 2) ** 0.5
                for lx, ly in placed_anchors
            ) if placed_anchors else 1.0
            score = min(min_pt_dist, min_lbl_dist)
            if score > best_score:
                best_score = score
                best_pos = candidate
        dx, dy = _TEXTPOS_OFFSETS[best_pos]
        placed_anchors.append((px + dx, py + dy))
        assigned.append(best_pos)
    return assigned


def _compute_scatter_textpositions(
    y2_vals: list[float],
    bar_vals: list[float],
    y1_max: float,
    y2_max: float,
) -> list[str]:
    """Place secondary-axis scatter labels away from the bottom/top edges and bar midpoints."""
    positions: list[str] = []
    safe_y1_max = max(float(y1_max), 1.0)
    safe_y2_max = max(float(y2_max), 1.0)
    for y2, bar_val in zip(y2_vals, bar_vals, strict=True):
        ratio = y2 / safe_y2_max
        if ratio < 0.14:
            positions.append("top center")
            continue
        if ratio >= 0.88:
            positions.append("bottom center")
            continue
        mapped_y = ratio * safe_y1_max
        bar_mid = float(bar_val) * 0.5
        if abs(mapped_y - bar_mid) <= 14.0 and mapped_y < bar_mid:
            positions.append("bottom center")
        else:
            positions.append("top center")
    return positions


def _point_to_interval_distance(val: float, low: float, high: float) -> float:
    """Return vertical distance from val to the closed interval [low, high]."""
    lo, hi = (low, high) if low <= high else (high, low)
    if lo <= val <= hi:
        return 0.0
    return min(abs(val - lo), abs(val - hi))


def _compute_dual_axis_bar_label_y(
    bar_vals: list[float],
    line_series: list[tuple[list[float], list[str]]],
    y1_max: float,
    y2_max: float,
) -> tuple[list[float], list[str]]:
    """Compute non-colliding y1 coordinates and text colors for dual-axis bar labels."""
    y_positions: list[float] = []
    text_colors: list[str] = []
    safe_y1_max = max(float(y1_max), 1.0)
    safe_y2_max = max(float(y2_max), 1.0)
    n_bars = len(bar_vals)

    for idx, raw_bar in enumerate(bar_vals):
        bar_val = float(raw_bar)
        if bar_val < 18.0:
            raw_candidates = [
                min(bar_val + 6.5, safe_y1_max - 4.0),
                min(bar_val + 13.0, safe_y1_max - 4.0),
            ]
            label_color = PALETTE["text"]
        else:
            top_in = max(8.0, bar_val - 7.5)
            bottom_in = min(8.0, top_in)
            raw_candidates = [
                top_in,
                bottom_in,
                max(bottom_in, min(top_in, bar_val * 0.50)),
                max(bottom_in, min(top_in, bar_val * 0.65)),
                max(bottom_in, min(top_in, bar_val * 0.35)),
            ]
            label_color = PALETTE["bg"]

        candidates: list[float] = []
        for cand in raw_candidates:
            rounded = round(cand, 3)
            if rounded not in candidates:
                candidates.append(rounded)

        best_cand = candidates[0]
        best_clearance = -1.0
        for cand in candidates:
            min_clearance = safe_y1_max
            for y2_vals, textpositions in line_series:
                if idx >= len(y2_vals):
                    continue
                y1_curr = (float(y2_vals[idx]) / safe_y2_max) * safe_y1_max
                min_clearance = min(min_clearance, abs(cand - y1_curr))

                tpos = textpositions[idx] if idx < len(textpositions) else "top center"
                if "top" in tpos:
                    y1_lbl = y1_curr + 8.0
                elif "bottom" in tpos:
                    y1_lbl = y1_curr - 8.0
                else:
                    y1_lbl = y1_curr
                min_clearance = min(min_clearance, abs(cand - y1_lbl))

                if idx > 0:
                    y1_prev = (float(y2_vals[idx - 1]) / safe_y2_max) * safe_y1_max
                    y1_left = y1_curr + 0.18 * (y1_prev - y1_curr)
                    min_clearance = min(
                        min_clearance,
                        _point_to_interval_distance(cand, y1_curr, y1_left),
                    )
                if idx < n_bars - 1:
                    y1_next = (float(y2_vals[idx + 1]) / safe_y2_max) * safe_y1_max
                    y1_right = y1_curr + 0.18 * (y1_next - y1_curr)
                    min_clearance = min(
                        min_clearance,
                        _point_to_interval_distance(cand, y1_curr, y1_right),
                    )

            if min_clearance > best_clearance + 0.5:
                best_clearance = min_clearance
                best_cand = cand

        y_positions.append(best_cand)
        text_colors.append(label_color)

    return y_positions, text_colors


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
    effective_y1_range = y1_range or [0, 100]
    if not df.empty:
        bar_vals = df[bar_col].astype(float).tolist()
        line_vals = df[line_col].astype(float).tolist()
        fig.add_trace(
            go.Bar(
                name=bar_name,
                x=x_labels,
                y=df[bar_col],
                marker_color=bar_color,
                text=None,
                textposition="none",
            ),
            secondary_y=False,
        )
        scatter_textpos = _compute_scatter_textpositions(
            line_vals,
            bar_vals,
            y1_max=float(effective_y1_range[1]),
            y2_max=float(y2_range[1]),
        )
        bar_label_y, bar_label_colors = _compute_dual_axis_bar_label_y(
            bar_vals,
            [(line_vals, scatter_textpos)],
            y1_max=float(effective_y1_range[1]),
            y2_max=float(y2_range[1]),
        )
        fig.add_trace(
            go.Scatter(
                name=f"{bar_name} Value",
                x=x_labels,
                y=bar_label_y,
                mode="text",
                text=[f"{val:.1f}" for val in bar_vals],
                textposition="middle center",
                textfont={"color": bar_label_colors, "size": 12},
                showlegend=False,
                hoverinfo="skip",
            ),
            secondary_y=False,
        )
        scatter_kwargs: dict[str, object] = {
            "name": line_name,
            "x": x_labels,
            "y": df[line_col],
            "mode": "lines+markers+text",
            "text": df[line_col].round(1).astype(str) + "%",
            "textposition": scatter_textpos,
            "textfont": {"size": 12},
            "line": {"color": line_color, "width": 3},
        }
        if line_marker is not None:
            scatter_kwargs["marker"] = line_marker
        fig.add_trace(go.Scatter(**scatter_kwargs), secondary_y=True)
    fig = _apply_theme(fig, title, height=height)
    fig.update_yaxes(title_text=y1_title, range=effective_y1_range, secondary_y=False)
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
        category_orders={"Burnout_Risk_Level": BURNOUT_RISK_ORDER},
        labels={"Engagement_Index": "Engagement Index (0-100)", "Burnout_Risk_Level": "Burnout Tier"},
    )
    mean_val = float(df["Engagement_Index"].mean())
    thresh_pos = "top left" if threshold <= mean_val else "top right"
    mean_pos = "top right" if threshold <= mean_val else "top left"
    fig.add_vline(
        x=threshold,
        line_dash="dash",
        line_color=PALETTE["accent"],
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
        "1 (Low / Poor)": PALETTE["red"],
        "2 (Moderate)": PALETTE["amber"],
        "3 (High)": PALETTE["blue"],
        "4 (Very High / Excellent)": PALETTE["teal"],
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
        category_orders={"Rating": RATING_ORDER},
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
    fig.add_vline(x=threshold, line_dash="dash", line_color=PALETTE["accent"])
    fig.add_hline(y=60.0, line_dash="dot", line_color=PALETTE["muted"])
    return _apply_theme(fig, "Engagement Level vs. Cross-Dimension Satisfaction Stability", height=400)


def chart_burnout_tier_donut(df: pd.DataFrame) -> go.Figure:
    """Donut chart summarizing Low / Medium / High Burnout Risk tiers."""
    if df.empty:
        return _apply_theme(go.Figure(), "Burnout Risk Tier Composition", height=370)
    counts = (
        df["Burnout_Risk_Level"]
        .value_counts()
        .reindex(BURNOUT_RISK_ORDER, fill_value=0)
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
        category_orders={"Tier": BURNOUT_RISK_ORDER},
    )
    fig.update_traces(
        textposition="inside",
        textinfo="label+percent+value",
        insidetextfont={"size": 12, "color": PALETTE["bg"]},
        marker={"line": {"color": PALETTE["bg"], "width": 2}},
        sort=False,
    )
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

    non_null_z = [val for row in z_vals for val in row if val is not None]
    if not non_null_z:
        zmin, zmax = 0.0, 1.0
    else:
        zmin = min(non_null_z)
        zmax = max(non_null_z)
        if zmin == zmax:
            zmin = 0.0
            zmax = max(zmax, 1.0)

    x_labels = [f"WLB {col}" for col in pivot_attr.columns]
    y_labels = [f"OverTime: {idx}" for idx in pivot_attr.index]

    fig = go.Figure(
        data=go.Heatmap(
            z=z_vals,
            x=x_labels,
            y=y_labels,
            text=text_labels,
            zmin=zmin,
            zmax=zmax,
            xgap=2,
            ygap=2,
            colorscale=HEATMAP_COLORSCALE,
            colorbar={"title": "Attrition %"},
            hovertemplate="%{y} | %{x}<br>%{text}<extra></extra>",
        )
    )
    for i, y_label in enumerate(y_labels):
        for j, x_label in enumerate(x_labels):
            font_hex, bg_color = _heatmap_cell_style(z_vals[i][j], zmin, zmax)
            ann_kwargs: dict[str, object] = {
                "x": x_label,
                "y": y_label,
                "text": text_labels[i][j],
                "showarrow": False,
                "font": {"color": font_hex, "size": 12},
            }
            if bg_color is not None:
                ann_kwargs["bgcolor"] = bg_color
                ann_kwargs["borderpad"] = 3
            fig.add_annotation(**ann_kwargs)
    return _apply_theme(fig, "OverTime × Work-Life Balance Risk Matrix (Contextual Attrition %)", height=370)


def chart_overtime_comparison(ot_df: pd.DataFrame) -> go.Figure:
    """Explicit OverTime = Yes vs No diagnostic comparison across engagement, stress, and attrition."""
    fig = go.Figure()
    ordered = _order_by_category(ot_df, "OverTime", ["No", "Yes"])
    if not ordered.empty:
        metrics = [
            ("Engagement Index (0-100)", "Engagement_Index", PALETTE["blue"]),
            ("Burnout Risk Score (0-100)", "Burnout_Risk_Score", PALETTE["amber"]),
            ("Workload Stress (0-100)", "Workload_Stress", PALETTE["accent"]),
            ("Contextual Attrition (%)", "Contextual_Attrition_Pct", PALETTE["red"]),
        ]
        x_labels = [
            f"OverTime: {row['OverTime']} (n={int(row['Headcount'])})"
            for _, row in ordered.iterrows()
        ]
        for label, col, color in metrics:
            fig.add_trace(
                go.Bar(
                    name=label,
                    x=x_labels,
                    y=ordered[col],
                    marker_color=color,
                    text=ordered[col].round(1),
                    textposition="outside",
                    textfont={"size": 12},
                )
            )
    y_upper = (
        _padded_upper_limit(
            [
                ordered["Engagement_Index"],
                ordered["Burnout_Risk_Score"],
                ordered["Workload_Stress"],
                ordered["Contextual_Attrition_Pct"],
            ],
            min_upper=100.0,
            pad=1.18,
        )
        if not ordered.empty
        else 100.0
    )
    fig.update_layout(barmode="group", yaxis_title="Score / Rate (%)")
    fig.update_yaxes(range=[0, y_upper])
    return _apply_theme(fig, "OverTime vs. Non-Overtime: Engagement, Strain & Contextual Attrition", height=380)


def chart_workload_stress_gradient(stress_df: pd.DataFrame) -> go.Figure:
    """Dual-axis view across the 6 Workload Stress Indicator tiers (0 to 100)."""
    ordered = (
        stress_df.sort_values("Workload_Stress_Indicator").reset_index(drop=True)
        if not stress_df.empty and "Workload_Stress_Indicator" in stress_df.columns
        else stress_df
    )
    x_labels = (
        [f"Stress {int(v)} (n={int(n)})" for v, n in zip(ordered["Workload_Stress_Indicator"], ordered["Headcount"], strict=True)]
        if not ordered.empty
        else []
    )
    y2_upper = (
        _padded_upper_limit([ordered["Contextual_Attrition_Pct"]], min_upper=52.0)
        if not ordered.empty
        else 52.0
    )
    return _build_dual_axis_bar_line_chart(
        ordered,
        x_labels=x_labels,
        bar_col="Engagement_Index",
        bar_name="Engagement Index (0-100)",
        bar_color=PALETTE["blue"],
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
    ordered = _order_by_category(travel_df, "Travel_Label", TRAVEL_ORDER)
    if not ordered.empty:
        x_labels = ordered["Travel_Label"].astype(str).tolist()
        headcounts = ordered["Headcount"].astype(int).tolist()
        fig.add_trace(
            go.Bar(
                name="Engagement Index (0-100)",
                x=x_labels,
                y=ordered["Engagement_Index"],
                marker_color=PALETTE["blue"],
                text=ordered["Engagement_Index"].round(1),
                textposition="outside",
                textfont={"size": 12},
                customdata=headcounts,
                hovertemplate="%{x} (n=%{customdata})<br>Engagement Index: %{y:.1f}<extra></extra>",
            )
        )
        fig.add_trace(
            go.Bar(
                name="High Burnout (%)",
                x=x_labels,
                y=ordered["High_Burnout_Pct"],
                marker_color=PALETTE["accent"],
                text=ordered["High_Burnout_Pct"].round(1).astype(str) + "%",
                textposition="outside",
                textfont={"size": 12},
                customdata=headcounts,
                hovertemplate="%{x} (n=%{customdata})<br>High Burnout: %{y:.1f}%<extra></extra>",
            )
        )
        fig.add_trace(
            go.Bar(
                name="Contextual Attrition (%)",
                x=x_labels,
                y=ordered["Contextual_Attrition_Pct"],
                marker_color=PALETTE["red"],
                text=ordered["Contextual_Attrition_Pct"].round(1).astype(str) + "%",
                textposition="outside",
                textfont={"size": 12},
                customdata=headcounts,
                hovertemplate="%{x} (n=%{customdata})<br>Contextual Attrition: %{y:.1f}%<extra></extra>",
            )
        )
    y_upper = (
        _padded_upper_limit(
            [
                ordered["Engagement_Index"],
                ordered["High_Burnout_Pct"],
                ordered["Contextual_Attrition_Pct"],
            ],
            min_upper=72.0,
        )
        if not ordered.empty
        else 72.0
    )
    fig.update_layout(barmode="group", yaxis_title="Score (0-100) / Share (%)")
    fig.update_yaxes(range=[0, y_upper])
    return _apply_theme(fig, "Business Travel Frequency: Engagement, Burnout & Contextual Attrition", height=380)


def chart_commute_stress(commute_df: pd.DataFrame) -> go.Figure:
    """Compare Engagement Index, High Burnout %, and Contextual Attrition across commute distance bands."""
    fig = go.Figure()
    ordered = _order_by_category(commute_df, "Commute_Band", COMMUTE_BAND_LABELS)
    if not ordered.empty:
        x_labels = [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered["Commute_Band"], ordered["Headcount"], strict=True)]
        fig.add_trace(
            go.Bar(
                name="Engagement Index (0-100)",
                x=x_labels,
                y=ordered["Engagement_Index"],
                marker_color=PALETTE["teal"],
                text=ordered["Engagement_Index"].round(1),
                textposition="outside",
                textfont={"size": 12},
                customdata=ordered["WLB_Index"].round(2),
                hovertemplate="%{x}<br>Engagement: %{y:.1f}<br>Mean WLB: %{customdata}/4<extra></extra>",
            )
        )
        fig.add_trace(
            go.Bar(
                name="High Burnout (%)",
                x=x_labels,
                y=ordered["High_Burnout_Pct"],
                marker_color=PALETTE["amber"],
                text=ordered["High_Burnout_Pct"].round(1).astype(str) + "%",
                textposition="outside",
                textfont={"size": 12},
            )
        )
        fig.add_trace(
            go.Bar(
                name="Contextual Attrition (%)",
                x=x_labels,
                y=ordered["Contextual_Attrition_Pct"],
                marker_color=PALETTE["red"],
                text=ordered["Contextual_Attrition_Pct"].round(1).astype(str) + "%",
                textposition="outside",
                textfont={"size": 12},
            )
        )
    y_upper = (
        _padded_upper_limit(
            [
                ordered["Engagement_Index"],
                ordered["High_Burnout_Pct"],
                ordered["Contextual_Attrition_Pct"],
            ],
            min_upper=72.0,
        )
        if not ordered.empty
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
        color_continuous_scale=[
            [0.0, PALETTE["teal"]],
            [0.5, PALETTE["amber"]],
            [1.0, PALETTE["red"]],
        ],
        hover_data=["Headcount", "OverTime_Pct", "WLB_Index", "Stagnation_Pct", "Contextual_Attrition_Pct"],
        labels={
            "Engagement_Index": "Mean Engagement Index (0-100)",
            "High_Burnout_Pct": "High Burnout Risk Share (%)",
            "Burnout_Risk_Score": "Burnout Score",
        },
    )
    fig.update_traces(
        textposition=_assign_role_textpositions(role_df),
        textfont={"size": 11.5},
    )
    x_min = float(role_df["Engagement_Index"].min())
    x_max = float(role_df["Engagement_Index"].max())
    x_span = max(x_max - x_min, 6.0)
    y_min = float(role_df["High_Burnout_Pct"].min())
    y_max = float(role_df["High_Burnout_Pct"].max())
    y_span = max(y_max - y_min, 6.0)
    fig = _apply_theme(fig, "Job Role Diagnostic Quadrant: Engagement vs. High Burnout Exposure", height=430)
    fig.update_xaxes(range=[max(0.0, x_min - x_span * 0.30), min(100.0, x_max + x_span * 0.30)])
    fig.update_yaxes(range=[max(-2.0, y_min - y_span * 0.24), y_max + y_span * 0.28])
    return fig


def chart_career_stage_trends(level_df: pd.DataFrame, tenure_df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    """Return dual-axis charts for JobLevel seniority and Company Tenure diagnostics."""
    ordered_lvl = (
        level_df.sort_values("JobLevel").reset_index(drop=True)
        if not level_df.empty and "JobLevel" in level_df.columns
        else level_df
    )
    x_lvl = (
        [f"Level {int(v)} (n={int(n)})" for v, n in zip(ordered_lvl["JobLevel"], ordered_lvl["Headcount"], strict=True)]
        if not ordered_lvl.empty
        else []
    )
    y2_lvl_upper = (
        _padded_upper_limit([ordered_lvl["Contextual_Attrition_Pct"]], min_upper=40.0)
        if not ordered_lvl.empty
        else 40.0
    )
    fig_lvl = _build_dual_axis_bar_line_chart(
        ordered_lvl,
        x_labels=x_lvl,
        bar_col="Engagement_Index",
        bar_name="Engagement Index",
        bar_color=PALETTE["blue"],
        line_col="Contextual_Attrition_Pct",
        line_name="Contextual Attrition (%)",
        line_color=PALETTE["red"],
        title="Engagement & Contextual Attrition by Job Seniority Level",
        height=380,
        y2_title="Contextual Attrition (%)",
        y2_range=[0, y2_lvl_upper],
    )

    ordered_ten = _order_by_category(tenure_df, "Tenure_Band", TENURE_BAND_LABELS)
    x_ten = (
        [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_ten["Tenure_Band"], ordered_ten["Headcount"], strict=True)]
        if not ordered_ten.empty
        else []
    )
    y2_ten_upper = (
        _padded_upper_limit([ordered_ten["Stagnation_Pct"]], min_upper=92.0)
        if not ordered_ten.empty
        else 92.0
    )
    fig_ten = _build_dual_axis_bar_line_chart(
        ordered_ten,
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
    ordered_rt = _order_by_category(role_ten_df, "Role_Tenure_Band", ROLE_TENURE_LABELS)
    x_rt = (
        [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_rt["Role_Tenure_Band"], ordered_rt["Headcount"], strict=True)]
        if not ordered_rt.empty
        else []
    )
    y2_rt_upper = (
        _padded_upper_limit([ordered_rt["Contextual_Attrition_Pct"]], min_upper=42.0)
        if not ordered_rt.empty
        else 42.0
    )
    fig_role_ten = _build_dual_axis_bar_line_chart(
        ordered_rt,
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

    ordered_promo = _order_by_category(promo_df, "Promotion_Gap_Band", PROMOTION_GAP_LABELS)
    y2_promo_upper = (
        _padded_upper_limit([ordered_promo["Stagnation_Pct"]], min_upper=125.0, pad=1.38)
        if not ordered_promo.empty
        else 125.0
    )
    fig_promo = make_subplots(specs=[[{"secondary_y": True}]])
    if not ordered_promo.empty:
        x_pr = [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_promo["Promotion_Gap_Band"], ordered_promo["Headcount"], strict=True)]
        fig_promo.add_trace(
            go.Bar(
                x=x_pr,
                y=ordered_promo["Engagement_Index"],
                name="Engagement Index",
                marker_color=PALETTE["teal"],
                text=ordered_promo["Engagement_Index"].round(1),
                textposition="inside",
                insidetextanchor="end",
                textfont={"color": PALETTE["bg"], "size": 12},
            ),
            secondary_y=False,
        )
        fig_promo.add_trace(
            go.Bar(
                x=x_pr,
                y=ordered_promo["Stability_Score"],
                name="Stability Score",
                marker_color=PALETTE["purple"],
                text=ordered_promo["Stability_Score"].round(1),
                textposition="inside",
                insidetextanchor="end",
                textfont={"color": PALETTE["bg"], "size": 12},
            ),
            secondary_y=False,
        )
        stag_pct_vals = ordered_promo["Stagnation_Pct"].astype(float).tolist()
        eng_vals = ordered_promo["Engagement_Index"].astype(float).tolist()
        stab_vals = ordered_promo["Stability_Score"].astype(float).tolist()
        promo_textpos: list[str] = []
        safe_y2_promo = max(float(y2_promo_upper), 1.0)
        for y2_val, eng_v, stab_v in zip(stag_pct_vals, eng_vals, stab_vals, strict=True):
            ratio = y2_val / safe_y2_promo
            if ratio < 0.14:
                promo_textpos.append("top center")
                continue
            if ratio >= 0.88:
                promo_textpos.append("bottom center")
                continue
            mapped_y = ratio * 100.0
            bar_top_lbls = [max(4.0, eng_v - 4.0), max(4.0, stab_v - 4.0)]
            top_clear = min(abs((mapped_y + 8.0) - lbl_y) for lbl_y in bar_top_lbls)
            bot_clear = min(abs((mapped_y - 8.0) - lbl_y) for lbl_y in bar_top_lbls)
            promo_textpos.append("bottom center" if bot_clear >= top_clear else "top center")
        fig_promo.add_trace(
            go.Scatter(
                x=x_pr,
                y=ordered_promo["Stagnation_Pct"],
                name="Stagnation Flag (%)",
                mode="lines+markers+text",
                text=ordered_promo["Stagnation_Pct"].round(1).astype(str) + "%",
                textposition=promo_textpos,
                textfont={"size": 12},
                line={"color": PALETTE["amber"], "width": 3},
            ),
            secondary_y=True,
        )
    fig_promo.update_layout(barmode="group")
    fig_promo = _apply_theme(fig_promo, "Promotion Lag: Stability Erosion & Stagnation Surge", height=370)
    fig_promo.update_yaxes(title_text="Score (0-100)", range=[0, 100], secondary_y=False)
    fig_promo.update_yaxes(
        title_text="Stagnation Flag (%)", range=[0, y2_promo_upper], secondary_y=True, showgrid=False
    )

    ordered_stag = _order_by_category(stag_df, "Stagnation_Status", STAGNATION_ORDER)
    fig_stag = go.Figure()
    if not ordered_stag.empty:
        x_s = [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_stag["Stagnation_Status"], ordered_stag["Headcount"], strict=True)]
        for name, col, color in [
            ("Engagement Index", "Engagement_Index", PALETTE["blue"]),
            ("Satisfaction Stability", "Stability_Score", PALETTE["purple"]),
            ("Below Threshold (%)", "Below_Threshold_Pct", PALETTE["amber"]),
            ("High Burnout (%)", "High_Burnout_Pct", PALETTE["red"]),
        ]:
            fig_stag.add_trace(
                go.Bar(
                    name=name,
                    x=x_s,
                    y=ordered_stag[col],
                    marker_color=color,
                    text=ordered_stag[col].round(1),
                    textposition="outside",
                    textfont={"size": 12},
                )
            )
    y_stag_upper = (
        _padded_upper_limit(
            [
                ordered_stag["Engagement_Index"],
                ordered_stag["Stability_Score"],
                ordered_stag["Below_Threshold_Pct"],
                ordered_stag["High_Burnout_Pct"],
            ],
            min_upper=75.0,
        )
        if not ordered_stag.empty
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
    ordered_mgr = _order_by_category(mgr_df, "Manager_Tenure_Band", MANAGER_TENURE_LABELS)
    x_m = (
        [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_mgr["Manager_Tenure_Band"], ordered_mgr["Headcount"], strict=True)]
        if not ordered_mgr.empty
        else []
    )
    y2_mgr_upper = (
        _padded_upper_limit([ordered_mgr["Contextual_Attrition_Pct"]], min_upper=44.0)
        if not ordered_mgr.empty
        else 44.0
    )
    fig_mgr = _build_dual_axis_bar_line_chart(
        ordered_mgr,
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

    ordered_train = _order_by_category(train_df, "Training_Band", TRAINING_BAND_LABELS)
    fig_train = go.Figure()
    if not ordered_train.empty:
        x_t = [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_train["Training_Band"], ordered_train["Headcount"], strict=True)]
        for name, col, color in [
            ("Engagement Index", "Engagement_Index", PALETTE["blue"]),
            ("High Burnout (%)", "High_Burnout_Pct", PALETTE["accent"]),
            ("Contextual Attrition (%)", "Contextual_Attrition_Pct", PALETTE["red"]),
        ]:
            fig_train.add_trace(
                go.Bar(
                    name=name,
                    x=x_t,
                    y=ordered_train[col],
                    marker_color=color,
                    text=ordered_train[col].round(1),
                    textposition="outside",
                    textfont={"size": 12},
                )
            )
    y_train_upper = (
        _padded_upper_limit(
            [
                ordered_train["Engagement_Index"],
                ordered_train["High_Burnout_Pct"],
                ordered_train["Contextual_Attrition_Pct"],
            ],
            min_upper=75.0,
        )
        if not ordered_train.empty
        else 75.0
    )
    fig_train.update_layout(barmode="group", yaxis_title="Score / Percentage")
    fig_train.update_yaxes(range=[0, y_train_upper])
    fig_train = _apply_theme(fig_train, "Training Exposure: Engagement, Burnout & Contextual Attrition", height=360)

    stock_order = [STOCK_OPTION_LABELS[i] for i in sorted(STOCK_OPTION_LABELS)]
    ordered_stock = _order_by_category(stock_df, "Stock_Option_Label", stock_order)
    fig_stock = go.Figure()
    if not ordered_stock.empty:
        x_st = [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_stock["Stock_Option_Label"], ordered_stock["Headcount"], strict=True)]
        for name, col, color in [
            ("Engagement Index", "Engagement_Index", PALETTE["teal"]),
            ("High Burnout (%)", "High_Burnout_Pct", PALETTE["amber"]),
            ("Contextual Attrition (%)", "Contextual_Attrition_Pct", PALETTE["red"]),
        ]:
            fig_stock.add_trace(
                go.Bar(
                    name=name,
                    x=x_st,
                    y=ordered_stock[col],
                    marker_color=color,
                    text=ordered_stock[col].round(1),
                    textposition="outside",
                    textfont={"size": 12},
                )
            )
    y_stock_upper = (
        _padded_upper_limit(
            [
                ordered_stock["Engagement_Index"],
                ordered_stock["High_Burnout_Pct"],
                ordered_stock["Contextual_Attrition_Pct"],
            ],
            min_upper=72.0,
        )
        if not ordered_stock.empty
        else 72.0
    )
    fig_stock.update_layout(barmode="group", yaxis_title="Score / Percentage")
    fig_stock.update_yaxes(range=[0, y_stock_upper])
    fig_stock = _apply_theme(fig_stock, "Equity Context (Stock Option Level): Engagement & Retention", height=360)

    ordered_inc = _order_by_category(income_df, "Income_Quartile", INCOME_QUARTILE_LABELS)
    y2_inc_upper = (
        _padded_upper_limit(
            [ordered_inc["Stagnation_Pct"], ordered_inc["Contextual_Attrition_Pct"]],
            min_upper=56.0,
        )
        if not ordered_inc.empty
        else 56.0
    )
    fig_inc = make_subplots(specs=[[{"secondary_y": True}]])
    if not ordered_inc.empty:
        x_inc = [f"{lbl} (n={int(n)})" for lbl, n in zip(ordered_inc["Income_Quartile"], ordered_inc["Headcount"], strict=True)]
        inc_bars = ordered_inc["Engagement_Index"].astype(float).tolist()
        fig_inc.add_trace(
            go.Bar(
                x=x_inc,
                y=ordered_inc["Engagement_Index"],
                name="Engagement Index",
                marker_color=PALETTE["blue"],
                text=None,
                textposition="none",
            ),
            secondary_y=False,
        )
        stag_vals = ordered_inc["Stagnation_Pct"].astype(float).tolist()
        attr_vals = ordered_inc["Contextual_Attrition_Pct"].astype(float).tolist()
        stag_textpos = _compute_scatter_textpositions(
            stag_vals, inc_bars, y1_max=100.0, y2_max=y2_inc_upper
        )
        attr_textpos = _compute_scatter_textpositions(
            attr_vals, inc_bars, y1_max=100.0, y2_max=y2_inc_upper
        )
        for idx, (s_val, a_val) in enumerate(zip(stag_vals, attr_vals, strict=True)):
            if abs(s_val - a_val) / max(y2_inc_upper, 1.0) < 0.18:
                if s_val >= a_val:
                    stag_textpos[idx] = "top center"
                    attr_textpos[idx] = "bottom center"
                else:
                    attr_textpos[idx] = "top center"
                    stag_textpos[idx] = "bottom center"
        inc_label_y, inc_label_colors = _compute_dual_axis_bar_label_y(
            inc_bars,
            [(stag_vals, stag_textpos), (attr_vals, attr_textpos)],
            y1_max=100.0,
            y2_max=y2_inc_upper,
        )
        fig_inc.add_trace(
            go.Scatter(
                x=x_inc,
                y=inc_label_y,
                name="Engagement Index Value",
                mode="text",
                text=[f"{val:.1f}" for val in inc_bars],
                textposition="middle center",
                textfont={"color": inc_label_colors, "size": 12},
                showlegend=False,
                hoverinfo="skip",
            ),
            secondary_y=False,
        )
        fig_inc.add_trace(
            go.Scatter(
                x=x_inc,
                y=ordered_inc["Stagnation_Pct"],
                name="Career Stagnation (%)",
                mode="lines+markers+text",
                text=ordered_inc["Stagnation_Pct"].round(1).astype(str) + "%",
                textposition=stag_textpos,
                textfont={"size": 12},
                line={"color": PALETTE["amber"], "width": 3},
            ),
            secondary_y=True,
        )
        fig_inc.add_trace(
            go.Scatter(
                x=x_inc,
                y=ordered_inc["Contextual_Attrition_Pct"],
                name="Contextual Attrition (%)",
                mode="lines+markers+text",
                text=ordered_inc["Contextual_Attrition_Pct"].round(1).astype(str) + "%",
                textposition=attr_textpos,
                textfont={"size": 12},
                line={"color": PALETTE["red"], "width": 3},
            ),
            secondary_y=True,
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
        y_labels = [
            f"{r['Department'].replace('Research & Development', 'R&D')} — {r['JobRole']} (n={int(r['Headcount'])})"
            for _, r in top.iterrows()
        ]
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
                textfont={"size": 12},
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
        fig = _apply_theme(go.Figure(), "Flagged Alert Root-Cause Breakdown by Tier", height=420)
        fig.update_layout(
            margin={"l": 24, "r": 24, "t": 120, "b": 36},
            title={"y": 0.97},
            legend={"y": 1.01},
        )
        return fig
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
        category_orders={"Alert_Tier": ALERT_TIER_ORDER},
        labels={"Count": "Flagged Employees", "Gap_Group": "", "Alert_Tier": "Alert Tier"},
    )
    fig.update_layout(barmode="stack", yaxis={"categoryorder": "total ascending"})
    fig = _apply_theme(fig, "Primary Dissatisfaction Gap Among Flagged Alerts", height=420)
    fig.update_layout(
        margin={"l": 24, "r": 24, "t": 120, "b": 36},
        title={"y": 0.97},
        legend={"y": 1.01},
    )
    return fig


def chart_stayed_vs_left_dimensions(df: pd.DataFrame) -> go.Figure:
    """Contextual comparison of all 4 engagement dims + WLB between Stayed and Left cohorts."""
    if df.empty:
        return _apply_theme(go.Figure(), "Contextual Validation: Dimension Means (Stayed vs. Left)", height=390)
    cols = [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]
    rows: list[dict[str, object]] = []
    for status in ATTRITION_STATUS_ORDER:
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
        category_orders={"Status": ATTRITION_STATUS_ORDER},
        labels={"Mean_Score": "Mean Score (1-4 Scale)", "Dimension": ""},
    )
    y_upper = _padded_upper_limit([plot_df["Mean_Score"]], min_upper=3.6)
    fig.update_traces(textposition="outside", textfont={"size": 12})
    fig.update_yaxes(range=[0, y_upper])
    return _apply_theme(fig, "Contextual Validation: Dimension Means (Stayed vs. Left)", height=390)
