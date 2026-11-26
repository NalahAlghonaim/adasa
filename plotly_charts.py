import plotly.graph_objects as go
from plotly.subplots import make_subplots

from chart_style import CHART_THEMES


def build_comparison_chart(growth, drawdowns, amount, mode="light"):
    theme = CHART_THEMES[mode]
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.16,
        subplot_titles=(f"Growth of £{amount:,.2f} in each investment",
                        "Decline from previous peak"),
    )
    for index, symbol in enumerate(growth.columns):
        portfolio = symbol == "Portfolio"
        line = dict(
            color=theme["text"] if portfolio else theme["lines"][index % len(theme["lines"])],
            dash="dot" if portfolio else ("solid" if index % 2 == 0 else "dash"),
            width=3 if portfolio else 2,
        )
        fig.add_trace(go.Scatter(
            x=growth.index, y=growth[symbol], name=symbol,
            mode="lines", line=line, legendgroup=symbol,
            hovertemplate="£%{y:,.2f}<extra>%{fullData.name}</extra>",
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
    fig.update_yaxes(title_text="Value (£)", tickprefix="£", row=1, col=1)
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
                        str(growth.index[-1]), len(growth), amount)),
        paper_bgcolor=theme["background"], plot_bgcolor=theme["background"],
        font=dict(color=theme["text"], size=13),
        margin=dict(l=65, r=20, t=80, b=45),
        legend=dict(orientation="h", y=1.12, x=0,
                    groupclick="togglegroup", bgcolor=theme["background"]),
        modebar=dict(bgcolor=theme["background"], color=theme["reference"],
                     activecolor=theme["text"]),
    )
    return fig


def build_return_distribution(returns, mode="light"):
    theme = CHART_THEMES[mode]
    fig = go.Figure()
    for index, symbol in enumerate(returns.columns):
        color = theme["text"] if symbol == "Portfolio" else theme["lines"][index % 2]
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
    return fig


def build_contribution_chart(values, invested, mode="light"):
    theme = CHART_THEMES[mode]
    fig = go.Figure()
    for index, symbol in enumerate(values.columns):
        portfolio = symbol == "Portfolio"
        fig.add_trace(go.Scatter(
            x=values.index, y=values[symbol], name=symbol, mode="lines",
            line=dict(color=theme["text"] if portfolio else theme["lines"][index % 2],
                      dash="dot" if portfolio else ("solid" if index % 2 == 0 else "dash")),
            hovertemplate="£%{y:,.2f}<extra>%{fullData.name}</extra>",
        ))
    fig.add_trace(go.Scatter(
        x=invested.index, y=invested, name="Money invested", mode="lines",
        line=dict(color=theme["reference"], dash="dashdot", shape="hv"),
        hovertemplate="£%{y:,.2f}<extra>Money invested</extra>",
    ))
    fig.update_layout(
        template="none", height=420, hovermode="x unified",
        paper_bgcolor=theme["background"], plot_bgcolor=theme["background"],
        font=dict(color=theme["text"]), margin=dict(l=60, r=20, t=50, b=45),
        legend=dict(orientation="h", y=1.15),
        xaxis=dict(title="Date", gridcolor=theme["grid"]),
        yaxis=dict(title="Value (£)", tickprefix="£", gridcolor=theme["grid"]),
    )
    return fig
