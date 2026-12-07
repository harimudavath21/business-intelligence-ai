"""Interactive Plotly chart builders with consistent SaaS visual hierarchy."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from app.config import PLOTLY_PALETTE


def _style_fig(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=28, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.20)")
    return fig


def line_trend_chart(
    df: pd.DataFrame,
    x: str,
    y: str | list[str],
    y_title: str = "Amount",
    height: int = 350,
) -> go.Figure:
    fig = px.line(
        df,
        x=x,
        y=y,
        color_discrete_sequence=PLOTLY_PALETTE,
        markers=len(df) <= 45,
    )
    fig.update_layout(xaxis_title="", yaxis_title=y_title)
    return _style_fig(fig, height=height)


def bar_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    color: str | None = None,
    horizontal: bool = False,
    y_title: str = "",
    height: int = 350,
) -> go.Figure:
    if horizontal:
        fig = px.bar(
            df,
            x=y,
            y=x,
            color=color,
            orientation="h",
            color_discrete_sequence=PLOTLY_PALETTE,
        )
        fig.update_layout(xaxis_title=y_title, yaxis_title="")
    else:
        fig = px.bar(
            df,
            x=x,
            y=y,
            color=color,
            color_discrete_sequence=PLOTLY_PALETTE,
        )
        fig.update_layout(xaxis_title="", yaxis_title=y_title)
    return _style_fig(fig, height=height)


def donut_chart(
    df: pd.DataFrame,
    names: str,
    values: str,
    height: int = 350,
) -> go.Figure:
    fig = px.pie(
        df,
        names=names,
        values=values,
        hole=0.52,
        color_discrete_sequence=PLOTLY_PALETTE,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    return _style_fig(fig, height=height)


def forecast_with_intervals_chart(
    hist_df: pd.DataFrame,
    fc_df: pd.DataFrame,
    currency_sym: str = "$",
    height: int = 410,
) -> go.Figure:
    """Plot historical daily revenue alongside predicted revenue and 80% prediction interval."""
    fig = go.Figure()

    if not hist_df.empty:
        fig.add_trace(
            go.Scatter(
                x=hist_df["date"],
                y=hist_df["revenue"],
                name="Historical revenue",
                mode="lines",
                line=dict(color="#1D4ED8", width=2.2),
            )
        )

    if not fc_df.empty:
        # Upper/Lower interval band
        fig.add_trace(
            go.Scatter(
                x=fc_df["date"],
                y=fc_df["upper_bound"],
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=fc_df["date"],
                y=fc_df["lower_bound"],
                mode="lines",
                line=dict(width=0),
                fill="tonexty",
                fillcolor="rgba(13, 148, 136, 0.18)",
                name="80% prediction interval",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=fc_df["date"],
                y=fc_df["predicted_revenue"],
                name="Predicted revenue",
                mode="lines+markers",
                line=dict(color="#0D9488", width=2.6, dash="dash"),
                marker=dict(size=5),
            )
        )

    fig.update_layout(
        yaxis_title=f"Revenue ({currency_sym})",
        xaxis_title="Date",
    )
    return _style_fig(fig, height=height)
