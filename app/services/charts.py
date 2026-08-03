from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime

import plotly.graph_objects as go
import plotly.io as pio

from app.services.analytics import normalize_series, safe_pct_change

COLORS = {
    "green": "#6fa889",
    "red": "#c2777f",
    "blue": "#6b9fd0",
    "amber": "#bca36a",
    "muted": "#7b838f",
    "grid": "rgba(176, 184, 194, 0.10)",
    "paper": "rgba(0,0,0,0)",
}


def _base_layout(fig: go.Figure, height: int = 330) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={"l": 52, "r": 16, "t": 16, "b": 36},
        paper_bgcolor=COLORS["paper"],
        plot_bgcolor=COLORS["paper"],
        font={"family": "Inter, ui-sans-serif, system-ui", "color": "#9aa1aa", "size": 10},
        hoverlabel={"bgcolor": "#171a1f", "bordercolor": "#343940", "font_color": "#f1f3f5"},
        hovermode="x unified",
        legend={"orientation": "h", "x": 0, "y": 1.06, "font": {"size": 10}},
        xaxis={"gridcolor": "rgba(0,0,0,0)", "zeroline": False, "showline": False},
        yaxis={"gridcolor": COLORS["grid"], "zeroline": False, "showline": False},
    )
    return fig


def to_spec(fig: go.Figure) -> dict[str, object]:
    return json.loads(pio.to_json(fig, validate=True, pretty=False))


def performance_chart(
    portfolio_history: Sequence[dict[str, float | str]],
    benchmark_history: Sequence[dict[str, float | str]],
) -> dict[str, object]:
    portfolio = normalize_series(portfolio_history)
    benchmark = normalize_series(benchmark_history)
    portfolio_map = {str(point["date"]): float(point["value"]) for point in portfolio}
    benchmark_map = {str(point["date"]): float(point["value"]) for point in benchmark}
    common_dates = sorted(set(portfolio_map) & set(benchmark_map))
    portfolio_values = [portfolio_map[date] for date in common_dates]
    benchmark_values = [benchmark_map[date] for date in common_dates]
    weekly_returns = [0.0]
    for index in range(1, len(portfolio_values)):
        lookback = max(0, index - 5)
        weekly_returns.append(safe_pct_change(portfolio_values[index], portfolio_values[lookback]))
    customdata = list(zip(benchmark_values, weekly_returns, strict=False))
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=common_dates,
            y=portfolio_values,
            customdata=customdata,
            name="Strategy",
            mode="lines",
            line={"color": COLORS["blue"], "width": 2.2, "shape": "linear"},
            hovertemplate=(
                "Date %{x}<br>Strategy %{y:.2f}<br>Benchmark %{customdata[0]:.2f}"
                "<br>Weekly return %{customdata[1]:+.2f}%<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=common_dates,
            y=benchmark_values,
            name="Benchmark · S&P 500",
            mode="lines",
            line={"color": "#8a919b", "width": 1.5, "dash": "dash", "shape": "linear"},
            hovertemplate="Benchmark %{y:.2f}<extra></extra>",
        )
    )
    fig.update_yaxes(title="Growth of 100", ticksuffix="")
    return to_spec(_base_layout(fig, 430))


def drawdown_chart(history: Sequence[dict[str, float | str]]) -> dict[str, object]:
    normalized = normalize_series(history)
    peak = 0.0
    drawdowns: list[float] = []
    for point in normalized:
        value = float(point["value"])
        peak = max(peak, value)
        drawdowns.append((value / peak - 1) * 100 if peak else 0.0)
    fig = go.Figure(
        go.Scatter(
            x=[point["date"] for point in normalized],
            y=drawdowns,
            name="Drawdown",
            mode="lines",
            line={"color": COLORS["red"], "width": 1.6, "shape": "linear"},
            fill="tozeroy",
            fillcolor="rgba(194,119,127,0.10)",
            hovertemplate="%{x}<br>Drawdown %{y:.2f}%<extra></extra>",
        )
    )
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    return to_spec(_base_layout(fig, 250))


def weekly_return_heatmap(history: Sequence[dict[str, float | str]]) -> dict[str, object]:
    weekly: dict[tuple[int, int], tuple[str, float]] = {}
    for point in history:
        parsed = datetime.fromisoformat(str(point["date"]).replace("Z", "+00:00"))
        year, week, _ = parsed.isocalendar()
        weekly[(year, week)] = (parsed.date().isoformat(), float(point["close"]))
    ordered = [weekly[key] for key in sorted(weekly)][-53:]
    returns: list[tuple[str, float]] = []
    for index in range(1, len(ordered)):
        returns.append(
            (ordered[index][0], safe_pct_change(ordered[index][1], ordered[index - 1][1]))
        )
    returns = returns[-52:]
    z = [[None for _ in range(13)] for _ in range(4)]
    custom = [["" for _ in range(13)] for _ in range(4)]
    for index, (date_value, return_value) in enumerate(returns):
        row, column = divmod(index, 13)
        z[row][column] = round(return_value, 3)
        custom[row][column] = date_value
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=[f"W{week}" for week in range(1, 14)],
            y=["Q1", "Q2", "Q3", "Q4"],
            customdata=custom,
            zmid=0,
            colorscale=[[0, "#6d3f46"], [0.5, "#24282e"], [1, "#466c58"]],
            colorbar={"title": "%", "thickness": 8, "len": 0.72, "outlinewidth": 0},
            hovertemplate="Week ending %{customdata}<br>Return %{z:+.2f}%<extra></extra>",
        )
    )
    fig.update_layout(hovermode="closest")
    return to_spec(_base_layout(fig, 250))


def allocation_chart(positions: Sequence[dict[str, object]]) -> dict[str, object]:
    labels = [str(position["ticker"]) for position in positions] or ["Unallocated"]
    values = [float(position["market_value"]) for position in positions] or [1.0]
    palette = ["#6b9fd0", "#567b9e", "#7791a8", "#485d70", "#8ba4bb", "#3d4d5b", "#a4b3c0"]
    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.68,
            marker={"colors": palette[: len(labels)], "line": {"color": "#15181c", "width": 1}},
            textinfo="label+percent",
            textfont={"size": 10},
            hovertemplate="%{label}<br>$%{value:,.2f}<br>%{percent}<extra></extra>",
        )
    )
    fig.update_layout(showlegend=False)
    return to_spec(_base_layout(fig, 305))


def projection_chart(points: Sequence[dict[str, float | int]]) -> dict[str, object]:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=[point["year"] for point in points],
            y=[point["contributions"] for point in points],
            name="Contributions",
            marker_color="rgba(138,145,155,0.45)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[point["year"] for point in points],
            y=[point["projected_value"] for point in points],
            name="Illustrative value",
            line={"color": COLORS["blue"], "width": 2.0, "shape": "linear"},
            mode="lines+markers",
        )
    )
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    fig.update_xaxes(title="Year")
    return to_spec(_base_layout(fig, 330))


def yearly_scorecard_chart(rows: Sequence[dict[str, object]]) -> dict[str, object]:
    years = [str(row["year"]) for row in rows]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=years,
            y=[float(row["portfolio_return_pct"]) for row in rows],
            name="Portfolio",
            marker_color=COLORS["blue"],
        )
    )
    fig.add_trace(
        go.Bar(
            x=years,
            y=[float(row["benchmark_return_pct"]) for row in rows],
            name="S&P 500",
            marker_color="rgba(138,145,155,0.68)",
        )
    )
    fig.add_hline(y=0, line_color="rgba(255,255,255,0.18)", line_width=1)
    fig.update_layout(barmode="group")
    fig.update_yaxes(ticksuffix="%")
    return to_spec(_base_layout(fig, 320))
