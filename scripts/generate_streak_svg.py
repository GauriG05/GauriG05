#!/usr/bin/env python3
"""Generate an animated GitHub-streak SVG (squares light up one by one).
Works standalone; designed to run in a GitHub Action daily to stay live.
Usage: python generate_streak_svg.py [username] [output.svg]
"""
import sys, json, os, datetime, urllib.request, random
from collections import deque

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


def build_fish_animation():
    """Build a natural, randomized closed-loop swim tour strictly through blank cells."""
    step = CELL + GAP
    blank = [[False] * 7 for _ in range(NW)]
    for i, c in enumerate(contribs):
        blank[i // 7][i % 7] = (c["level"] == 0)

    def cx(wk):
        return LEFT + wk * step + CELL / 2

    def cy(r):
        return TOP + r * step + CELL / 2

    # Find largest 4-connected component of blank cells
    visited = set()
    best_comp = set()
    for wk in range(NW):
        for r in range(7):
            if not blank[wk][r] or (wk, r) in visited:
                continue
            comp = set()
            q = deque([(wk, r)])
            visited.add((wk, r))
            while q:
                cw, cr = q.popleft()
                comp.add((cw, cr))
                for dw, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nw_, nr_ = cw + dw, cr + dr
                    if 0 <= nw_ < NW and 0 <= nr_ < 7 and blank[nw_][nr_] and (nw_, nr_) not in visited:
                        visited.add((nw_, nr_))
                        q.append((nw_, nr_))
            if len(comp) > len(best_comp):
                best_comp = comp

    def bfs_path(src, dst):
        if src == dst:
            return [src]
        q = deque([src])
        prev = {src: None}
        while q:
            cur = q.popleft()
            if cur == dst:
                break
            cw, cr = cur
            for dw, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (cw + dw, cr + dr)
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

    interior = [c for c in best_comp if 4 <= c[0] <= NW - 6 and 1 <= c[1] <= 5] or sorted(best_comp)
    start = rng.choice(interior)
    tour = [start]
    cur = start
    dir_x = rng.choice([-1, 1])

    # Build 14 varied swimming legs across left/middle/right blank pockets, with pauses
    pause_indices = set()
    for leg in range(14):
        if leg % 4 == 1:
            # Sweep toward a random blank region across the grid
            zone_lo = 2 if dir_x < 0 else NW // 3
            zone_hi = NW // 2 if dir_x < 0 else NW - 3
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

    # Close the loop smoothly back to start
    back = bfs_path(cur, start)
    if len(back) > 1:
        tour.extend(back[1:])

    # Build path points + per-segment duration weights (with pauses)
    pts = [(cx(w), cy(r)) for w, r in tour]
    # Simplify strictly collinear consecutive points WITHOUT removing pause vertices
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

    # Construct path string and track cumulative arc length per vertex
    cmds = [f"M {sim_pts[0][0]:.1f} {sim_pts[0][1]:.1f}"]
    vert_s = [0.0]
    rad = 4.0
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
        # If reversing 180° or pausing, keep sharp vertex to avoid overshoot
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

    # Time schedule: ~82 px/sec swim speed + 0.8s pauses
    speed = 78.0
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
        # Tilt gently during vertical climbs/dives
        if abs(dy) > 1.0 and abs(dx) < 1.0:
            ang = 22 if dy > 0 else -22
        else:
            ang = 0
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

    # Deduplicate monotonic keyTimes for scale/tilt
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

    # ~1.4x x 1.5x (~2x visual area: 14.0 x 9.0 px) fish with tail wag, bobbing, facing flip, and pitch tilt
    return (
        f'<g id="fish" opacity="0">'
        f'<animate attributeName="opacity" from="0" to="1" dur="0.6s" begin="0.8s" fill="freeze"/>'
        f'<animateMotion path="{path_str}" keyPoints="{kp_str}" keyTimes="{kt_str}" '
        f'calcMode="linear" dur="{dur}s" begin="0.8s" repeatCount="indefinite" rotate="0"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="scale" values="{scale_vals}" '
        f'keyTimes="{scale_kt}" calcMode="discrete" dur="{dur}s" begin="0.8s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="rotate" values="{tilt_vals}" '
        f'keyTimes="{tilt_kt}" calcMode="discrete" dur="{dur}s" begin="0.8s" repeatCount="indefinite"/>'
        f'<g>'
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="0 -0.8;0 0.8;0 -0.8" dur="1.4s" repeatCount="indefinite"/>'
        f'<path d="M -3.0 0 L -7.2 -3.6 Q -5.8 0 -7.2 3.6 Z" fill="#58a6ff" opacity="0.95">'
        f'<animateTransform attributeName="transform" type="rotate" '
        f'values="-18 -3.0 0;18 -3.0 0;-18 -3.0 0" dur="0.42s" repeatCount="indefinite"/>'
        f'</path>'
        f'<path d="M -3.4 0 C -1.6 -4.3 3.6 -4.5 6.8 0 C 3.6 4.5 -1.6 4.3 -3.4 0 Z" fill="#58a6ff"/>'
        f'<path d="M -1.4 -1.1 C 0.6 -3.1 3.2 -2.8 4.8 -0.8 C 2.6 -1.4 0.4 -1.4 -1.4 -1.1 Z" fill="#79c0ff" opacity="0.88"/>'
        f'<circle cx="4.4" cy="-0.8" r="1.0" fill="#0d1117"/>'
        f'<circle cx="4.7" cy="-1.1" r="0.32" fill="#e6edf3"/>'
        f'</g></g></g></g>'
    )


fish_svg = build_fish_animation()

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
