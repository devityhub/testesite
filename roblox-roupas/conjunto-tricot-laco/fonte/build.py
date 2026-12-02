# Gera o conjunto de tricô (top tomara-que-caia com laço + cardigã de manga sino)
# como Layered Clothing do Roblox, em cima do molde oficial (armature R15 + cages).
#
# Uso:  python build.py -- <molde.fbx> <pasta_saida> <variante> [nome]
#   variante: set | top | cardigan
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
BASE, OUT = argv[0], argv[1]
VARIANT = argv[2] if len(argv) > 2 else 'set'
NAME = argv[3] if len(argv) > 3 else 'ConjuntoTricotLaco'
os.makedirs(OUT, exist_ok=True)
DO_TOP = VARIANT in ('set', 'top')
DO_CARD = VARIANT in ('set', 'cardigan')

pi = math.pi
Z = Vector((0, 0, 1))


def sstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# ----------------------------------------------------------------------------
# molde: armature + cages + attachment
# ----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=BASE)
arm = bpy.data.objects['Armature']
old = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.endswith(('Cage', '_Att'))][0]
icage = [o for o in bpy.data.objects if o.name.endswith('_InnerCage')][0]
ocage = [o for o in bpy.data.objects if o.name.endswith('_OuterCage')][0]
bpy.data.objects.remove(old, do_unlink=True)
# o molde vem com a cage externa ja ajustada a outra roupa: volta ao estado neutro
for vi, vo in zip(icage.data.vertices, ocage.data.vertices):
    vo.co = vi.co

MW = icage.matrix_world.copy()
body_v = [MW @ v.co for v in icage.data.vertices]
body_f = [tuple(p.vertices) for p in icage.data.polygons]
bvh = BVHTree.FromPolygons(body_v, body_f)

J = {b.name: (arm.matrix_world @ b.head_local) for b in arm.data.bones}
S, E, W = J['LeftUpperArm'], J['LeftLowerArm'], J['LeftHand']
HND = W + (W - E).normalized() * 0.70
A_UP = (E - S).normalized()
YC = -0.07


_RD = Vector((0.371, 0.533, 0.760)).normalized()


def is_inside(p):
    """paridade de intersecoes (a cage e fechada)"""
    cnt = 0
    o = p.copy()
    for _ in range(40):
        loc, n, i, dist = bvh.ray_cast(o, _RD)
        if loc is None:
            break
        cnt += 1
        o = loc + _RD * 1e-4
    return cnt % 2 == 1


def nearest(p):
    loc, n, i, d = bvh.find_nearest(p)
    inside = (p - loc).dot(n) < 0
    if inside and d > 0.02:
        inside = is_inside(p)
    return loc, n, d, inside


def sdist(p):
    loc, n, d, inside = nearest(p)
    return -d if inside else d


def out_dir(p):
    loc, n, d, inside = nearest(p)
    if inside or d < 1e-6:
        return n.normalized()
    return (p - loc) / d


def push_out(p, c):
    loc, n, d, inside = nearest(p)
    if inside:
        return loc + n.normalized() * c
    if d < c:
        return loc + ((p - loc) / d if d > 1e-6 else n.normalized()) * c
    return p.copy()


def set_dist(p, c):
    loc, n, d, inside = nearest(p)
    if inside or d < 1e-6:
        return loc + n.normalized() * c
    return loc + (p - loc) / d * c


def hdir(th):
    return Vector((math.sin(th), -math.cos(th), 0.0))


def ray(o, d):
    loc, n, i, dist = bvh.ray_cast(o, d)
    return loc, n


def cumlen(pts):
    L = [0.0]
    for i in range(1, len(pts)):
        L.append(L[-1] + (pts[i] - pts[i - 1]).length)
    return L


def resample(pts, n):
    L = cumlen(pts)
    tot = L[-1]
    out = []
    j = 0
    for k in range(n + 1):
        t = tot * k / n
        while j < len(L) - 2 and L[j + 1] < t:
            j += 1
        seg = L[j + 1] - L[j]
        f = (t - L[j]) / seg if seg > 1e-9 else 0.0
        out.append(pts[j].lerp(pts[j + 1], min(max(f, 0.0), 1.0)))
    return out


def mir(p):
    return Vector((-p.x, p.y, p.z))


# altura da axila: primeiro z em que o raio lateral entra no braco
z_ap = 0.85
while z_ap < 1.4:
    loc, n = ray(Vector((0, YC, z_ap)), hdir(pi / 2))
    if loc is None or loc.x > 0.62:
        break
    z_ap += 0.005
print('armpit z', round(z_ap, 3))


# ----------------------------------------------------------------------------
# construtor de malha
# ----------------------------------------------------------------------------
class MB:
    def __init__(s):
        s.v, s.w, s.part = [], [], []
        s.f, s.uv = [], []

    def add(s, p, w, part):
        s.v.append(Vector(p))
        s.w.append(w)
        s.part.append(part)
        return len(s.v) - 1

    def quad(s, idx, uv, island, flip=False):
        idx, uv = list(idx), list(uv)
        if flip:
            idx.reverse()
            uv.reverse()
        s.f.append(tuple(idx))
        s.uv.append((island, uv))

    def nrm(s, idx):
        p = [s.v[i] for i in idx]
        n = Vector((0, 0, 0))
        for k in range(len(p)):
            a, b = p[k], p[(k + 1) % len(p)]
            n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
        return n

    def strip(s, A, B, uvA, uvB, island, ref, closed=False):
        """faixa de quads entre as linhas A e B. ref(centro) -> direcao para fora."""
        n = len(A)
        rng = range(n) if closed else range(n - 1)
        for i in rng:
            j = (i + 1) % n
            idx = [A[i], A[j], B[j], B[i]]
            uv = [uvA[i], uvA[i + 1], uvB[i + 1], uvB[i]]
            c = sum((s.v[k] for k in idx), Vector((0, 0, 0))) / 4
            s.quad(idx, uv, island, flip=s.nrm(idx).dot(ref(c)) < 0)


mb = MB()
ISL = {}  # ilha UV -> dict(w,h) em unidades


def w_torso(p):
    wl = sstep(0.34, 0.10, p.z)
    return {'UpperTorso': 1 - wl, 'LowerTorso': wl} if wl > 0 else {'UpperTorso': 1.0}


def arm_d(p):
    q = Vector((abs(p.x), p.y, p.z))
    return (q - S).dot(A_UP)


def arm_line_dist(p):
    q = Vector((abs(p.x), p.y, p.z)) - S
    return (q - A_UP * q.dot(A_UP)).length


def side(p):
    return 'Left' if p.x >= 0 else 'Right'


# ----------------------------------------------------------------------------
# TOP tomara-que-caia
# ----------------------------------------------------------------------------
TOP_OFF = 0.032
Z_TOP, Z_THEM = 1.155, 0.40
top_bvh = None


def bust(p):
    g = math.exp(-((abs(p.x) - 0.2) / 0.15) ** 2) * math.exp(-((p.z - 1.0) / 0.14) ** 2)
    return 0.04 * g if p.y < YC else 0.0


def torso_half_ring(z, off, n=140, zmax=None):
    zr = z if zmax is None else min(z, zmax)
    pts = []
    for k in range(n + 1):
        th = pi * k / n
        loc, nn = ray(Vector((0, YC, zr)), hdir(th))
        r = Vector((loc.x, loc.y - YC, 0)).length + off
        pts.append(Vector((0, YC, z)) + hdir(th) * r)
    pts[0].x = 0
    pts[-1].x = 0
    return pts


if DO_TOP:
    MT = 13  # meias colunas
    zs = [Z_TOP, 1.05, 0.92, 0.79, 0.66, 0.54, 0.455, Z_THEM]
    rows, urows = [], []
    for z in zs:
        half = torso_half_ring(z, TOP_OFF, zmax=z_ap - 0.07)
        half = [push_out(p, TOP_OFF * 0.9) for p in half]
        for p in half:
            p.y -= bust(p)
            p.z = z
        half = resample(half, MT)
        half[0].x = 0
        half[-1].x = 0
        L = cumlen(half)
        # ordem: costas(direita) ... frente ... costas(esquerda); costura UV nas costas
        ring = [mir(p) for p in half[::-1]] + half[1:]
        u = [-x for x in L[::-1]] + L[1:]
        rows.append(ring)
        urows.append(u)
    Lmax = max(u[-1] for u in urows)
    Htop = Z_TOP - Z_THEM
    ISL['top'] = dict(w=2 * Lmax, h=Htop)
    idx_rows = []
    for ring in rows:
        ids = [mb.add(p, w_torso(p), 'top') for p in ring[:-1]]
        idx_rows.append(ids)
    refo = lambda c: out_dir(c)
    for r in range(len(rows) - 1):
        uvA = [(u + Lmax, zs[r] - Z_THEM) for u in urows[r]]
        uvB = [(u + Lmax, zs[r + 1] - Z_THEM) for u in urows[r + 1]]
        mb.strip(idx_rows[r], idx_rows[r + 1], uvA, uvB, 'top', refo, closed=True)
    # dobras (espessura) em cima e embaixo
    for r, dz, up in ((0, -0.022, Vector((0, 0, 1))), (len(rows) - 1, 0.022, Vector((0, 0, -1)))):
        ids = []
        for p in rows[r][:-1]:
            q = set_dist(p, 0.008)
            q.z = p.z + dz
            ids.append(mb.add(q, w_torso(q), 'top'))
        v0 = zs[r] - Z_THEM
        uvA = [(u + Lmax, v0) for u in urows[r]]
        uvB = [(u + Lmax, v0 + dz) for u in urows[r]]
        mb.strip(idx_rows[r], ids, uvA, uvB, 'top', lambda c, up=up: up, closed=True)
    tv = [v.copy() for v, p in zip(mb.v, mb.part) if p == 'top']
    base = min(i for i, p in enumerate(mb.part) if p == 'top')
    tf = [tuple(i - base for i in f) for f in mb.f]
    top_bvh = BVHTree.FromPolygons(tv, tf)

    # ---------------- laco ----------------
    ISL['bow'] = dict(w=0.30, h=0.30)
    zb = 1.035
    hit = top_bvh.ray_cast(Vector((0, -2, zb)), Vector((0, 1, 0)))[0]
    C = Vector((0, hit.y - 0.03, zb))
    WB = {'UpperTorso': 1.0}

    def tube(path, frames, prof, cap_end=False, closed_path=False):
        rings = []
        for p, (a, b) in zip(path, frames):
            rings.append([mb.add(p + a * x + b * y, WB, 'bow') for x, y in prof])
        npf = len(prof)
        for r in range(len(rings) - 1):
            A, B = rings[r], rings[r + 1]
            ca, cb = path[r], path[r + 1]
            uvA = [(0.11 + 0.08 * k / npf, 0.11 + 0.08 * r / len(rings)) for k in range(npf + 1)]
            uvB = [(0.11 + 0.08 * k / npf, 0.11 + 0.08 * (r + 1) / len(rings)) for k in range(npf + 1)]
            mid = (ca + cb) / 2
            mb.strip(A, B, uvA, uvB, 'bow', lambda c, mid=mid: c - mid, closed=True)
        if cap_end:
            A = rings[-1]
            t = path[-1] - path[-2]
            mb.quad(A, [(0.15, 0.15)] * len(A), 'bow', flip=mb.nrm(A).dot(t) < 0)

    def frames_for(path, depth=Vector((0, -1, 0))):
        fr = []
        for k in range(len(path)):
            t = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
            b = (depth - t * depth.dot(t)).normalized()
            a = t.cross(b).normalized()
            fr.append((a, b))
        return fr

    rect = lambda wa, wb: [(-wa / 2, -wb / 2), (wa / 2, -wb / 2), (wa / 2, wb / 2), (-wa / 2, wb / 2)]
    for sgn in (1, -1):
        # alca
        path = []
        nL = 13
        for k in range(nL):
            u = 0.03 + 0.94 * k / (nL - 1)
            s = math.sin(pi * u)
            x = 0.015 + 0.245 * s ** 0.9
            z = 0.098 * math.sin(2 * pi * u) * (0.5 + 0.5 * s) + 0.04 * s - 0.035 * s * s
            y = -0.035 * s
            path.append(C + Vector((sgn * x, y, z)))
        tube(path, frames_for(path), rect(0.032, 0.034))
        # ponta pendente
        path = []
        nT = 8
        for k in range(nT):
            t = k / (nT - 1)
            x = 0.012 + 0.085 * t + 0.014 * math.sin(pi * t * 1.4)
            z = zb - 0.015 - 0.50 * t
            h = top_bvh.ray_cast(Vector((sgn * x, -2, z)), Vector((0, 1, 0)))[0]
            y = (h.y if h is not None else C.y) - 0.02 - 0.012 * (1 - t) ** 2
            path.append(Vector((sgn * x, y, z)))
        tube(path, frames_for(path), rect(0.036, 0.016), cap_end=True)
    # no
    kc = C + Vector((0, -0.012, 0))
    rk = Vector((0.036, 0.03, 0.04))
    nseg, nring = 6, 4
    krings = []
    for r in range(nring + 1):
        ph = pi * r / nring
        if r in (0, nring):
            krings.append([mb.add(kc + Vector((0, 0, rk.z * math.cos(ph))), WB, 'bow')] * nseg)
        else:
            krings.append([mb.add(kc + Vector((rk.x * math.sin(ph) * math.cos(2 * pi * k / nseg),
                                               rk.y * math.sin(ph) * math.sin(2 * pi * k / nseg),
                                               rk.z * math.cos(ph))), WB, 'bow') for k in range(nseg)])
    for r in range(nring):
        for k in range(nseg):
            k2 = (k + 1) % nseg
            idx = [krings[r][k], krings[r][k2], krings[r + 1][k2], krings[r + 1][k]]
            idx = [i for n_, i in enumerate(idx) if i not in idx[:n_]]
            cc = sum((mb.v[i] for i in idx), Vector((0, 0, 0))) / len(idx)
            mb.quad(idx, [(0.15, 0.15)] * len(idx), 'bow', flip=mb.nrm(idx).dot(cc - kc) < 0)

# ----------------------------------------------------------------------------
# CARDIGA
# ----------------------------------------------------------------------------
if DO_CARD:
    C_OFF = 0.085
    Z_CHEM = 0.445
    ZP = z_ap + 0.035
    PIV = Vector((0, YC, ZP))
    NECK = dict(ax=0.315, ay=0.265, cy=-0.02)
    JY = 5
    MF, MBK = 6, 11
    NF = 150

    def card_off(p, th):
        base = C_OFF + 0.03 * abs(math.sin(th)) * sstep(ZP, ZP - 0.25, p.z)
        wz = sstep(0.10, 0.28, arm_d(p)) * (1.0 if arm_line_dist(p) < 0.45 else 0.0) * sstep(z_ap - 0.12, z_ap - 0.02, p.z)
        return lerp(base, 0.05, wz)

    def yoke_hit(th, ph):
        d = Vector((math.cos(ph) * math.sin(th), -math.cos(ph) * math.cos(th), math.sin(ph)))
        loc, n = ray(PIV, d)
        return loc, n, d

    def phi_max(th):
        prev = None
        for deg in range(4, 89):
            ph = math.radians(deg)
            loc, n, d = yoke_hit(th, ph)
            e = math.sqrt((loc.x / NECK['ax']) ** 2 + ((loc.y - NECK['cy']) / NECK['ay']) ** 2)
            if e <= 1.0:
                if prev is None:
                    return ph
                f = (prev[1] - 1.0) / (prev[1] - e)
                return lerp(prev[0], ph, f)
            prev = (ph, e)
        return math.radians(88)

    ths = [0.03 + (pi - 0.03) * k / NF for k in range(NF + 1)]
    pmax = [phi_max(t) for t in ths]
    # suaviza phi_max
    for _ in range(3):
        pmax = [pmax[0]] + [(pmax[k - 1] + 2 * pmax[k] + pmax[k + 1]) / 4 for k in range(1, NF)] + [pmax[-1]]

    zlow = [z_ap - 0.035, 0.90, 0.78, 0.66, 0.55, Z_CHEM]
    fine_rows = []
    for j in range(JY + 1):
        row = []
        for th, pm in zip(ths, pmax):
            ph = pm * (1 - j / JY)
            loc, n, d = yoke_hit(th, ph)
            od = (n.normalized() + d).normalized()
            p = loc + od * C_OFF
            p = loc + od * card_off(p, th)
            row.append(p)
        fine_rows.append(row)
    for z in zlow:
        row = []
        for th in ths:
            loc, n = ray(Vector((0, YC, z)), hdir(th))
            p = loc + hdir(th) * C_OFF
            p = loc + hdir(th) * card_off(p, th)
            p.z = z
            row.append(p)
        fine_rows.append(row)
    NR = len(fine_rows)
    ksh = min(range(NF + 1), key=lambda k: abs(ths[k] - pi / 2))

    def x_edge(r):
        if r <= JY:
            return lerp(0.215, 0.36, (r / JY) ** 0.9)
        return lerp(0.36, 0.405, (r - JY) / (NR - 1 - JY))

    half_rows = []
    for r, row in enumerate(fine_rows):
        xe = x_edge(r)
        k = next(k for k in range(1, ksh) if row[k].x >= xe)
        f = (xe - row[k - 1].x) / (row[k].x - row[k - 1].x)
        start = row[k - 1].lerp(row[k], f)
        front = resample([start] + row[k:ksh + 1], MF)
        back = resample(row[ksh:], MBK)
        back[-1].x = 0
        half_rows.append(front + back[1:])
    # suavizacao leve entre linhas/colunas (so interior) + folga minima
    MH = MF + MBK
    for _ in range(2):
        new = [[p.copy() for p in row] for row in half_rows]
        for r in range(1, NR - 1):
            for c in range(1, MH):
                if r in (JY, JY + 1) and abs(c - MF) <= 3:
                    continue
                avg = (half_rows[r - 1][c] + half_rows[r + 1][c] + half_rows[r][c - 1] + half_rows[r][c + 1]) / 4
                new[r][c] = half_rows[r][c].lerp(avg, 0.35)
        half_rows = new
    for r in range(NR):
        for c in range(MH + 1):
            p = half_rows[r][c]
            cl = 0.05 if (arm_d(p) > 0.25 and arm_line_dist(p) < 0.45 and p.z > z_ap - 0.1) else C_OFF * 0.9
            q = push_out(p, cl)
            if r > JY:
                q.z = p.z
            half_rows[r][c] = q
        half_rows[r][MH].x = 0

    def w_card(p, r):
        if r <= JY and arm_line_dist(p) < 0.5:
            wa = sstep(0.06, 0.34, arm_d(p))
            if wa > 0.001:
                return {'UpperTorso': 1 - wa, side(p) + 'UpperArm': wa}
        return w_torso(p)

    # v por linha (distancia media acumulada a partir da barra)
    vrow = [0.0] * NR
    for r in range(NR - 2, -1, -1):
        dd = [(half_rows[r][c] - half_rows[r + 1][c]).length for c in range(MH + 1)]
        vrow[r] = vrow[r + 1] + sorted(dd)[len(dd) // 2]
    Hc = vrow[0]
    Lb = [cumlen(row[MF:][::-1]) for row in half_rows]  # a partir do centro das costas
    Lf = [cumlen(row[:MF + 1]) for row in half_rows]     # a partir da borda da frente
    Lb_max = max(l[-1] for l in Lb)
    Lf_max = max(l[-1] for l in Lf)
    ISL['back'] = dict(w=2 * Lb_max, h=Hc)
    ISL['front'] = dict(w=Lf_max, h=Hc)

    grid = []  # indices [r][col 0..2MH]
    for r in range(NR):
        left = [mb.add(p, w_card(p, r), 'card') for p in half_rows[r]]
        right = [mb.add(mir(p), w_card(mir(p), r), 'card') for p in half_rows[r][:MH]]
        grid.append(left + right[::-1])
    NCOL = 2 * MH

    def card_uv(r, c):
        """(ilha, uv) da coluna c na linha r, por painel."""
        cc = c if c <= MH else NCOL - c       # coluna equivalente no lado esquerdo
        sgn = 1 if c <= MH else -1
        ub = Lb_max + sgn * Lb[r][MH - cc] if cc >= MF else None
        uf = Lf[r][cc] if cc <= MF else None
        return ub, uf, vrow[r]

    refo = lambda c: out_dir(c)
    for r in range(NR - 1):
        for c in range(NCOL):
            idx = [grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]]
            cl, cr = (c, c + 1)
            is_front = (cr <= MF) or (cl >= NCOL - MF)
            uv = []
            for (rr, cc) in ((r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c)):
                ub, uf, v = card_uv(rr, cc)
                uv.append((uf, v) if is_front else (ub, v))
            cen = sum((mb.v[i] for i in idx), Vector((0, 0, 0))) / 4
            mb.quad(idx, uv, 'front' if is_front else 'back', flip=mb.nrm(idx).dot(refo(cen)) < 0)
    # dobra da barra
    ids = []
    for c in range(NCOL + 1):
        p = mb.v[grid[NR - 1][c]]
        q = set_dist(p, 0.012)
        q.z = p.z + 0.03
        ids.append(mb.add(q, w_torso(q), 'card'))
    for c in range(NCOL):
        idx = [grid[NR - 1][c], grid[NR - 1][c + 1], ids[c + 1], ids[c]]
        is_front = (c + 1 <= MF) or (c >= NCOL - MF)
        uv = []
        for cc, dv in ((c, 0), (c + 1, 0), (c + 1, 0.03), (c, 0.03)):
            ub, uf, v = card_uv(NR - 1, cc)
            uv.append(((uf if is_front else ub), dv))
        mb.quad(idx, uv, 'front' if is_front else 'back', flip=mb.nrm(idx).dot(Vector((0, 0, -1))) < 0)

    # ---------------- gola / faixa da frente / tiras ----------------
    BW0, BW1, BH0, BH1 = -0.028, 0.098, -0.014, 0.032
    TIE = 0.46
    def nrmz(v):
        return v.normalized()

    raw_p, raw_t = [], []
    for r in range(NR - 1, 0, -1):                                   # barra -> pescoco (esq.)
        raw_p.append(half_rows[r][0])
        raw_t.append(nrmz(half_rows[r][1] - half_rows[r][0]))
    raw_p.append(half_rows[0][0])
    raw_t.append(nrmz(nrmz(half_rows[0][1] - half_rows[0][0]) + nrmz(half_rows[1][0] - half_rows[0][0])))
    for c in range(1, MH + 1):                                       # pescoco -> centro das costas
        raw_p.append(half_rows[0][c])
        raw_t.append(nrmz(half_rows[1][c] - half_rows[0][c]))
    npath = max(8, round(cumlen(raw_p)[-1] / 0.085))
    Lraw = cumlen(raw_p)
    pathL, tinL = [], []
    j = 0
    for k in range(npath + 1):
        t = Lraw[-1] * k / npath
        while j < len(Lraw) - 2 and Lraw[j + 1] < t:
            j += 1
        f = min(max((t - Lraw[j]) / max(Lraw[j + 1] - Lraw[j], 1e-9), 0), 1)
        pathL.append(raw_p[j].lerp(raw_p[j + 1], f))
        tinL.append(nrmz(raw_t[j].lerp(raw_t[j + 1], f)))
    for _ in range(2):
        pathL = [pathL[0]] + [(pathL[k - 1] + pathL[k] * 2 + pathL[k + 1]) / 4 for k in range(1, npath)] + [pathL[-1]]
        tinL = [tinL[0]] + [nrmz(tinL[k - 1] + tinL[k] * 2 + tinL[k + 1]) for k in range(1, npath)] + [tinL[-1]]
    pathL = [set_dist(p, C_OFF) if k > 0 else p for k, p in enumerate(pathL)]
    pathL[-1].x = 0
    ntie = 5
    tie = []
    for k in range(ntie, 0, -1):
        p = pathL[0] + Vector((0.004 * k, 0, -TIE * k / ntie))
        q = set_dist(p, C_OFF + 0.01)
        tie.append(Vector((p.x, q.y, p.z)))
    full = tie + pathL            # ponta da tira -> centro das costas
    tins = [tinL[0]] * ntie + tinL
    nst = len(full)
    Lp = cumlen(full)
    ISL['band'] = dict(w=(BW1 - BW0) + 0.05, h=Lp[-1])
    stations = []
    for k, p in enumerate(full):
        t = (full[min(k + 1, nst - 1)] - full[max(k - 1, 0)]).normalized()
        if k == nst - 1:
            t = Vector((-1, 0, 0))
        if k < ntie:
            t = (full[ntie + 1] - full[ntie]).normalized()
        tin = tins[k]
        tin = nrmz(tin - t * tin.dot(t))
        n = t.cross(tin).normalized()
        if n.dot(out_dir(full[max(k, ntie)])) < 0:
            n = -n
        if k == nst - 1:
            tin = Vector((0, tin.y, tin.z)).normalized()
            n = Vector((0, n.y, n.z)).normalized()
        col = sstep(Lp[-1] - 0.75, Lp[-1] - 0.15, Lp[k])   # gola mais alta atras do pescoco
        h1 = BH1 + 0.02 * col
        w1 = BW1 + 0.02 * col
        prof = [(BW0, BH0), (w1, BH0), (w1, h1), (BW0, h1)]
        pts = [p + tin * a_ + n * h for a_, h in prof]
        pts = [push_out(q, 0.045) for q in pts]
        stations.append(pts)

    def w_band(p):
        return w_torso(p)

    ringsL = [[mb.add(q, w_band(q), 'band') for q in st] for st in stations]
    ringsR = [[mb.add(mir(q), w_band(q), 'band') for q in st] for st in stations[:-1]] + [ringsL[-1]]
    bw = BW1 - BW0
    upos = [0.0, bw, bw + 0.022, 0.022, 0.0]     # base, lateral, topo (volta), lateral
    for rings in (ringsL, ringsR):
        for k in range(nst - 1):
            A, B = rings[k], rings[k + 1]
            mid = sum((mb.v[i] for i in A + B), Vector((0, 0, 0))) / 8
            uvA = [(0.012 + u, Lp[k]) for u in upos]
            uvB = [(0.012 + u, Lp[k + 1]) for u in upos]
            mb.strip(A, B, uvA, uvB, 'band', lambda c, mid=mid: c - mid, closed=True)
        A = rings[0]
        t = mb.v[rings[0][0]] - mb.v[rings[1][0]]
        mb.quad(A, [(0.03, 0.01)] * 4, 'band', flip=mb.nrm(A).dot(t) < 0)

    # ---------------- mangas sino ----------------
    ctrl = [S - (E - S), S, E, W, HND, HND + (HND - W)]

    def catmull(p0, p1, p2, p3, t):
        return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)

    axis = []
    for sgi in range(1, 4):
        for k in range(60):
            axis.append(catmull(ctrl[sgi - 1], ctrl[sgi], ctrl[sgi + 1], ctrl[sgi + 2], k / 60))
    axis.append(HND)
    axL = cumlen(axis)

    def ax_at(d):
        d = min(max(d, 0.0), axL[-1] - 1e-6)
        j = max(0, np.searchsorted(axL, d) - 1)
        j = min(j, len(axis) - 2)
        f = (d - axL[j]) / (axL[j + 1] - axL[j])
        p = axis[j].lerp(axis[j + 1], f)
        t = (axis[min(j + 2, len(axis) - 1)] - axis[max(j - 1, 0)]).normalized()
        return p, t

    D_END = 2.11
    R0, R1 = 0.295, 0.53
    NS = 22

    def Rd(d):
        return R0 + (R1 - R0) * (max(d - 0.2, 0) / (D_END - 0.2)) ** 1.18

    def kd(d):
        return lerp(0.86, 0.62, sstep(0.2, D_END, d))

    def gap(d):
        return lerp(0.066, 0.33, sstep(0.2, D_END, d))

    def hang(d):
        c0, t = ax_at(d)
        v = (Z - t * Z.dot(t)).normalized()
        rtop = lerp(0.20, 0.09, sstep(0.1, 1.7, d))        # raio aproximado do braco
        if d < 0.9:                                        # perto do ombro: mede o braco de verdade
            loc, n = ray(c0, v)
            if loc is not None:
                rtop = lerp(min((loc - c0).length, 0.26), rtop, sstep(0.5, 0.9, d))
        return max(Rd(d) - rtop - gap(d), 0.0)

    def ring_pts(d, R, k, hg, wave=0.0):
        c0, t = ax_at(d)
        v = (Z - t * Z.dot(t)).normalized()
        u = t.cross(v).normalized()
        c = c0 - v * hg
        pts = []
        for i in range(NS):
            ps = pi + 2 * pi * i / NS
            rr = 1.0 + wave * math.cos(5 * ps + 0.7)
            pts.append(c + v * (R * rr * math.cos(ps)) + u * (R * k * rr * math.sin(ps)))
        return pts, c0, v

    def w_sleeve(d, sd, under=0.0):
        wt = 1 - sstep(0.06, 0.30, d)
        wt = max(wt, 0.8 * under * (1 - sstep(0.30, 0.95, d)))     # axila: tecido preso ao tronco
        wl = sstep(0.60, 0.89, d)
        w = {'UpperTorso': wt, sd + 'UpperArm': (1 - wt) * (1 - wl), sd + 'LowerArm': (1 - wt) * wl}
        return {k: x for k, x in w.items() if x > 1e-4}

    ds = [0.12, 0.205, 0.33, 0.48, 0.65, 0.84, 1.05, 1.27, 1.49, 1.71, 1.92, D_END]
    sl_rings = []
    for n_, d in enumerate(ds):
        if n_ == 0:
            pts, c0, v = ring_pts(d, 0.10, 1.0, 0.0)
            pts = [set_dist(p, 0.05) for p in pts]
        else:
            wave = 0.045 * sstep(0.7, D_END, d)
            pts, c0, v = ring_pts(d, Rd(d), kd(d), hang(d), wave)
            out = []
            for p in pts:
                up = (p - c0).dot(v) > -0.25 * Rd(d)
                out.append(push_out(p, min(gap(d) * 0.95, 0.10) if (up and d < 1.3) else 0.035))
            pts = out
        sl_rings.append(pts)
    # forro: barra dobrada -> cone escuro ate o braco
    dl = [D_END, 1.84, 1.54, 1.24, 0.96, 0.93]
    ln_rings = []
    for n_, d in enumerate(dl):
        s = (D_END - d) / (D_END - 0.96)
        if n_ == len(dl) - 1:
            pts, c0, v = ring_pts(d, 0.06, 1.0, 0.0)
            pts = [set_dist(p, 0.014) for p in pts]
        else:
            s = min(s, 1.0)
            wave = 0.045 * sstep(0.7, D_END, d) * (1 - s)
            pts, c0, v = ring_pts(d, lerp(Rd(d) - 0.035, 0.21, s ** 1.2), lerp(kd(d), 1.0, s), lerp(hang(d), 0.0, s), wave)
            pts = [push_out(p, 0.03) for p in pts]
        ln_rings.append(pts)
    Ws = 2.45
    Hs = ds[-1] - ds[0]
    ISL['sleeve'] = dict(w=Ws, h=Hs)
    ISL['lining'] = dict(w=Ws, h=dl[0] - dl[-1])
    for sd in ('Left', 'Right'):
        m = (lambda p: p) if sd == 'Left' else mir
        und = [sstep(0.1, 0.75, -math.cos(pi + 2 * pi * i / NS)) for i in range(NS)]
        ids_o = [[mb.add(m(p), w_sleeve(d, sd, und[i]), 'sleeve') for i, p in enumerate(pts)] for d, pts in zip(ds, sl_rings)]
        ids_l = [ids_o[-1]] + [[mb.add(m(p), w_sleeve(d, sd, und[i]), 'sleeve') for i, p in enumerate(pts)] for d, pts in zip(dl[1:], ln_rings[1:])]
        cen_o = [m(ax_at(d)[0]) for d in ds]
        for r in range(len(ds) - 1):
            mid = (cen_o[r] + cen_o[r + 1]) / 2 - Z * 0.5 * (hang(ds[r]) + hang(ds[r + 1]))
            uvA = [(Ws * i / NS, ds[r] - ds[0]) for i in range(NS + 1)]
            uvB = [(Ws * i / NS, ds[r + 1] - ds[0]) for i in range(NS + 1)]
            mb.strip(ids_o[r], ids_o[r + 1], uvA, uvB, 'sleeve', lambda c, mid=mid: c - mid, closed=True)
        for r in range(len(dl) - 1):
            mid = (m(ax_at(dl[r])[0]) + m(ax_at(dl[r + 1])[0])) / 2
            uvA = [(Ws * i / NS, dl[0] - dl[r]) for i in range(NS + 1)]
            uvB = [(Ws * i / NS, dl[0] - dl[r + 1]) for i in range(NS + 1)]
            mb.strip(ids_l[r], ids_l[r + 1], uvA, uvB, 'lining', lambda c, mid=mid: mid - c, closed=True)

# folga minima final contra o corpo (nada pode ficar dentro da cage interna)
for _ in range(3):
    for i, p in enumerate(mb.v):
        if sdist(p) < 0.012:
            mb.v[i] = push_out(p, 0.014)

# ----------------------------------------------------------------------------
# atlas UV (unidades -> pixels)
# ----------------------------------------------------------------------------
TEX = 1024
PAD = 8
order_rows = [['back', 'front', 'band'], ['sleeve', 'bow'], ['top'], ['lining']]
VSC = {'lining': 0.55, 'band': 0.62}       # compressao em V (ao longo do canelado)
for k, d in ISL.items():
    d['hs'] = d['h'] * VSC.get(k, 1.0)
rows_used = [[k for k in row if k in ISL] for row in order_rows]
rows_used = [r for r in rows_used if r]
row_w = [sum(ISL[k]['w'] for k in row) for row in rows_used]
row_h = [max(ISL[k]['hs'] for k in row) for row in rows_used]
npad_x = max(len(r) for r in rows_used) + 1
SX = (TEX - PAD * npad_x) / max(row_w)
SY = (TEX - PAD * (len(rows_used) + 1)) / sum(row_h)
SX = min(SX, 345.0)
SY = min(SY, 300.0)
y = PAD
for row, h in zip(rows_used, row_h):
    x = PAD
    for k in row:
        d = ISL[k]
        d['px'] = (x, y, d['w'] * SX, d['hs'] * SY)     # x0,y0 (origem embaixo), larg, alt
        x += d['w'] * SX + PAD
    y += h * SY + PAD
print('atlas scale px/unit', round(SX, 1), round(SY, 1), {k: [round(a) for a in d['px']] for k, d in ISL.items()})


def to_uv(island, u, v):
    d = ISL[island]
    x0, y0, w, h = d['px']
    return ((x0 + u * SX) / TEX, (y0 + v * VSC.get(island, 1.0) * SY) / TEX)


# ----------------------------------------------------------------------------
# texturas (cor, normal, rugosidade, metal)
# ----------------------------------------------------------------------------
from PIL import Image
rng = np.random.default_rng(7)
P = 8.0                                              # periodo do canelado em px
yy, xx = np.mgrid[0:TEX, 0:TEX].astype(np.float32)   # yy = v (origem embaixo)
freq = np.ones((TEX, TEX), np.float32)
shade = np.ones((TEX, TEX), np.float32)
seam = np.zeros((TEX, TEX), np.float32)
bowm = np.zeros((TEX, TEX), np.float32)


def rect_mask(k, u0=None, u1=None, v0=None, v1=None, grow=PAD // 2):
    x0, y0, w, h = ISL[k]['px']
    vs = VSC.get(k, 1.0) * SY
    xa = x0 + (u0 * SX if u0 is not None else -grow)
    xb = x0 + (u1 * SX if u1 is not None else w + grow)
    ya = y0 + (v0 * vs if v0 is not None else -grow)
    yb = y0 + (v1 * vs if v1 is not None else h + grow)
    return (xx >= xa) & (xx < xb) & (yy >= ya) & (yy < yb)


def vline(k, v, width=2.2):
    x0, y0, w, h = ISL[k]['px']
    yv = y0 + v * VSC.get(k, 1.0) * SY
    m = rect_mask(k) & (np.abs(yy - yv) < width)
    seam[m] = np.maximum(seam[m], 1 - np.abs(yy[m] - yv) / width)


def vgrad(k, f0, f1, v0=0.0, v1=None):
    x0, y0, w, h = ISL[k]['px']
    vs = VSC.get(k, 1.0) * SY
    v1 = ISL[k]['h'] if v1 is None else v1
    m = rect_mask(k)
    t = np.clip((yy[m] - (y0 + v0 * vs)) / max((v1 - v0) * vs, 1e-6), 0, 1)
    shade[m] *= f0 + (f1 - f0) * t


for k in ('back', 'front'):
    if k in ISL:
        freq[rect_mask(k, v1=0.075)] = 2.0
        vline(k, 0.075)
        vgrad(k, 0.93, 1.0, 0.0, 0.5)
        vgrad(k, 1.0, 0.95, ISL[k]['h'] - 0.25, ISL[k]['h'])
if 'top' in ISL:
    h = ISL['top']['h']
    freq[rect_mask('top', v1=0.07)] = 2.0
    freq[rect_mask('top', v0=h - 0.06)] = 2.0
    vline('top', 0.07)
    vline('top', h - 0.06)
    vgrad('top', 0.93, 1.0, 0.0, 0.35)
    x0, y0, w, hh = ISL['top']['px']
    m = rect_mask('top')
    uu = np.abs((xx[m] - x0) / SX - ISL['top']['w'] / 2)
    shade[m] *= 1.0 - 0.10 * np.clip((uu - 0.34) / 0.25, 0, 1)
if 'sleeve' in ISL:
    h = ISL['sleeve']['h']
    freq[rect_mask('sleeve', v0=h - 0.075)] = 2.0
    vline('sleeve', h - 0.075)
    vgrad('sleeve', 0.95, 1.0, 0.0, 0.25)
    vgrad('lining', 0.86, 0.50)
if 'bow' in ISL:
    bowm[rect_mask('bow')] = 1.0

ph = xx / P * freq
rib = (0.5 + 0.5 * np.cos(2 * np.pi * ph)) ** 0.7                         # 1 = topo do gomo
fr = np.abs((ph % 1.0) - 0.5) * 2                                          # 1 = centro do gomo
st = 0.5 + 0.5 * np.cos(2 * np.pi * (yy / 6.5) + (1 - fr) * 2.6)           # pontos em "V"
height = rib * (0.82 + 0.18 * st)
noise = rng.normal(0, 1, (TEX, TEX)).astype(np.float32)
lo = np.asarray(Image.fromarray(((rng.random((TEX // 16, TEX // 16))) * 255).astype(np.uint8)).resize((TEX, TEX), Image.BICUBIC), np.float32) / 255
BASE_C = np.array([0.800, 0.735, 0.652], np.float32)       # bege aveia
DARK_C = np.array([0.545, 0.470, 0.395], np.float32)
lum = (0.66 + 0.34 * rib) * (0.94 + 0.06 * st) * shade * (0.97 + 0.06 * lo) + noise * 0.012
lum *= 1 - 0.30 * seam
lum = np.clip(lum, 0, 1.1)
col = DARK_C[None, None, :] + (BASE_C - DARK_C)[None, None, :] * lum[..., None]
BOW_C = np.array([0.955, 0.940, 0.915], np.float32)
bw_ = (bowm > 0)
col[bw_] = BOW_C * (0.97 + 0.03 * np.cos(yy[bw_] / 3.0))[:, None]
# o resto do atlas (fora das ilhas) fica com o tricô base: sem costura visivel
alb = np.clip(col, 0, 1)
alb_img = (alb[::-1] * 255 + 0.5).astype(np.uint8)
Image.fromarray(alb_img, 'RGB').save(os.path.join(OUT, f'{NAME}_ALB.png'))
for cname, (bc, dc) in {'taupe': ((0.640, 0.575, 0.510), (0.415, 0.360, 0.310)),
                        'cinza': ((0.470, 0.440, 0.415), (0.290, 0.268, 0.250))}.items():
    c2 = np.array(dc, np.float32)[None, None, :] + (np.array(bc, np.float32) - np.array(dc, np.float32))[None, None, :] * lum[..., None]
    c2[bw_] = col[bw_]
    Image.fromarray((np.clip(c2, 0, 1)[::-1] * 255 + 0.5).astype(np.uint8), 'RGB').save(os.path.join(OUT, f'{NAME}_ALB_{cname}.png'))
hgt = height * (1 - bw_) * (1 - 0.5 * seam)
gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5
gy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 0.5     # yy cresce para cima = OpenGL (Y+)
STR = 3.2
nx, ny, nz = -gx * STR, -gy * STR, np.ones_like(gx)
ln = np.sqrt(nx * nx + ny * ny + nz * nz)
nor = np.stack([nx / ln, ny / ln, nz / ln], -1) * 0.5 + 0.5
Image.fromarray((nor[::-1] * 255 + 0.5).astype(np.uint8), 'RGB').save(os.path.join(OUT, f'{NAME}_NOR.png'))
rgh = np.where(bw_, 0.42, 0.90 - 0.06 * rib).astype(np.float32)
Image.fromarray((rgh[::-1] * 255 + 0.5).astype(np.uint8), 'L').save(os.path.join(OUT, f'{NAME}_RGH.png'))
Image.fromarray(np.zeros((TEX, TEX), np.uint8), 'L').save(os.path.join(OUT, f'{NAME}_MET.png'))

# ----------------------------------------------------------------------------
# objeto Blender
# ----------------------------------------------------------------------------
AI = arm.matrix_world.inverted()
me = bpy.data.meshes.new(NAME)
me.from_pydata([tuple(AI @ v) for v in mb.v], [], mb.f)
uvl = me.uv_layers.new(name='UVMap')
li = 0
for (isl, uvs) in mb.uv:
    for (u, v) in uvs:
        uvl.data[li].uv = to_uv(isl, u, v)
        li += 1
me.update()
for p in me.polygons:
    p.use_smooth = True
ob = bpy.data.objects.new(NAME, me)
bpy.context.scene.collection.objects.link(ob)
ob.parent = arm
for b in arm.data.bones:
    ob.vertex_groups.new(name=b.name)
for i, w in enumerate(mb.w):
    tot = sum(w.values())
    for k, x in w.items():
        ob.vertex_groups[k].add([i], x / tot, 'REPLACE')
md = ob.modifiers.new('Armature', 'ARMATURE')
md.object = arm

mat = bpy.data.materials.new(NAME + '_Mat')
mat.use_nodes = True
nt = mat.node_tree
bsdf = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]


def img_node(suffix, noncolor):
    n = nt.nodes.new('ShaderNodeTexImage')
    n.image = bpy.data.images.load(os.path.join(OUT, f'{NAME}_{suffix}.png'))
    if noncolor:
        n.image.colorspace_settings.name = 'Non-Color'
    return n


nt.links.new(img_node('ALB', False).outputs['Color'], bsdf.inputs['Base Color'])
nt.links.new(img_node('RGH', True).outputs['Color'], bsdf.inputs['Roughness'])
nt.links.new(img_node('MET', True).outputs['Color'], bsdf.inputs['Metallic'])
nm = nt.nodes.new('ShaderNodeNormalMap')
nt.links.new(img_node('NOR', True).outputs['Color'], nm.inputs['Color'])
nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
me.materials.append(mat)

# ----------------------------------------------------------------------------
# cage externa: desloca ao longo da normal ate cobrir a roupa (com teto)
# ----------------------------------------------------------------------------
def part_bvh(parts):
    fs = [f for f in mb.f if mb.part[f[0]] in parts]
    return BVHTree.FromPolygons([v.copy() for v in mb.v], fs) if fs else None


bvh_sl = part_bvh(('sleeve',))
bvh_to = part_bvh(('top', 'bow', 'card', 'band'))


def farthest(b, o, n, reach):
    if b is None:
        return 0.0
    far, t = 0.0, 0.0
    while t < reach:
        loc, nn, fi, dist = b.ray_cast(o + n * t, n, reach - t)
        if loc is None:
            break
        t += dist + 1e-4
        far = t
    return far


N3 = MW.to_3x3()
cv = body_v
cn = [(N3 @ v.normal).normalized() for v in icage.data.vertices]
nv = len(cv)
adj = [set() for _ in range(nv)]
for e in icage.data.edges:
    a_, b_ = e.vertices
    adj[a_].add(b_)
    adj[b_].add(a_)
raw = np.zeros(nv)
armv = np.zeros(nv, bool)
LUA = (E - S).length
for i, (p, n) in enumerate(zip(cv, cn)):
    q = Vector((abs(p.x), p.y, p.z))
    on_arm = (q.x > 0.5 and arm_line_dist(p) < 0.32 and arm_d(p) > 0.0) or q.x > 0.95
    o = p - n * 0.02
    if on_arm:
        dal = (q - S).dot(A_UP) if q.z > E.z else LUA + (q - E).dot((W - E).normalized())
        if dal > 1.58:
            continue
        armv[i] = True
        cap = 0.42 * (1 - sstep(1.25, 1.58, dal))
        far = max(farthest(bvh_sl, o, n, 0.95), farthest(bvh_to, o, n, 0.16)) - 0.02
        if far > 0:
            raw[i] = min(far + 0.014, cap)
        elif bvh_sl is not None and 0.2 < dal:
            raw[i] = -1.0                      # coberto pela manga, mas o raio escapou: preencher
    else:
        if p.z < 0.30 or p.z > 1.80:
            continue
        far = max(farthest(bvh_to, o, n, 0.32), farthest(bvh_sl, o, n, 0.14)) - 0.02
        if far > 0:
            raw[i] = min(far + 0.014, 0.30)
for _ in range(6):                              # preenche buracos na regiao da manga
    for i in np.where(raw < 0)[0]:
        nb = [raw[j] for j in adj[i] if raw[j] > 0]
        if len(nb) >= 2:
            raw[i] = float(np.mean(nb))
raw[raw < 0] = 0.0
disp = raw.copy()
for _ in range(5):
    sm = np.array([np.mean([disp[j] for j in adj[i]]) if adj[i] else disp[i] for i in range(nv)])
    disp = np.maximum(raw, 0.5 * disp + 0.5 * sm)
sm = np.array([np.mean([disp[j] for j in adj[i]]) if adj[i] else disp[i] for i in range(nv)])
disp = np.maximum(raw, 0.6 * disp + 0.4 * sm)
touched = raw > 0
near = np.array([touched[i] or any(touched[j] for j in adj[i]) for i in range(nv)])
disp[~near] = 0.0
# simetria
keys = {(round(p.x, 3), round(p.y, 3), round(p.z, 3)): i for i, p in enumerate(cv)}
for i, p in enumerate(cv):
    j = keys.get((round(-p.x, 3), round(p.y, 3), round(p.z, 3)))
    if j is not None:
        dmx = max(disp[i], disp[j])
        disp[i] = disp[j] = dmx
MWI = MW.inverted()
for i, v in enumerate(ocage.data.vertices):
    v.co = MWI @ (cv[i] + cn[i] * disp[i])
ocage.data.update()
icage.name = NAME + '_InnerCage'
ocage.name = NAME + '_OuterCage'
icage.data.name = icage.name
ocage.data.name = ocage.name

# ----------------------------------------------------------------------------
# relatorio
# ----------------------------------------------------------------------------
ocv = [cv[i] + cn[i] * disp[i] for i in range(nv)]
obvh = BVHTree.FromPolygons(ocv, body_f)


def osd(p):
    loc, n, i, d = obvh.find_nearest(p)
    return d if (p - loc).dot(n) >= 0 else -d


so = np.array([osd(v) for v in mb.v])
elen = np.array([(ocv[e.vertices[0]] - ocv[e.vertices[1]]).length for e in icage.data.edges])
tris = sum(len(f) - 2 for f in mb.f)
sd = np.array([sdist(v) for v in mb.v])
uvs = np.array([uvl.data[i].uv[:] for i in range(len(uvl.data))])
ws = np.array([v.co for v in me.vertices])
rep = dict(variant=VARIANT, name=NAME, verts=len(mb.v), faces=len(mb.f), tris=tris,
           min_body_dist=float(sd.min()), verts_inside_body=int((sd < 0).sum()),
           uv_min=uvs.min(0).tolist(), uv_max=uvs.max(0).tolist(),
           bbox_min=np.array(mb.v).min(0).tolist(), bbox_max=np.array(mb.v).max(0).tolist(),
           cage_moved=int((disp > 1e-5).sum()), cage_max_disp=float(disp.max()), cage_min_edge=float(elen.min()),
           verts_outside_outer_cage=int((so > 0.005).sum()), max_outside_outer=float(so.max()),
           parts={p: mb.part.count(p) for p in set(mb.part)})
print('REPORT', json.dumps(rep))
json.dump(rep, open(os.path.join(OUT, f'{NAME}_report.json'), 'w'), indent=1)

bpy.context.scene.unit_settings.system = 'NONE'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f'{NAME}.blend'))

# ----------------------------------------------------------------------------
# FBX para o Roblox Studio (configuracao da documentacao oficial)
# ----------------------------------------------------------------------------
bpy.ops.export_scene.fbx(
    filepath=os.path.join(OUT, f'{NAME}.fbx'),
    use_selection=False,
    object_types={'ARMATURE', 'MESH', 'EMPTY'},
    apply_scale_options='FBX_SCALE_UNITS',
    add_leaf_bones=False,
    bake_anim=False,
    path_mode='COPY',
    embed_textures=True,
)
print('exported', os.path.join(OUT, f'{NAME}.fbx'))
