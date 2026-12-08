"""Run the final design, the iteration study, and draw every figure for the portfolio page.

Put truss.py, design.py and this file in one folder and run `python make_all.py`.
Figures are written to a `figures/` folder next to this script, and the numbers to `results.json`.
"""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch, Rectangle, Circle
from design import design, half_span_loads
from truss import (solve_forces, ok, MATERIALS, CATALOG, geom, self_weight_loads,
                   member_capacity, stiffness_displacements, DEFL_LIMIT, FOS)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

# palette (dataviz reference instance)
BLUE, ORANGE, AQUA, RED, GRAY = "#257de0", "#f47230", "#00b894", "#ec4647", "#9c9c9c"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": INK2,
                     "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 200,
                     "savefig.bbox": "tight", "figure.facecolor": "white"})

MAT = "6061-T6 aluminum"
final = design("pratt", 6, 2.0, MAT, "grouped")
nodes, members, bot = final["nodes"], final["members"], final["bot"]
NAMES = {i: f"L{i}" for i in range(7)}
NAMES.update({7 + k: f"U{k + 1}" for k in range(5)})


def mname(i, j):
    a, b = NAMES[i], NAMES[j]
    return a + b if (a[0], int(a[1:])) <= (b[0], int(b[1:])) or a[0] == "L" and b[0] == "U" and int(a[1:]) <= int(b[1:]) else b + a


for r in final["rows"]:
    r["name"] = NAMES[r["i"]] + NAMES[r["j"]]

# ------------------------------------------------------------------ iteration study
def run(kind, n, h, mat, mode="grouped", cases=("full",)):
    d = design(kind, n, h, mat, mode, cases=cases)
    return dict(kind=kind, n=n, h=h, mat=mat, mode=mode, mass=d["mass"], defl=d["delta_unit"],
                sec={k if isinstance(k, str) else str(k): v["name"] for k, v in d["sec"].items()})

iters = [
    ("1  Initial sketch", run("pratt", 4, 3.0, "S355 steel")),
    ("2  Lower height to 2.0 m", run("pratt", 4, 2.0, "S355 steel")),
    ("3  Six panels instead of four", run("pratt", 6, 2.0, "S355 steel")),
    ("4  Steel to 6061-T6 aluminum", run("pratt", 6, 2.0, MAT)),
]
indiv = run("pratt", 6, 2.0, MAT, "individual")

sweep = []
for kind in ["pratt", "howe", "warren"]:
    for n in [4, 6, 8]:
        for h in [2.0, 2.5, 3.0]:
            for mat in [MAT, "S355 steel"]:
                sweep.append(run(kind, n, h, mat))

hs = np.round(np.arange(2.0, 3.0001, 0.1), 2)
hcurve = {k: [design(k, 6, h, MAT)["mass"] for h in hs] for k in ["pratt", "howe", "warren"]}

# ------------------------------------------------------------------ half-span robustness check
Ls, _ = geom(nodes, members)
mat = MATERIALS[MAT]
cat = CATALOG[MAT]
half = {}
for side in ["left", "right"]:
    P = half_span_loads(nodes, bot, side) + final["Psw"]
    half[side] = solve_forces(nodes, members, final["supports"], P)[0]
fails = []
for r in final["rows"]:
    for side in half:
        Nn = half[side][r["e"]]
        s = dict(A=r["A"], r=r["r"])
        if not ok(s, r["L"], Nn, mat):
            fails.append((r["name"], side, Nn))
# targeted upgrade: resize only the members that fail, with the envelope of all three cases
upg_sec = {r["e"]: next(s for s in cat if s["name"] == r["sec"]) for r in final["rows"]}
fail_e = sorted({r["e"] for r in final["rows"] for side in half
                 if not ok(dict(A=r["A"], r=r["r"]), r["L"], half[side][r["e"]], mat)})
for _ in range(10):
    A_e = np.array([upg_sec[e]["A"] for e in range(len(members))])
    Psw = self_weight_loads(nodes, members, A_e, mat["rho"])
    Ns = [solve_forces(nodes, members, final["supports"], final["Plive"] + Psw)[0]] + \
         [solve_forces(nodes, members, final["supports"], half_span_loads(nodes, bot, sd) + Psw)[0]
          for sd in ["left", "right"]]
    changed = False
    for e in range(len(members)):
        if not all(ok(upg_sec[e], Ls[e], Nc[e], mat) for Nc in Ns):
            i0 = cat.index(upg_sec[e])
            upg_sec[e] = next(s for s in cat[i0:] if all(ok(s, Ls[e], Nc[e], mat) for Nc in Ns))
            changed = True
            if e not in fail_e:
                fail_e.append(e)
    if not changed:
        break
upg_mass = float(sum(mat["rho"] * upg_sec[e]["A"] * Ls[e] for e in range(len(members))))
upgrade = dict(mass=upg_mass, members=[(final["rows"][e]["name"], final["rows"][e]["sec"], upg_sec[e]["name"])
                                       for e in sorted(fail_e)])

# ------------------------------------------------------------------ results file
out = dict(
    final=dict(mass_truss=final["mass"], mass_bridge=2 * final["mass"], delta_unit=final["delta_unit"],
               delta_stiff=final["delta_stiff"], R={str(k): v for k, v in final["R"].items()},
               self_weight_N=-final["Psw"][:, 1].sum(),
               sections={k: dict(name=v["name"], D=v["D"], t=v["t"], A=v["A"], I=v["I"], r=v["r"])
                         for k, v in final["sec"].items()},
               rows=[{k: (float(v) if isinstance(v, (np.floating, float)) else v) for k, v in r.items()}
                     for r in final["rows"]],
               max_u=float(-final["u"][:, 1].min())),
    iterations=[(a, b) for a, b in iters], individual=indiv, sweep=sweep,
    hcurve=dict(h=hs.tolist(), **{k: v for k, v in hcurve.items()}),
    half_fails=fails, upgrade=upgrade,
)
with open(os.path.join(HERE, "results.json"), "w") as fh:
    json.dump(out, fh, indent=1, default=float)

# ================================================================== FIGURES
def draw_truss(ax, nodes, members, color="k", lw=2.0, labels=False, alpha=1):
    for i, j, _ in members:
        ax.plot(*zip(nodes[i], nodes[j]), color=color, lw=lw, solid_capstyle="round", alpha=alpha, zorder=2)
    ax.plot(nodes[:, 0], nodes[:, 1], "o", ms=4.5, mfc="white", mec=color, mew=1.3, zorder=3)
    if labels:
        for k, (x, y) in enumerate(nodes):
            end = y == 0 and x in (0, 12)
            ax.annotate(NAMES[k], (x, y), xytext=((-16 if x == 0 else 16) if end else 0, 6 if end else (-14 if y == 0 else 8)),
                        textcoords="offset points", ha="center", fontsize=9, color=INK)


def supports(ax, x0=0, x1=12, s=0.35):
    ax.add_patch(Polygon([[x0, 0], [x0 - s, -s * 1.2], [x0 + s, -s * 1.2]], closed=True, fc="white", ec=INK, lw=1.2))
    ax.plot([x0 - s * 1.4, x0 + s * 1.4], [-s * 1.25] * 2, color=INK, lw=1.2)
    for k in range(6):
        xx = x0 - s * 1.3 + k * s * 0.5
        ax.plot([xx, xx - 0.15], [-s * 1.25, -s * 1.6], color=INK, lw=0.8)
    ax.add_patch(Polygon([[x1, 0], [x1 - s, -s * 0.9], [x1 + s, -s * 0.9]], closed=True, fc="white", ec=INK, lw=1.2))
    for dx in (-s * 0.55, 0, s * 0.55):
        ax.add_patch(Circle((x1 + dx, -s * 1.05), s * 0.14, fc="white", ec=INK, lw=1))
    ax.plot([x1 - s * 1.4, x1 + s * 1.4], [-s * 1.22] * 2, color=INK, lw=1.2)


def arrow(ax, x, y, dx, dy, color=INK, lw=1.4, ms=10):
    ax.add_patch(FancyArrowPatch((x, y), (x + dx, y + dy), arrowstyle="-|>", mutation_scale=ms, color=color, lw=lw, zorder=5))


# --- 1. initial sketches (hand-drawn look)
with plt.xkcd(scale=0.6, length=120, randomness=2):
    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, axs = plt.subplots(3, 1, figsize=(8, 6.6))
    for ax, kind, title in zip(axs, ["pratt", "howe", "warren"],
                               ["A. Pratt: diagonals in tension, interior verticals in compression",
                                "B. Howe: diagonals in compression, verticals in tension",
                                "C. Warren: isosceles triangles, diagonals alternate tension/compression, no verticals"]):
        from truss import build
        nd, mb, bt, sp = build(kind, 6, 2.5)
        for i, j, _ in mb:
            ax.plot(*zip(nd[i], nd[j]), color=INK, lw=1.6)
        for nb in bt[1:-1]:
            ax.annotate("", (nd[nb, 0], nd[nb, 1] - 0.95), (nd[nb, 0], nd[nb, 1] - 0.08),
                        arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.2))
        ax.plot([0], [0], "^", ms=12, color=INK2)
        ax.plot([12], [0], "o", ms=9, color=INK2)
        ax.set_title(title, fontsize=10, loc="left", color=INK)
        ax.set_xlim(-0.8, 12.8); ax.set_ylim(-1.2, 3.0); ax.axis("off")
    fig.tight_layout()
    fig.savefig(f"{OUT}/01-initial-sketches.png")
    plt.close(fig)
plt.rcParams.update({"font.family": "DejaVu Sans"})

# --- 2. load path / cross-section
fig, axs = plt.subplots(1, 2, figsize=(10, 3.8), gridspec_kw=dict(width_ratios=[1, 1.5]))
ax = axs[0]
ax.add_patch(Rectangle((-0.1, -0.12), 2.2, 0.12, fc="#d9d9d9", ec=INK, lw=1))   # deck
ax.add_patch(Rectangle((-0.1, -0.22), 2.2, 0.10, fc="white", ec=INK, lw=1))     # floor beam
for x in (0, 2.0):
    ax.plot([x, x], [-0.22, 2.0], color=INK, lw=3)
    ax.plot(x, 2.0, "o", mfc="white", mec=INK, ms=6)
ax.plot([0, 2], [2.0, 2.0], color=INK2, lw=1.2, ls="--")
ax.text(1.0, 2.07, "top lateral strut at each panel point", ha="center", fontsize=8, color=INK2)
for x in np.linspace(0.15, 1.85, 7):
    arrow(ax, x, 0.55, 0, -0.5, BLUE, 1.1, 8)
ax.text(1.0, 0.7, "w = 30 kN / (12 m × 2 m)\n= 1.25 kPa on the deck", ha="center", fontsize=8.5, color=INK,
        bbox=dict(fc="white", ec="none", pad=1))
ax.annotate("", (0, -0.45), (2, -0.45), arrowprops=dict(arrowstyle="<->", color=INK, lw=1))
ax.text(1, -0.6, "2.0 m (bridge width)", ha="center", va="top", fontsize=9)
ax.text(-0.15, 1.0, "truss A", rotation=90, ha="right", va="center", fontsize=9)
ax.text(2.15, 1.0, "truss B", rotation=90, ha="left", va="center", fontsize=9)
ax.text(1.0, 1.25, "15 kN to each truss\n(symmetric section)", ha="center", fontsize=9, color=INK)
ax.set_xlim(-0.6, 2.6); ax.set_ylim(-0.85, 2.3); ax.set_aspect("equal"); ax.axis("off")
ax.set_title("Cross-section (looking along span)", fontsize=10, loc="left")
ax = axs[1]
draw_truss(ax, nodes, members, color=INK2, lw=1.4, labels=True)
supports(ax)
pl = final["Plive"][:, 1]
for k in bot:
    f = -pl[k] / 1e3
    ln = 0.35 * f
    arrow(ax, nodes[k, 0], ln + 0.05, 0, -ln, BLUE, 1.4, 9)
    ax.text(nodes[k, 0], ln + 0.12, f"{f:.2f}", ha="center", fontsize=8.5, color=INK)
ax.text(6, -1.1, "Pedestrian UDL on one truss lumped to bottom-chord panel points (kN):\n"
        "interior 15/6 = 2.50 kN, ends 15/12 = 1.25 kN (go straight into the supports)",
        ha="center", va="top", fontsize=8.5, color=INK2)
ax.set_xlim(-0.8, 12.8); ax.set_ylim(-1.9, 2.6); ax.set_aspect("equal"); ax.axis("off")
ax.set_title("Elevation: deck load to panel points", fontsize=10, loc="left")
fig.tight_layout(); fig.savefig(f"{OUT}/02-load-path.png"); plt.close(fig)

# --- 3. global FBD + joint FBDs
fig = plt.figure(figsize=(10, 6.2))
ax = fig.add_axes([0.02, 0.42, 0.96, 0.56])
draw_truss(ax, nodes, members, color=INK2, lw=1.2, labels=True)
P = final["P"][:, 1]
for k in range(len(nodes)):
    if P[k] < 0:
        f = -P[k] / 1e3
        y0 = nodes[k, 1]
        ln = 0.2 * f + 0.35
        arrow(ax, nodes[k, 0] + (0.2 if y0 > 0 else 0), y0 + ln + 0.05, 0, -ln + 0.02,
              BLUE if y0 == 0 else ORANGE, 1.2, 8)
Ry = final["R"][(0, 1)] / 1e3
for x in (0, 12):
    arrow(ax, x, -1.35, 0, 1.25, INK, 1.6, 11)
    ax.text(x + 0.15, -0.9, f"{'A_y' if x == 0 else 'G_y'} = {Ry:.2f} kN", ha="left", va="center", fontsize=9)
arrow(ax, -1.3, 0, 1.2, 0, INK, 1.6, 11)
ax.text(-1.35, 0.12, "A_x = 0", ha="right", fontsize=9)
ax.text(6, -1.55, "Nodal loads in kN.  Blue: pedestrian load + self-weight at bottom-chord joints.  "
        "Orange: self-weight at top-chord joints\n(half of each member's weight is lumped to each of its two end joints).",
        ha="center", va="top", fontsize=8, color=INK2)
for k in range(len(nodes)):
    if P[k] < 0:
        ax.text(nodes[k, 0] + (0.3 if nodes[k, 1] > 0 else 0.12), nodes[k, 1] + (0.42 if nodes[k, 1] > 0 else 0.62),
                f"{-P[k] / 1e3:.2f}", fontsize=7.5, color=INK, ha="left" if nodes[k, 1] > 0 else "left")
ax.set_xlim(-2.6, 14.2); ax.set_ylim(-2.1, 3.0); ax.set_aspect("equal"); ax.axis("off")
ax.set_title("Global free-body diagram, one truss (live + self-weight)", fontsize=10, loc="left")
Nf = {r["name"]: r["N"] / 1e3 for r in final["rows"]}


def joint(ax, title, center, legs, ext):
    ax.set_title(title, fontsize=9.5, loc="left")
    ax.plot(0, 0, "o", ms=9, mfc="white", mec=INK, mew=1.5, zorder=4)
    for ang, lab, F in legs:
        dx, dy = np.cos(np.radians(ang)), np.sin(np.radians(ang))
        col = BLUE if F > 0 else RED
        if F > 0:   # tension pulls away from the joint
            arrow(ax, 0.18 * dx, 0.18 * dy, 0.72 * dx, 0.72 * dy, col, 1.5, 10)
        else:
            arrow(ax, 1.0 * dx, 1.0 * dy, -0.78 * dx, -0.78 * dy, col, 1.5, 10)
        ax.text(1.25 * dx, 1.25 * dy, f"{lab}\n{F:+.2f} kN", ha="center", va="center", fontsize=8.5)
    for (x, y, dx, dy, lab) in ext:
        arrow(ax, x, y, dx, dy, INK, 1.5, 10)
        ax.text(x + dx / 2 + (0.15 if dx == 0 else 0), y + dy / 2 + (0.18 if dy == 0 else 0), lab,
                ha="left" if dx == 0 else "center", va="center", fontsize=8.5)
    ax.set_xlim(-1.8, 1.8); ax.set_ylim(-1.6, 1.6); ax.set_aspect("equal"); ax.axis("off")


fy0 = -final["P"][0, 1] / 1e3
a1 = fig.add_axes([0.02, 0.0, 0.3, 0.4])
joint(a1, f"Joint L0 (pin)", 0, [(0, "L0L1", Nf["L0L1"]), (45, "L0U1", Nf["L0U1"])],
      [(0, -1.4, 0, 1.15, f"A_y = {Ry:.2f}"), (0.0, 0.05, 0, -0.0001, "")][:1] +
      [(-0.25, 0.9, 0, -0.65, f"{fy0:.2f}")])
a2 = fig.add_axes([0.35, 0.0, 0.3, 0.4])
fyu1 = -final["P"][7, 1] / 1e3
joint(a2, "Joint U1", 0, [(225, "L0U1", Nf["L0U1"]), (0, "U1U2", Nf["U1U2"]), (270, "L1U1", Nf["L1U1"]),
                          (-45, "U1L2", Nf["U1L2"])], [(-0.3, 1.25, 0, -0.9, f"{fyu1:.2f}")])
a3 = fig.add_axes([0.68, 0.0, 0.3, 0.4])
fyl3 = -final["P"][3, 1] / 1e3
joint(a3, "Joint L3 (midspan)", 0, [(180, "L2L3", Nf["L2L3"]), (0, "L3L4", Nf["L3L4"]), (90, "L3U3", Nf["L3U3"]),
                                    (135, "U2L3", Nf["U2L3"]), (45, "L3U4", Nf["L3U4"])],
      [(0.25, -0.35, 0, -0.9, f"{fyl3:.2f}")])
fig.text(0.5, -0.03, "Joint FBDs: blue = tension (arrow pulls away from joint), red = compression (pushes on joint); black = external load (kN)",
         ha="center", fontsize=8.5, color=INK2)
fig.savefig(f"{OUT}/03-free-body-diagrams.png"); plt.close(fig)

# --- 4. member force diagram
def force_plot(fname, vals, title, fmt="{:+.2f}", unit="kN", scale=1e-3, note=None):
    fig, ax = plt.subplots(figsize=(10, 3.6))
    vmax = max(abs(v) for v in vals) or 1
    for (i, j, _), v in zip(members, vals):
        col = BLUE if v > 0.1 * vmax / 10 and v > 0 and abs(v) > 0.01 * vmax else (RED if v < 0 and abs(v) > 0.01 * vmax else GRAY)
        lw = 1.2 + 4.5 * abs(v) / vmax
        ax.plot(*zip(nodes[i], nodes[j]), color=col, lw=lw, solid_capstyle="round", zorder=2)
        xm, ym = (nodes[i] + nodes[j]) / 2
        ang = np.degrees(np.arctan2(*(nodes[j] - nodes[i])[::-1]))
        if ang > 90: ang -= 180
        if ang < -90: ang += 180
        off = 0.22 if abs(ang) < 1 else 0
        ax.text(xm + (0.25 if abs(abs(ang) - 90) < 1 else 0), ym + (off if ym > 1 else (-off if ym < 0.1 else 0)),
                ("0" if abs(v * scale) < 5e-4 else fmt.format(v * scale)), rotation=ang, ha="center", va="center", fontsize=8,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9), zorder=4)
    ax.plot(nodes[:, 0], nodes[:, 1], "o", ms=4, mfc="white", mec=INK, zorder=3)
    for k, (x, y) in enumerate(nodes):
        end = y == 0 and x in (0, 12)
        ax.text(x + ((-0.45 if x == 0 else 0.45) if end else 0), y + (0.12 if end else (-0.5 if y == 0 else 0.48)),
                NAMES[k], ha="center", fontsize=8.5, color=INK2)
    supports(ax, s=0.25)
    ax.plot([], [], color=BLUE, lw=3, label="tension")
    ax.plot([], [], color=RED, lw=3, label="compression")
    ax.plot([], [], color=GRAY, lw=2, label="~zero")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False, fontsize=8.5)
    ax.set_title(title, fontsize=10, loc="left")
    if note:
        ax.text(12.6, -0.75, note, ha="right", va="top", fontsize=8, color=INK2)
    ax.set_xlim(-0.6, 12.6); ax.set_ylim(-0.95, 2.7); ax.set_aspect("equal"); ax.axis("off")
    fig.savefig(f"{OUT}/{fname}"); plt.close(fig)


force_plot("04-member-forces.png", final["N"], "Member forces N (kN), live load + self-weight; line width ∝ |N|")
force_plot("05-unit-load-forces.png", [r["n"] for r in final["rows"]],
           "Virtual member forces n from a 1 kN downward unit load at L3 (midspan)", fmt="{:+.3f}", scale=1,
           note="n is dimensionless (kN per kN)")

# --- 6. deflected shape
u = final["u"]
fig, ax = plt.subplots(figsize=(10, 3.4))
draw_truss(ax, nodes, members, color=GRAY, lw=1.0, alpha=0.8)
amp = 40
dn = nodes + amp * u
for i, j, _ in members:
    ax.plot(*zip(dn[i], dn[j]), color=BLUE, lw=1.8, zorder=3)
ax.plot(dn[:, 0], dn[:, 1], "o", ms=4, mfc="white", mec=BLUE, zorder=4)
ax.annotate(f"L3: δ = {final['delta_unit'] * 1e3:.1f} mm  (limit 25 mm)", (dn[3, 0], dn[3, 1]),
            xytext=(6, -1.05), textcoords="data", ha="center", fontsize=9,
            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
supports(ax, s=0.25)
ax.set_title(f"Deflected shape under live + self-weight (displacements exaggerated {amp}x)", fontsize=10, loc="left")
ax.text(12.6, 2.5, "grey: undeformed   blue: deformed", ha="right", va="top", fontsize=8.5, color=INK2)
ax.set_xlim(-0.6, 12.6); ax.set_ylim(-1.4, 2.6); ax.set_aspect("equal"); ax.axis("off")
fig.savefig(f"{OUT}/06-deflected-shape.png"); plt.close(fig)

# --- 7. FoS per member
rows = final["rows"]
order = sorted(rows, key=lambda r: r["FS"])
fig, ax = plt.subplots(figsize=(10, 3.6))
xs = np.arange(len(order))
fsv = [min(r["FS"], 12) for r in order]
cols = [BLUE if r["N"] > 0 else RED for r in order]
ax.bar(xs, fsv, color=cols, width=0.72, zorder=2)
ax.axhline(FOS, color=INK, lw=1.2, ls="--", zorder=3, label="required FoS = 2.0")
for x, r in zip(xs, order):
    if r["FS"] > 12:
        ax.text(x, 12.15, f"{r['FS']:.0f}", ha="center", fontsize=7.5, color=INK2)
ax.set_xticks(xs, [r["name"] for r in order], rotation=60, fontsize=8)
ax.set_ylabel("factor of safety")
ax.set_ylim(0, 13)
ax.grid(axis="y", color=GRID, zorder=0)
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
ax.legend(handles=[Patch(color=BLUE, label="tension member (capacity = yield)"),
                   Patch(color=RED, label="compression member (capacity = buckling)"),
                   Line2D([], [], color=INK, ls="--", lw=1.2, label="required FoS = 2.0")],
          frameon=False, loc="upper left", fontsize=8.5)
ax.set_title("Factor of safety for every member (capped at 12 for display)", fontsize=10, loc="left")
fig.savefig(f"{OUT}/07-factor-of-safety.png"); plt.close(fig)

# --- 8. iteration charts
fig, axs = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw=dict(width_ratios=[1.15, 1]))
ax = axs[0]
labels = [a for a, _ in iters]
masses = [b["mass"] for _, b in iters]
y = np.arange(len(labels))[::-1]
ax.barh(y, masses, color=[GRAY, GRAY, GRAY, BLUE], height=0.6, zorder=2)
for yy, m, (_, b) in zip(y, masses, iters):
    ax.text(m + 1.5, yy, f"{m:.1f} kg", va="center", fontsize=9)
    ax.text(1.5, yy - 0.42, f"{b['kind'].title()}, {b['n']} panels, h = {b['h']:.1f} m, {b['mat'].split()[0]}",
            fontsize=7.5, color=INK2, va="center")
ax.set_yticks(y, labels)
ax.set_xlabel("mass of one truss (kg)")
ax.set_xlim(0, 120)
ax.grid(axis="x", color=GRID, zorder=0)
ax.set_title("Design iterations (each fully sized to FoS 2)", fontsize=10, loc="left")
ax = axs[1]
for k, c in zip(["pratt", "howe", "warren"], [BLUE, ORANGE, AQUA]):
    ax.plot(hs, hcurve[k], color=c, lw=2, marker="o", ms=4)
    ax.text(hs[-1] + 0.03, hcurve[k][-1], k.title(), color=INK, va="center", fontsize=9)
ax.set_xlabel("truss height h (m)")
ax.set_ylabel("mass of one truss (kg)")
ax.set_xlim(1.95, 3.25)
ax.grid(color=GRID, zorder=0)
ax.set_title("Height sweep, 6 panels, 6061-T6", fontsize=10, loc="left")
fig.tight_layout(); fig.savefig(f"{OUT}/08-iterations.png"); plt.close(fig)

# --- 9. dimensioned engineering drawing
SEC = final["sec"]
fig = plt.figure(figsize=(11, 6.3))
ax = fig.add_axes([0.03, 0.30, 0.94, 0.68])
for i, j, g in members:
    w = SEC[g]["D"] * 1e3 / 25
    ax.plot(*zip(nodes[i], nodes[j]), color=INK, lw=1.2 + 1.6 * w, solid_capstyle="round", zorder=2)
ax.plot(nodes[:, 0], nodes[:, 1], "o", ms=6, mfc="white", mec=INK, mew=1.3, zorder=3)
for k, (x, yv) in enumerate(nodes):
    end = yv == 0 and x in (0, 12)
    ax.text(x + ((-0.5 if x == 0 else 0.5) if end else 0.12), yv + (0.12 if end else (-0.35 if yv == 0 else 0.22)), NAMES[k],
            ha="center" if end else "left", fontsize=9, color=INK)
supports(ax, s=0.28)
ax.text(0, -0.75, "PIN", ha="center", fontsize=8.5)
ax.text(12, -0.75, "ROLLER", ha="center", fontsize=8.5)


def dim(ax, p0, p1, off, text, vertical=False):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    if vertical:
        x = p0[0] + off
        ax.plot([p0[0], x + 0.1 * np.sign(off)], [p0[1]] * 2, color=INK2, lw=0.6)
        ax.plot([p1[0], x + 0.1 * np.sign(off)], [p1[1]] * 2, color=INK2, lw=0.6)
        ax.annotate("", (x, p0[1]), (x, p1[1]), arrowprops=dict(arrowstyle="<|-|>", color=INK, lw=0.8, mutation_scale=7))
        ax.text(x + 0.12 * np.sign(off), (p0[1] + p1[1]) / 2, text, rotation=90, ha="center", va="center",
                fontsize=9, bbox=dict(fc="white", ec="none", pad=1))
    else:
        yv = p0[1] + off
        ax.plot([p0[0]] * 2, [p0[1] - 0.05 * np.sign(off) * 0, yv - 0.1 * np.sign(off) * -1], color=INK2, lw=0.6)
        ax.plot([p1[0]] * 2, [p1[1], yv - 0.1 * np.sign(off) * -1], color=INK2, lw=0.6)
        ax.annotate("", (p0[0], yv), (p1[0], yv), arrowprops=dict(arrowstyle="<|-|>", color=INK, lw=0.8, mutation_scale=7))
        ax.text((p0[0] + p1[0]) / 2, yv, text, ha="center", va="center", fontsize=9, bbox=dict(fc="white", ec="none", pad=1))


for k in range(6):
    dim(ax, (2 * k, 0), (2 * k + 2, 0), -1.15, "2000")
dim(ax, (0, 0), (12, 0), -1.65, "12 000  (span, 6 panels @ 2000)")
dim(ax, (12, 0), (12, 2), 0.9, "2000", vertical=True)
ax.text(0.85, 0.28, "45°", fontsize=9, color=INK2, ha="left")
from matplotlib.patches import Arc
ax.add_patch(Arc((0, 0), 1.6, 1.6, theta1=0, theta2=45, color=INK2, lw=0.8))
tags = {"top chord": (7, 2.0, 0.4), "bottom chord": (7, 0, -0.4), "end post": (0.55, 1.1, 0.0),
        "vertical": (2, 1.0, 0), "diagonal": (2.95, 1.05, 0)}
callout = {"top chord": "TC", "bottom chord": "BC", "end post": "EP", "vertical": "V", "diagonal": "D"}
for g, (x, yv, dy) in tags.items():
    ax.text(x + (0.18 if g in ("vertical",) else 0), yv + dy, callout[g], fontsize=9, fontweight="bold", color=BLUE,
            ha="left" if g == "vertical" else "center",
            bbox=dict(boxstyle="circle,pad=0.2", fc="white", ec=BLUE, lw=1))
ax.set_xlim(-1.0, 13.6); ax.set_ylim(-1.95, 2.75); ax.set_aspect("equal"); ax.axis("off")
ax.set_title("Pratt truss, 6061-T6 aluminum round tube  —  ELEVATION, one of two identical trusses (dimensions in mm)",
             fontsize=10, loc="left")
# section table
tax = fig.add_axes([0.03, 0.035, 0.94, 0.25]); tax.axis("off")
cnt = {}
for i, j, g in members:
    cnt[g] = cnt.get(g, 0) + 1
hdr = ["Tag", "Member group", "Members", "Section (OD x wall)", "OD x t (mm)", "A (mm²)", "Qty", "Mass (kg)"]
body = []
for g in ["top chord", "bottom chord", "end post", "vertical", "diagonal"]:
    s = SEC[g]
    ms = [r for r in final["rows"] if r["group"] == g]
    body.append([callout[g], g, ", ".join(r["name"] for r in ms) if len(ms) <= 5 else "L0L1 through L5L6 (all six)",
                 s["name"].replace("Tube ", ""), f"{s['D'] * 1e3:.1f} x {s['t'] * 1e3:.2f}", f"{s['A'] * 1e6:.0f}",
                 str(cnt[g]), f"{sum(r['mass'] for r in ms):.1f}"])
body.append(["", "TOTAL", "one truss (bridge = 2 trusses)", "", "", "", str(len(members)), f"{final['mass']:.1f}"])
tb = tax.table(cellText=body, colLabels=hdr, loc="center", cellLoc="left", colLoc="left",
               colWidths=[0.04, 0.12, 0.26, 0.15, 0.13, 0.08, 0.05, 0.09])
tb.auto_set_font_size(False); tb.set_fontsize(8.5); tb.scale(1, 1.35)
for (rr, cc), cell in tb.get_celld().items():
    cell.set_edgecolor("#cccccc")
    if rr == 0 or rr == len(body):
        cell.set_text_props(fontweight="bold")
fig.text(0.97, 0.005, "Material: Al 6061-T6 (E = 68.9 GPa, σy = 276 MPa, ρ = 2700 kg/m³).  Joints: bolted gusset plates, idealized as pins.  "
         "Drawn by C. Lin, ENGRD 2020, Fall 2026", ha="right", fontsize=7.5, color=INK2)
fig.savefig(f"{OUT}/09-engineering-drawing.png"); plt.close(fig)

# --- 10. hero: final design rendering
fig, ax = plt.subplots(figsize=(10, 4.2))
for (i, j, g), v in zip(members, final["N"]):
    col = BLUE if v > 100 else (RED if v < -100 else GRAY)
    ax.plot(*zip(nodes[i], nodes[j]), color=col, lw=2 + SEC[g]["D"] * 1e3 / 12, solid_capstyle="round", zorder=2)
ax.plot(nodes[:, 0], nodes[:, 1], "o", ms=6, mfc="white", mec=INK, mew=1.3, zorder=3)
supports(ax, s=0.3)
ax.text(0, 2.55, f"12 m Pratt pedestrian truss  ·  6061-T6 aluminum  ·  {final['mass']:.1f} kg per truss  ·  "
        f"δ = {final['delta_unit'] * 1e3:.1f} mm  ·  FoS ≥ 2.0", fontsize=10, color=INK)
ax.plot([], [], color=BLUE, lw=3, label="tension"); ax.plot([], [], color=RED, lw=3, label="compression")
ax.plot([], [], color=GRAY, lw=3, label="~zero force")
ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.12), ncol=3, frameon=False, fontsize=9)
ax.set_xlim(-0.6, 12.6); ax.set_ylim(-0.6, 2.8); ax.set_aspect("equal"); ax.axis("off")
fig.savefig(f"{OUT}/00-hero.png"); plt.close(fig)

print(json.dumps(dict(mass=final["mass"], d=final["delta_unit"], ds=final["delta_stiff"], maxu=out["final"]["max_u"],
                      fails=fails, upgrade=upgrade, indiv=indiv["mass"],
                      iters=[(a, round(b["mass"], 1)) for a, b in iters]), indent=1, default=float))
