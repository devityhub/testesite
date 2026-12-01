"""Reconstroi o penteado com fios continuos usando o modelo do Meshy como molde.

1. campo_do_molde: transforma os milhares de pedacinhos do Meshy numa grade 3D com
   'tem cabelo aqui?' (ocupacao) e 'para onde o cabelo corre aqui?' (direcao).
2. crescer_fios: planta raizes no couro cabeludo do ped e faz cada fio andar pelo campo,
   todos ao mesmo tempo (numpy). Se o fio bate no corpo, ele contorna e cai com gravidade.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import pipeline as P

PASSO_GRADE = 0.005

# ------------------------------------------------------------------ utilidades de grade
def _blur(A, vezes=2):
    for _ in range(vezes):
        for ax in range(3):
            B = A.copy()
            sl = [slice(None)] * A.ndim
            s1 = list(sl); s1[ax] = slice(1, None); s0 = list(sl); s0[ax] = slice(None, -1)
            B[tuple(s1)] += A[tuple(s0)]; B[tuple(s0)] += A[tuple(s1)]
            A = B / 3.0
    return A

class Grade:
    def __init__(self, mn, mx, passo=PASSO_GRADE):
        self.mn = np.array(mn, float); self.passo = passo
        self.dims = np.ceil((np.array(mx) - self.mn) / passo).astype(int) + 1

    def indice(self, X):
        return np.clip(np.round((X - self.mn) / self.passo).astype(int), 0, self.dims - 1)

    def amostrar(self, A, X):
        """trilinear; A pode ter canais extras no fim."""
        u = np.clip((X - self.mn) / self.passo, 0, self.dims - 1.001)
        i0 = np.floor(u).astype(int); f = u - i0
        out = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                    v = A[i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz]
                    out = out + (w[:, None] * v if v.ndim == 2 else w * v)
        return out

# ------------------------------------------------------------------ 1. campo do molde
def campo_do_molde(cab):
    me = cab.data; n = len(me.vertices)
    X = np.empty(n * 3); me.vertices.foreach_get("co", X); X = X.reshape(-1, 3)
    E = np.empty(len(me.edges) * 2, dtype=np.int64); me.edges.foreach_get("vertices", E); E = E.reshape(-1, 2)
    # ilhas (pedacinhos) por union-find
    par = np.arange(n)
    def raiz(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for a, b in E:
        ra, rb = raiz(a), raiz(b)
        if ra != rb: par[ra] = rb
    lab = np.array([raiz(i) for i in range(n)])
    _, lab = np.unique(lab, return_inverse=True)
    k = lab.max() + 1
    # PCA por ilha: direcao principal + quao "alongada" ela e
    cnt = np.bincount(lab, minlength=k).astype(float)
    mu = np.stack([np.bincount(lab, X[:, i], k) for i in range(3)], 1) / cnt[:, None]
    Y = X - mu[lab]
    C = np.zeros((k, 3, 3))
    for i in range(3):
        for j in range(3):
            C[:, i, j] = np.bincount(lab, Y[:, i] * Y[:, j], k) / cnt
    ev, evec = np.linalg.eigh(C)
    d = evec[:, :, 2]                                   # maior autovalor
    lin = np.clip((ev[:, 2] - ev[:, 1]) / (ev[:, 2] + 1e-12), 0, 1) * (cnt >= 6)
    # grade
    mn = X.min(0) - 0.03; mx = X.max(0) + 0.03
    g = Grade(mn, mx)
    idx = g.indice(X)
    occ = np.zeros(g.dims, np.float32)
    np.add.at(occ, (idx[:, 0], idx[:, 1], idx[:, 2]), 1.0)
    T = np.zeros(tuple(g.dims) + (6,), np.float32)
    dv = d[lab] * np.sqrt(lin[lab])[:, None]
    comps = [dv[:, 0] ** 2, dv[:, 1] ** 2, dv[:, 2] ** 2, dv[:, 0] * dv[:, 1], dv[:, 0] * dv[:, 2], dv[:, 1] * dv[:, 2]]
    for c in range(6):
        np.add.at(T[..., c], (idx[:, 0], idx[:, 1], idx[:, 2]), comps[c])
    occ = _blur(occ, 2)
    for c in range(6):
        T[..., c] = _blur(T[..., c], 3)
    occ /= max(np.percentile(occ[occ > 0], 90), 1e-6)
    P.log(f"Molde lido: {k:,} pedacinhos, grade {g.dims[0]}x{g.dims[1]}x{g.dims[2]}.".replace(",", "."))
    return g, occ, T

def _direcao(T6):
    M = np.empty((len(T6), 3, 3))
    M[:, 0, 0], M[:, 1, 1], M[:, 2, 2] = T6[:, 0], T6[:, 1], T6[:, 2]
    M[:, 0, 1] = M[:, 1, 0] = T6[:, 3]; M[:, 0, 2] = M[:, 2, 0] = T6[:, 4]; M[:, 1, 2] = M[:, 2, 1] = T6[:, 5]
    ev, vec = np.linalg.eigh(M)
    return vec[:, :, 2], ev[:, 2] / (ev.sum(1) + 1e-12)

def _norm(V):
    return V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-12)

# ------------------------------------------------------------------ 2. raizes
def raizes(cabeca, g, occ, n=1800, seed=3):
    HEAD = P.bvh_de(cabeca)
    rng = np.random.default_rng(seed)
    pts, nors = [], []
    tentativas = 0
    while len(pts) < n and tentativas < n * 60:
        tentativas += 1
        d = Vector(rng.normal(size=3)).normalized()
        if d.z < -0.2 or (d.y < -0.5 and d.z < 0.55):
            continue
        hit = HEAD.ray_cast(P.CRANIO, d)[0]
        if hit is None: continue
        nr = (hit - P.CRANIO).normalized()
        teste = np.array([hit + nr * k for k in (0.004, 0.008, 0.013, 0.019, 0.026)])
        if g.amostrar(occ, teste).max() < 0.15:
            continue
        pts.append(np.array(hit + nr * 0.0015)); nors.append(np.array(nr))
    P.log(f"{len(pts)} raizes plantadas no couro cabeludo.")
    return np.array(pts), np.array(nors)

# ------------------------------------------------------------------ 3. crescer
def crescer_fios(R, N, g, occ, T, G, passo=0.003, max_passos=260, margem=0.004, contornar=True, orcamento=None, lado_frente=0.5, max_queda=0.13):
    """Faz todos os fios andarem juntos pelo campo. Retorna lista de arrays (pontos de cada fio)."""
    n = len(R)
    p = R.copy()
    topo = R[np.argmax(R[:, 2])]
    ref = p - topo; ref = ref - N * (ref * N).sum(1, keepdims=True); ref = _norm(ref) + [0, 0, -0.6]
    d0, _ = _direcao(g.amostrar(T, p + N * 0.006))
    d0 = d0 * np.sign((d0 * ref).sum(1, keepdims=True) + 1e-9)
    prev = _norm(d0 * 0.7 + N * 0.3)
    vivo = np.ones(n, bool); fora = np.zeros(n, int); livre = np.zeros(n, bool)
    comp = np.zeros(n); queda = np.zeros(n)
    trilhas = [[p[i].copy()] for i in range(n)]
    baixo = np.array([0, 0, -1.0])
    for s in range(max_passos):
        if not vivo.any(): break
        I = np.where(vivo)[0]
        pi = p[I]
        df, conf = _direcao(g.amostrar(T, pi))
        df = df * np.sign((df * prev[I]).sum(1, keepdims=True) + 1e-9)
        o = g.amostrar(occ, pi)
        # puxa levemente para dentro do molde
        e = PASSO_GRADE
        grad = np.stack([g.amostrar(occ, pi + v) - g.amostrar(occ, pi - v) for v in np.eye(3) * e], 1)
        dirn = _norm(0.55 * df + 0.45 * prev[I] + 0.15 * _norm(grad) * (o < 0.5)[:, None])
        # fios que ja sairam pelo corpo: caem com gravidade
        L = livre[I]
        if L.any():
            sdl = P._amostrar(G, pi[L])
            dirn[L] = _norm(0.55 * prev[I][L] + 0.8 * baixo + np.array([0, -1.0, 0]) * lado_frente * (sdl < 0.02)[:, None])
        q = pi + dirn * passo
        if contornar:
            sd = P._amostrar(G, q)
            bate = sd < margem
            if bate.any():
                qs = q[bate]
                gr = np.stack([P._amostrar(G, qs + v) - P._amostrar(G, qs - v) for v in np.eye(3) * P.SDF_PASSO], 1)
                gr = _norm(gr)
                dd = dirn[bate]
                dd = dd - gr * np.minimum((dd * gr).sum(1, keepdims=True), 0)    # desliza na pele
                frente = np.array([0, -1.0, 0]) * (qs[:, 2] < 0.60)[:, None]
                dd = _norm(dd + gr * 0.25 + baixo * 0.3 + frente * lado_frente)
                dirn[bate] = dd
                q[bate] = pi[bate] + dd * passo
                sd2 = P._amostrar(G, q[bate])
                q[bate] += gr * np.clip(margem - sd2, 0, None)[:, None]
                # so vira 'queda livre' quando bate no corpo abaixo do queixo (ombros/costas/peito)
                livre[I[bate]] |= q[bate][:, 2] < 0.60
        p[I] = q; prev[I] = dirn; comp[I] += passo; queda[I] += passo * livre[I]
        for j, i in enumerate(I):
            trilhas[i].append(q[j].copy())
        # parada: saiu do molde (so conta enquanto ainda esta no molde) ou acabou o comprimento
        fora[I] = np.where((o < 0.18) & ~livre[I], fora[I] + 1, 0)
        acabou = fora[I] > 3

        if orcamento is not None:
            acabou |= comp[I] >= orcamento[I]
        acabou |= queda[I] > max_queda
        vivo[I[acabou]] = False
    # tira o finalzinho que ficou fora do molde
    out = []
    for i, t in enumerate(trilhas):
        t = np.array(t)
        if orcamento is None and len(t) > 6:
            t = t[:-3] if fora[i] > 3 else t
        out.append(t)
    return out, comp

LADOS = {"frente": 0.5, "tras": -0.5, "auto": 0.0}

def reconstruir(cab, cabeca, G, n_guias=2600, comprimento=1.0, lado="frente"):
    g, occ, T = campo_do_molde(cab)
    R, N = raizes(cabeca, g, occ, n_guias)
    # 1a passada: ignora o corpo para saber o comprimento que cada fio deveria ter
    _, comp = crescer_fios(R, N, g, occ, T, G, contornar=False)
    # 2a passada: contorna o corpo e cai com gravidade ate completar o comprimento
    fios, _ = crescer_fios(R, N, g, occ, T, G, contornar=True, orcamento=comp * 0.75 * comprimento,
                           lado_frente=LADOS.get(lado, 0.5), max_queda=0.13 * comprimento)
    fios = [f for f in fios if len(f) >= 4]
    P.log(f"{len(fios)} fios-guia reconstruidos.")
    return fios

def criar_curvas(fios, nome="guias", raio=0.0004, material=None, colecao=None):
    cv = bpy.data.hair_curves.new(nome)
    cv.add_curves([len(f) for f in fios])
    cv.position_data.foreach_set("vector", np.concatenate(fios).astype(np.float32).ravel())
    rad = np.concatenate([raio * (1 - 0.7 * np.linspace(0, 1, len(f)) ** 1.5) for f in fios]).astype(np.float32)
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", 'FLOAT', 'POINT')
    ra.data.foreach_set("value", rad)
    if material: cv.materials.append(material)
    ob = bpy.data.objects.new(nome, cv)
    (colecao or bpy.context.scene.collection).objects.link(ob)
    return ob


# ------------------------------------------------------------------ 4. fios filhos + mechas
def _reamostrar(f, m):
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(f, axis=0), axis=1))])
    t = np.linspace(0, L[-1], m)
    return np.stack([np.interp(t, L, f[:, k]) for k in range(3)], 1), L[-1]

def filhos(guias, cabeca, G, g, occ, n=25000, m=40, mecha=0.55, seed=5, margem=0.003):
    """Cria fios entre as guias (interpolacao das 3 guias mais proximas) e junta em mechas."""
    rng = np.random.default_rng(seed)
    GU = []; GL = []
    for f in guias:
        r, L = _reamostrar(np.asarray(f), m); GU.append(r); GL.append(L)
    GU = np.array(GU); GL = np.array(GL)          # (ng, m, 3)
    raizG = GU[:, 0]
    # raizes dos filhos: perto das raizes das guias, espalhadas no couro cabeludo
    HEAD = P.bvh_de(cabeca)
    base = raizG[rng.integers(0, len(raizG), n)] + rng.normal(0, 0.006, (n, 3))
    R = np.empty((n, 3))
    for i in range(n):
        loc, nor, _, _ = HEAD.find_nearest(Vector(base[i]))
        R[i] = np.array(loc + nor * 0.0015) if loc is not None else base[i]
    d2 = ((R[:, None, :] - raizG[None, :, :]) ** 2).sum(-1)
    viz = np.argsort(d2, axis=1)[:, :8]
    dv = np.sqrt(np.take_along_axis(d2, viz, 1)) + 1e-4
    # so vale guia que vai para o MESMO lugar que a guia mais proxima (meio e ponta parecidos)
    meio, ponta = m // 2, m - 1
    ref_m = GU[viz[:, 0], meio]; ref_p = GU[viz[:, 0], ponta]
    sim = (np.linalg.norm(GU[viz, meio] - ref_m[:, None], axis=2) < 0.025) & \
          (np.linalg.norm(GU[viz, ponta] - ref_p[:, None], axis=2) < 0.05)
    w = np.where(sim, 1 / dv, 0.0); w /= w.sum(1, keepdims=True)
    rel = GU[viz] - raizG[viz][:, :, None, :]                        # (n,8,m,3)
    C = R[:, None, :] + (w[:, :, None, None] * rel).sum(1)           # (n,m,3)
    # mechas: puxa para a guia mais proxima, mais forte na ponta
    alvo = GU[viz[:, 0]] + (R - raizG[viz[:, 0]])[:, None, :] * 0.3
    t = np.linspace(0, 1, m)[None, :, None]
    forca = mecha * rng.uniform(0.6, 1.0, (n, 1, 1)) * t ** 0.9
    C = C * (1 - forca) + alvo * forca
    # comprimento varia um pouco
    corte = np.clip(rng.normal(1.0, 0.07, n), 0.7, 1.0)
    out = []
    flat = C.reshape(-1, 3)
    sd = P._amostrar(G, flat)
    bate = sd < margem
    if bate.any():
        xs = flat[bate]
        gr = np.stack([P._amostrar(G, xs + v) - P._amostrar(G, xs - v) for v in np.eye(3) * P.SDF_PASSO], 1)
        gr = _norm(gr)
        flat[bate] = xs + gr * (margem - sd[bate])[:, None]
    C = flat.reshape(n, m, 3)
    for i in range(n):
        k = max(6, int(m * corte[i]))
        out.append(C[i, :k])
    P.log(f"{n:,} fios criados entre as guias.".replace(",", "."))
    return out

def cor_do_molde(cab, pontos):
    """Cor media da textura do Meshy perto de cada ponto (para a previa)."""
    me = cab.data
    img = None
    for s in cab.material_slots:
        if s.material and s.material.node_tree:
            for nd in s.material.node_tree.nodes:
                if nd.type == 'TEX_IMAGE' and nd.image and nd.image.colorspace_settings.name == 'sRGB':
                    img = nd.image
    if img is None:
        return None
    W, H = img.size
    px = np.empty(W * H * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(H, W, 4)
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    T = BVHTree.FromBMesh(bm)
    cols = np.zeros((len(pontos), 3))
    for i, p in enumerate(pontos):
        loc, nor, fi, d = T.find_nearest(Vector(p))
        if fi is None: continue
        f = bm.faces[fi]
        u = sum(l[uv].uv.x for l in f.loops) / len(f.loops); v = sum(l[uv].uv.y for l in f.loops) / len(f.loops)
        cols[i] = px[int(np.clip(v, 0, 0.999) * H), int(np.clip(u, 0, 0.999) * W), :3]
    return cols
