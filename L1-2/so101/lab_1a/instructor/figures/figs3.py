"""Beginner-friendly figures for Section 5.2 of the Lab 1 instructor guide.

Uses the same everyday picture as lab_1a\\so101_servo_knobs.html:
P = spring, D = shock absorber, torque limit = strength cap.
Real data comes from the reference logs; the "quick jump" and "limit 300" panels come from the
same simplified one-joint model as the learner page and are labelled as simulated.

Usage: python figs3.py <reference_logs folder> <output folder>
"""
import csv
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, Polygon

LOGS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
RUN_COL = {1: "#2a78d6", 2: "#eb6834", 3: "#1baf7a", 4: "#eda100", 5: "#e87ba4"}
P_COL, D_COL, CAP_COL, LOAD_COL, TGT_COL, POS_COL = "#2e9b5a", "#7d4fc2", "#d23c3c", "#c7731b", "#8a8f98", "#2f6fd6"

plt.rcParams.update({
    "font.family": "Calibri", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.facecolor": SURFACE, "figure.facecolor": SURFACE,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titlecolor": INK, "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "legend.frameon": False,
})

RUNS = {1: "arm_forward_back_20261124_085906.csv", 2: "arm_forward_back_20261124_092302.csv",
        3: "arm_forward_back_20261124_092615.csv", 4: "arm_forward_back_20261124_092912.csv",
        5: "arm_forward_back_20261124_093417.csv"}


def load(run):
    rows = list(csv.DictReader(open(LOGS / RUNS[run])))
    col = lambda k: [float(r[k]) for r in rows]
    return col("t"), col("target_shoulder_lift"), col("pos_shoulder_lift"), col("load_shoulder_lift")


def holding(run):
    """Average error and load at 3/4 of each period (target at -20 deg, momentarily still)."""
    t, g, p, l = load(run)
    ids = [i for i in range(90, len(t)) if abs((t[i] % 3) / 3 - 0.75) < 0.012]
    return abs(sum(g[i] - p[i] for i in ids) / len(ids)), sum(l[i] for i in ids) / len(ids)


# ---------------------------------------------------------------- simplified joint model
# Same constants as so101_servo_knobs.html. Angle in deg (+ = lifting), push in % of full torque.
KP, KD, J, FRICTION, DT = 0.27, 0.0086, 0.0104, 0.02, 0.0005


def simulate(P, D, L, W, target, seconds, warm=0.0, every=0.01):
    th, w = 0.0, 0.0
    out = {"t": [], "tgt": [], "pos": [], "load": [], "sat": []}
    n, nxt = int((warm + seconds) / DT), warm
    for i in range(n):
        t = i * DT
        tg = target(t - warm)
        push = KP * P * (tg - th) - KD * D * w
        act = max(-L, min(L, push))
        acc = (act - W * math.cos(math.radians(th - 35)) - FRICTION * w) / J
        w += acc * DT
        th += w * DT
        if t >= nxt:
            out["t"].append(t - warm); out["tgt"].append(tg); out["pos"].append(th)
            out["load"].append(abs(act)); out["sat"].append(abs(act) >= 0.95 * L)
            nxt += every
    return out


def shade_sat(ax, t, flag, color=CAP_COL):
    start = None
    for i, f in enumerate(flag + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            ax.axvspan(t[start], t[i - 1], color=color, alpha=0.13, lw=0)
            start = None


def spring(ax, x0, y0, x1, y1, coils=6, amp=0.35, color=P_COL, lw=2.2):
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    pts = [(x0, y0), (x0 + ux * length * 0.12, y0 + uy * length * 0.12)]
    for k in range(coils * 2):
        f = 0.12 + 0.76 * (k + 0.5) / (coils * 2)
        s = amp if k % 2 == 0 else -amp
        pts.append((x0 + ux * length * f + nx * s, y0 + uy * length * f + ny * s))
    pts += [(x0 + ux * length * 0.88, y0 + uy * length * 0.88), (x1, y1)]
    ax.plot(*zip(*pts), color=color, lw=lw, solid_joinstyle="round")


# ======================================================================= F. the three knobs
fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.55))
for ax in axes:
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.2); ax.axis("off"); ax.set_aspect("equal")

ax = axes[0]
ax.plot([0.8, 0.8], [2.0, 5.0], color=TGT_COL, lw=2, ls=(0, (3, 2)))
ax.text(0.95, 5.05, "target", fontsize=7.5, color=INK2)
spring(ax, 0.8, 3.5, 7.0, 3.5, amp=0.55)
ax.add_patch(Circle((7.9, 3.5), 0.9, fc=POS_COL, ec="none"))
ax.annotate("", xy=(4.6, 1.75), xytext=(7.9, 1.75), arrowprops=dict(arrowstyle="-|>", color=P_COL, lw=1.4))
ax.text(5.0, 1.05, "pulls back", fontsize=7.5, color=P_COL)
ax.set_title("P = a spring", color=P_COL, fontsize=10.5)
ax.text(0, -0.15, "Bigger gap → bigger pull.\nHigher P = stronger spring.", fontsize=8, color=INK, va="top")

ax = axes[1]
ax.add_patch(FancyBboxPatch((1.0, 2.6), 5.0, 1.8, boxstyle="round,pad=0.05,rounding_size=0.25", fc="none", ec=D_COL, lw=2))
ax.add_patch(Rectangle((1.15, 2.75), 2.8, 1.5, fc=D_COL, alpha=0.18, ec="none"))
ax.plot([4.0, 4.0], [2.75, 4.25], color=D_COL, lw=3.5)
ax.plot([4.0, 9.0], [3.5, 3.5], color=D_COL, lw=2.6)
ax.plot([0.2, 1.0], [3.5, 3.5], color=D_COL, lw=2.6)
ax.annotate("", xy=(9.0, 1.75), xytext=(6.4, 1.75), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.2))
ax.text(6.4, 1.05, "fast motion", fontsize=7.5, color=INK2)
ax.annotate("", xy=(3.2, 1.75), xytext=(5.6, 1.75), arrowprops=dict(arrowstyle="-|>", color=D_COL, lw=1.4))
ax.text(2.6, 1.05, "brake", fontsize=7.5, color=D_COL)
ax.set_title("D = a shock absorber", color=D_COL, fontsize=10.5)
ax.text(0, -0.15, "Faster motion → harder brake.\nStops overshoot and bouncing.", fontsize=8, color=INK, va="top")

ax = axes[2]
ax.plot([0.3, 9.7], [4.4, 4.4], color=CAP_COL, lw=2.2)
ax.text(0.35, 4.6, "torque limit", fontsize=7.5, color=CAP_COL)
for x, h in [(0.9, 1.5), (3.1, 2.6), (5.3, 3.4), (7.5, 3.4)]:
    ax.add_patch(Rectangle((x, 1.0), 1.5, h, fc=LOAD_COL, ec="none"))
for x, extra in [(5.3, 1.1), (7.5, 1.6)]:
    ax.add_patch(Rectangle((x, 4.4), 1.5, extra, fc="none", ec=CAP_COL, ls=(0, (2, 2)), lw=1))
ax.text(8.25, 2.6, "SAT", fontsize=8, color="white", fontweight="bold", ha="center")
ax.text(6.05, 2.6, "SAT", fontsize=8, color="white", fontweight="bold", ha="center")
ax.set_title("Torque limit = a strength cap", color=CAP_COL, fontsize=10.5)
ax.text(0, -0.15, "Push is cut off at the line.\nAt the line the tools show SAT.", fontsize=8, color=INK, va="top")
fig.suptitle("push  =  P × gap  −  D × speed,   cut off at the torque limit", x=0.5, y=0.86,
             fontsize=11.5, fontweight="bold", color=INK)
fig.savefig(OUT / "figF_three_knobs.png", dpi=220, bbox_inches="tight")
plt.close(fig)

# ======================================================================= G. spring and sag (real data)
H = {r: holding(r) for r in (2, 1, 3)}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.7), gridspec_kw={"width_ratios": [1, 1.25], "wspace": 0.35})
a1.set_xlim(0, 10); a1.set_ylim(0, 7); a1.axis("off"); a1.set_aspect("equal")
a1.add_patch(FancyBboxPatch((0.4, 0.4), 1.2, 3.6, boxstyle="round,pad=0.02,rounding_size=0.2", fc="#efede6", ec="#d9d6cd"))
px, py, ln, sag = 1.0, 4.2, 7.6, math.radians(14)
a1.plot([px, px + ln], [py, py], color=TGT_COL, lw=2.4, ls=(0, (4, 3)))
a1.text(px + ln - 1.4, py + 0.35, "target", fontsize=8, color=TGT_COL, fontweight="bold")
ex, ey = px + ln * math.cos(sag), py - ln * math.sin(sag)
a1.plot([px, ex], [py, ey], color=POS_COL, lw=7, solid_capstyle="round")
a1.add_patch(Circle((px, py), 0.28, fc=INK, ec="none", zorder=5))
spring(a1, px + ln, py - 0.1, ex + 0.12, ey + 0.25, coils=4, amp=0.3)
a1.text(px + ln + 0.35, (py + ey) / 2, "P", fontsize=9, color=P_COL, fontweight="bold")
a1.add_patch(Rectangle((ex - 0.45, ey - 1.05), 0.9, 0.75, fc=LOAD_COL, ec="none"))
a1.annotate("", xy=(ex, ey - 2.0), xytext=(ex, ey - 1.1), arrowprops=dict(arrowstyle="-|>", color=LOAD_COL, lw=1.6))
a1.text(ex - 0.7, ey - 1.85, "weight", fontsize=8, color=LOAD_COL, ha="right", fontweight="bold")
a1.text(4.0, py - 0.55, "gap", fontsize=8.5, color=INK, fontweight="bold")
a1.text(2.4, 1.35, "real position", fontsize=8, color=POS_COL, fontweight="bold")
a1.set_title("The arm sags until spring pull = weight", fontsize=9.5)

labels = {2: "P 8", 1: "P 16 (default)", 3: "P 32"}
for yi, r in enumerate((2, 1, 3)):
    err, ld = H[r]
    a2.barh(yi, err, height=0.58, color=RUN_COL[r], edgecolor=SURFACE, linewidth=2)
    a2.text(err + 0.2, yi, f"{err:.1f}° gap  (load {ld:.0f} %)", va="center", fontsize=8, color=INK)
a2.set_yticks(range(3), [labels[r] for r in (2, 1, 3)])
a2.invert_yaxis()
a2.set_xlim(0, 15.5)
a2.grid(axis="y", visible=False)
a2.set_xlabel("gap while holding the arm at the − end (deg)")
a2.set_title("Same weight, weaker spring → bigger gap (real arm)", fontsize=9.5)
fig.savefig(OUT / "figG_spring_sag.png", dpi=220, bbox_inches="tight")
plt.close(fig)

# ======================================================================= H. damping: slow swing vs quick jump
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.7), gridspec_kw={"wspace": 0.28})
for r, lab in [(3, "P 32, D 32 (run 3)"), (4, "P 32, D 8 (run 4)")]:
    t, g, p, _ = load(r)
    idx = [i for i, x in enumerate(t) if 9.0 <= x <= 12.0]
    if r == 3:
        a1.plot([t[i] - 9 for i in idx], [g[i] for i in idx], color=TGT_COL, lw=1.4, ls=(0, (4, 3)), label="target")
    a1.plot([t[i] - 9 for i in idx], [p[i] for i in idx], color=RUN_COL[r], lw=2.2 if r == 3 else 1.6,
            ls="-" if r == 3 else (0, (2, 1.5)), label=lab)
a1.set_xlim(0, 3); a1.set_ylim(-25, 30)
a1.set_xlabel("time in one swing (s)"); a1.set_ylabel("shoulder_lift (deg)")
a1.set_title("Slow swing, real arm: D 8 ≈ D 32", fontsize=9.5)
a1.legend(fontsize=7.5, loc="upper right", ncol=1)
a1.text(0.05, -23, "Speed is low, so the brake has\nlittle to act on.", fontsize=7.8, color=INK2)

jump = lambda t: 0.0 if t < 0.1 else 20.0
for D, col, lab in [(32, RUN_COL[3], "D 32"), (8, RUN_COL[4], "D 8")]:
    s = simulate(32, D, 100, 0, jump, 1.2)
    a2.plot(s["t"], s["pos"], color=col, lw=2.2, label=lab)
a2.plot([0, 0.1, 0.1, 1.2], [0, 0, 20, 20], color=TGT_COL, lw=1.4, ls=(0, (4, 3)), label="target")
a2.set_xlim(0, 1.2); a2.set_ylim(-3, 38)
a2.set_xlabel("time (s)")
a2.set_title("Quick 20° jump, simulated: D matters", fontsize=9.5)
a2.legend(fontsize=7.5, loc="upper right")
a2.text(0.33, 3, "Fast motion → the brake works hard.\nWith D 8 the joint overshoots and rings.", fontsize=7.8, color=INK2)
fig.savefig(OUT / "figH_damping_slow_vs_fast.png", dpi=220, bbox_inches="tight")
plt.close(fig)

# ======================================================================= I. torque cap: 400 vs 300 (simulated)
swing = lambda t: 20 * math.sin(2 * math.pi * t / 3)
fig, axes = plt.subplots(2, 2, figsize=(7.2, 3.6), sharex=True, gridspec_kw={"height_ratios": [1.2, 1], "hspace": 0.12, "wspace": 0.22})
for col, (L, title) in enumerate([(40, "Limit 400: SAT line at 38 %"), (30, "Limit 300: SAT line at 28.5 %")]):
    s = simulate(16, 32, L, 36, swing, 6, warm=3)
    top, bot = axes[0][col], axes[1][col]
    shade_sat(top, s["t"], s["sat"]); shade_sat(bot, s["t"], s["sat"])
    top.plot(s["t"], s["tgt"], color=TGT_COL, lw=1.4, ls=(0, (4, 3)), label="target")
    top.plot(s["t"], s["pos"], color=POS_COL, lw=2.2, label="position")
    bot.plot(s["t"], s["load"], color=LOAD_COL, lw=2.2, label="load %")
    bot.axhline(0.95 * L, color=CAP_COL, lw=1.6)
    bot.text(0.05, 0.95 * L + 2, f"SAT {0.95 * L:.1f} %", fontsize=7.5, color=CAP_COL)
    top.set_ylim(-40, 26); bot.set_ylim(0, 48)
    top.set_title(title, fontsize=9.5)
    sat_pct = 100 * sum(s["sat"]) / len(s["sat"])
    top.text(5.95, -37, f"SAT {sat_pct:.0f} % of steps", fontsize=8, color=CAP_COL if sat_pct else INK2, ha="right", fontweight="bold")
    bot.set_xlabel("time (s)")
axes[0][0].set_ylabel("angle (deg)"); axes[1][0].set_ylabel("load (%)")
axes[0][0].legend(fontsize=7.5, loc="lower left", ncol=2)
fig.suptitle("Simulated prediction: the cap does nothing until the push reaches it, then the joint falls behind while lifting",
             x=0.08, ha="left", fontsize=9.5, fontweight="bold", color=INK, y=1.0)
fig.savefig(OUT / "figI_torque_cap_sim.png", dpi=220, bbox_inches="tight")
plt.close(fig)

for r, (e, ld) in H.items():
    print(f"run {r}: holding gap {e:.2f} deg at {ld:.1f} % load")
