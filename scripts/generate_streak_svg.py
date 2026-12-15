#!/usr/bin/env python3
"""Generate an animated GitHub-streak SVG (squares light up one by one).
Works standalone; designed to run in a GitHub Action daily to stay live.
Usage: python generate_streak_svg.py [username] [output.svg]
"""
import sys, json, os, datetime, urllib.request

USER = sys.argv[1] if len(sys.argv) > 1 else "GauriG05"
OUT  = sys.argv[2] if len(sys.argv) > 2 else "streak.svg"

def get_data(user):
    # prefer the snapshot fetch_contributions.py just scraped from github itself,
    # so this graph and stats.svg always agree on the numbers
    snap = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "contributions.json")
    if os.path.exists(snap):
        d = json.load(open(snap, encoding="utf-8"))
        if d.get("username", "").lower() == user.lower() and all("level" in x for x in d["days"]):
            return {"contributions": d["days"], "total": {"lastYear": d["total_contributions"]}}
    url = f"https://github-contributions-api.jogruber.de/v4/{user}?y=last"
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        # fallback to a local snapshot if the API is unreachable
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contrib.json")
        if os.path.exists(here):
            print("API failed (%s); using local contrib.json" % e)
            return json.load(open(here, encoding="utf-8"))
        raise

data = get_data(USER)
contribs = data["contributions"]
total = data["total"]["lastYear"]

# ---- layout ----
CELL, GAP, RAD, LEFT, TOP = 13, 3, 2.5, 34, 24
COLORS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
FLASH = "#b4ffaa"
GRAY = "#7d8590"
MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

n = len(contribs)
NW = (n + 6) // 7
W = LEFT + NW*(CELL+GAP) + 6
H = TOP + 7*(CELL+GAP) + 22

# timing (seconds)
REVEAL, DUR = 3.6, 0.55
maxorder = (NW-1) + 6*0.55

rects, labels = [], []
sd = datetime.date.fromisoformat(contribs[0]["date"])
last_m = None
for wk in range(NW):
    d = sd + datetime.timedelta(days=wk*7)
    if d.month != last_m:
        last_m = d.month
        labels.append(f'<text class="lbl" x="{LEFT+wk*(CELL+GAP)}" y="{TOP-8}">{MONTHS[d.month-1]}</text>')
for name, r in [("Mon",1),("Wed",3),("Fri",5)]:
    labels.append(f'<text class="lbl" x="2" y="{TOP+r*(CELL+GAP)+CELL-2}">{name}</text>')

for i, c in enumerate(contribs):
    wk, row, lvl = i//7, i%7, c["level"]
    x = LEFT + wk*(CELL+GAP); y = TOP + row*(CELL+GAP)
    delay = round((wk + row*0.55)/maxorder * REVEAL, 3)
    cls = "c g" if lvl >= 1 else "c e"
    rects.append(
        f'<rect class="{cls}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="{RAD}" '
        f'fill="{COLORS[lvl]}" style="animation-delay:{delay}s"/>'
    )


def build_fish_path():
    """Build a smooth SVG path through strictly zero-contribution cells (left -> right)."""
    step = CELL + GAP
    blank = [[False] * 7 for _ in range(NW)]
    for i, c in enumerate(contribs):
        blank[i // 7][i % 7] = (c["level"] == 0)

    def cx(wk):
        return LEFT + wk * step + CELL / 2

    def cy(r):
        return TOP + r * step + CELL / 2

    # DP across full columns 0..NW-2 (and optionally NW-1 if reachable horizontally)
    max_wk = NW - 1 if any(blank[NW - 1][r] for r in range(7)) else NW - 2
    dp = [{} for _ in range(NW)]
    parent = [{} for _ in range(NW)]
    for r in range(7):
        if blank[0][r]:
            dp[0][r] = abs(r - 3) * 0.5
            parent[0][r] = None

    last_wk = 0
    for wk in range(1, max_wk + 1):
        for r in range(7):
            if not blank[wk][r]:
                continue
            best_cost, best_pr = None, None
            for pr, prev_cost in dp[wk - 1].items():
                if r == pr:
                    step_cost = 0.0
                elif abs(r - pr) == 1 and (blank[wk - 1][r] or blank[wk][pr]):
                    step_cost = 12.0
                else:
                    continue
                cand = prev_cost + step_cost + abs(r - 3) * 0.05
                if best_cost is None or cand < best_cost:
                    best_cost, best_pr = cand, pr
            if best_cost is not None:
                dp[wk][r] = best_cost
                parent[wk][r] = best_pr
                last_wk = wk

    # Prefer ending at NW-1 only if it doesn't force extra detours over NW-2
    if last_wk == NW - 1 and dp[NW - 2]:
        best_last = min(dp[NW - 1].values())
        best_prev = min(dp[NW - 2].values())
        if best_last > best_prev + 6.0:
            last_wk = NW - 2

    end_r = min(dp[last_wk], key=lambda r: dp[last_wk][r])
    cols_rows = []
    cur_r = end_r
    for wk in range(last_wk, -1, -1):
        cols_rows.append((wk, cur_r))
        cur_r = parent[wk][cur_r]
    cols_rows.reverse()

    # Convert (wk, r) sequence into orthogonal centerline waypoints with smooth rounded corners
    pts = [(cx(cols_rows[0][0]), cy(cols_rows[0][1]))]
    for idx in range(1, len(cols_rows)):
        pwk, pr = cols_rows[idx - 1]
        wk, r = cols_rows[idx]
        if r != pr:
            if blank[pwk][r]:
                pts.append((cx(pwk), cy(r)))
            else:
                pts.append((cx(wk), cy(pr)))
        pts.append((cx(wk), cy(r)))

    # Simplify collinear points
    simp = [pts[0]]
    for p in pts[1:]:
        if len(simp) >= 2:
            x0, y0 = simp[-2]
            x1, y1 = simp[-1]
            x2, y2 = p
            if (x0 == x1 == x2) or (y0 == y1 == y2):
                simp[-1] = p
                continue
        simp.append(p)

    # Emit SVG path with gentle quadratic corners inside blank cells
    cmds = [f"M {simp[0][0]:.1f} {simp[0][1]:.1f}"]
    rad = 4.0
    for i in range(1, len(simp) - 1):
        x0, y0 = simp[i - 1]
        x1, y1 = simp[i]
        x2, y2 = simp[i + 1]
        dx1, dy1 = x1 - x0, y1 - y0
        dx2, dy2 = x2 - x1, y2 - y1
        l1 = (dx1 * dx1 + dy1 * dy1) ** 0.5 or 1.0
        l2 = (dx2 * dx2 + dy2 * dy2) ** 0.5 or 1.0
        r_in = min(rad, l1 * 0.4)
        r_out = min(rad, l2 * 0.4)
        ax, ay = x1 - dx1 / l1 * r_in, y1 - dy1 / l1 * r_in
        bx, by = x1 + dx2 / l2 * r_out, y1 + dy2 / l2 * r_out
        cmds.append(f"L {ax:.1f} {ay:.1f} Q {x1:.1f} {y1:.1f} {bx:.1f} {by:.1f}")
    cmds.append(f"L {simp[-1][0]:.1f} {simp[-1][1]:.1f}")
    return " ".join(cmds)


fish_path = build_fish_path()
FISH_DUR = 14
FISH_BEGIN = 0.8
fish_svg = (
    f'<g id="fish" opacity="0">'
    f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.04;0.95;1" '
    f'dur="{FISH_DUR}s" begin="{FISH_BEGIN}s" repeatCount="indefinite"/>'
    f'<animateMotion path="{fish_path}" dur="{FISH_DUR}s" begin="{FISH_BEGIN}s" '
    f'repeatCount="indefinite" rotate="auto"/>'
    f'<g>'
    f'<animateTransform attributeName="transform" type="translate" '
    f'values="0 -1.1;0 1.1;0 -1.1" dur="1.3s" repeatCount="indefinite"/>'
    f'<path d="M -2.5 0 L -5.6 -2.6 Q -4.6 0 -5.6 2.6 Z" fill="#58a6ff" opacity="0.9">'
    f'<animateTransform attributeName="transform" type="rotate" '
    f'values="-18 -2.5 0;18 -2.5 0;-18 -2.5 0" dur="0.45s" repeatCount="indefinite"/>'
    f'</path>'
    f'<path d="M -2.8 0 C -1.4 -2.9 2.6 -3.0 4.8 0 C 2.6 3.0 -1.4 2.9 -2.8 0 Z" fill="#58a6ff"/>'
    f'<path d="M -1.4 -0.8 C 0.2 -2.1 2.2 -1.9 3.4 -0.6 C 1.8 -1.0 0.0 -1.0 -1.4 -0.8 Z" fill="#79c0ff" opacity="0.85"/>'
    f'<circle cx="3.0" cy="-0.6" r="0.7" fill="#0d1117"/>'
    f'</g></g>'
)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">
<style>
  text.lbl {{ fill:{GRAY}; font-size:13px; font-weight:600; }}
  text.total {{ fill:#e6edf3; font-size:15px; font-weight:700; }}
  .c {{ transform-box:fill-box; transform-origin:center; opacity:0; animation:pop {DUR}s ease-out both; }}
  .g {{ animation:pop {DUR}s ease-out both, flash {DUR+0.15}s ease-out both; }}
  @keyframes pop {{ 0%{{opacity:0;transform:scale(.2)}} 60%{{opacity:1;transform:scale(1.1)}} 100%{{opacity:1;transform:scale(1)}} }}
  @keyframes flash {{ 0%{{filter:brightness(2.4)}} 45%{{filter:brightness(2.4)}} 100%{{filter:brightness(1)}} }}
  @media (prefers-reduced-motion: reduce) {{ .c {{ opacity:1 !important; animation:none !important; }} #fish {{ display:none; }} }}
</style>
<rect width="{W}" height="{H}" fill="none"/>
{''.join(labels)}
{''.join(rects)}
{fish_svg}
<text class="total" x="{LEFT}" y="{H-6}">{total:,} contributions in the last year</text>
</svg>'''

with open(OUT, "w", encoding="utf-8") as f:
    f.write(svg)
print(f"Wrote {OUT}: {n} days, {total:,} contributions, {len(svg)//1024} KB")
