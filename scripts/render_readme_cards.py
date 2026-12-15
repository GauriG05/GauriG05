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
SOURCE_PREPPED = os.path.join(ROOT, "source-prepped.png")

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
def hero_portrait(px=516, py=44, size=332):
    """Render a crisp, high-contrast zoomable ASCII/code portrait from source-prepped.png."""
    if os.path.exists(SOURCE_PREPPED):
        import numpy as np
        from PIL import Image

        arr = np.asarray(Image.open(SOURCE_PREPPED).convert("L"), dtype=np.float32) / 255.0
        ih, iw = arr.shape
        cols, rows = 148, 108
        ch, cw = ih / rows, iw / cols
        step_y = size / rows
        font_size = step_y * 1.18  # overlap slightly vertically to eliminate scanline gaps
        buckets = (
            " ",
            ".'`",
            ":;-~",
            "+=<>",
            "rxcs",
            "01ae",
            "%#&8",
            "@MWB",
        )
        rows_svg = []
        for r in range(rows):
            y0, y1 = int(r * ch), max(int((r + 1) * ch), int(r * ch) + 1)
            chars = []
            for c in range(cols):
                x0, x1 = int(c * cw), max(int((c + 1) * cw), int(c * cw) + 1)
                patch = arr[y0:y1, x0:x1]
                v = 0.58 * float(patch.mean()) + 0.42 * float(patch.min())
                if v >= 0.92:
                    chars.append(" ")
                    continue
                dark = (1.0 - v) ** 0.68
                b_idx = max(1, min(len(buckets) - 1, int(dark * (len(buckets) - 1) + 0.5)))
                bucket = buckets[b_idx]
                chars.append(bucket[(r * 7 + c * 13) % len(bucket)])
            line = "".join(chars)
            if line.strip():
                y = py + (r + 0.82) * step_y
                rows_svg.append(
                    f'<text class="f" style="animation-delay:{0.20 + r * 0.014:.3f}s;animation-duration:.35s" '
                    f'xml:space="preserve" x="{px}" y="{y:.1f}" font-size="{font_size:.2f}" '
                    f'textLength="{size}" lengthAdjust="spacing">{escape(line)}</text>'
                )
        return (
            f'<g fill="{INK}" stroke="{INK}" stroke-width="0.16" stroke-linejoin="round" font-weight="700" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">{"".join(rows_svg)}</g>'
        )

    src = open(PORTRAIT, encoding="utf-8").read()
    rows = re.findall(r'<text xml:space="preserve"[^>]*\by="([\d.]+)"[^>]*>(.*?)</text>', src, re.S)
    portrait = [
        f'<text class="f" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
        f'xml:space="preserve" x="20" y="{y}" fill="{INK}" font-size="7.2" '
        f'textLength="800" lengthAdjust="spacing">{txt}</text>'
        for i, (y, txt) in enumerate(rows)
    ]
    return (
        f'<g transform="translate(520 46) scale(0.41) translate(-20 -37)" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">{"".join(portrait)}</g>'
    )


def hero():
    h = 420
    intro_1 = [
        "I build intelligent AI systems, agentic RAG pipelines,",
        "conversational AI agents, and workflow automations.",
    ]
    intro_2 = [
        "I love solving complex problems, exploring creative ideas,",
        "and turning them into practical, scalable solutions.",
    ]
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
  <rect class="live" x="48" y="46" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="66" y="54" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">AI ENGINEER / GEN AI ENGINEER</text>
</g>
<text class="r" {d(0.15)} x="44" y="176" font-family="{SERIF}" font-size="116" letter-spacing="-2.5" fill="{INK}">Gauri</text>
<text class="r" {d(0.3)} x="44" y="270" font-family="{SERIF}" font-style="italic" font-size="116" letter-spacing="-2.5" fill="url(#shine)">Gaikwad</text>
<g class="r" {d(0.55)}>
  {text_lines(48, 318, intro_1, 22, f'font-family="{SANS}" font-size="15.5" fill="{INK_SOFT}"')}
  {text_lines(48, 368, intro_2, 22, f'font-family="{SANS}" font-size="15.5" fill="{INK_SOFT}"')}
</g>
{hero_portrait()}
"""
    write("hero.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                          "Gauri Tanaji Gaikwad. AI Engineer / Gen AI Engineer. I build intelligent AI systems, agentic RAG pipelines, conversational AI agents, and workflow automations. I love solving complex problems, exploring creative ideas, and turning them into practical, scalable solutions."))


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
REPO_W, REPO_H = 880 / 3 - 8, 186
REPOS = [
    ("industrialops-ai", "AI-powered industrial service intelligence, RAG retrieval, and workflow automation.", ["Python", "RAG", "Automation"], TECH, False),
    ("niel-industrial-ai", "Agentic RAG platform for industrial equipment specs, lead capture, and support.", ["Python", "Agentic RAG"], STUDIO, False),
    ("Figmentaa", "Conversational discovery agent with RAG, n8n workflows, Supabase, and Discord.", ["TypeScript", "RAG", "n8n", "Supabase"], LEARN, True),
]
EXTRA_PROJECTS = [
    ("proj-anant-residency.svg", "Anant Residency", "Next.js & Supabase property platform with rent ledgers, OCR, and offline sync.", ["Next.js", "Supabase", "OCR"], STUDIO, None, False),
    ("proj-autonomous-ticket-agent.svg", "Autonomous Ticket Agent", "Playwright & WebSocket booking hub with human-in-the-loop payment safety.", ["Node.js", "Playwright", "WebSocket"], LEARN, None, False),
    ("repo-gauri-n8n-workflows.svg", "gauri-n8n-workflows", "n8n automation suite for invoices, LinkedIn content, support, and RAG chat.", ["n8n", "LLMs", "RAG"], TECH, "gauri-n8n-workflows", False),
]

CARD_THEMES = {
    TECH: {
        "bg0": "#eef3ff",
        "bg1": "#f7f9ff",
        "border": "#c5d3ff",
        "divider": "#d8e2ff",
        "pill_bg": "#ffffff",
        "pill_border": "#cad7ff",
        "badge_bg": "#e1e9ff",
        "badge_border": "#b9cbff",
        "accent": TECH,
        "icon_fg": TECH,
        "ring_opacity": "0.10",
    },
    STUDIO: {
        "bg0": "#fff0ef",
        "bg1": "#fff8f7",
        "border": "#f8c7c3",
        "divider": "#fadbda",
        "pill_bg": "#ffffff",
        "pill_border": "#f7cbc7",
        "badge_bg": "#fde2e0",
        "badge_border": "#f5b8b3",
        "accent": STUDIO,
        "icon_fg": STUDIO,
        "ring_opacity": "0.10",
    },
    LEARN: {
        "bg0": "#fff8e1",
        "bg1": "#fffdf4",
        "border": "#f2da83",
        "divider": "#f6e6aa",
        "pill_bg": "#ffffff",
        "pill_border": "#f0d77d",
        "badge_bg": "#fdf0c2",
        "badge_border": "#ebd06b",
        "accent": LEARN,
        "icon_fg": INK,
        "ring_opacity": "0.18",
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
            out.append(f'<circle cx="{cx + pad_x + 2.5:.1f}" cy="{cy + pill_h / 2:.1f}" r="2.5" fill="{dot_color}" opacity="0.9"/>')
            tx += dot_w
        out.append(
            f'<text x="{tx:.1f}" y="{cy + pill_h * 0.67:.1f}" font-family="{font_family}" '
            f'font-size="{font_size}" fill="{fg}">{escape(label)}</text>'
        )
        cx += pw + gap_x
    return "".join(out), rows_used


def repo_card(i, name, desc, stack, color, stars=None, out_name=None, delay_base=4.6, is_live=False):
    delay = delay_base + i * 0.12
    ct = CARD_THEMES[color]
    title_size = 15.8 if len(name) > 20 else 17.5
    pills = list(stack)
    if stars:
        pills.append(f"★ {stars}")
    pills_svg, _ = render_pills(
        pills, 24, REPO_H - 42, REPO_W - 48,
        bg=ct["pill_bg"], border=ct["pill_border"], fg=INK_SOFT,
        font_family=MONO, font_size=10.5, pill_h=22, pad_x=6.5, gap_x=5,
    )
    if is_live:
        top_badge = (
            f'<rect x="{REPO_W - 76:.1f}" y="22" width="52" height="20" rx="10" fill="#e1e9ff" stroke="#b9cbff" stroke-width="1"/>'
            f'<rect class="live" x="{REPO_W - 67:.1f}" y="29" width="6" height="6" rx="1.5" fill="{TECH}"/>'
            f'<text x="{REPO_W - 56:.1f}" y="35.5" font-family="{MONO}" font-size="10" fill="{TECH}">LIVE</text>'
        )
    else:
        top_badge = f'<text class="nu" style="animation-delay:{delay + 0.6:.2f}s" x="{REPO_W - 24:.1f}" y="38" text-anchor="end" font-family="{MONO}" font-size="13" fill="{ct["icon_fg"]}">&#8599;</text>'
    gid = re.sub(r"[^a-zA-Z0-9]", "", name)
    body = f"""
<defs>
  <clipPath id="rc-{gid}"><rect width="{REPO_W:.3f}" height="{REPO_H}" rx="14"/></clipPath>
  <linearGradient id="rg-{gid}" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{ct["bg0"]}"/><stop offset="1" stop-color="{ct["bg1"]}"/>
  </linearGradient>
</defs>
<g clip-path="url(#rc-{gid})">
  <rect width="{REPO_W:.3f}" height="{REPO_H}" fill="url(#rg-{gid})"/>
  <rect width="{REPO_W:.3f}" height="3.5" fill="{ct["accent"]}"/>
  <circle cx="{REPO_W - 34:.1f}" cy="{REPO_H - 28}" r="54" fill="none" stroke="{ct["accent"]}" stroke-opacity="{ct["ring_opacity"]}" stroke-width="1.5"/>
</g>
<rect x="0.5" y="0.5" width="{REPO_W - 1:.3f}" height="{REPO_H - 1}" rx="14" fill="none" stroke="{ct["border"]}"/>
<g class="r" {d(delay)}>
  <rect x="24" y="29" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="38" font-family="{SANS}" font-weight="600" font-size="{title_size}" fill="{INK}">{escape(name)}</text>
  {top_badge}
  {text_lines(24, 68, wrap(desc, 34), 20, f'font-family="{SANS}" font-size="13.5" fill="{INK_SOFT}"')}
  <rect x="24" y="{REPO_H - 54}" width="{REPO_W - 48:.1f}" height="1" fill="{ct["divider"]}"/>
  {pills_svg}
</g>
"""
    stack_label = ", ".join(stack)
    write(out_name or f"repo-{name}.svg", svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"],
                                              f"{name}: {desc} Tech stack: {stack_label}.",
                                              left=4 * i, right=8 - 4 * i))


def about_card():
    h = 200
    ct = CARD_THEMES[TECH]
    lines = [
        "With a foundation in AI & Data Science, I enjoy diving into unfamiliar challenges, debugging",
        "tough edge cases, and continuously sharpening how I design reliable, human-centered software.",
        "Away from the screen, I fuel that curiosity through drawing, dancing, acting, music, and travel.",
    ]
    third = W / 3
    body = f"""
<defs>
  <clipPath id="ab-clip"><rect width="{W}" height="{h}" rx="14"/></clipPath>
  <linearGradient id="ab-bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{ct["bg0"]}"/><stop offset="0.55" stop-color="{ct["bg1"]}"/><stop offset="1" stop-color="#fffbf0"/>
  </linearGradient>
</defs>
<g clip-path="url(#ab-clip)">
  <rect width="{W}" height="{h}" fill="url(#ab-bg)"/>
  <rect x="0" y="0" width="{third:.2f}" height="3.5" fill="{TECH}"/>
  <rect x="{third:.2f}" y="0" width="{third:.2f}" height="3.5" fill="{STUDIO}"/>
  <rect x="{third * 2:.2f}" y="0" width="{third + 1:.2f}" height="3.5" fill="{LEARN}"/>
  <circle cx="{W - 56}" cy="{h - 32}" r="74" fill="none" stroke="{TECH}" stroke-opacity="0.08" stroke-width="1.5"/>
</g>
<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="14" fill="none" stroke="{ct["border"]}"/>
<g class="f" {d(0.8)}>
  <rect x="40" y="34" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="58" y="42" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">GAURIG05  ·  AI &amp; DATA SCIENCE  ·  BEYOND CODE</text>
</g>
<text class="r" {d(0.9)} x="40" y="86" font-family="{SERIF}" font-size="36" fill="{INK}">Turning unstructured data into <tspan font-style="italic" fill="{TECH}">intelligent workflows.</tspan></text>
<g class="r" {d(1.05)}>
  {text_lines(40, 116, lines, 19, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
</g>
<rect class="f" {d(1.1)} x="40" y="167" width="{W - 80}" height="1" fill="{ct["divider"]}"/>
<text class="f" {d(1.15)} x="40" y="186" font-family="{MONO}" font-size="11.5" letter-spacing="0.8" fill="{MUTED}">AMBITIOUS &amp; GOAL-ORIENTED  ·  CREATIVE MINDSET  ·  EXPLORING NEW HORIZONS</text>
"""
    write("about.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                           "About Gauri Tanaji Gaikwad: AI & Data Science foundation, creative mindset, drawing, dancing, acting, music, and travel."))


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


def stack_card():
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
        ct = CARD_THEMES[accent_key]
        pills_svg, rows_used = render_pills(
            techs, pad_x, 68, inner_w,
            bg="#ffffff", border=RULE, fg=INK_SOFT,
            font_family=SANS, font_size=12.5, pill_h=26, pad_x=10, gap_x=7, gap_y=8,
            dot_color=ct["accent"],
        )
        rendered.append((idx, num, title, len(techs), ct, icon_kind, pills_svg, rows_used))

    # Equalize height per pair row (2 columns x 3 rows)
    row_heights = []
    for r in range(3):
        max_rows = max(rendered[r * 2][7], rendered[r * 2 + 1][7])
        row_heights.append(68 + max_rows * 26 + (max_rows - 1) * 8 + 18)

    row_y = [0, row_heights[0] + GAP, row_heights[0] + GAP + row_heights[1] + GAP]
    total_h = sum(row_heights) + GAP * 2

    cards = []
    for idx, num, title, count, ct, icon_kind, pills_svg, _ in rendered:
        r_idx, c_idx = divmod(idx, 2)
        x = c_idx * (card_w + GAP)
        y = row_y[r_idx]
        ch = row_heights[r_idx]
        cards.append(
            f'<g transform="translate({x:.1f} {y})">'
            f'<g class="r" {d(4.0 + idx * 0.06)}>'
            f'<rect x="0.5" y="0.5" width="{card_w - 1:.1f}" height="{ch - 1}" rx="14" fill="{PAPER}" stroke="{RULE}"/>'
            f'<rect x="{pad_x}" y="18" width="30" height="30" rx="8" fill="{ct["badge_bg"]}" stroke="{ct["badge_border"]}" stroke-width="1"/>'
            f'<g transform="translate({pad_x + 7} 25)">{stack_icon(icon_kind, ct["icon_fg"])}</g>'
            f'<text x="{pad_x + 40}" y="38" font-family="{SANS}" font-weight="600" font-size="15.5" fill="{INK}">{escape(title)}</text>'
            f'<text x="{card_w - pad_x}" y="37" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.6" fill="{MUTED}">{num} · {count}</text>'
            f'<rect x="{pad_x}" y="56" width="{inner_w:.1f}" height="1" fill="{PAPER_DEEP}"/>'
            f'{pills_svg}'
            f'</g></g>'
        )

    write("stack.svg", svg(W, total_h, "".join(cards), ["sans", "sans-b", "mono"],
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
    }
    return icons[kind]


CONNECT_CARDS = [
    ("github", "GitHub", "@GauriG05", "CODE & REPOS", TECH, "github", 0),
    ("linkedin", "LinkedIn", "/in/gaurigaikwad05", "NETWORK", TECH, "linkedin", 1),
    ("gmail", "Gmail", "gaikwadgauri05@gmail.com", "COMPOSE", STUDIO, "gmail", 2),
]


def connect_cards():
    cw = 880 / 3 - 8  # 285.333 matching 3-column grid
    ch = 96
    extra_css = (
        ".conn-box{transition:stroke .2s ease}"
        "svg:hover .conn-box{stroke-opacity:.9}"
    )
    for idx, (slug, name, subtitle, tag, accent_key, icon_kind, pos) in enumerate(CONNECT_CARDS):
        ct = CARD_THEMES[accent_key]
        delay = 5.3 + idx * 0.08
        body = f"""
<g class="r" {d(delay)}>
  <rect class="conn-box" x="0.5" y="0.5" width="{cw - 1:.3f}" height="{ch - 1}" rx="14" fill="{PAPER}" stroke="{RULE}"/>
  <rect x="20" y="20" width="36" height="36" rx="9" fill="{ct["badge_bg"]}" stroke="{ct["badge_border"]}" stroke-width="1"/>
  <g transform="translate(28 28)">{connect_icon(icon_kind, ct["icon_fg"])}</g>
  <text x="68" y="35" font-family="{SANS}" font-weight="600" font-size="15.5" fill="{INK}">{escape(name)}</text>
  <text x="68" y="51" font-family="{MONO}" font-size="9.5" letter-spacing="0.6" fill="{ct["icon_fg"]}">{escape(tag)}</text>
  <rect x="{cw - 44:.1f}" y="22" width="26" height="26" rx="8" fill="#ffffff" stroke="{RULE}" stroke-width="1"/>
  <text class="nu" style="animation-delay:{delay + 0.5:.2f}s" x="{cw - 31:.1f}" y="39.5" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{ct["icon_fg"]}">&#8599;</text>
  <text x="20" y="78" font-family="{MONO}" font-size="11.5" fill="{MUTED}">{escape(subtitle)}</text>
</g>
"""
        write(
            f"connect-{slug}.svg",
            svg(cw, ch, body, ["sans", "sans-b", "mono"], f"{name}: {subtitle}",
                extra_css=extra_css, left=4 * pos, right=8 - 4 * pos, bottom=GAP),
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
CELL_MOVE_DURATION_MS = 220  # fast, lively swim speed (~66 px/s, ~4.5 cells/sec)


def level_for(c):
    return 0 if c == 0 else 1 if c <= 5 else 2 if c <= 15 else 3 if c <= 30 else 4 if c <= 50 else 5


def build_heatmap_fish(valid, blocked, ncols, gx, gy, cell, step):
    """Build a grid-aligned, obstacle-avoiding fish tour moving straight until encountering an obstacle."""
    def cx(col):
        return gx + col * step + cell / 2

    def cy(row):
        return gy + row * step + cell / 2

    DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

    # Largest 4-connected component of passable (in-bounds, valid, unblocked) cells
    visited = set()
    best_comp = set()
    for col in range(ncols):
        for row in range(7):
            if not valid[col][row] or blocked[col][row] or (col, row) in visited:
                continue
            comp = set()
            q = deque([(col, row)])
            visited.add((col, row))
            while q:
                cc, cr = q.popleft()
                comp.add((cc, cr))
                for dc, dr in DIRS:
                    nc, nr = cc + dc, cr + dr
                    if 0 <= nc < ncols and 0 <= nr < 7 and valid[nc][nr] and not blocked[nc][nr] and (nc, nr) not in visited:
                        visited.add((nc, nr))
                        q.append((nc, nr))
            if len(comp) > len(best_comp):
                best_comp = comp

    if len(best_comp) < 2:
        return ""

    seed_val = os.environ.get("FISH_SEED")
    rng = random.Random(int(seed_val)) if seed_val is not None else random.Random()

    def is_valid_cell(cell_pos):
        c, r = cell_pos
        return 0 <= c < ncols and 0 <= r < 7 and valid[c][r] and not blocked[c][r] and cell_pos in best_comp

    def bfs_path(src, dst):
        """Shortest strictly orthogonal path around obstacles to close the animation loop smoothly."""
        if src == dst:
            return [src]
        q = deque([src])
        prev = {src: None}
        while q:
            cur = q.popleft()
            if cur == dst:
                break
            cc, cr = cur
            for dc, dr in DIRS:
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

    # 1. Randomly pick starting cell (with at least one valid neighbor) and initial direction
    candidates_start = [cell_pos for cell_pos in sorted(best_comp) if any(is_valid_cell((cell_pos[0] + dc, cell_pos[1] + dr)) for dc, dr in DIRS)]
    cur = rng.choice(candidates_start)
    init_dirs = [dv for dv in DIRS if is_valid_cell((cur[0] + dv[0], cur[1] + dv[1]))]
    dvec = rng.choice(init_dirs)

    tour = [cur]
    seen_cols = {cur[0]}
    seen_rows = {cur[1]}

    # 2. Move one cell at a time in current direction; turn randomly only when an obstacle is reached
    for step_i in range(420):
        nxt = (cur[0] + dvec[0], cur[1] + dvec[1])
        if is_valid_cell(nxt):
            cur = nxt
            tour.append(cur)
        else:
            # Obstacle (calendar boundary or blocked contribution cell): avoid immediate reversal unless forced
            rev = (-dvec[0], -dvec[1])
            turn_cands = [dv for dv in DIRS if dv != rev and is_valid_cell((cur[0] + dv[0], cur[1] + dv[1]))]
            if not turn_cands:
                turn_cands = [dv for dv in DIRS if is_valid_cell((cur[0] + dv[0], cur[1] + dv[1]))]
            if not turn_cands:
                break
            dvec = rng.choice(turn_cands)
            cur = (cur[0] + dvec[0], cur[1] + dvec[1])
            tour.append(cur)
        seen_cols.add(cur[0])
        seen_rows.add(cur[1])
        if step_i >= 240 and len(seen_cols) >= min(48, ncols - 5) and len(seen_rows) == 7:
            break

    # 3. Smoothly close the loop back to start cell along valid orthogonal cells (no teleportation)
    back = bfs_path(tour[-1], tour[0])
    if len(back) > 1:
        tour.extend(back[1:])

    if len(tour) < 2:
        return ""

    # Convert to SVG pixel centers and collapse strictly collinear runs in the same direction
    pts = [(cx(c), cy(r)) for c, r in tour]
    sim_pts = [pts[0]]
    for pt in pts[1:]:
        if len(sim_pts) >= 2:
            x0, y0 = sim_pts[-2]
            x1, y1 = sim_pts[-1]
            x2, y2 = pt
            if (abs(x0 - x1) < 1e-6 and abs(x1 - x2) < 1e-6) or (abs(y0 - y1) < 1e-6 and abs(y1 - y2) < 1e-6):
                if (x1 - x0) * (x2 - x1) >= 0 and (y1 - y0) * (y2 - y1) >= 0:
                    sim_pts[-1] = pt
                    continue
        sim_pts.append(pt)

    # Build smooth orthogonal SVG path with small 2.4px fillets at 90-degree obstacle turns
    cmds = [f"M {sim_pts[0][0]:.1f} {sim_pts[0][1]:.1f}"]
    vert_s = [0.0]
    rad = 2.4
    total_len = 0.0
    prev_end = sim_pts[0]

    for i in range(1, len(sim_pts) - 1):
        x0, y0 = sim_pts[i - 1]
        x1, y1 = sim_pts[i]
        x2, y2 = sim_pts[i + 1]
        dx1, dy1 = x1 - x0, y1 - y0
        dx2, dy2 = x2 - x1, y2 - y1
        l1 = math.hypot(dx1, dy1)
        l2 = math.hypot(dx2, dy2)
        if l1 == 0 or l2 == 0:
            vert_s.append(total_len)
            continue
        dot = (dx1 * dx2 + dy1 * dy2) / (l1 * l2)
        if dot < -0.5:
            total_len += math.hypot(x1 - prev_end[0], y1 - prev_end[1])
            cmds.append(f"L {x1:.1f} {y1:.1f}")
            vert_s.append(total_len)
            prev_end = (x1, y1)
        else:
            r_in = min(rad, l1 * 0.35)
            r_out = min(rad, l2 * 0.35)
            ax, ay = x1 - dx1 / l1 * r_in, y1 - dy1 / l1 * r_in
            bx, by = x1 + dx2 / l2 * r_out, y1 + dy2 / l2 * r_out
            total_len += math.hypot(ax - prev_end[0], ay - prev_end[1])
            cmds.append(f"L {ax:.1f} {ay:.1f} Q {x1:.1f} {y1:.1f} {bx:.1f} {by:.1f}")
            q_len = math.hypot(bx - ax, by - ay) * 1.11
            vert_s.append(total_len + q_len * 0.5)
            total_len += q_len
            prev_end = (bx, by)

    ex, ey = sim_pts[-1]
    total_len += math.hypot(ex - prev_end[0], ey - prev_end[1])
    cmds.append(f"L {ex:.1f} {ey:.1f}")
    vert_s.append(total_len)
    total_len = max(total_len, 1.0)

    cell_sec = max(0.08, CELL_MOVE_DURATION_MS / 1000.0)
    speed = step / cell_sec
    dur = round(total_len / speed, 2)

    scales = []
    rotates = []
    for i in range(1, len(sim_pts)):
        t_start = vert_s[i - 1] / total_len
        dx = sim_pts[i][0] - sim_pts[i - 1][0]
        dy = sim_pts[i][1] - sim_pts[i - 1][1]
        if abs(dx) >= abs(dy):
            sc = "1 1" if dx >= 0 else "-1 1"
            ang = "0"
        else:
            sc = "1 1"
            ang = "90" if dy > 0 else "-90"
        scales.append((t_start, sc))
        rotates.append((t_start, ang))

    def fmt_kt(seq):
        return ";".join(f"{v:.6f}" for v in seq)

    def build_discrete(events):
        kt, vals = [], []
        last_t = -1.0
        for t_norm, v in events:
            nt = min(1.0, max(0.0, t_norm))
            if not kt:
                kt.append(0.0)
                vals.append(v)
                last_t = 0.0
            elif nt <= last_t + 1e-6:
                vals[-1] = v
            elif v != vals[-1]:
                kt.append(nt)
                vals.append(v)
                last_t = nt
        if kt[-1] < 1.0:
            kt.append(1.0)
            vals.append(vals[-1])
        return fmt_kt(kt), ";".join(vals)

    scale_kt, scale_vals = build_discrete(scales)
    rot_kt, rot_vals = build_discrete(rotates)
    path_str = " ".join(cmds)

    return (
        f'<g id="fish" opacity="0">'
        f'<animate attributeName="opacity" from="0" to="0.92" dur="0.6s" begin="1.6s" fill="freeze"/>'
        f'<animateMotion path="{path_str}" calcMode="paced" dur="{dur}s" begin="1.6s" repeatCount="indefinite" rotate="0"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="scale" values="{scale_vals}" '
        f'keyTimes="{scale_kt}" calcMode="discrete" dur="{dur}s" begin="1.6s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="rotate" values="{rot_vals}" '
        f'keyTimes="{rot_kt}" calcMode="discrete" dur="{dur}s" begin="1.6s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="0 -0.5;0 0.5;0 -0.5" dur="1.4s" repeatCount="indefinite"/>'
        f'<path d="M -4.2 0 L -10.2 -4.8 Q -8.0 0 -10.2 4.8 Z" fill="{INK_SOFT}" stroke="{PAPER}" stroke-width="0.7" stroke-linejoin="round">'
        f'<animateTransform attributeName="transform" type="rotate" '
        f'values="-16 -4.2 0;16 -4.2 0;-16 -4.2 0" dur="0.45s" repeatCount="indefinite"/>'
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
    valid = [[False] * 7 for _ in range(ncols)]
    blocked = [[False] * 7 for _ in range(ncols)]
    cells, months, seen = [], [], set()
    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        valid[col][row] = True
        blocked[col][row] = (c > 0)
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
    fish_svg = build_heatmap_fish(valid, blocked, ncols, gx, gy, cell, step)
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
         "Public repositories spanning industrial AI, discovery agents, and web tools.", 3.1, 0)
    tile("brand", "AUTOMATE", STUDIO, "#ffffff", str(WORKFLOW_COUNT), "workflows",
         "n8n pipelines for invoices, support, content, and RAG retrieval.", 3.35, 1)
    tile("learn", "ACTIVE", LEARN, INK, str(data["active_days"]), "days",
         "Days with GitHub contributions recorded over the last 12 months.", 3.6, 2)
    activity(data)
    about_card()
    stack_card()
    stars = repo_stars()
    for i, (name, desc, stack, color, is_live) in enumerate(REPOS):
        repo_card(i, name, desc, stack, color, stars.get(name), is_live=is_live)
    for i, (out_name, name, desc, stack, color, star_key, is_live) in enumerate(EXTRA_PROJECTS):
        repo_card(i, name, desc, stack, color, stars.get(star_key) if star_key else None, out_name=out_name, delay_base=4.95, is_live=is_live)
    connect_cards()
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
