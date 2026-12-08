"""Planar pin-jointed truss analysis and sizing for the ENGRD 2020 pedestrian bridge.

Units: m, N, Pa, kg.
"""
import numpy as np

G = 9.81
SPAN = 12.0
LIVE_TOTAL = 30e3          # N, whole bridge
LIVE_PER_TRUSS = LIVE_TOTAL / 2
FOS = 2.0
DEFL_LIMIT = 0.025         # m
SLENDER_C = 200            # max KL/r, compression members
SLENDER_T = 300            # max L/r, tension members

# ---------------------------------------------------------------- materials
MATERIALS = {
    "S355 steel": dict(E=210e9, fy=355e6, rho=7850.0),
    "6061-T6 aluminum": dict(E=68.9e9, fy=276e6, rho=2700.0),
}


def _tube(D, t):
    d = D - 2 * t
    A = np.pi / 4 * (D**2 - d**2)
    I = np.pi / 64 * (D**4 - d**4)
    return dict(D=D, t=t, A=A, I=I, r=np.sqrt(I / A))


# EN 10219 cold-formed circular hollow sections (OD x wall, mm)
_STEEL_CHS = [(21.3, 2.0), (26.9, 2.0), (33.7, 2.0), (33.7, 2.6), (42.4, 2.0), (42.4, 2.6),
              (48.3, 2.0), (48.3, 2.6), (48.3, 3.2), (60.3, 2.0), (60.3, 2.6), (60.3, 3.2),
              (76.1, 2.0), (76.1, 2.6), (76.1, 3.2), (88.9, 2.6), (88.9, 3.2), (88.9, 4.0),
              (101.6, 3.2), (101.6, 4.0), (114.3, 3.2), (114.3, 3.6), (114.3, 4.0),
              (114.3, 5.0), (139.7, 4.0), (139.7, 5.0), (168.3, 5.0), (168.3, 6.3)]
# Common 6061-T6 drawn/extruded round tube (OD x wall, inches)
_ALU_TUBE_IN = [(1.0, 0.065), (1.0, 0.125), (1.25, 0.065), (1.25, 0.125), (1.5, 0.065),
                (1.5, 0.125), (1.75, 0.125), (2.0, 0.125), (2.0, 0.25), (2.5, 0.125),
                (2.5, 0.25), (3.0, 0.125), (3.0, 0.25), (3.5, 0.125), (3.5, 0.25),
                (4.0, 0.125), (4.0, 0.25), (5.0, 0.25), (6.0, 0.25)]

CATALOG = {
    "S355 steel": [dict(_tube(D / 1e3, t / 1e3), name=f"CHS {D:g}x{t:g}") for D, t in _STEEL_CHS],
    "6061-T6 aluminum": [dict(_tube(D * 0.0254, t * 0.0254), name=f"Tube {D:g}\" x {t:g}\"")
                          for D, t in _ALU_TUBE_IN],
}
for k in CATALOG:
    CATALOG[k].sort(key=lambda s: s["A"])


# ---------------------------------------------------------------- geometry
def build(kind, n, h, L=SPAN):
    """Return nodes (N x 2), members [(i, j, group)], bottom-node indices, supports.

    kind: 'pratt' | 'howe' | 'warren' | 'warren_v' (Warren with verticals).
    Deck (and load) on the bottom chord. Pin at bottom-left, roller at bottom-right.
    """
    dx = L / n
    nodes, members = [], []
    bot = list(range(n + 1))
    nodes += [(i * dx, 0.0) for i in range(n + 1)]
    if kind in ("pratt", "howe"):
        top = {}
        for i in range(1, n):
            top[i] = len(nodes)
            nodes.append((i * dx, h))
        for i in range(n):
            members.append((bot[i], bot[i + 1], "bottom chord"))
        for i in range(1, n - 1):
            members.append((top[i], top[i + 1], "top chord"))
        members.append((bot[0], top[1], "end post"))
        members.append((bot[n], top[n - 1], "end post"))
        for i in range(1, n):
            members.append((bot[i], top[i], "vertical"))
        mid = n // 2
        for i in range(1, n - 1):
            # panel between x_i and x_{i+1}
            if kind == "pratt":   # diagonals slope down toward midspan -> tension
                a, b = (top[i], bot[i + 1]) if i < mid else (bot[i], top[i + 1])
            else:                 # howe: slope down toward supports -> compression
                a, b = (bot[i], top[i + 1]) if i < mid else (top[i], bot[i + 1])
            members.append((a, b, "diagonal"))
    elif kind in ("warren", "warren_v"):
        top = []
        for i in range(n):
            top.append(len(nodes))
            nodes.append(((i + 0.5) * dx, h))
        for i in range(n):
            members.append((bot[i], bot[i + 1], "bottom chord"))
        for i in range(n - 1):
            members.append((top[i], top[i + 1], "top chord"))
        for i in range(n):
            g0 = "end post" if i == 0 else "diagonal"
            g1 = "end post" if i == n - 1 else "diagonal"
            members.append((bot[i], top[i], g0))
            members.append((top[i], bot[i + 1], g1))
        if kind == "warren_v":
            raise NotImplementedError
    else:
        raise ValueError(kind)
    nodes = np.array(nodes, float)
    supports = {bot[0]: (1, 1), bot[n]: (0, 1)}   # pin, roller (x free)
    return nodes, members, bot, supports


def geom(nodes, members):
    Ls, cs = [], []
    for i, j, _ in members:
        d = nodes[j] - nodes[i]
        L = np.hypot(*d)
        Ls.append(L)
        cs.append(d / L)
    return np.array(Ls), np.array(cs)


def equilibrium_matrix(nodes, members, supports):
    """Columns: member forces (tension +) then reactions. Rows: x,y equilibrium of each joint."""
    nj, m = len(nodes), len(members)
    rcols = [(nd, k) for nd, fix in supports.items() for k in (0, 1) if fix[k]]
    A = np.zeros((2 * nj, m + len(rcols)))
    _, cs = geom(nodes, members)
    for e, (i, j, _) in enumerate(members):
        c = cs[e]
        A[2 * i:2 * i + 2, e] += c       # tension pulls joint i toward j
        A[2 * j:2 * j + 2, e] -= c
    for k, (nd, dof) in enumerate(rcols):
        A[2 * nd + dof, m + k] = 1.0
    return A, rcols


def solve_forces(nodes, members, supports, P):
    """P: (nj,2) applied loads. Returns member forces (tension +) and reactions."""
    A, rcols = equilibrium_matrix(nodes, members, supports)
    assert A.shape[0] == A.shape[1], "not statically determinate (m + r != 2j)"
    assert np.linalg.matrix_rank(A) == A.shape[0], "truss is not rigid"
    x = np.linalg.solve(A, -P.reshape(-1))
    m = len(members)
    return x[:m], dict(zip(rcols, x[m:]))


def stiffness_displacements(nodes, members, supports, P, A_e, E):
    """Direct stiffness method (independent check of the unit-load result)."""
    nj = len(nodes)
    K = np.zeros((2 * nj, 2 * nj))
    Ls, cs = geom(nodes, members)
    for e, (i, j, _) in enumerate(members):
        c = cs[e][:, None]
        k = A_e[e] * E / Ls[e] * (c @ c.T)
        dofs = [2 * i, 2 * i + 1, 2 * j, 2 * j + 1]
        K[np.ix_(dofs, dofs)] += np.block([[k, -k], [-k, k]])
    fixed = [2 * nd + k for nd, fix in supports.items() for k in (0, 1) if fix[k]]
    free = [d for d in range(2 * nj) if d not in fixed]
    u = np.zeros(2 * nj)
    u[free] = np.linalg.solve(K[np.ix_(free, free)], P.reshape(-1)[free])
    return u.reshape(nj, 2)


def live_loads(nodes, bot, total=LIVE_PER_TRUSS):
    """UDL on the deck lumped to bottom-chord panel points by tributary length."""
    P = np.zeros_like(nodes)
    n = len(bot) - 1
    for k, nd in enumerate(bot):
        P[nd, 1] -= total / n * (0.5 if k in (0, n) else 1.0)
    return P


def self_weight_loads(nodes, members, A_e, rho):
    P = np.zeros_like(nodes)
    Ls, _ = geom(nodes, members)
    for e, (i, j, _) in enumerate(members):
        W = rho * A_e[e] * Ls[e] * G
        P[i, 1] -= W / 2
        P[j, 1] -= W / 2
    return P


def compression_capacity(sec, L, mat):
    """Euler buckling with Johnson parabola for short columns (K = 1, pinned)."""
    E, fy = mat["E"], mat["fy"]
    lam = L / sec["r"]
    Cc = np.sqrt(2 * np.pi**2 * E / fy)
    if lam >= Cc:
        scr = np.pi**2 * E / lam**2
    else:
        scr = fy * (1 - fy * lam**2 / (4 * np.pi**2 * E))
    return scr * sec["A"], ("Euler" if lam >= Cc else "Johnson")


def member_capacity(sec, L, F, mat):
    if F >= 0:
        return mat["fy"] * sec["A"], "yield"
    return compression_capacity(sec, L, mat)


def ok(sec, L, F, mat):
    lam = L / sec["r"]
    if F < 0 and lam > SLENDER_C:
        return False
    if F >= 0 and lam > SLENDER_T:
        return False
    cap, _ = member_capacity(sec, L, F, mat)
    return cap >= FOS * abs(F) - 1e-9


def lightest(L, F, mat, cat):
    for s in cat:                      # catalogue sorted by area
        if ok(s, L, F, mat):
            return s
    raise RuntimeError("no section in catalogue works")
