"""Size a truss for FoS, self-weight and the deflection limit."""
import numpy as np
from truss import (build, geom, solve_forces, live_loads, self_weight_loads, stiffness_displacements,
                   lightest, ok, member_capacity, MATERIALS, CATALOG, FOS, DEFL_LIMIT, LIVE_PER_TRUSS)


def group_keys(members, nodes, mode):
    """mode 'grouped': one section per member family; 'individual': per symmetric pair."""
    if mode == "grouped":
        return [g for _, _, g in members]
    keys = []
    xc = nodes[:, 0].max() / 2
    for i, j, g in members:
        mx = abs((nodes[i, 0] + nodes[j, 0]) / 2 - xc)
        my = (nodes[i, 1] + nodes[j, 1]) / 2
        keys.append((g, round(mx, 3), round(my, 3)))
    return keys


def unit_load_deflection(nodes, members, supports, N, A_e, E, node):
    """delta = sum(N n L / (A E)) with n from a 1 N downward load at `node`."""
    Pu = np.zeros_like(nodes)
    Pu[node, 1] = -1.0
    n_u, _ = solve_forces(nodes, members, supports, Pu)
    Ls, _ = geom(nodes, members)
    terms = N * n_u * Ls / (A_e * E)
    return terms.sum(), n_u, terms


def half_span_loads(nodes, bot, side, total=LIVE_PER_TRUSS):
    """Same deck intensity as the full UDL, applied over one half of the span only."""
    P = np.zeros_like(nodes)
    n = len(bot) - 1
    L = nodes[bot[-1], 0]
    w = total / L
    dx = L / n
    for nd in bot:
        x = nodes[nd, 0]
        a, b = max(x - dx / 2, 0), min(x + dx / 2, L)
        lo, hi = (0, L / 2) if side == "left" else (L / 2, L)
        trib = max(0.0, min(b, hi) - max(a, lo))
        P[nd, 1] -= w * trib
    return P


def design(kind, n, h, matname, mode="grouped", check_defl=True, cases=("full",)):
    mat, cat = MATERIALS[matname], CATALOG[matname]
    nodes, members, bot, supports = build(kind, n, h)
    Ls, _ = geom(nodes, members)
    keys = group_keys(members, nodes, mode)
    uniq = list(dict.fromkeys(keys))
    idx = {k: [e for e in range(len(members)) if keys[e] == k] for k in uniq}
    Plive = live_loads(nodes, bot)
    Lcases = {"full": Plive}
    for c in cases:
        if c != "full":
            Lcases[c] = half_span_loads(nodes, bot, c)
    sec = {k: cat[0] for k in uniq}

    def env_ok(s, k, Ns):
        return all(ok(s, Ls[e], Nc[e], mat) for Nc in Ns for e in idx[k])

    def all_forces(A_e):
        Psw_ = self_weight_loads(nodes, members, A_e, mat["rho"])
        return [solve_forces(nodes, members, supports, Lcases[c] + Psw_)[0] for c in Lcases]

    def areas():
        return np.array([sec[keys[e]]["A"] for e in range(len(members))])

    # 1) strength sizing, iterating on self-weight until sections stop changing
    for it in range(30):
        Ns = all_forces(areas())
        new = {}
        for k in uniq:
            for s in cat:
                if env_ok(s, k, Ns):
                    new[k] = s
                    break
            else:
                raise RuntimeError("no section")
        if all(new[k]["name"] == sec[k]["name"] for k in uniq):
            break
        sec = new
    strength_only = dict(sec)

    # 2) deflection check (service load = live + self-weight, unfactored)
    mid = bot[n // 2]
    steps = []
    while True:
        A_e = areas()
        P = Plive + self_weight_loads(nodes, members, A_e, mat["rho"])
        N, R = solve_forces(nodes, members, supports, P)
        # self-weight changes forces: re-confirm strength
        Ns = all_forces(A_e)
        for k in uniq:
            if not env_ok(sec[k], k, Ns):
                i0 = cat.index(sec[k])
                for s in cat[i0:]:
                    if env_ok(s, k, Ns):
                        sec[k] = s
                        break
                break
        else:
            d, n_u, terms = unit_load_deflection(nodes, members, supports, N, A_e, mat["E"], mid)
            if not check_defl or d <= DEFL_LIMIT:
                break
            # greedy upsizing: best deflection reduction per kg added
            best = None
            for k in uniq:
                i0 = cat.index(sec[k])
                if i0 + 1 >= len(cat):
                    continue
                for s in cat[i0 + 1:i0 + 4]:
                    if s["I"] < sec[k]["I"] * 0.999 and any(N[e] < 0 for e in idx[k]):
                        continue
                    dA = s["A"] - sec[k]["A"]
                    if dA <= 0:
                        continue
                    dd = sum(terms[e] * (1 - sec[k]["A"] / s["A"]) for e in idx[k])
                    dm = mat["rho"] * dA * sum(Ls[e] for e in idx[k])
                    score = dd / dm
                    if best is None or score > best[0]:
                        best = (score, k, s)
            if best is None:
                raise RuntimeError("cannot meet deflection")
            steps.append((best[1], sec[best[1]]["name"], best[2]["name"]))
            sec[best[1]] = best[2]

    A_e = areas()
    Psw = self_weight_loads(nodes, members, A_e, mat["rho"])
    P = Plive + Psw
    N, R = solve_forces(nodes, members, supports, P)
    d, n_u, terms = unit_load_deflection(nodes, members, supports, N, A_e, mat["E"], mid)
    u = stiffness_displacements(nodes, members, supports, P, A_e, mat["E"])
    mass = float(np.sum(mat["rho"] * A_e * Ls))
    Ns = all_forces(A_e)
    Nenv = {c: Nc for c, Nc in zip(Lcases, Ns)}
    rows = []
    for e, (i, j, g) in enumerate(members):
        s = sec[keys[e]]
        cap, mode_ = member_capacity(s, Ls[e], N[e], mat)
        Nmax = max(Nc[e] for Nc in Ns)
        Nmin = min(Nc[e] for Nc in Ns)
        capT = mat["fy"] * s["A"]
        capC, _ = member_capacity(s, Ls[e], -1.0, mat)
        FSenv = min(capT / Nmax if Nmax > 1e-6 else np.inf, capC / -Nmin if Nmin < -1e-6 else np.inf)
        rows.append(dict(e=e, i=i, j=j, group=g, L=Ls[e], N=N[e], n=n_u[e], sec=s["name"],
                         A=s["A"], r=s["r"], D=s["D"], t=s["t"], cap=cap, mode=mode_,
                         FS=cap / abs(N[e]) if abs(N[e]) > 1e-6 else np.inf,
                         slender=Ls[e] / s["r"], term=terms[e],
                         stress=N[e] / s["A"], mass=mat["rho"] * s["A"] * Ls[e],
                         Nmax=Nmax, Nmin=Nmin, FSenv=FSenv))
    return dict(kind=kind, n=n, h=h, mat=matname, mode=mode, nodes=nodes, members=members, bot=bot,
                supports=supports, N=N, R=R, P=P, Plive=Plive, Psw=Psw, delta_unit=d,
                delta_stiff=-u[mid, 1], u=u, mass=mass, rows=rows, sec=sec, keys=keys,
                strength_only=strength_only, steps=steps, mid=mid, Nenv=Nenv, Lcases=Lcases)
