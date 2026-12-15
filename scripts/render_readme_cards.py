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
REPO_W, REPO_H = 880 / 3 - 8, 176
REPOS = [
    ("industrialops-ai", "AI-powered industrial service intelligence, RAG retrieval, and workflow automation.", "Python", TECH),
    ("niel-industrial-ai", "Agentic RAG platform for industrial equipment specs, lead capture, and support.", "Python", STUDIO),
    ("Figmentaa", "Conversational discovery agent with RAG, n8n workflows, Supabase, and Discord.", "TypeScript", LEARN),
]
EXTRA_PROJECTS = [
    ("proj-anant-residency.svg", "Anant Residency", "Next.js & Supabase property platform with rent/electricity ledgers, OCR, and offline sync.", "Next.js  ·  Supabase", TECH, None),
    ("proj-autonomous-ticket-agent.svg", "Autonomous Ticket Agent", "Browser automation hub with Express, WebSockets, and Playwright human-in-the-loop safety.", "Node.js  ·  Playwright", STUDIO, None),
    ("repo-gauri-n8n-workflows.svg", "gauri-n8n-workflows", "n8n automation suite for invoices, LinkedIn content, support, and RAG chat.", "n8n", LEARN, "gauri-n8n-workflows"),
]


def repo_card(i, name, desc, lang, color, stars=None, out_name=None, delay_base=4.6):
    delay = delay_base + i * 0.12
    if stars is None:
        meta = lang if "·" in lang else f"{lang}  ·  live"
    else:
        meta = f"{lang}  ·  ★ {stars}" if stars else f"{lang}  ·  live"
    body = f"""
<rect width="{REPO_W}" height="{REPO_H}" rx="14" fill="{PAPER}"/>
<g class="r" {d(delay)}>
  <rect x="24" y="30" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="39" font-family="{SANS}" font-weight="600" font-size="18" fill="{INK}">{escape(name)}</text>
  {text_lines(24, 72, wrap(desc, 34), 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 24}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    write(out_name or f"repo-{name}.svg", svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"], f"{name}: {desc}",
                                              left=4 * i, right=8 - 4 * i))


def about_card():
    h = 200
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="f" {d(3.8)}>
  <rect x="40" y="36" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="58" y="44" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">AI ENGINEER  ·  GEN AI ENGINEER</text>
</g>
<text class="r" {d(3.9)} x="40" y="92" font-family="{SERIF}" font-size="36" fill="{INK}">Turning unstructured data into <tspan font-style="italic" fill="{TECH}">intelligent workflows.</tspan></text>
<g class="r" {d(4.05)}>
  {text_lines(40, 126, ["Gauri Tanaji Gaikwad — building agentic RAG systems, conversational AI", "assistants, and automated pipelines across Python, TypeScript, and n8n."], 22, f'font-family="{SANS}" font-size="15" fill="{INK_SOFT}"')}
</g>
<rect class="f" {d(4.1)} x="40" y="162" width="{W - 80}" height="1" fill="{RULE}"/>
<text class="f" {d(4.15)} x="40" y="184" font-family="{MONO}" font-size="12" letter-spacing="0.8" fill="{MUTED}">GAURIG05  ·  AGENTIC RAG  ·  LLM APPLICATIONS  ·  WORKFLOW AUTOMATION</text>
"""
    write("about.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                           "About Gauri Tanaji Gaikwad: AI Engineer and Gen AI Engineer building agentic RAG systems and workflow automations."))


def stack_card():
    rows = [
        ("AI &amp; ML", "Python, NumPy, Pandas, Scikit-learn, TensorFlow, PyTorch", TECH),
        ("GENERATIVE AI", "LLMs, RAG, LangChain, Hugging Face, Vector Databases, Prompt Engineering", STUDIO),
        ("BACKEND &amp; APIS", "FastAPI, Flask, REST APIs, Node.js", LEARN),
        ("FRONTEND", "React, TypeScript, JavaScript, HTML5, CSS3", TECH),
        ("DATABASES", "SQL, PostgreSQL, Supabase", STUDIO),
        ("TOOLS &amp; PLATFORMS", "Git, GitHub, Docker, VS Code", LEARN),
    ]
    row_h = 38
    h = 44 + len(rows) * row_h
    items = []
    for idx, (cat, techs, col) in enumerate(rows):
        y = 40 + idx * row_h
        items.append(
            f'<g class="r" {d(4.0 + idx * 0.06)}>'
            f'<rect x="40" y="{y - 8}" width="7" height="7" rx="1.5" fill="{col}"/>'
            f'<text x="56" y="{y}" font-family="{MONO}" font-size="12" letter-spacing="0.8" fill="{MUTED}">{cat}</text>'
            f'<text x="248" y="{y}" font-family="{SANS}" font-size="14" fill="{INK}">{escape(techs)}</text>'
            f'</g>'
        )
        if idx < len(rows) - 1:
            items.append(f'<rect class="f" {d(4.0)} x="40" y="{y + 15}" width="{W - 80}" height="1" fill="{RULE}"/>')
    body = f'<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>' + "".join(items)
    write("stack.svg", svg(W, h, body, ["sans", "mono"],
                           "Tech Stack: AI & ML, Generative AI, Backend & APIs, Frontend, Databases, Tools & Platforms."))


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


def build_heatmap_fish(blank, ncols, gx, gy, cell, step):
    """Build a natural, randomized closed-loop fish swim strictly through empty heatmap cells."""
    def cx(col):
        return gx + col * step + cell / 2

    def cy(row):
        return gy + row * step + cell / 2

    visited = set()
    best_comp = set()
    for col in range(ncols):
        for row in range(7):
            if not blank[col][row] or (col, row) in visited:
                continue
            comp = set()
            q = deque([(col, row)])
            visited.add((col, row))
            while q:
                cc, cr = q.popleft()
                comp.add((cc, cr))
                for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nc, nr = cc + dc, cr + dr
                    if 0 <= nc < ncols and 0 <= nr < 7 and blank[nc][nr] and (nc, nr) not in visited:
                        visited.add((nc, nr))
                        q.append((nc, nr))
            if len(comp) > len(best_comp):
                best_comp = comp

    if not best_comp:
        return ""

    def bfs_path(src, dst):
        if src == dst:
            return [src]
        q = deque([src])
        prev = {src: None}
        while q:
            cur = q.popleft()
            if cur == dst:
                break
            cc, cr = cur
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (cc + dc, cr + dr)
                if nxt in best_comp and nxt not in prev:
                    prev[nxt] = cur
                    q.append(nxt)
        out = []
        p = dst
        while p is not None:
            out.append(p)
            p = prev.get(p)
        return list(reversed(out))

    seed_val = os.environ.get("FISH_SEED")
    rng = random.Random(int(seed_val)) if seed_val is not None else random.Random()

    interior = [c for c in best_comp if 4 <= c[0] <= ncols - 6 and 1 <= c[1] <= 5] or sorted(best_comp)
    start = rng.choice(interior)
    tour = [start]
    cur = start
    dir_x = rng.choice([-1, 1])
    pause_indices = set()

    for leg in range(14):
        if leg % 4 == 1:
            zone_lo = 2 if dir_x < 0 else ncols // 3
            zone_hi = ncols // 2 if dir_x < 0 else ncols - 3
            cands = [c for c in best_comp if zone_lo <= c[0] <= zone_hi]
        else:
            cands = [
                c for c in best_comp
                if 2 <= abs(c[0] - cur[0]) <= 16 and abs(c[1] - cur[1]) <= 4
                and ((c[0] - cur[0]) * dir_x > 0 or rng.random() < 0.3)
            ]
        if not cands:
            cands = list(best_comp)
        target = rng.choice(cands)
        seg = bfs_path(cur, target)
        if len(seg) > 1:
            tour.extend(seg[1:])
            cur = target
        if rng.random() < 0.45:
            pause_indices.add(len(tour) - 1)
        if rng.random() < 0.65:
            dir_x *= -1

    back = bfs_path(cur, start)
    if len(back) > 1:
        tour.extend(back[1:])

    pts = [(cx(c), cy(r)) for c, r in tour]
    sim_pts = [pts[0]]
    sim_pause = set()
    for idx in range(1, len(pts)):
        is_p = idx in pause_indices
        if len(sim_pts) >= 2 and (len(sim_pts) - 1) not in sim_pause:
            x0, y0 = sim_pts[-2]
            x1, y1 = sim_pts[-1]
            x2, y2 = pts[idx]
            if (x0 == x1 == x2) or (y0 == y1 == y2):
                sim_pts[-1] = pts[idx]
                if is_p:
                    sim_pause.add(len(sim_pts) - 1)
                continue
        sim_pts.append(pts[idx])
        if is_p:
            sim_pause.add(len(sim_pts) - 1)

    cmds = [f"M {sim_pts[0][0]:.1f} {sim_pts[0][1]:.1f}"]
    vert_s = [0.0]
    rad = 3.8
    total_len = 0.0
    prev_end = sim_pts[0]

    for i in range(1, len(sim_pts) - 1):
        x0, y0 = sim_pts[i - 1]
        x1, y1 = sim_pts[i]
        x2, y2 = sim_pts[i + 1]
        dx1, dy1 = x1 - x0, y1 - y0
        dx2, dy2 = x2 - x1, y2 - y1
        l1 = (dx1 * dx1 + dy1 * dy1) ** 0.5
        l2 = (dx2 * dx2 + dy2 * dy2) ** 0.5
        if l1 == 0 or l2 == 0:
            vert_s.append(total_len)
            continue
        dot = (dx1 * dx2 + dy1 * dy2) / (l1 * l2)
        if dot < -0.5 or i in sim_pause:
            seg_len = ((x1 - prev_end[0]) ** 2 + (y1 - prev_end[1]) ** 2) ** 0.5
            total_len += seg_len
            cmds.append(f"L {x1:.1f} {y1:.1f}")
            vert_s.append(total_len)
            prev_end = (x1, y1)
        else:
            r_in = min(rad, l1 * 0.4)
            r_out = min(rad, l2 * 0.4)
            ax, ay = x1 - dx1 / l1 * r_in, y1 - dy1 / l1 * r_in
            bx, by = x1 + dx2 / l2 * r_out, y1 + dy2 / l2 * r_out
            seg_len = ((ax - prev_end[0]) ** 2 + (ay - prev_end[1]) ** 2) ** 0.5
            total_len += seg_len
            cmds.append(f"L {ax:.1f} {ay:.1f} Q {x1:.1f} {y1:.1f} {bx:.1f} {by:.1f}")
            q_len = (((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5) * 1.11
            vert_s.append(total_len + q_len * 0.5)
            total_len += q_len
            prev_end = (bx, by)

    ex, ey = sim_pts[-1]
    total_len += ((ex - prev_end[0]) ** 2 + (ey - prev_end[1]) ** 2) ** 0.5
    cmds.append(f"L {ex:.1f} {ey:.1f}")
    vert_s.append(total_len)
    total_len = max(total_len, 1.0)

    speed = 74.0
    pause_sec = 0.85
    times = [0.0]
    kps = [0.0]
    scales = []
    tilts = []
    cur_face = 1 if (len(sim_pts) > 1 and sim_pts[1][0] >= sim_pts[0][0]) else -1
    scales.append((0.0, f"{cur_face} 1"))
    tilts.append((0.0, "0"))

    elapsed = 0.0
    for i in range(1, len(sim_pts)):
        ds = max(0.0, vert_s[i] - vert_s[i - 1])
        dt = ds / speed
        dx = sim_pts[i][0] - sim_pts[i - 1][0]
        dy = sim_pts[i][1] - sim_pts[i - 1][1]
        if abs(dx) > 1.0:
            cur_face = 1 if dx > 0 else -1
        ang = (14 if dy > 0 else -14) if (abs(dy) > 1.0 and abs(dx) < 1.0) else 0
        t_start = elapsed
        elapsed += dt
        s_frac = min(1.0, vert_s[i] / total_len)
        scales.append((t_start, f"{cur_face} 1"))
        tilts.append((t_start, str(ang)))
        times.append(elapsed)
        kps.append(s_frac)
        if i in sim_pause:
            elapsed += pause_sec
            times.append(elapsed)
            kps.append(s_frac)
            tilts.append((elapsed, "0"))

    dur = max(24.0, round(elapsed, 1))
    norm_t = [t / elapsed for t in times]
    norm_t[0], norm_t[-1] = 0.0, 1.0

    def fmt_kt(seq):
        return ";".join(f"{v:.4f}" for v in seq)

    def build_discrete(events):
        kt, vals = [], []
        last_t = -1.0
        for t, v in events:
            nt = min(1.0, max(0.0, t / elapsed))
            if nt <= last_t + 1e-4:
                if vals:
                    vals[-1] = v
            else:
                kt.append(nt)
                vals.append(v)
                last_t = nt
        if kt[-1] < 1.0:
            kt.append(1.0)
            vals.append(vals[-1])
        return fmt_kt(kt), ";".join(vals)

    scale_kt, scale_vals = build_discrete(scales)
    tilt_kt, tilt_vals = build_discrete(tilts)
    kp_str = ";".join(f"{k:.4f}" for k in kps)
    kt_str = fmt_kt(norm_t)
    path_str = " ".join(cmds)

    # 13.6 x 8.6 px ink fish matching the paper/ink aesthetic
    return (
        f'<g id="fish" opacity="0">'
        f'<animate attributeName="opacity" from="0" to="1" dur="0.6s" begin="2.4s" fill="freeze"/>'
        f'<animateMotion path="{path_str}" keyPoints="{kp_str}" keyTimes="{kt_str}" '
        f'calcMode="linear" dur="{dur}s" begin="2.4s" repeatCount="indefinite" rotate="0"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="scale" values="{scale_vals}" '
        f'keyTimes="{scale_kt}" calcMode="discrete" dur="{dur}s" begin="2.4s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="rotate" values="{tilt_vals}" '
        f'keyTimes="{tilt_kt}" calcMode="discrete" dur="{dur}s" begin="2.4s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="0 -0.5;0 0.5;0 -0.5" dur="1.4s" repeatCount="indefinite"/>'
        f'<path d="M -2.8 0 L -7.0 -3.4 Q -5.6 0 -7.0 3.4 Z" fill="{INK_SOFT}" opacity="0.95">'
        f'<animateTransform attributeName="transform" type="rotate" '
        f'values="-18 -2.8 0;18 -2.8 0;-18 -2.8 0" dur="0.42s" repeatCount="indefinite"/>'
        f'</path>'
        f'<path d="M -3.2 0 C -1.5 -4.1 3.5 -4.3 6.6 0 C 3.5 4.3 -1.5 4.1 -3.2 0 Z" fill="{INK}"/>'
        f'<path d="M -1.3 -1.0 C 0.5 -2.8 3.0 -2.5 4.6 -0.7 C 2.5 -1.3 0.4 -1.3 -1.3 -1.0 Z" fill="{INK_SOFT}" opacity="0.7"/>'
        f'<circle cx="4.3" cy="-0.8" r="0.95" fill="{PAPER}"/>'
        f'</g></g></g></g>'
    )


def heatmap(data):
    days = data["days"]
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 44, 96
    ncols = (len(days) + lead + 6) // 7
    blank = [[False] * 7 for _ in range(ncols)]
    cells, months, seen = [], [], set()
    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        blank[col][row] = (c == 0)
        delay = 1.0 + col * 0.03 + row * 0.02
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step}" y="{gy + row * step}" '
            f'width="{cell}" height="{cell}" rx="3" fill="{BLUE[level_for(c)]}">'
            f'<title>{day["date"]}: {c} contribution{"s" if c != 1 else ""}</title></rect>'
        )
    right = gx + ncols * step - 3
    labels = "".join(
        f'<text x="{gx + col * step}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
        for col, m in months if col < ncols - 12
    )
    legend_x = right - len(BLUE) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14}" y="{gy + 7 * step + 6}" width="11" height="11" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(BLUE)
    )
    h = gy + 7 * step + 44
    fish_svg = build_heatmap_fish(blank, ncols, gx, gy, cell, step)
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="r" {d(0.8)} x="42" y="62" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="{TECH}">in blue</tspan></text>
<text class="f" {d(0.8)} x="{right}" y="60" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">REFRESHED DAILY</text>
{''.join(cells)}
{fish_svg}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{gy + 7 * step + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>
{legend}
<text x="{legend_x + len(BLUE) * 14 + 2}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    write("heatmap.svg", svg(W, h, body, ["serif", "serif-i", "mono"],
                             f'Contribution graph: {data["total_contributions"]:,} contributions in the last year'))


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
    stack_card()
    stars = repo_stars()
    for i, (name, desc, lang, color) in enumerate(REPOS):
        repo_card(i, name, desc, lang, color, stars.get(name))
    for i, (out_name, name, desc, lang, color, star_key) in enumerate(EXTRA_PROJECTS):
        repo_card(i, name, desc, lang, color, stars.get(star_key) if star_key else None, out_name=out_name, delay_base=4.95)
    for slug, t1, t2, dl in [
        ("contributions", "GitHub", "contributions", 0.7),
        ("stats", "GitHub", "statistics", 1.8),
        ("about", "About", "me", 3.7),
        ("stack", "Tech", "stack", 3.9),
        ("coding", "Featured", "projects", 4.4),
        ("connect", "Connect", "with me", 5.2),
    ]:
        section_title(t1, t2, "dark", slug=slug, delay=dl)
        section_title(t1, t2, "light", slug=slug, delay=dl)
    heatmap(data)
