"""Unit tests and WCAG 2.2 AA contrast audit for all Plotly chart builders."""

from __future__ import annotations

import re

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
from src.config import BURNOUT_COLORS, BURNOUT_RISK_ORDER, PALETTE, TRAVEL_ORDER
from src.data_loader import load_and_prepare_dataset
from src.metrics import (
    build_flagged_employees_table,
    build_priority_action_table,
    compute_overtime_wlb_matrix,
    compute_segment_summary,
    enrich_diagnostic_metrics,
)

BG_CANVAS = "#0E1117"
BG_SURFACE = "#161B22"
STRUCTURAL_PALETTE_KEYS = {"bg", "surface", "border"}
FILL_TEST_TOKENS = ("teal", "amber", "red", "accent", "blue", "purple")


def _parse_color_to_rgb(color: str) -> tuple[int, int, int]:
    """Parse #RRGGBB or rgb(r, g, b) into 0-255 RGB tuple."""
    c = color.strip()
    if c.startswith("#"):
        h = c.lstrip("#")
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    m = re.match(r"rgba?\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)", c)
    if m:
        return int(round(float(m.group(1)))), int(round(float(m.group(2)))), int(round(float(m.group(3))))
    raise ValueError(f"Unsupported color format: {color!r}")


def _relative_luminance(color: str) -> float:
    """Compute WCAG 2.2 relative luminance for an sRGB color."""
    r, g, b = _parse_color_to_rgb(color)

    def _lin(channel: int) -> float:
        s = channel / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _contrast_ratio(fg: str, bg: str) -> float:
    """Compute WCAG 2.2 contrast ratio between two colors."""
    l1 = _relative_luminance(fg)
    l2 = _relative_luminance(bg)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _interpolate_colorscale(colorscale: list[list[object]], t: float) -> str:
    """Interpolate a Plotly normalized colorscale at t in [0, 1] -> #RRGGBB."""
    t_clamped = max(0.0, min(1.0, t))
    stops = sorted((float(pos), str(col)) for pos, col in colorscale)
    if t_clamped <= stops[0][0]:
        return stops[0][1]
    if t_clamped >= stops[-1][0]:
        return stops[-1][1]
    for (p0, c0), (p1, c1) in zip(stops, stops[1:], strict=False):
        if p0 <= t_clamped <= p1:
            span = p1 - p0
            alpha = 0.0 if span == 0 else (t_clamped - p0) / span
            r0, g0, b0 = _parse_color_to_rgb(c0)
            r1, g1, b1 = _parse_color_to_rgb(c1)
            r = int(round(r0 + alpha * (r1 - r0)))
            g = int(round(g0 + alpha * (g1 - g0)))
            b = int(round(b0 + alpha * (b1 - b0)))
            return f"#{r:02X}{g:02X}{b:02X}"
    return stops[-1][1]


def _resolve_heatmap_cell_bg(trace: go.Heatmap, row_idx: int, col_idx: int) -> str:
    """Determine rendered background hex for a single heatmap cell."""
    z_val = trace.z[row_idx][col_idx]
    if z_val is None:
        return BG_SURFACE
    zmin = float(trace.zmin) if trace.zmin is not None else 0.0
    zmax = float(trace.zmax) if trace.zmax is not None else 100.0
    span = zmax - zmin
    t = 0.0 if span <= 0 else (float(z_val) - zmin) / span
    colorscale = [[float(p), str(c)] for p, c in trace.colorscale]
    return _interpolate_colorscale(colorscale, t)


def audit_wcag_contrast(df: pd.DataFrame | None = None) -> list[dict[str, object]]:
    """Run programmatic WCAG 2.2 AA audit on all palette tokens and heatmap cells."""
    results: list[dict[str, object]] = []

    for token, hex_val in PALETTE.items():
        if token in STRUCTURAL_PALETTE_KEYS:
            continue
        cr_canvas = _contrast_ratio(hex_val, BG_CANVAS)
        cr_surface = _contrast_ratio(hex_val, BG_SURFACE)
        cr_fill = _contrast_ratio(BG_CANVAS, hex_val) if token in FILL_TEST_TOKENS else None
        passes = cr_canvas >= 4.5 and cr_surface >= 4.5 and (cr_fill is None or cr_fill >= 4.5)
        results.append(
            {
                "scope": f"PALETTE[{token}]",
                "color": hex_val,
                "vs_0E1117": round(cr_canvas, 2),
                "vs_161B22": round(cr_surface, 2),
                "dark_text_on_fill": round(cr_fill, 2) if cr_fill is not None else None,
                "pass_aa": passes,
            }
        )

    for tier, hex_val in BURNOUT_COLORS.items():
        cr_canvas = _contrast_ratio(hex_val, BG_CANVAS)
        cr_surface = _contrast_ratio(hex_val, BG_SURFACE)
        cr_fill = _contrast_ratio(BG_CANVAS, hex_val)
        passes = cr_canvas >= 4.5 and cr_surface >= 4.5 and cr_fill >= 4.5
        results.append(
            {
                "scope": f"BURNOUT_COLORS[{tier}]",
                "color": hex_val,
                "vs_0E1117": round(cr_canvas, 2),
                "vs_161B22": round(cr_surface, 2),
                "dark_text_on_fill": round(cr_fill, 2),
                "pass_aa": passes,
            }
        )

    if df is not None and not df.empty:
        fig = chart_overtime_wlb_heatmap(compute_overtime_wlb_matrix(df))
        trace = fig.data[0]
        x_labels = list(trace.x)
        y_labels = list(trace.y)
        for ann in fig.layout.annotations:
            col_idx = x_labels.index(ann.x)
            row_idx = y_labels.index(ann.y)
            cell_bg = _resolve_heatmap_cell_bg(trace, row_idx, col_idx)
            eff_bg = ann.bgcolor if getattr(ann, "bgcolor", None) else cell_bg
            fg_col = str(ann.font.color)
            cr = _contrast_ratio(fg_col, str(eff_bg))
            results.append(
                {
                    "scope": f"Heatmap[{ann.y}, {ann.x}]",
                    "color": fg_col,
                    "cell_bg": str(eff_bg),
                    "contrast": round(cr, 2),
                    "pass_aa": cr >= 4.5,
                }
            )

    return results


@pytest.fixture(scope="module")
def full_df() -> pd.DataFrame:
    df, _ = load_and_prepare_dataset()
    return enrich_diagnostic_metrics(df)


def _build_all_22_figures(df: pd.DataFrame, threshold: float = 45.0) -> list[go.Figure]:
    return [
        chart_engagement_distribution(df, threshold),
        chart_dimension_ratings_stacked(df),
        chart_stability_vs_engagement(df, threshold),
        chart_burnout_tier_donut(df),
        chart_overtime_wlb_heatmap(compute_overtime_wlb_matrix(df)),
        chart_overtime_comparison(compute_segment_summary(df, "OverTime", threshold)),
        chart_workload_stress_gradient(compute_segment_summary(df, "Workload_Stress_Indicator", threshold)),
        chart_workload_stress_drivers(compute_segment_summary(df, "Travel_Label", threshold)),
        chart_commute_stress(compute_segment_summary(df, "Commute_Band", threshold)),
        chart_role_burnout_engagement(compute_segment_summary(df, "JobRole", threshold)),
        *chart_career_stage_trends(
            compute_segment_summary(df, "JobLevel", threshold),
            compute_segment_summary(df, "Tenure_Band", threshold),
        ),
        *chart_stagnation_diagnostics(
            compute_segment_summary(df, "Role_Tenure_Band", threshold),
            compute_segment_summary(df, "Promotion_Gap_Band", threshold),
            compute_segment_summary(df, "Stagnation_Status", threshold),
        ),
        *chart_secondary_context(
            compute_segment_summary(df, "Manager_Tenure_Band", threshold),
            compute_segment_summary(df, "Training_Band", threshold),
            compute_segment_summary(df, "Stock_Option_Label", threshold),
            compute_segment_summary(df, "Income_Quartile", threshold),
        ),
        chart_priority_hotspots(build_priority_action_table(df, threshold)),
        chart_alert_gap_breakdown(build_flagged_employees_table(df, threshold)),
        chart_stayed_vs_left_dimensions(df),
    ]


def test_all_chart_builders_return_valid_figures(full_df: pd.DataFrame) -> None:
    figs = _build_all_22_figures(full_df, 45.0)
    assert len(figs) == 22
    assert all(isinstance(fig, go.Figure) and len(fig.data) >= 1 for fig in figs)


def test_unified_top_left_legends_and_font_scale(full_df: pd.DataFrame) -> None:
    figs = _build_all_22_figures(full_df, 45.0)
    for idx, fig in enumerate(figs):
        legend = fig.layout.legend
        assert legend.orientation == "h", f"Figure {idx} legend orientation={legend.orientation}"
        assert legend.x == 0.0, f"Figure {idx} legend.x={legend.x}"
        assert legend.xanchor == "left", f"Figure {idx} legend.xanchor={legend.xanchor}"
        assert legend.y is not None and legend.y >= 1.0, f"Figure {idx} legend.y={legend.y}"
        assert legend.yanchor == "bottom", f"Figure {idx} legend.yanchor={legend.yanchor}"
        assert fig.layout.font.size is not None and fig.layout.font.size >= 12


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
    assert trace.xgap == 2
    assert trace.ygap == 2
    assert list(trace.y) == ["OverTime: No", "OverTime: Yes"]
    assert list(trace.x) == ["WLB 1", "WLB 2", "WLB 3", "WLB 4"]
    assert all(cell == "n=0" for cell in trace.text[0])
    assert len(fig.layout.annotations) == 8

    # Verify per-cell contrast on the filtered slice as well
    audit_rows = audit_wcag_contrast(ot_only)
    heatmap_rows = [r for r in audit_rows if str(r["scope"]).startswith("Heatmap[")]
    assert len(heatmap_rows) == 8
    assert all(bool(r["pass_aa"]) for r in heatmap_rows), f"Contrast failure: {heatmap_rows}"


def test_overtime_wlb_heatmap_full_dataset_annotations_and_gaps(full_df: pd.DataFrame) -> None:
    fig = chart_overtime_wlb_heatmap(compute_overtime_wlb_matrix(full_df))
    trace = fig.data[0]
    assert trace.xgap == 2
    assert trace.ygap == 2
    assert len(fig.layout.annotations) == 8
    for ann in fig.layout.annotations:
        assert ann.font.size is not None and ann.font.size >= 12


def test_workload_stress_drivers_monotonic_travel_order(full_df: pd.DataFrame) -> None:
    travel_df = compute_segment_summary(full_df, "Travel_Label", 45.0)
    fig = chart_workload_stress_drivers(travel_df)
    assert len(fig.data) >= 1
    for trace in fig.data:
        assert list(trace.x) == TRAVEL_ORDER


def test_burnout_tier_donut_labels_and_borders(full_df: pd.DataFrame) -> None:
    fig = chart_burnout_tier_donut(full_df)
    trace = fig.data[0]
    assert trace.textinfo == "label+percent+value"
    assert trace.textposition == "inside"
    assert str(trace.marker.line.color).upper() == "#0E1117"
    assert list(trace.labels) == BURNOUT_RISK_ORDER


def test_role_burnout_engagement_non_overlapping_positions(full_df: pd.DataFrame) -> None:
    role_df = compute_segment_summary(full_df, "JobRole", 45.0)
    fig = chart_role_burnout_engagement(role_df)
    trace = fig.data[0]
    texts = list(trace.text)
    assert len(texts) == 9
    tp = trace.textposition
    assert isinstance(tp, (list, tuple)) and len(tp) == 9
    assert all(isinstance(pos, str) and pos.strip() for pos in tp)
    lab_pos = tp[texts.index("Laboratory Technician")]
    sales_pos = tp[texts.index("Sales Executive")]
    assert lab_pos != sales_pos, (
        f"Closest role pair should have distinct textposition values, both got {lab_pos!r}"
    )


def _mapped_line_y1_and_label(
    y2_val: float,
    textpos: str,
    y1_max: float,
    y2_max: float,
) -> tuple[float, float]:
    """Map a secondary-axis point and its text label into primary y1 [0, 100] coordinates."""
    y1_eq = (float(y2_val) / max(y2_max, 1.0)) * y1_max
    if "top" in textpos:
        y1_lbl = y1_eq + 8.0
    elif "bottom" in textpos:
        y1_lbl = y1_eq - 8.0
    else:
        y1_lbl = y1_eq
    return y1_eq, y1_lbl


def test_dual_axis_charts_non_overlapping_bar_labels_and_y2_headroom(full_df: pd.DataFrame) -> None:
    threshold = 45.0
    fig_stress = chart_workload_stress_gradient(
        compute_segment_summary(full_df, "Workload_Stress_Indicator", threshold)
    )
    fig_lvl, fig_ten = chart_career_stage_trends(
        compute_segment_summary(full_df, "JobLevel", threshold),
        compute_segment_summary(full_df, "Tenure_Band", threshold),
    )
    fig_role_ten, fig_promo, _ = chart_stagnation_diagnostics(
        compute_segment_summary(full_df, "Role_Tenure_Band", threshold),
        compute_segment_summary(full_df, "Promotion_Gap_Band", threshold),
        compute_segment_summary(full_df, "Stagnation_Status", threshold),
    )
    fig_mgr, _, _, fig_inc = chart_secondary_context(
        compute_segment_summary(full_df, "Manager_Tenure_Band", threshold),
        compute_segment_summary(full_df, "Training_Band", threshold),
        compute_segment_summary(full_df, "Stock_Option_Label", threshold),
        compute_segment_summary(full_df, "Income_Quartile", threshold),
    )
    dual_axis_figs = {
        "chart_workload_stress_gradient": fig_stress,
        "fig_lvl": fig_lvl,
        "fig_ten": fig_ten,
        "fig_role_ten": fig_role_ten,
        "fig_promo": fig_promo,
        "fig_mgr": fig_mgr,
        "fig_inc": fig_inc,
    }
    for name, fig in dual_axis_figs.items():
        bars = [t for t in fig.data if isinstance(t, go.Bar)]
        scatters = [t for t in fig.data if isinstance(t, go.Scatter)]
        line_scatters = [
            t for t in scatters if "lines" in (getattr(t, "mode", None) or "") or t.yaxis == "y2"
        ]
        label_scatters = [t for t in scatters if getattr(t, "mode", None) == "text"]

        assert bars, f"{name} missing go.Bar trace"
        assert line_scatters, f"{name} missing secondary-axis line go.Scatter trace"

        y1_range = fig.layout.yaxis.range
        y2_range = fig.layout.yaxis2.range
        assert y1_range is not None and len(y1_range) == 2, f"{name} missing yaxis.range"
        assert y2_range is not None and len(y2_range) == 2, f"{name} missing yaxis2.range"
        y1_max = float(y1_range[1])
        y2_max = float(y2_range[1])

        y2_vals: list[float] = []
        for scatter in line_scatters:
            tp = scatter.textposition
            if isinstance(tp, (list, tuple)):
                assert len(tp) == len(scatter.y), f"{name} line scatter textposition length mismatch"
                assert all(isinstance(p, str) and p.strip() for p in tp), (
                    f"{name} line scatter contains empty textposition: {tp}"
                )
            else:
                assert isinstance(tp, str) and tp.strip(), (
                    f"{name} line scatter missing textposition: {tp!r}"
                )
            y2_vals.extend(float(v) for v in scatter.y if v is not None)

        if name == "fig_promo":
            assert not label_scatters, f"{name} should use grouped inside bar labels, not text scatter"
            assert {bar.name for bar in bars} == {"Engagement Index", "Stability Score"}
            for bar in bars:
                assert bar.textposition == "inside", f"{name} bar {bar.name!r} textposition={bar.textposition!r}"
                assert bar.insidetextanchor == "end", (
                    f"{name} bar {bar.name!r} insidetextanchor={bar.insidetextanchor!r}, expected 'end'"
                )
                for idx, raw_bar_y in enumerate(bar.y):
                    bar_lbl_y1 = max(4.0, float(raw_bar_y) - 4.0)
                    for line_tr in line_scatters:
                        tp = line_tr.textposition
                        pos = tp[idx] if isinstance(tp, (list, tuple)) else str(tp)
                        y1_eq, y1_lbl = _mapped_line_y1_and_label(
                            float(line_tr.y[idx]), pos, y1_max, y2_max
                        )
                        assert abs(bar_lbl_y1 - y1_eq) >= 10.0, (
                            f"{name} {bar.name}[{idx}] bar_lbl_y1={bar_lbl_y1:.2f} too close to "
                            f"line y1_eq={y1_eq:.2f}"
                        )
                        assert abs(bar_lbl_y1 - y1_lbl) >= 10.0, (
                            f"{name} {bar.name}[{idx}] bar_lbl_y1={bar_lbl_y1:.2f} too close to "
                            f"line label y1_lbl={y1_lbl:.2f}"
                        )
        else:
            assert len(bars) == 1, f"{name} expected 1 bar trace, got {len(bars)}"
            assert bars[0].textposition == "none", (
                f"{name} bar should delegate labels to mode='text' scatter, got textposition={bars[0].textposition!r}"
            )
            assert len(label_scatters) == 1, (
                f"{name} expected 1 mode='text' bar-label scatter trace, got {len(label_scatters)}"
            )
            lbl_tr = label_scatters[0]
            assert lbl_tr.yaxis in (None, "y"), f"{name} label scatter must sit on primary yaxis, got {lbl_tr.yaxis!r}"
            assert lbl_tr.textposition == "middle center"
            assert len(lbl_tr.y) == len(bars[0].y), f"{name} bar-label y length mismatch"
            assert len(lbl_tr.text) == len(bars[0].y), f"{name} bar-label text length mismatch"
            for idx, (bar_y, lbl_y, lbl_txt) in enumerate(
                zip(bars[0].y, lbl_tr.y, lbl_tr.text, strict=True)
            ):
                parsed = float(str(lbl_txt))
                assert abs(parsed - float(bar_y)) <= 0.1, (
                    f"{name}[{idx}] label text {lbl_txt!r} does not match bar y={bar_y}"
                )
                bar_lbl_y1 = float(lbl_y)
                for line_tr in line_scatters:
                    tp = line_tr.textposition
                    pos = tp[idx] if isinstance(tp, (list, tuple)) else str(tp)
                    y1_eq, y1_lbl = _mapped_line_y1_and_label(
                        float(line_tr.y[idx]), pos, y1_max, y2_max
                    )
                    assert abs(bar_lbl_y1 - y1_eq) >= 9.0, (
                        f"{name}[{idx}] bar_lbl_y1={bar_lbl_y1:.2f} too close to "
                        f"{line_tr.name} y1_eq={y1_eq:.2f}"
                    )
                    assert abs(bar_lbl_y1 - y1_lbl) >= 12.0, (
                        f"{name}[{idx}] bar_lbl_y1={bar_lbl_y1:.2f} too close to "
                        f"{line_tr.name} label y1_lbl={y1_lbl:.2f}"
                    )

        if y2_vals and max(y2_vals) > 0:
            assert float(y2_range[1]) >= 1.15 * max(y2_vals) - 1e-6, (
                f"{name} y2 max {y2_range[1]} < 1.15 * {max(y2_vals)}"
            )


def test_alert_gap_breakdown_legend_and_margin_guard(full_df: pd.DataFrame) -> None:
    flagged_df = build_flagged_employees_table(full_df, 45.0)
    fig = chart_alert_gap_breakdown(flagged_df)
    assert fig.layout.legend.orientation == "h"
    assert fig.layout.legend.x == 0.0
    assert fig.layout.legend.xanchor == "left"
    assert fig.layout.legend.y is not None and fig.layout.legend.y >= 1.0
    assert fig.layout.height is not None and fig.layout.height >= 420
    assert fig.layout.margin.t is not None and fig.layout.margin.t >= 115


def test_wcag_aa_contrast_audit_passes(full_df: pd.DataFrame) -> None:
    results = audit_wcag_contrast(full_df)
    failures = [r for r in results if not r["pass_aa"]]
    assert not failures, f"WCAG 2.2 AA contrast failures: {failures}"
    assert PALETTE["teal"].upper() == "#2DD4BF"
    assert BURNOUT_COLORS["Low"].upper() == "#2DD4BF"


if __name__ == "__main__":
    dataset, _ = load_and_prepare_dataset()
    enriched = enrich_diagnostic_metrics(dataset)
    report = audit_wcag_contrast(enriched)
    for item in report:
        print(item)
    if all(bool(r["pass_aa"]) for r in report):
        print("PASS (>= 4.5:1 text, >= 3.0:1 UI)")
    else:
        raise SystemExit("FAIL: One or more tokens/cells failed WCAG 2.2 AA contrast.")
