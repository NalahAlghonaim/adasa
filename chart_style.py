CHART_THEMES = {
    "light": {
        "background": "#F5F4EE", "panel": "#FAFAF5",
        "text": "#293C32", "border": "#B5BFB4",
        "grid": "#CDD5CA", "reference": "#788578",
        "lines": ["#355E48", "#7B9463", "#A8643C", "#4F6D8A", "#7A5A7E"],
        "up": "#2F6B45", "up_background": "#E2EEE4",
        "down": "#9A3D3D", "down_background": "#F5E2DF",
    },
    "dark": {
        "background": "#17212C", "panel": "#1D2B39",
        "text": "#DEE6EF", "border": "#526477",
        "grid": "#405267", "reference": "#8799AD",
        "lines": ["#8FB8DE", "#E0B36A", "#9CC9A1", "#E59A8C", "#B7A6D9"],
        "up": "#9BD3AE", "up_background": "#23402F",
        "down": "#F0A6A6", "down_background": "#4A2A2E",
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
