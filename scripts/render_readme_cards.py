#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Design: "Three Worlds", matched to the monochrome terminal + paper/ink aesthetic.

Every card is a standalone SVG shown through <img>, so it can only use what GitHub
allows there: inline CSS animations, SMIL and fonts embedded as data URIs (no JS,
no external requests). Fonts are subset WOFFs in fonts/ (SIL OFL).

Live numbers come from data/contributions.json (fetch_contributions.py) and
public GitHub profile/repo metadata for GauriG05.

Run by .github/workflows/update-profile-art.yml after fetch_contributions.py.
"""
import base64
import datetime
import json
import math
import os
import random
import re
from collections import deque
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "cards")
FONTS = os.path.join(ROOT, "fonts")
PORTRAIT = os.path.join(ROOT, "gauri-ascii.svg")

# ---- profile defaults (overridden live from GitHub API when reachable) -------
USERNAME = os.environ.get("GH_PROFILE_USER", "GauriG05")
DEFAULT_PROJECTS = 5
WORKFLOW_COUNT = 5

# ---- brand tokens -----------------------------------------------------------
PAPER = "#f3f3f1"
PAPER_DEEP = "#e2e2de"
INK = "#111111"
INK_SOFT = "#3a3a3c"
MUTED = "#6e6e73"
RULE = "#dcdcd7"
TECH = "#2f55ff"
STUDIO = "#ef3b2d"
LEARN = "#ffc81a"
W = 880  # full card width, GitHub's README column at 100%

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.live{animation:pulse 1.6s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
@media (prefers-reduced-motion: reduce){.r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.rg{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg,#fish{display:none}}
"""


def font_face(keys):
    out = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        b64 = base64.b64encode(open(os.path.join(FONTS, fn), "rb").read()).decode()
        out.append(
            f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


GAP = 12          # gap between cards, baked into the SVGs (GitHub's own spacing is uneven)
BOTTOM = 12       # bottom padding per row, matching GAP
COL = W / 3       # each card in a row of three is exactly a third of the column


def svg(w, h, body, fonts, label, extra_css="", left=0, right=0, bottom=BOTTOM):
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile exactly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_face(fonts) + BASE_CSS + extra_css
    if os.environ.get("STATIC"):  # preview: show every animation at its end state
        css += ".r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg,#fish{display:none}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"wrote cards/{name} ({len(content) // 1024} KB)")


def d(s):  # animation delay attribute
    return f'style="animation-delay:{s:.2f}s"'


def wrap(text, n):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )


# ---- 1 · hero -----------------------------------------------------------------
def hero():
    h = 420
    src = open(PORTRAIT, encoding="utf-8").read()
    rows = re.findall(r'<text xml:space="preserve"[^>]*\by="([\d.]+)"[^>]*>(.*?)</text>', src, re.S)
    n = len(rows)
    portrait = []
    for i, (y, txt) in enumerate(rows):
        # rows "print" top to bottom like a slow terminal
        portrait.append(
            f'<text class="f" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
            f'xml:space="preserve" x="20" y="{y}" fill="{INK}" font-size="7.2" '
            f'textLength="800" lengthAdjust="spacing">{txt}</text>'
        )
    s = 0.41
    body = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{INK}"/><stop offset=".42" stop-color="{INK}"/>
    <stop offset=".5" stop-color="{TECH}"/><stop offset=".58" stop-color="{INK}"/>
    <stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="7s" begin="1.6s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="f" {d(0)}>
  <rect class="live" x="48" y="49" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="66" y="57" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">AI ENGINEER / GEN AI ENGINEER</text>
</g>
<text class="r" {d(0.15)} x="44" y="190" font-family="{SERIF}" font-size="116" letter-spacing="-2.5" fill="{INK}">Gauri</text>
<text class="r" {d(0.3)} x="44" y="290" font-family="{SERIF}" font-style="italic" font-size="116" letter-spacing="-2.5" fill="url(#shine)">Gaikwad</text>
<g class="r" {d(0.55)}>
  {text_lines(48, 338, ["I build agentic RAG systems, conversational", "AI agents, and n8n workflow automations."], 27, f'font-family="{SANS}" font-size="18" fill="{INK_SOFT}"')}
</g>
<g class="f" {d(0.8)}>
  <text x="48" y="396" font-family="{MONO}" font-size="13" fill="{INK}">github.com/GauriG05</text>
  <text class="nu" x="208" y="396" font-family="{MONO}" font-size="13" fill="{TECH}">&#8599;</text>
</g>
<g transform="translate(520 46) scale({s}) translate(-20 -37)" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
  {''.join(portrait)}
</g>
"""
    write("hero.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                          "Gauri Tanaji Gaikwad. AI Engineer / Gen AI Engineer. I build agentic RAG systems, conversational AI agents, and n8n workflow automations."))


# ---- 2 · world tiles ----------------------------------------------------------
TILE_W, TILE_H = 880 / 3 - 8, 210  # 285.33: two 12px gaps across the row


def count_up(num, word, x, y, attrs, begin, dur=1.1, frames=18):
    """Number counts up from 0 with SMIL <set> frames (works inside <img>), easing out."""
    m = re.match(r"([\d.]+)(.*)", num)
    val, suf = float(m.group(1)), m.group(2)
    dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
    tail = f' <tspan font-style="italic">{escape(word)}</tspan>'
    if os.environ.get("STATIC"):
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'
    out = []
    for i in range(frames + 1):
        e = 1 - (1 - i / frames) ** 3
        txt = num if i == frames else f"{val * e:.{dec}f}{suf}"
        on = begin + dur * i / frames
        off = "" if i == frames else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        out.append(f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(txt)}{tail}'
                   f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>{off}</text>')
    return "".join(out)


def tile(name, label, color, on, num, word, blurb, delay, pos):
    lines = wrap(blurb, 34)
    blurb_svg = "".join(
        f'<text class="r" {d(delay + 0.75 + i * 0.1)} x="24" y="{150 + i * 20}" font-family="{SANS}" '
        f'font-size="14" fill="{on}" opacity=".92">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    body = f"""
<defs>
  <clipPath id="card"><rect width="{TILE_W}" height="{TILE_H}" rx="14"/></clipPath>
  <clipPath id="slot"><rect x="0" y="62" width="{TILE_W}" height="62"/></clipPath>
  <linearGradient id="gl" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<g class="ti" {d(delay)}>
  <g clip-path="url(#card)">
    <rect width="{TILE_W}" height="{TILE_H}" fill="{color}"/>
    <circle class="rg" {d(delay + 0.5)} cx="{TILE_W - 40}" cy="{TILE_H - 40}" r="60" fill="none" stroke="{on}" stroke-opacity=".5" stroke-width="2"/>
    <rect class="sh" style="animation-delay:{delay + 1.4:.2f}s" x="0" y="-20" width="90" height="{TILE_H + 40}" fill="url(#gl)" transform="translate(-260 0)"/>
  </g>
  <text class="sl" {d(delay + 0.35)} x="24" y="38" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{on}">{label}</text>
  <g class="ai" {d(delay + 0.5)}><text class="n" style="animation-delay:{delay + 1.3:.2f}s" x="250" y="38" font-family="{MONO}" font-size="14" fill="{on}">&#8594;</text></g>
  <g clip-path="url(#slot)"><g class="ro" {d(delay + 0.45)}>
    {count_up(num, word, 22, 112, f'font-family="{SERIF}" font-size="44" fill="{on}"', delay + 0.45)}
  </g></g>
  {blurb_svg}
</g>
"""
    write(f"{name}.svg", svg(TILE_W, TILE_H, body, ["serif", "serif-i", "sans", "mono"],
                             f"{label}: {num} {word}. {blurb}", left=4 * pos, right=8 - 4 * pos))


# ---- 3 · activity (monthly bars) ------------------------------------------------
def activity(data):
    h = 340
    monthly = data["monthly"][-12:]
    best = max(monthly[:-1] or monthly, key=lambda m: m["total"])
    top = best["total"] or 1
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        partial = i == len(monthly) - 1
        is_best = m is best
        bh = max(4, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = TECH if is_best else ("#c9c9c4" if partial else INK)
        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}"><title>{label}: {m["total"]:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 22}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text>'
        )
        if is_best:
            bars.append(
                f'<text class="p" style="animation-delay:3.2s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{TECH}">{m["total"]:,}</text>'
            )
    cs = data["current_streak"]["length"]
    ls = data["longest_streak"]["length"]
    streak_note = "current streak, and the longest" if cs >= ls else f"current streak, longest {ls}"
    total_days = len(data["days"])
    stats = [
        (f'{cs} <tspan font-style="italic">days</tspan>', streak_note),
        (f'{data["active_days"]}<tspan fill="#8e8e93"> / {total_days}</tspan>', "days with a commit"),
        (f'{data["best_day"]["count"]}', "on the busiest day"),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text x="650" y="{y}" font-family="{SERIF}" font-size="40" fill="{INK}">{big}</text>'
            f'<text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" fill="{MUTED}">{small}</text></g>'
        )
        if i < 2:
            side.append(f'<rect class="f" {d(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>')
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="f" {d(1.9)} x="40" y="58" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
<text class="r" {d(2.0)} x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{data["total_contributions"]:,} <tspan font-style="italic">contributions</tspan></text>
{''.join(bars)}
{''.join(side)}
"""
    write("activity.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                              f'{data["total_contributions"]:,} contributions in the last year, {cs}-day streak'))


# ---- 4 · repo & project cards --------------------------------------------------
REPO_W, REPO_H = 880 / 3 - 8, 194
REPOS = [
    ("industrialops-ai", "AI-powered industrial service intelligence, RAG retrieval, and workflow automation.", ["Python", "RAG", "Automation"], TECH, False),
    ("niel-industrial-ai", "Agentic RAG platform for industrial equipment specs, lead capture, and support.", ["Python", "Agentic RAG"], STUDIO, False),
    ("Figmentaa", "Conversational discovery agent with RAG, n8n workflows, Supabase, and Discord.", ["TypeScript", "RAG", "n8n", "Supabase"], LEARN, True),
]
EXTRA_PROJECTS = [
    ("proj-anant-residency.svg", "Anant Residency", "Next.js & Supabase property platform with rent/electricity ledgers, OCR, and offline sync.", ["Next.js", "Supabase", "OCR"], TECH, None, False),
    ("proj-autonomous-ticket-agent.svg", "Autonomous Ticket Agent", "Playwright & WebSocket booking hub with human-in-the-loop payment safety.", ["Node.js", "Playwright", "WebSocket"], STUDIO, None, False),
    ("repo-gauri-n8n-workflows.svg", "gauri-n8n-workflows", "n8n automation suite for invoices, LinkedIn content, support, and RAG chat.", ["n8n", "LLMs", "RAG"], LEARN, "gauri-n8n-workflows", False),
]

THEME_TOKENS = {
    "light": {
        "card_bg": PAPER,
        "card_border": RULE,
        "divider": PAPER_DEEP,
        "pill_bg": "#ffffff",
        "pill_border": RULE,
        "pill_text": "#2c2c2e",
        "ink": INK,
        "ink_soft": INK_SOFT,
        "muted": MUTED,
        "accents": {
            TECH: ("#e4e9fc", "#c2cffc", "#2f55ff"),
            STUDIO: ("#fce6e4", "#f8c4bf", "#ef3b2d"),
            LEARN: ("#fdf4d7", "#f3de96", "#a87400"),
        },
    },
    "dark": {
        "card_bg": "#161b22",
        "card_border": "#30363d",
        "divider": "#21262d",
        "pill_bg": "#0d1117",
        "pill_border": "#30363d",
        "pill_text": "#c9d1d9",
        "ink": "#e6edf3",
        "ink_soft": "#b1bac4",
        "muted": "#8b949e",
        "accents": {
            TECH: ("#18243d", "#263c66", "#58a6ff"),
            STUDIO: ("#331c1e", "#572b2e", "#ff7b72"),
            LEARN: ("#2e2614", "#4d3f1d", "#f2cc60"),
        },
    },
}


def measure_sans(text, size=12.5):
    """Conservative pixel width estimate for Geist sans text inside rounded pills."""
    total = 0.0
    for ch in text:
        if ch in "iIljt1.,':;!|":
            total += 0.34
        elif ch in "fr ":
            total += 0.38
        elif ch in "mwMWGOQDBRK":
            total += 0.78
        elif ch.isupper():
            total += 0.68
        else:
            total += 0.56
    return total * size + 2


def render_pills(pills, x0, y0, max_w, bg, border, fg, font_family=SANS, font_size=12.5, pill_h=26, pad_x=11, gap_x=7, gap_y=8, dot_color=None):
    """Lay out rounded pills left-to-right with automatic wrapping."""
    out = []
    cx, cy = x0, y0
    rows_used = 1
    for label in pills:
        if font_family == MONO:
            tw = len(label) * (font_size * 0.61) + 2
        else:
            tw = measure_sans(label, font_size)
        dot_w = 11 if dot_color else 0
        pw = round(tw + pad_x * 2 + dot_w, 1)
        if cx > x0 and (cx - x0 + pw) > max_w:
            cx = x0
            cy += pill_h + gap_y
            rows_used += 1
        out.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{pw:.1f}" height="{pill_h}" rx="7" '
            f'fill="{bg}" stroke="{border}" stroke-width="1"/>'
        )
        tx = cx + pad_x
        if dot_color:
            out.append(f'<circle cx="{cx + pad_x + 2.5:.1f}" cy="{cy + pill_h / 2:.1f}" r="2.5" fill="{dot_color}" opacity="0.85"/>')
            tx += dot_w
        out.append(
            f'<text x="{tx:.1f}" y="{cy + pill_h * 0.67:.1f}" font-family="{font_family}" '
            f'font-size="{font_size}" fill="{fg}">{escape(label)}</text>'
        )
        cx += pw + gap_x
    return "".join(out), rows_used


def repo_card(i, name, desc, stack, color, stars=None, out_name=None, delay_base=4.6, is_live=False):
    delay = delay_base + i * 0.12
    title_size = 16 if len(name) > 20 else 17.5
    pills = list(stack)
    if stars:
        pills.append(f"★ {stars}")
    pills_svg, _ = render_pills(
        pills, 24, REPO_H - 42, REPO_W - 48,
        bg="#ffffff", border=RULE, fg=INK_SOFT,
        font_family=MONO, font_size=10.5, pill_h=22, pad_x=6.5, gap_x=5,
    )
    if is_live:
        top_badge = (
            f'<rect x="{REPO_W - 76:.1f}" y="22" width="52" height="20" rx="10" fill="#e3f5eb" stroke="#b3e2c7" stroke-width="1"/>'
            f'<circle class="live" cx="{REPO_W - 65:.1f}" cy="32" r="2.8" fill="#16a34a"/>'
            f'<text x="{REPO_W - 58:.1f}" y="36" font-family="{MONO}" font-size="10" fill="#15803d">LIVE</text>'
        )
    else:
        top_badge = f'<text class="nu" style="animation-delay:{delay + 0.6:.2f}s" x="{REPO_W - 24:.1f}" y="38" text-anchor="end" font-family="{MONO}" font-size="13" fill="{MUTED}">&#8599;</text>'
    body = f"""
<rect x="0.5" y="0.5" width="{REPO_W - 1:.3f}" height="{REPO_H - 1}" rx="14" fill="{PAPER}" stroke="{RULE}"/>
<g class="r" {d(delay)}>
  <rect x="24" y="29" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="38" font-family="{SANS}" font-weight="600" font-size="{title_size}" fill="{INK}">{escape(name)}</text>
  {top_badge}
  {text_lines(24, 72, wrap(desc, 34), 20, f'font-family="{SANS}" font-size="13.5" fill="{INK_SOFT}"')}
  <rect x="24" y="{REPO_H - 54}" width="{REPO_W - 48:.1f}" height="1" fill="{PAPER_DEEP}"/>
  {pills_svg}
</g>
"""
    stack_label = ", ".join(stack)
    write(out_name or f"repo-{name}.svg", svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"],
                                              f"{name}: {desc} Tech stack: {stack_label}.",
                                              left=4 * i, right=8 - 4 * i))


def about_card():
    h = 200
    body = f"""
<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="14" fill="{PAPER}" stroke="{RULE}"/>
<g class="f" {d(0.8)}>
  <rect x="40" y="36" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="58" y="44" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">AI ENGINEER  ·  GEN AI ENGINEER</text>
</g>
<text class="r" {d(0.9)} x="40" y="92" font-family="{SERIF}" font-size="36" fill="{INK}">Turning unstructured data into <tspan font-style="italic" fill="{TECH}">intelligent workflows.</tspan></text>
<g class="r" {d(1.05)}>
  {text_lines(40, 126, ["Gauri Tanaji Gaikwad — AI &amp; Data Science background, building agentic RAG", "systems, conversational AI agents, and n8n workflow automations."], 22, f'font-family="{SANS}" font-size="15" fill="{INK_SOFT}"')}
</g>
<rect class="f" {d(1.1)} x="40" y="162" width="{W - 80}" height="1" fill="{RULE}"/>
<text class="f" {d(1.15)} x="40" y="184" font-family="{MONO}" font-size="12" letter-spacing="0.8" fill="{MUTED}">GAURIG05  ·  AI &amp; DATA SCIENCE  ·  AGENTIC RAG  ·  WORKFLOW AUTOMATION</text>
"""
    write("about.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                           "About Gauri Tanaji Gaikwad: AI & Gen AI Engineer building agentic RAG systems, conversational AI agents, and workflow automations."))


def stack_icon(kind, stroke_color):
    """Crisp 16x16 vector icons for Tech Stack category badges."""
    icons = {
        "ai_ml": (
            f'<circle cx="4" cy="4" r="1.8" stroke="{stroke_color}" stroke-width="1.5" fill="none"/>'
            f'<circle cx="4" cy="12" r="1.8" stroke="{stroke_color}" stroke-width="1.5" fill="none"/>'
            f'<circle cx="12.5" cy="8" r="2" stroke="{stroke_color}" stroke-width="1.5" fill="none"/>'
            f'<path d="M5.6 4.8 L10.6 7.2 M5.6 11.2 L10.6 8.8 M4 5.8 L4 10.2" stroke="{stroke_color}" stroke-width="1.4" stroke-linecap="round"/>'
        ),
        "genai": (
            f'<path d="M8 1.5 L9.4 5.6 L13.5 7 L9.4 8.4 L8 12.5 L6.6 8.4 L2.5 7 L6.6 5.6 Z" stroke="{stroke_color}" stroke-width="1.4" stroke-linejoin="round" fill="none"/>'
            f'<path d="M13 11.5 L13.6 13 L15 13.5 L13.6 14 L13 15.5 L12.4 14 L11 13.5 L12.4 13 Z" fill="{stroke_color}"/>'
        ),
        "backend": (
            f'<rect x="2" y="2.5" width="12" height="4.5" rx="1.2" stroke="{stroke_color}" stroke-width="1.4" fill="none"/>'
            f'<rect x="2" y="9" width="12" height="4.5" rx="1.2" stroke="{stroke_color}" stroke-width="1.4" fill="none"/>'
            f'<circle cx="4.5" cy="4.75" r="0.8" fill="{stroke_color}"/>'
            f'<circle cx="4.5" cy="11.25" r="0.8" fill="{stroke_color}"/>'
        ),
        "frontend": (
            f'<rect x="2" y="2.5" width="12" height="11" rx="2" stroke="{stroke_color}" stroke-width="1.4" fill="none"/>'
            f'<line x1="2" y1="6" x2="14" y2="6" stroke="{stroke_color}" stroke-width="1.4"/>'
            f'<line x1="6.5" y1="6" x2="6.5" y2="13.5" stroke="{stroke_color}" stroke-width="1.4"/>'
        ),
        "databases": (
            f'<ellipse cx="8" cy="4" rx="5.2" ry="2" stroke="{stroke_color}" stroke-width="1.4" fill="none"/>'
            f'<path d="M2.8 4 V12 C2.8 13.1 5.1 14 8 14 C10.9 14 13.2 13.1 13.2 12 V4" stroke="{stroke_color}" stroke-width="1.4" fill="none"/>'
            f'<path d="M2.8 8 C2.8 9.1 5.1 10 8 10 C10.9 10 13.2 9.1 13.2 8" stroke="{stroke_color}" stroke-width="1.4" fill="none"/>'
        ),
        "tools": (
            f'<rect x="2" y="2.5" width="12" height="11" rx="2" stroke="{stroke_color}" stroke-width="1.4" fill="none"/>'
            f'<path d="M5 6.5 L7.5 8.5 L5 10.5" stroke="{stroke_color}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<line x1="8.8" y1="10.5" x2="11.5" y2="10.5" stroke="{stroke_color}" stroke-width="1.4" stroke-linecap="round"/>'
        ),
    }
    return icons[kind]


def stack_card(theme="light"):
    t = THEME_TOKENS[theme]
    categories = [
        ("01", "AI & ML", ["Python", "NumPy", "Pandas", "Scikit-learn", "TensorFlow", "PyTorch"], TECH, "ai_ml"),
        ("02", "Generative AI", ["LLMs", "RAG", "LangChain", "Hugging Face", "Vector Databases", "Prompt Engineering"], STUDIO, "genai"),
        ("03", "Backend & APIs", ["FastAPI", "Flask", "REST APIs", "Node.js"], LEARN, "backend"),
        ("04", "Frontend", ["React", "TypeScript", "JavaScript", "HTML5", "CSS3"], TECH, "frontend"),
        ("05", "Databases", ["SQL", "PostgreSQL", "Supabase"], STUDIO, "databases"),
        ("06", "Tools & Platforms", ["Git", "GitHub", "Docker", "VS Code"], LEARN, "tools"),
    ]
    card_w = (W - GAP) / 2  # 434.0
    pad_x = 22
    inner_w = card_w - pad_x * 2  # 390.0

    # Pre-render pill blocks to calculate exact row heights cleanly
    rendered = []
    for idx, (num, title, techs, accent_key, icon_kind) in enumerate(categories):
        badge_bg, badge_border, accent_fg = t["accents"][accent_key]
        pills_svg, rows_used = render_pills(
            techs, pad_x, 68, inner_w,
            bg=t["pill_bg"], border=t["pill_border"], fg=t["pill_text"],
            font_family=SANS, font_size=12.5, pill_h=26, pad_x=10, gap_x=7, gap_y=8,
            dot_color=accent_fg,
        )
        rendered.append((idx, num, title, len(techs), badge_bg, badge_border, accent_fg, icon_kind, pills_svg, rows_used))

    # Equalize height per pair row (2 columns x 3 rows)
    row_heights = []
    for r in range(3):
        max_rows = max(rendered[r * 2][9], rendered[r * 2 + 1][9])
        row_heights.append(68 + max_rows * 26 + (max_rows - 1) * 8 + 18)

    row_y = [0, row_heights[0] + GAP, row_heights[0] + GAP + row_heights[1] + GAP]
    total_h = sum(row_heights) + GAP * 2

    cards = []
    for idx, num, title, count, badge_bg, badge_border, accent_fg, icon_kind, pills_svg, _ in rendered:
        r_idx, c_idx = divmod(idx, 2)
        x = c_idx * (card_w + GAP)
        y = row_y[r_idx]
        ch = row_heights[r_idx]
        cards.append(
            f'<g transform="translate({x:.1f} {y})">'
            f'<g class="r" {d(4.0 + idx * 0.06)}>'
            f'<rect x="0.5" y="0.5" width="{card_w - 1:.1f}" height="{ch - 1}" rx="14" fill="{t["card_bg"]}" stroke="{t["card_border"]}"/>'
            f'<rect x="{pad_x}" y="18" width="30" height="30" rx="8" fill="{badge_bg}" stroke="{badge_border}" stroke-width="1"/>'
            f'<g transform="translate({pad_x + 7} 25)">{stack_icon(icon_kind, accent_fg)}</g>'
            f'<text x="{pad_x + 40}" y="38" font-family="{SANS}" font-weight="600" font-size="15.5" fill="{t["ink"]}">{escape(title)}</text>'
            f'<text x="{card_w - pad_x}" y="37" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.6" fill="{t["muted"]}">{num} · {count}</text>'
            f'<rect x="{pad_x}" y="56" width="{inner_w:.1f}" height="1" fill="{t["divider"]}"/>'
            f'{pills_svg}'
            f'</g></g>'
        )

    out_name = "stack.svg" if theme == "light" else "stack-dark.svg"
    write(out_name, svg(W, total_h, "".join(cards), ["sans", "sans-b", "mono"],
                        "Tech Stack: AI & ML, Generative AI, Backend & APIs, Frontend, Databases, Tools & Platforms.",
                        bottom=GAP))


def connect_icon(kind, color):
    """Crisp 20x20 vector icons for Connect With Me cards."""
    icons = {
        "github": (
            f'<path d="M10 1.8a8.2 8.2 0 0 0-2.59 15.98c.41.08.56-.18.56-.4v-1.4c-2.28.5-2.76-1.1-2.76-1.1-.37-.95-.91-1.2-.91-1.2-.74-.51.06-.5.06-.5.82.06 1.25.84 1.25.84.73 1.25 1.91.89 2.38.68.07-.53.29-.89.52-1.1-1.82-.21-3.73-.91-3.73-4.05 0-.9.32-1.63.85-2.2-.08-.21-.37-1.05.08-2.18 0 0 .69-.22 2.26.84a7.8 7.8 0 0 1 4.12 0c1.57-1.06 2.26-.84 2.26-.84.45 1.13.16 1.97.08 2.18.53.57.85 1.3.85 2.2 0 3.15-1.92 3.84-3.75 4.04.3.25.56.75.56 1.52v2.25c0 .22.15.48.57.4A8.2 8.2 0 0 0 10 1.8Z" fill="{color}"/>'
        ),
        "linkedin": (
            f'<rect x="2.2" y="2.2" width="15.6" height="15.6" rx="3.2" stroke="{color}" stroke-width="1.6" fill="none"/>'
            f'<circle cx="6.2" cy="6.6" r="1.05" fill="{color}"/>'
            f'<path d="M6.2 9.1 V14.2 M9.8 14.2 V9.1 M9.8 10.6 C9.8 9.4 11.1 8.9 12.2 8.9 C13.5 8.9 14.2 9.7 14.2 11.2 V14.2" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
        ),
        "gmail": (
            f'<rect x="2" y="4" width="16" height="12" rx="2.2" stroke="{color}" stroke-width="1.6" fill="none"/>'
            f'<path d="M2.6 5.2 L10 10.8 L17.4 5.2" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
        ),
        "globe": (
            f'<circle cx="10" cy="10" r="7.5" stroke="{color}" stroke-width="1.6" fill="none"/>'
            f'<ellipse cx="10" cy="10" rx="3.4" ry="7.5" stroke="{color}" stroke-width="1.4" fill="none"/>'
            f'<line x1="2.8" y1="10" x2="17.2" y2="10" stroke="{color}" stroke-width="1.4"/>'
        ),
    }
    return icons[kind]


CONNECT_CARDS = [
    ("github", "GitHub", "github.com/GauriG05", "OPEN SOURCE", TECH, "github", 0),
    ("linkedin", "LinkedIn", "linkedin.com/in/gaurigaikwad05", "PROFILE", TECH, "linkedin", 1),
    ("gmail", "Gmail", "gaikwadgauri05@gmail.com", "COMPOSE", STUDIO, "gmail", 0),
    ("figmentaa", "Figmentaa Live", "figmentaa.netlify.app", "LIVE DEMO", LEARN, "globe", 1),
]


def connect_cards(theme="light"):
    t = THEME_TOKENS[theme]
    cw = (W - GAP) / 2  # 434.0
    ch = 88
    extra_css = (
        ".conn-wrap{transition:transform .2s ease}"
        ".conn-box{transition:stroke .2s ease}"
        "svg:hover .conn-box{stroke-opacity:.9}"
    )
    for idx, (slug, name, subtitle, tag, accent_key, icon_kind, pos) in enumerate(CONNECT_CARDS):
        badge_bg, badge_border, accent_fg = t["accents"][accent_key]
        delay = 5.3 + idx * 0.08
        body = f"""
<g class="r conn-wrap" {d(delay)}>
  <rect class="conn-box" x="0.5" y="0.5" width="{cw - 1:.1f}" height="{ch - 1}" rx="14" fill="{t["card_bg"]}" stroke="{t["card_border"]}"/>
  <rect x="20" y="23" width="42" height="42" rx="11" fill="{badge_bg}" stroke="{badge_border}" stroke-width="1"/>
  <g transform="translate(31 34)">{connect_icon(icon_kind, accent_fg)}</g>
  <text x="76" y="40" font-family="{SANS}" font-weight="600" font-size="16" fill="{t["ink"]}">{escape(name)}</text>
  <rect x="76" y="51" width="{len(tag) * 6.2 + 12:.1f}" height="18" rx="5" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>
  <text x="82" y="63.5" font-family="{MONO}" font-size="9.5" letter-spacing="0.6" fill="{accent_fg}">{escape(tag)}</text>
  <text x="{76 + len(tag) * 6.2 + 20:.1f}" y="64" font-family="{MONO}" font-size="11.5" fill="{t["muted"]}">{escape(subtitle)}</text>
  <rect x="{cw - 50:.1f}" y="29" width="30" height="30" rx="9" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>
  <text class="nu" style="animation-delay:{delay + 0.5:.2f}s" x="{cw - 35:.1f}" y="49" text-anchor="middle" font-family="{MONO}" font-size="14" fill="{accent_fg}">&#8599;</text>
</g>
"""
        write(
            f"connect-{slug}-{theme}.svg",
            svg(cw, ch, body, ["sans", "sans-b", "mono"], f"{name}: {subtitle}",
                extra_css=extra_css, left=6 * pos, right=6 * (1 - pos), bottom=GAP),
        )


def section_title(text, italic, theme, slug="coding", delay=4.4):
    fg = "#e6edf3" if theme == "dark" else INK
    body = (
        f'<text class="r" {d(delay)} x="2" y="46" font-family="{SERIF}" font-size="34" fill="{fg}">{escape(text)} '
        f'<tspan font-style="italic">{escape(italic)}</tspan></text>'
    )
    write(f"title-{slug}-{theme}.svg", svg(W, 64, body, ["serif", "serif-i"], f"{text} {italic}", bottom=0))


# ---- 5 · blue contribution graph -----------------------------------------------
BLUE = [PAPER_DEEP, "#c8d3ff", "#94a8ff", "#6280ff", TECH, "#1a3be0"]


def level_for(c):
    return 0 if c == 0 else 1 if c <= 5 else 2 if c <= 15 else 3 if c <= 30 else 4 if c <= 50 else 5


def build_heatmap_fish(ncols, gx, gy, cell, step):
    """Build a smooth, organic closed-loop fish swim across the ENTIRE contribution calendar."""
    x_min = gx + cell / 2 + 2.0
    x_max = gx + (ncols - 1) * step + cell / 2 - 2.0
    y_min = gy + cell / 2 + 2.0
    y_max = gy + 6 * step + cell / 2 - 2.0

    def clamp_pt(x, y):
        return (min(x_max, max(x_min, x)), min(y_max, max(y_min, y)))

    def col_to_x(col_f):
        return gx + col_f * step + cell / 2

    def row_to_y(row_f):
        return gy + row_f * step + cell / 2

    seed_val = os.environ.get("FISH_SEED")
    rng = random.Random(int(seed_val)) if seed_val is not None else random.Random()

    # Sweep across all 6 longitudinal zones from left to right and back on varied rows
    zones = [
        (1.5, 6.0),
        (9.0, 15.5),
        (18.5, 25.5),
        (28.0, 35.0),
        (37.5, 44.5),
        (max(45.5, ncols - 6.5), ncols - 2.0),
    ]
    waypoints = []
    # Left -> right organic exploration (mixing upper, middle, lower rows + diagonal dives/climbs)
    row_cursor = rng.uniform(1.4, 4.8)
    for lo, hi in zones:
        c1 = rng.uniform(lo, (lo + hi) * 0.55)
        row_cursor = max(0.7, min(5.3, row_cursor + rng.choice([-1, 1]) * rng.uniform(1.0, 2.8)))
        waypoints.append(clamp_pt(col_to_x(c1), row_to_y(row_cursor)))
        if rng.random() < 0.65:
            c2 = rng.uniform((lo + hi) * 0.55, hi)
            row_cursor = max(0.7, min(5.3, row_cursor + rng.choice([-1, 1]) * rng.uniform(0.9, 2.4)))
            waypoints.append(clamp_pt(col_to_x(c2), row_to_y(row_cursor)))

    # Right -> left return sweep visiting alternate rows across the entire calendar
    for lo, hi in reversed(zones):
        c1 = rng.uniform((lo + hi) * 0.45, hi)
        row_cursor = max(0.7, min(5.3, 6.0 - row_cursor + rng.uniform(-1.1, 1.1)))
        waypoints.append(clamp_pt(col_to_x(c1), row_to_y(row_cursor)))
        if rng.random() < 0.55:
            c2 = rng.uniform(lo, (lo + hi) * 0.45)
            row_cursor = max(0.7, min(5.3, row_cursor + rng.choice([-1, 1]) * rng.uniform(0.8, 2.2)))
            waypoints.append(clamp_pt(col_to_x(c2), row_to_y(row_cursor)))

    m = len(waypoints)
    # Midpoints form C1-continuous closed quadratic Bezier chain inside the convex hull
    mids = [
        ((waypoints[i][0] + waypoints[(i + 1) % m][0]) / 2,
         (waypoints[i][1] + waypoints[(i + 1) % m][1]) / 2)
        for i in range(m)
    ]

    cmds = [f"M {mids[-1][0]:.1f} {mids[-1][1]:.1f}"]
    samples = []  # (cum_len, dx, dy)
    cum_len = 0.0
    substeps = 8

    for i in range(m):
        ax, ay = mids[(i - 1) % m]
        cx_p, cy_p = waypoints[i]
        dx_p, dy_p = mids[i]
        cmds.append(f"Q {cx_p:.1f} {cy_p:.1f} {dx_p:.1f} {dy_p:.1f}")
        prev_x, prev_y = ax, ay
        for s_i in range(1, substeps + 1):
            u = s_i / substeps
            omt = 1.0 - u
            px = omt * omt * ax + 2 * omt * u * cx_p + u * u * dx_p
            py = omt * omt * ay + 2 * omt * u * cy_p + u * u * dy_p
            tx = 2 * omt * (cx_p - ax) + 2 * u * (dx_p - cx_p)
            ty = 2 * omt * (cy_p - ay) + 2 * u * (dy_p - cy_p)
            cum_len += math.hypot(px - prev_x, py - prev_y)
            samples.append((cum_len, tx, ty))
            prev_x, prev_y = px, py
    cmds.append("Z")

    total_len = max(cum_len, 1.0)
    speed = 66.0  # smooth, calm swim speed (~32-40s full-calendar tour)
    dur = max(28.0, round(total_len / speed, 1))

    # Derive smooth pitch angles & facing flips from curve tangents
    face_kt, face_vals = [], []
    pitch_kt, pitch_vals = [], []
    cur_face = 1 if (samples and samples[0][1] >= 0) else -1
    last_face_t = -1.0
    last_pitch_t = -1.0

    for idx, (s_len, tx, ty) in enumerate(samples):
        t_norm = min(1.0, max(0.0, s_len / total_len))
        if idx == 0:
            t_norm = 0.0
        if abs(tx) > 1.2:
            new_face = 1 if tx > 0 else -1
        else:
            new_face = cur_face
        if not face_kt or (new_face != cur_face and t_norm > last_face_t + 1e-3):
            cur_face = new_face
            face_kt.append(t_norm)
            face_vals.append(f"{cur_face} 1")
            last_face_t = t_norm

        ang = round(math.degrees(math.atan2(ty, max(abs(tx), 1.5))), 1)
        ang = max(-42.0, min(42.0, ang))
        if idx % 2 == 0 or idx == len(samples) - 1:
            if t_norm > last_pitch_t + 1e-3:
                pitch_kt.append(t_norm)
                pitch_vals.append(f"{ang}")
                last_pitch_t = t_norm

    if face_kt[-1] < 1.0:
        face_kt.append(1.0)
        face_vals.append(face_vals[-1])
    if pitch_kt[-1] < 1.0:
        pitch_kt.append(1.0)
        pitch_vals.append(pitch_vals[0])

    path_str = " ".join(cmds)
    face_kt_str = ";".join(f"{v:.4f}" for v in face_kt)
    face_val_str = ";".join(face_vals)
    pitch_kt_str = ";".join(f"{v:.4f}" for v in pitch_kt)
    pitch_val_str = ";".join(pitch_vals)

    # Larger, higher-visibility ~20 x 12 px fish with crisp paper rim so cells show cleanly underneath
    return (
        f'<g id="fish" opacity="0">'
        f'<animate attributeName="opacity" from="0" to="0.92" dur="0.7s" begin="1.6s" fill="freeze"/>'
        f'<animateMotion path="{path_str}" calcMode="paced" dur="{dur}s" begin="1.6s" repeatCount="indefinite" rotate="0"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="scale" values="{face_val_str}" '
        f'keyTimes="{face_kt_str}" calcMode="discrete" dur="{dur}s" begin="1.6s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="rotate" values="{pitch_val_str}" '
        f'keyTimes="{pitch_kt_str}" calcMode="linear" dur="{dur}s" begin="1.6s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="0 -0.7;0 0.7;0 -0.7" dur="1.5s" repeatCount="indefinite"/>'
        f'<path d="M -4.2 0 L -10.2 -4.8 Q -8.0 0 -10.2 4.8 Z" fill="{INK_SOFT}" stroke="{PAPER}" stroke-width="0.7" stroke-linejoin="round">'
        f'<animateTransform attributeName="transform" type="rotate" '
        f'values="-18 -4.2 0;18 -4.2 0;-18 -4.2 0" dur="0.45s" repeatCount="indefinite"/>'
        f'</path>'
        f'<path d="M -4.8 0 C -2.2 -5.6 5.0 -5.8 9.2 0 C 5.0 5.8 -2.2 5.6 -4.8 0 Z" fill="{INK}" stroke="{PAPER}" stroke-width="0.9" stroke-linejoin="round"/>'
        f'<path d="M -1.8 -1.5 C 0.8 -4.0 4.4 -3.6 6.6 -1.0 C 3.8 -1.8 0.6 -1.8 -1.8 -1.5 Z" fill="{TECH}" opacity="0.85"/>'
        f'<circle cx="6.0" cy="-1.1" r="1.45" fill="{PAPER}"/>'
        f'<circle cx="6.35" cy="-1.1" r="0.65" fill="{INK}"/>'
        f'</g></g></g></g>'
    )


def heatmap(data):
    days = data["days"]
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 11.8, 14.6, 68, 104
    ncols = (len(days) + lead + 6) // 7
    cells, months, seen = [], [], set()
    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        delay = 0.8 + col * 0.02 + row * 0.015
        plural = "s" if c != 1 else ""
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step:.1f}" y="{gy + row * step:.1f}" '
            f'width="{cell}" height="{cell}" rx="2.8" fill="{BLUE[level_for(c)]}">'
            f'<title>{day["date"]}: {c} contribution{plural}</title></rect>'
        )

    right = gx + (ncols - 1) * step + cell
    month_labels = []
    last_col = -99
    for col, m in months:
        if col <= ncols - 2 and (col - last_col) >= 2:
            month_labels.append(
                f'<text x="{gx + col * step:.1f}" y="{gy - 10}" font-family="{MONO}" font-size="10.5" fill="{MUTED}">{m}</text>'
            )
            last_col = col

    weekday_labels = "".join(
        f'<text x="36" y="{gy + row * step + cell * 0.78:.1f}" font-family="{MONO}" font-size="10" fill="{MUTED}">{wname}</text>'
        for row, wname in ((1, "Mon"), (3, "Wed"), (5, "Fri"))
    )

    legend_y = gy + 6 * step + cell + 20
    legend_x = right - len(BLUE) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14:.1f}" y="{legend_y}" width="11" height="11" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(BLUE)
    )
    h = round(legend_y + 32)
    fish_svg = build_heatmap_fish(ncols, gx, gy, cell, step)
    rng = data["range"]
    body = f"""
<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="14" fill="{PAPER}" stroke="{RULE}"/>
<text class="r" {d(0.75)} x="36" y="54" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="{TECH}">in blue</tspan></text>
<text class="f" {d(0.75)} x="{right:.1f}" y="52" text-anchor="end" font-family="{MONO}" font-size="11.5" letter-spacing="1" fill="{MUTED}">REFRESHED DAILY</text>
<g class="f" {d(0.85)}>{''.join(month_labels)}{weekday_labels}</g>
{''.join(cells)}
{fish_svg}
<g class="f" {d(1.7)}>
  <text x="{gx}" y="{legend_y + 9.5:.1f}" font-family="{MONO}" font-size="10.5" fill="{MUTED}">{rng["start"]} &#8594; {rng["end"]}  ·  {data["total_contributions"]:,} contributions</text>
  <text x="{legend_x - 8:.1f}" y="{legend_y + 9.5:.1f}" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{MUTED}">Less</text>
  {legend}
  <text x="{legend_x + len(BLUE) * 14 + 2:.1f}" y="{legend_y + 9.5:.1f}" font-family="{MONO}" font-size="10.5" fill="{MUTED}">More</text>
</g>
"""
    write("heatmap.svg", svg(W, h, body, ["serif", "serif-i", "mono"],
                             f'GitHub contribution calendar: {data["total_contributions"]:,} contributions from {rng["start"]} to {rng["end"]}'))


def repo_stars():
    stars = {"gauri-n8n-workflows": 1}
    try:
        import requests

        names = [name for name, *_ in REPOS] + ["gauri-n8n-workflows"]
        for name in names:
            r = requests.get(f"https://api.github.com/repos/{USERNAME}/{name}", timeout=10)
            if r.ok:
                stars[name] = r.json().get("stargazers_count", 0)
    except Exception as e:  # offline: keep going with defaults
        print(f"stars unavailable: {e}")
    return stars


def project_count():
    try:
        import requests

        r = requests.get(f"https://api.github.com/users/{USERNAME}", timeout=10)
        if r.ok:
            total = r.json().get("public_repos")
            if isinstance(total, int) and total > 1:
                return total - 1  # exclude the profile README repo itself
    except Exception as e:
        print(f"profile stats unavailable: {e}")
    return DEFAULT_PROJECTS


if __name__ == "__main__":
    data = json.load(open(DATA, encoding="utf-8"))
    hero()
    tile("build", "BUILD", TECH, "#ffffff", str(project_count()), "projects",
         "Agentic RAG systems, conversational AI, and workflow automation.", 3.1, 0)
    tile("brand", "AUTOMATE", STUDIO, "#ffffff", str(WORKFLOW_COUNT), "workflows",
         "n8n pipelines for invoices, support, content, and RAG retrieval.", 3.35, 1)
    tile("learn", "ACTIVE", LEARN, INK, str(data["active_days"]), "days",
         "Days with GitHub contributions recorded over the last 12 months.", 3.6, 2)
    activity(data)
    about_card()
    stack_card("light")
    stack_card("dark")
    stars = repo_stars()
    for i, (name, desc, stack, color, is_live) in enumerate(REPOS):
        repo_card(i, name, desc, stack, color, stars.get(name), is_live=is_live)
    for i, (out_name, name, desc, stack, color, star_key, is_live) in enumerate(EXTRA_PROJECTS):
        repo_card(i, name, desc, stack, color, stars.get(star_key) if star_key else None, out_name=out_name, delay_base=4.95, is_live=is_live)
    connect_cards("light")
    connect_cards("dark")
    for slug, t1, t2, dl in [
        ("about", "About", "me", 0.7),
        ("contributions", "GitHub", "contributions", 1.1),
        ("stats", "GitHub", "statistics", 1.8),
        ("stack", "Tech", "stack", 3.9),
        ("coding", "Featured", "projects", 4.4),
        ("connect", "Connect", "with me", 5.2),
    ]:
        section_title(t1, t2, "dark", slug=slug, delay=dl)
        section_title(t1, t2, "light", slug=slug, delay=dl)
    heatmap(data)
