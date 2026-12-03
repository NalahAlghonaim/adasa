"""Movement for the page. All of it is switched off for people who ask their device to reduce motion."""
from html import escape

import streamlit as st

from chart_style import CHART_THEMES

# One wave, 600 pixels wide, repeated across the bottom of the banner.
WAVE = ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 46'%3E"
        "%3Cpath d='M0 24 Q150 0 300 24 T600 24 V46 H0 Z'/%3E%3C/svg%3E\")")


def motion_styles(mode):
    theme = CHART_THEMES[mode]
    st.html(f"""<style>
    .adasa-hero {{
        position: relative; overflow: hidden; border-radius: 18px; padding: 1.2rem 1.6rem 3rem;
        background: linear-gradient(120deg, {theme['panel']}, {theme['up_background']}, {theme['panel']});
        background-size: 220% 220%; border: 1px solid {theme['border']};
    }}
    .adasa-hero h1 {{margin: 0; padding: 0; font-size: 1.8rem; color: {theme['text']};}}
    .adasa-hero p {{margin: .35rem 0 0; color: {theme['text']};}}
    .adasa-wave {{
        position: absolute; left: 0; right: -600px; bottom: 0; height: 46px; background: {theme['lines'][0]};
        -webkit-mask: {WAVE} repeat-x 0 0 / 600px 46px; mask: {WAVE} repeat-x 0 0 / 600px 46px;
    }}
    .adasa-wave.back {{opacity: .16;}}
    .adasa-wave.front {{opacity: .26;}}
    .st-key-sections {{
        background: {theme['panel']}; border: 1px solid {theme['border']};
        border-radius: 999px; padding: .3rem; width: fit-content;
    }}
    .st-key-sections a {{border-radius: 999px; padding: .5rem 1.1rem; background: transparent;}}
    .st-key-sections a p, .st-key-sections a span {{color: {theme['text']};}}
    .st-key-section_open a {{background: {theme['up_background']};}}
    .adasa-ticker {{
        overflow: hidden; white-space: nowrap; border-block: 1px solid {theme['border']}; padding: .55rem 0;
    }}
    .adasa-ticker div {{display: inline-block;}}
    .adasa-ticker span {{margin-right: 3rem; color: {theme['text']};}}
    .adasa-ticker .up {{color: {theme['up']};}}
    .adasa-ticker .down {{color: {theme['down']};}}
    .adasa-split {{display: flex; height: 14px; border-radius: 999px; overflow: hidden;
                   background: {theme['border']};}}
    .adasa-split div {{background: {theme['lines'][0]}; height: 100%;}}
    @media (max-width: 700px) {{
        .adasa-hero {{padding: 1.1rem 1.1rem 3rem;}}
        .st-key-sections {{border-radius: 18px;}}
        .st-key-sections a {{padding: .45rem .7rem;}}
    }}
    @media (prefers-reduced-motion: no-preference) {{
        .stApp, [data-testid="stSidebar"], [data-testid="stMetric"] {{
            transition: background .4s ease, color .4s ease, transform .2s ease, box-shadow .2s ease;
        }}
        .adasa-hero {{animation: adasa-drift 14s ease infinite;}}
        .adasa-wave.back {{animation: adasa-wave 14s linear infinite;}}
        .adasa-wave.front {{animation: adasa-wave 8s linear infinite reverse;}}
        .adasa-ticker div {{animation: adasa-slide 30s linear infinite;}}
        .adasa-ticker:hover div {{animation-play-state: paused;}}
        .adasa-split div {{transition: width .6s ease;}}
        .st-key-sections a {{transition: background .25s ease, transform .2s ease;}}
        .st-key-sections a:hover {{transform: translateY(-1px);}}
        [data-testid="stMetric"] {{animation: adasa-rise .6s ease backwards;}}
        [data-testid="stMetric"]:hover {{transform: translateY(-4px); box-shadow: 0 10px 24px rgba(0, 0, 0, .14);}}
        [data-testid="stColumn"]:nth-child(2) [data-testid="stMetric"] {{animation-delay: .08s;}}
        [data-testid="stColumn"]:nth-child(3) [data-testid="stMetric"] {{animation-delay: .16s;}}
        [data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"] {{animation-delay: .24s;}}
        [data-testid="stColumn"]:nth-child(n+5) [data-testid="stMetric"] {{animation-delay: .32s;}}
        .stPlotlyChart .scatterlayer {{animation: adasa-draw 1.4s ease-out backwards;}}
        .stPlotlyChart .barlayer {{animation: adasa-fade 1s ease-out backwards;}}
        .stApp button:active {{transform: scale(.97);}}
        @supports (animation-timeline: view()) {{
            [data-testid="stExpander"], [data-testid="stTable"] {{
                animation: adasa-rise linear backwards;
                animation-timeline: view(); animation-range: entry 0% entry 60px;
            }}
        }}
    }}
    @keyframes adasa-drift {{50% {{background-position: 100% 50%;}}}}
    @keyframes adasa-wave {{to {{transform: translateX(-600px);}}}}
    @keyframes adasa-slide {{to {{transform: translateX(-50%);}}}}
    @keyframes adasa-rise {{from {{opacity: 0; transform: translateY(16px);}}}}
    @keyframes adasa-fade {{from {{opacity: 0;}}}}
    @keyframes adasa-draw {{from {{clip-path: inset(0 100% 0 0);}} to {{clip-path: inset(0 0 0 0);}}}}
    </style>""")


def hero(title, text):
    st.html(f'<div class="adasa-hero"><h1>{escape(title)}</h1><p>{escape(text)}</p>'
            '<div class="adasa-wave back"></div><div class="adasa-wave front"></div></div>')


def ticker(symbols, metrics):
    """A moving strip with each investment's return. The cards below show the same numbers."""
    items = ""
    for symbol in symbols:
        value = metrics[symbol]["period_return"]
        items += f'<span>{escape(symbol)} <b class="{"up" if value >= 0 else "down"}">{value:+.2%}</b></span>'
    # Two identical halves, so the strip can loop. Repeated to fill wide screens.
    half = items * (24 // len(symbols))
    st.html(f'<div class="adasa-ticker" aria-hidden="true"><div>{half}{half}</div></div>')


def split_bar(share):
    """Show how much of the balance was paid in."""
    st.html(f'<div class="adasa-split" aria-hidden="true"><div style="width: {share:.1%}"></div></div>')


def count_up():
    """Make money and percentage cards count to their new value when it changes."""
    st.html("""<script>
    if (!window.adasaCountUp && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
        window.adasaCountUp = true;
        const states = new WeakMap();
        const textNode = card => document.createTreeWalker(card, NodeFilter.SHOW_TEXT).nextNode();

        function check(card) {
            const node = textNode(card);
            const state = states.get(card) || {value: 0, text: null};
            // Our own frames also trigger the observer, so skip text we wrote ourselves.
            if (!node || node.nodeValue === state.text) return;
            const final = node.nodeValue;
            const match = final.match(/-?[\\d,]+\\.\\d+/);
            if (!match) return;
            cancelAnimationFrame(state.frame);
            states.set(card, state);
            const from = state.value, to = Number(match[0].replaceAll(",", ""));
            const digits = match[0].split(".")[1].length, begin = performance.now();

            function step(now) {
                const done = Math.min(Math.max(now - begin, 0) / 700, 1);
                state.value = done === 1 ? to : from + (to - from) * (1 - (1 - done) ** 3);
                state.text = done === 1 ? final : final.replace(match[0], () => state.value.toLocaleString(
                    "en-GB", {minimumFractionDigits: digits, maximumFractionDigits: digits}));
                node.nodeValue = state.text;
                if (done < 1) state.frame = requestAnimationFrame(step);
            }
            state.text = final;
            state.frame = requestAnimationFrame(step);
        }
        const checkAll = () => document.querySelectorAll('[data-testid="stMetricValue"]').forEach(check);
        new MutationObserver(checkAll).observe(document.body, {childList: true, characterData: true, subtree: true});
        checkAll();
    }
    </script>""", unsafe_allow_javascript=True)
