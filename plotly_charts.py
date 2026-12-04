import plotly.graph_objects as go
from plotly.subplots import make_subplots

from chart_style import CHART_THEMES
from currency import currency_prefix


DASHES = ["solid", "dash", "dashdot", "longdash", "longdashdot"]


def line_dash(index, points):
    """Dashes look messy with many points, so long periods use solid lines."""
    return "solid" if points > 800 else DASHES[index % len(DASHES)]


def line_colour(theme, index, portfolio=False):
    """The portfolio uses the text colour so it stands out from the investments."""
    return theme["text"] if portfolio else theme["lines"][index % len(theme["lines"])]


def build_comparison_chart(growth, drawdowns, amount, mode="light", currency="GBP"):
    prefix = currency_prefix(currency)
    theme = CHART_THEMES[mode]
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.16,
        subplot_titles=(f"Growth of {prefix}{amount:,.2f}",
                        "Decline from previous peak"),
    )
    for index, symbol in enumerate(growth.columns):
        portfolio = symbol == "Portfolio"
        line = dict(
            color=line_colour(theme, index, portfolio),
            dash="dot" if portfolio else line_dash(index, len(growth)),
            width=3 if portfolio else 2,
        )
        fig.add_trace(go.Scatter(
            x=growth.index, y=growth[symbol], name=symbol,
            mode="lines", line=line, legendgroup=symbol,
            hovertemplate=prefix + "%{y:,.2f}<extra>%{fullData.name}</extra>",
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=drawdowns.index, y=drawdowns[symbol], name=symbol,
            mode="lines", line=line, legendgroup=symbol, showlegend=False,
            hovertemplate="%{y:.2%}<extra>%{fullData.name}</extra>",
        ), row=2, col=1)

    fig.add_hline(y=amount, line_color=theme["reference"],
                  line_dash="dot", row=1, col=1)
    fig.add_hline(y=0, line_color=theme["reference"],
                  line_dash="dot", row=2, col=1)
    fig.update_yaxes(title_text=f"Value ({currency})", tickprefix=prefix, row=1, col=1)
    fig.update_yaxes(title_text="Drawdown", tickformat=".1%", row=2, col=1)
    fig.update_xaxes(title_text="Date", row=2, col=1)
    fig.update_xaxes(
        gridcolor=theme["grid"], linecolor=theme["border"],
        hoverformat="%d %b %Y", showspikes=True, spikemode="across",
        spikesnap="cursor", spikecolor=theme["reference"], spikethickness=1,
    )
    fig.update_yaxes(gridcolor=theme["grid"], linecolor=theme["border"],
                     zeroline=False)
    fig.update_layout(
        template="none", height=620, autosize=True,
        hovermode="x unified", hoversubplots="axis", dragmode="zoom",
        hoverlabel=dict(bgcolor=theme["panel"], bordercolor=theme["border"],
                        font=dict(color=theme["text"])),
        uirevision=str((tuple(growth.columns), str(growth.index[0]),
                        str(growth.index[-1]), len(growth), amount, currency)),
        paper_bgcolor=theme["background"], plot_bgcolor=theme["background"],
        font=dict(color=theme["text"], size=13),
        margin=dict(l=65, r=20, t=50, b=45),
        legend=dict(orientation="h", y=-0.16, yanchor="top", x=0,
                    groupclick="togglegroup", bgcolor=theme["background"]),
        modebar=dict(bgcolor=theme["background"], color=theme["reference"],
                     activecolor=theme["text"]),
    )
    fig.update_yaxes(automargin=True, title_standoff=10)
    return fig


def build_return_distribution(returns, mode="light"):
    theme = CHART_THEMES[mode]
    fig = go.Figure()
    for index, symbol in enumerate(returns.columns):
        color = line_colour(theme, index, symbol == "Portfolio")
        fig.add_trace(go.Histogram(
            x=returns[symbol], name=symbol, histnorm="percent", nbinsx=30,
            bingroup="returns", opacity=0.55, marker_color=color,
            hovertemplate="Daily return: %{x:.2%}<br>Days: %{y:.1f}%<extra>%{fullData.name}</extra>",
        ))
    fig.update_layout(
        template="none", barmode="overlay", height=330,
        paper_bgcolor=theme["background"], plot_bgcolor=theme["background"],
        font=dict(color=theme["text"]),
        margin=dict(l=60, r=20, t=30, b=45),
        legend=dict(orientation="h", y=1.15),
        xaxis=dict(title="Daily return", tickformat=".1%", gridcolor=theme["grid"]),
        yaxis=dict(title="Share of trading days", ticksuffix="%", gridcolor=theme["grid"]),
    )
    fig.update_yaxes(automargin=True, title_standoff=10)
    return fig


def build_contribution_chart(values, invested, mode="light", currency="GBP"):
    prefix = currency_prefix(currency)
    theme = CHART_THEMES[mode]
    fig = go.Figure()
    for index, symbol in enumerate(values.columns):
        portfolio = symbol == "Portfolio"
        fig.add_trace(go.Scatter(
            x=values.index, y=values[symbol], name=symbol, mode="lines",
            line=dict(color=line_colour(theme, index, portfolio),
                      dash="dot" if portfolio else line_dash(index, len(values))),
            hovertemplate=prefix + "%{y:,.2f}<extra>%{fullData.name}</extra>",
        ))
    fig.add_trace(go.Scatter(
        x=invested.index, y=invested, name="Money invested", mode="lines",
        line=dict(color=theme["reference"], dash="dashdot", shape="hv"),
        hovertemplate=prefix + "%{y:,.2f}<extra>Money invested</extra>",
    ))
    fig.update_layout(
        template="none", height=420, hovermode="x unified",
        paper_bgcolor=theme["background"], plot_bgcolor=theme["background"],
        font=dict(color=theme["text"]), margin=dict(l=60, r=20, t=50, b=45),
        legend=dict(orientation="h", y=1.15),
        xaxis=dict(title="Date", gridcolor=theme["grid"]),
        yaxis=dict(title=f"Value ({currency})", tickprefix=prefix, gridcolor=theme["grid"]),
    )
    fig.update_yaxes(automargin=True, title_standoff=10)
    return fig


def build_rolling_chart(rolling, mode="light"):
    theme = CHART_THEMES[mode]
    fig = go.Figure()
    for index, symbol in enumerate(rolling.columns):
        portfolio = symbol == "Portfolio"
        fig.add_trace(go.Scatter(
            x=rolling.index, y=rolling[symbol], name=symbol, mode="lines",
            line=dict(color=line_colour(theme, index, portfolio),
                      dash="dot" if portfolio else line_dash(index, len(rolling))),
            hovertemplate="%{y:+.2%}<extra>%{fullData.name}</extra>",
        ))
    fig.add_hline(y=0, line_color=theme["reference"])
    fig.update_layout(
        template="none", height=350, hovermode="x unified",
        paper_bgcolor=theme["background"], plot_bgcolor=theme["background"],
        font=dict(color=theme["text"]), margin=dict(l=60, r=20, t=40, b=45),
        legend=dict(orientation="h", y=1.15),
        xaxis=dict(gridcolor=theme["grid"]),
        yaxis=dict(title="Return over one year", tickformat=".0%", gridcolor=theme["grid"]),
    )
    fig.update_yaxes(automargin=True, title_standoff=10)
    return fig


def build_monthly_chart(returns, mode="light"):
    theme = CHART_THEMES[mode]
    labels = returns.index.strftime("%b %Y")
    fig = go.Figure(go.Bar(
        x=labels, y=returns,
        marker_color=[theme["lines"][0] if value >= 0 else theme["lines"][1]
                      for value in returns],
        marker_pattern_shape=["" if value >= 0 else "/" for value in returns],
        hovertemplate="%{x}<br>%{y:+.2%}<extra></extra>",
    ))
    fig.add_hline(y=0, line_color=theme["reference"])
    fig.update_layout(
        template="none", height=350, showlegend=False,
        paper_bgcolor=theme["background"], plot_bgcolor=theme["background"],
        font=dict(color=theme["text"]), margin=dict(l=55, r=20, t=20, b=65),
        xaxis=dict(title=None, tickangle=-45, nticks=12),
        yaxis=dict(title="Monthly return", tickformat=".0%", gridcolor=theme["grid"]),
    )
    fig.update_yaxes(automargin=True, title_standoff=10)
    return fig
