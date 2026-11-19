CHART_THEMES = {
    "light": {
        "background": "#F5F4EE", "panel": "#FAFAF5",
        "text": "#293C32", "border": "#B5BFB4",
        "grid": "#CDD5CA", "reference": "#788578",
        "lines": ["#355E48", "#7B9463"],
    },
    "dark": {
        "background": "#17212C", "panel": "#1D2B39",
        "text": "#DEE6EF", "border": "#526477",
        "grid": "#405267", "reference": "#8799AD",
        "lines": ["#91B5D5", "#5F87AB"],
    },
}

def style_chart(fig, axes, mode):
    theme = CHART_THEMES[mode]
    fig.set_facecolor(theme["background"])

    for ax in axes:
        ax.set_facecolor(theme["panel"])
        ax.tick_params(colors=theme["text"])
        ax.xaxis.label.set_color(theme["text"])
        ax.yaxis.label.set_color(theme["text"])
        ax.title.set_color(theme["text"])
        ax.grid(color=theme["grid"], alpha=0.4)
        for spine in ax.spines.values():
            spine.set_color(theme["border"])
        legend = ax.get_legend()
        if legend is not None:
            legend.get_frame().set_facecolor(theme["panel"])
            legend.get_frame().set_edgecolor(theme["border"])
            for text in legend.get_texts():
                text.set_color(theme["text"])

    for text in fig.texts:
        text.set_color(theme["text"])
