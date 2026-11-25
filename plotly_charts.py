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
        line = dict(color=theme["lines"][index % len(theme["lines"])],
                    dash="solid" if index % 2 == 0 else "dash", width=2)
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
