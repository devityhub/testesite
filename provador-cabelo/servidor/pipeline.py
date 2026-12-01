"""Etapas de processamento do cabelo, executadas dentro do Blender (bpy).

Tudo aqui roda na thread principal do Blender. O servidor chama estas funcoes
pela fila de tarefas e le o progresso por `estado`.
"""
import bpy, bmesh, math, os, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# ---------------------------------------------------------------- estado/progresso
estado = {"etapa": "pronto", "progresso": 0.0, "log": [], "erro": None, "ocupado": False, "versao": 0}

def log(msg, prog=None):
    estado["log"].append(time.strftime("%H:%M:%S ") + msg)
    estado["log"] = estado["log"][-200:]
    if prog is not None:
        estado["progresso"] = prog
    print("[provador]", msg, flush=True)

# ---------------------------------------------------------------- constantes do ped
CRANIO = Vector((0.0, -0.012, 0.70))   # centro aproximado do cranio do mp_f_freemode_01
TOPO_CABECA = 0.816
PIVO_PESCOCO = Vector((0.0, 0.029, 0.532))
OBJ_CABECA = "SKEL_ROOT"               # malha da cabeca dentro do Provador_FiveM.blend
OBJ_CORPO = ["SKEL_ROOT.001"]

def limpar_cena():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def bvh_de(obj, depsgraph=None):
    dg = depsgraph or bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(obj.matrix_world)
    ev.to_mesh_clear()
    return BVHTree.FromBMesh(bm)

# ---------------------------------------------------------------- ped
def extrair_ped(provador_blend, pasta_dados):
    """Le a cabeca e o tronco do ped do .blend do usuario e salva ped.glb + ped.blend
    (somente na maquina do usuario; nada disso vai para o repositorio)."""
    log("Lendo o ped do Provador_FiveM.blend...", 0.05)
    limpar_cena()
    with bpy.data.libraries.load(provador_blend) as (src, dst):
        dst.objects = [n for n in src.objects]
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    novos = []
    for nome in [OBJ_CABECA] + OBJ_CORPO:
        o = next((x for x in dst.objects if x and x.name == nome), None)
        if o is None:
            raise RuntimeError(f"Objeto '{nome}' nao encontrado no Provador_FiveM.blend")
        # liga temporariamente para avaliar o armature
        for x in dst.objects:
            if x and x.name not in sc.objects:
                sc.collection.objects.link(x)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        me.transform(o.matrix_world)
        novo = bpy.data.objects.new("ped_" + ("cabeca" if nome == OBJ_CABECA else "corpo"), me)
        novos.append(novo)
    for x in list(sc.objects):
        bpy.data.objects.remove(x)
    pele = bpy.data.materials.new("pele_ped")
    pele.use_nodes = True
    bsdf = pele.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.62, 0.47, 0.40, 1)
    bsdf.inputs["Roughness"].default_value = 0.55
    for o in novos:
        o.data.materials.clear(); o.data.materials.append(pele)
        for uv in list(o.data.uv_layers)[1:]:
            o.data.uv_layers.remove(uv)
        sc.collection.objects.link(o)
    os.makedirs(pasta_dados, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(pasta_dados, "ped.blend"), compress=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(pasta_dados, "ped.glb"), export_format='GLB',
                              export_apply=True, export_texcoords=False, export_normals=True)
    log("Ped pronto.", 0.1)

def carregar_ped(pasta_dados):
    with bpy.data.libraries.load(os.path.join(pasta_dados, "ped.blend")) as (src, dst):
        dst.objects = [n for n in src.objects]
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    return bpy.data.objects["ped_cabeca"]

# ---------------------------------------------------------------- importar + reduzir
def importar_glb(caminho):
    log(f"Importando {os.path.basename(caminho)}...", 0.15)
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=caminho)
    malhas = [o for o in bpy.data.objects if o not in antes and o.type == 'MESH']
    if not malhas:
        raise RuntimeError("O arquivo nao tem nenhuma malha.")
    # junta tudo num objeto so e aplica transformacoes
    for o in bpy.data.objects:
        o.select_set(o in malhas)
    bpy.context.view_layer.objects.active = malhas[0]
    if len(malhas) > 1:
        bpy.ops.object.join()
    cab = bpy.context.view_layer.objects.active
    cab.parent = None
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.data.objects):
        if o not in malhas and o.type != 'MESH' and o not in antes:
            bpy.data.objects.remove(o)
    cab.name = "cabelo"
    tris = sum(len(p.vertices) - 2 for p in cab.data.polygons)
    log(f"Malha importada: {tris:,} triangulos.".replace(",", "."), 0.3)
    return cab

def contar_tris(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)

def reduzir(obj, alvo_tris, prog=None):
    atual = contar_tris(obj)
    if atual <= alvo_tris:
        return
    log(f"Reduzindo {atual:,} -> ~{alvo_tris:,} triangulos (pode levar 1-2 min)...".replace(",", "."), prog)
    bpy.context.view_layer.objects.active = obj
    md = obj.modifiers.new("reduzir", 'DECIMATE')
    md.ratio = max(0.0005, alvo_tris / atual)
    md.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=md.name)
    log(f"Agora: {contar_tris(obj):,} triangulos.".replace(",", "."))

def reduzir_texturas(obj, lado):
    for slot in obj.material_slots:
        m = slot.material
        if not m or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and max(n.image.size) > lado:
                n.image.scale(lado, lado)

# ---------------------------------------------------------------- encaixe automatico
def _nelder_mead(f, x0, passo, it=220):
    n = len(x0); pts = [np.array(x0, float)]
    for i in range(n):
        x = np.array(x0, float); x[i] += passo[i]; pts.append(x)
    vals = [f(x) for x in pts]
    for _ in range(it):
        o = np.argsort(vals); pts = [pts[i] for i in o]; vals = [vals[i] for i in o]
        cen = np.mean(pts[:-1], axis=0)
        xr = cen + (cen - pts[-1]); fr = f(xr)
        if fr < vals[0]:
            xe = cen + 2 * (cen - pts[-1]); fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = cen + 0.5 * (pts[-1] - cen); fc = f(xc)
            if fc < vals[-1]:
                pts[-1], vals[-1] = xc, fc
            else:
                pts = [pts[0] + 0.5 * (p - pts[0]) for p in pts]; vals = [f(p) for p in pts]
    i = int(np.argmin(vals)); return pts[i], vals[i]

def encaixar(cab, cabeca, folga=0.004):
    """Acha escala + posicao que fazem a parte de dentro do cabelo ficar a `folga`
    metros do couro cabeludo do ped. Retorna (s, tx, ty, tz, folga_media_mm)."""
    log("Encaixando na cabeca do mp_f_freemode_01...", 0.6)
    HEAD = bvh_de(cabeca)
    me = cab.data
    V = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
    bm = bmesh.new(); bm.from_mesh(me); HAIR = BVHTree.FromBMesh(bm)
    rng = np.random.default_rng(1)
    dirs = []
    while len(dirs) < 220:
        d = Vector(rng.normal(size=3)).normalized()
        if d.z > 0.15 and not (d.y < -0.35 and d.z < 0.75):
            dirs.append(d)
    dk = []
    for d in dirs:
        h = HEAD.ray_cast(CRANIO, d)[0]
        dk.append((h - CRANIO).length if h else 0.09)

    def custo(p, detalhe=False):
        s, tx, ty, tz = p
        if s <= 0:
            return 1e9
        o = (CRANIO - Vector((tx, ty, tz))) / s
        res = []; miss = 0
        for d, k in zip(dirs, dk):
            h = HAIR.ray_cast(o, d)[0]
            if h is None:
                miss += 1; continue
            res.append((h - o).length * s - (k + folga))
        res = np.array(res)
        if len(res) < 20:
            return (1e9, res, miss) if detalhe else 1e9
        c = np.mean(np.where(res < 0, 6 * res ** 2, res ** 2)) + 0.0004 * miss / len(dirs)
        return (c, res, miss) if detalhe else c

    zmax = V[:, 2].max(); H = zmax - V[:, 2].min()
    topo = V[V[:, 2] > zmax - 0.05 * H]
    melhor = None
    for s in np.geomspace(0.002, 50, 160):
        tz = TOPO_CABECA + 0.010 - s * zmax
        ty = -0.010 - s * float(np.median(topo[:, 1]))
        tx = -s * float(np.median(topo[:, 0]))
        c = custo((s, tx, ty, tz))
        if melhor is None or c < melhor[0]:
            melhor = (c, (s, tx, ty, tz))
    if melhor[0] >= 1e9:
        raise RuntimeError("Nao consegui achar o encaixe (o cabelo parece nao ter a parte que cobre a cabeca).")
    p, _ = _nelder_mead(custo, melhor[1], [melhor[1][0] * 0.08, 0.01, 0.01, 0.01])
    c, res, miss = custo(p, True)
    media = float(res.mean() + folga) * 1000
    log(f"Encaixe: escala {p[0]:.4f}, folga media {media:.1f} mm.", 0.7)
    return float(p[0]), float(p[1]), float(p[2]), float(p[3]), media

def aplicar_transformacao(cab, s, tx, ty, tz, rz=0.0):
    M = Matrix.Translation((tx, ty, tz)) @ Matrix.Rotation(math.radians(rz), 4, 'Z') @ Matrix.Scale(s, 4)
    cab.data.transform(M)
    cab.matrix_world = Matrix.Identity(4)

def empurrar_para_fora(cab, cabeca, margem=0.002):
    HEAD = bvh_de(cabeca)
    n = 0
    for v in cab.data.vertices:
        loc, nor, _, dist = HEAD.find_nearest(v.co)
        if loc is not None and dist < 0.03 and (v.co - loc).dot(nor) < margem:
            v.co = loc + nor * margem; n += 1
    log(f"{n:,} vertices empurrados para fora da pele.".replace(",", "."))

# ---------------------------------------------------------------- balanco (pesos)
PRESETS_BALANCO = {
    # inicio/fim da faixa (m de distancia da pele) onde o peso vai de 0 a 1
    "nenhum":   None,
    "pouco":    (0.05, 0.14),
    "medio":    (0.03, 0.10),
    "bastante": (0.015, 0.07),
}

def pesos_balanco(cab, cabeca, preset="medio"):
    """Peso 0 = preso na cabeca, 1 = balanca livre. Base: distancia ate a pele."""
    HEAD = bvh_de(cabeca)
    me = cab.data
    faixa = PRESETS_BALANCO.get(preset) or (10, 11)
    a, b = faixa
    w = np.zeros(len(me.vertices), dtype=np.float32)
    for i, v in enumerate(me.vertices):
        loc, nor, _, dist = HEAD.find_nearest(v.co)
        d = dist if loc is not None else 1.0
        # abaixo da linha do queixo conta como mais solto
        d += max(0.0, 0.62 - v.co.z) * 0.6
        t = min(1.0, max(0.0, (d - a) / (b - a)))
        w[i] = t * t * (3 - 2 * t)
    vg = cab.vertex_groups.get("balanco") or cab.vertex_groups.new(name="balanco")
    for i in range(len(w)):
        vg.add([i], float(w[i]), 'REPLACE')
    # tambem como cor de vertice (a previa no navegador le daqui)
    attr = me.color_attributes.get("balanco") or me.color_attributes.new("balanco", 'BYTE_COLOR', 'POINT')
    cols = np.repeat(w[:, None], 4, axis=1); cols[:, 3] = 1
    attr.data.foreach_set("color", cols.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.active_color_index
    return w

def peso_cabeca(cab):
    vg = cab.vertex_groups.get("SKEL_Head") or cab.vertex_groups.new(name="SKEL_Head")
    vg.add(list(range(len(cab.data.vertices))), 1.0, 'REPLACE')


# ---------------------------------------------------------------- assentar no corpo (ombros)
SDF_PASSO = 0.005
SDF_MIN = np.array([-0.32, -0.22, 0.15])
SDF_MAX = np.array([0.32, 0.22, 0.92])

def mapa_distancia(objs_corpo, cache=None):
    """Grade 3D com a distancia (com sinal) ate a pele do ped. Negativo = dentro do corpo.
    Leva alguns segundos na primeira vez; depois fica salva em `cache`."""
    if cache and os.path.exists(cache):
        return np.load(cache)
    log("Calculando o mapa do corpo do ped (so na primeira vez)...")
    bm = bmesh.new()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs_corpo:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.transform(o.matrix_world); bm.from_mesh(me); ev.to_mesh_clear()
    bm.normal_update()
    T = BVHTree.FromBMesh(bm)
    dims = np.ceil((SDF_MAX - SDF_MIN) / SDF_PASSO).astype(int) + 1
    G = np.empty(dims, dtype=np.float32)
    for i in range(dims[0]):
        x = SDF_MIN[0] + i * SDF_PASSO
        for j in range(dims[1]):
            y = SDF_MIN[1] + j * SDF_PASSO
            for k in range(dims[2]):
                p = Vector((x, y, SDF_MIN[2] + k * SDF_PASSO))
                loc, nor, _, d = T.find_nearest(p, 0.2)
                if loc is None:
                    G[i, j, k] = 0.2
                else:
                    G[i, j, k] = d if (p - loc).dot(nor) >= 0 else -d
    if cache:
        np.save(cache, G)
    return G

def _amostrar(G, X):
    """Interpolacao trilinear da grade G nas posicoes X (n,3)."""
    u = (X - SDF_MIN) / SDF_PASSO
    u = np.clip(u, 0, np.array(G.shape) - 1.001)
    i0 = np.floor(u).astype(int); f = u - i0
    out = np.zeros(len(X))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out += w * G[i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz]
    return out

def assentar_no_corpo(cab, G, margem=0.005, iteracoes=160, gravidade=1.0):
    """Fisica simples (position based dynamics) direto na malha do cabelo:
    gravidade nas partes livres + comprimento das arestas preservado (a mecha dobra, nao estica)
    + memoria de forma + colisao com o corpo pelo mapa de distancia G."""
    log("Assentando o cabelo nos ombros (gravidade + colisao)...")
    me = cab.data; n = len(me.vertices)
    P0 = np.empty(n * 3); me.vertices.foreach_get("co", P0); P0 = P0.reshape(-1, 3)
    W = np.zeros(n)
    vg = cab.vertex_groups.get("balanco")
    if vg:
        gi = vg.index
        for v in me.vertices:
            for g in v.groups:
                if g.group == gi: W[v.index] = g.weight
    E = np.empty(len(me.edges) * 2, dtype=np.int64); me.edges.foreach_get("vertices", E); E = E.reshape(-1, 2)
    L0 = np.linalg.norm(P0[E[:, 1]] - P0[E[:, 0]], axis=1)
    inv = np.where(W > 0.02, 1.0, 0.0)            # massa inversa: 0 = preso na cabeca
    livre = inv > 0
    grau = np.zeros(n); np.add.at(grau, E[:, 0], 1); np.add.at(grau, E[:, 1], 1)
    grau = np.maximum(grau, 1)[:, None]
    X = P0.copy()
    h = 1.0 / np.array(G.shape)                   # para o gradiente
    antes = int((_amostrar(G, P0[livre]) < 0).sum())
    for it in range(iteracoes):
        # gravidade (mais nas pontas) + memoria de forma (mais perto da raiz)
        X[livre, 2] -= 0.0012 * gravidade * W[livre]
        X[livre] += (P0[livre] - X[livre]) * (0.02 + 0.10 * (1 - W[livre]))[:, None]
        # comprimento das arestas (algumas passadas)
        for _ in range(3):
            d = X[E[:, 1]] - X[E[:, 0]]
            L = np.linalg.norm(d, axis=1) + 1e-9
            wsum = inv[E[:, 0]] + inv[E[:, 1]]
            c = ((L - L0) / L / np.maximum(wsum, 1e-9))[:, None] * d
            acc = np.zeros_like(X)
            np.add.at(acc, E[:, 0], c * inv[E[:, 0]][:, None])
            np.add.at(acc, E[:, 1], -c * inv[E[:, 1]][:, None])
            X += 0.9 * acc / grau
        # colisao com o corpo
        idx = np.where(livre)[0]
        s = _amostrar(G, X[idx])
        bate = s < margem
        if bate.any():
            j = idx[bate]; xs = X[j]
            e = SDF_PASSO
            gx = _amostrar(G, xs + [e, 0, 0]) - _amostrar(G, xs - [e, 0, 0])
            gy = _amostrar(G, xs + [0, e, 0]) - _amostrar(G, xs - [0, e, 0])
            gz = _amostrar(G, xs + [0, 0, e]) - _amostrar(G, xs - [0, 0, e])
            gr = np.stack([gx, gy, gz], 1); gr /= np.linalg.norm(gr, axis=1, keepdims=True) + 1e-9
            X[j] += gr * (margem - s[bate])[:, None]
    depois = int((_amostrar(G, X[livre]) < 0).sum())
    me.vertices.foreach_set("co", X.astype(np.float32).ravel()); me.update()
    log(f"Ombros: {antes:,} vertices dentro do corpo antes, {depois:,} depois.".replace(",", "."))


def girar_mechas(cab, G, n_mechas=10, margem=0.006):
    """Divide a parte solta do cabelo em mechas e gira cada mecha inteira (a partir de onde
    ela sai da cabeca) para frente/tras/fora ate parar de atravessar o corpo. O giro cresce
    da raiz para a ponta, entao a mecha curva por cima do ombro sem se deformar."""
    log("Ajustando as mechas em volta dos ombros...")
    me = cab.data; n = len(me.vertices)
    P = np.empty(n * 3); me.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
    W = np.zeros(n)
    vg = cab.vertex_groups.get("balanco")
    if vg:
        gi = vg.index
        for v in me.vertices:
            for g in v.groups:
                if g.group == gi: W[v.index] = g.weight
    livre = np.where(W > 0.02)[0]
    if len(livre) < 50:
        return
    X = P[livre]; Wl = W[livre]
    # mechas: k-means na posicao (com mais peso na horizontal)
    rng = np.random.default_rng(0)
    feat = X * [1.0, 1.0, 0.35]
    k = min(n_mechas, max(1, len(livre) // 500))
    C = feat[rng.choice(len(feat), k, replace=False)]
    for _ in range(12):
        lab = np.argmin(((feat[:, None] - C[None]) ** 2).sum(-1), 1)
        for c in range(k):
            if (lab == c).any(): C[c] = feat[lab == c].mean(0)
    def rot(ax, ay):
        cx, sx, cy, sy = np.cos(ax), np.sin(ax), np.cos(ay), np.sin(ay)
        Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]); Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        return Ry @ Rx
    D = np.zeros_like(X); peso_total = np.zeros(len(X))
    angs = np.radians(np.arange(-70, 71, 5))
    for c in range(k):
        m = lab == c
        if m.sum() < 20: continue
        Xc = X[m]; Wc = Wl[m]
        # pivo: onde a mecha sai da parte presa (vertices de peso baixo mais altos)
        base = Wc < np.percentile(Wc, 15) + 1e-6
        piv = Xc[base].mean(0)
        t = np.clip(Wc, 0, 1)[:, None]
        def aplicar(ax, ay):
            R = rot(ax, ay)
            Y = piv + ((Xc - piv) @ R.T)
            return Xc + (Y - Xc) * t          # giro cresce para a ponta
        s0 = _amostrar(G, Xc)
        if (s0 < margem).mean() < 0.01:
            continue
        melhor = None
        for ax in angs:                         # frente/tras
            for ay in angs[::2]:                # para fora
                Y = aplicar(ax, ay)
                s = _amostrar(G, Y)
                pen = np.clip(margem - s, 0, None)
                custo = (pen ** 2).mean() * 1e5 + (ax ** 2 + ay ** 2) * 0.6
                if melhor is None or custo < melhor[0]:
                    melhor = (custo, ax, ay)
        _, ax, ay = melhor
        D[m] = aplicar(ax, ay) - Xc
        log(f"  mecha {c + 1}: {np.degrees(ax):+.0f} graus frente/tras, {np.degrees(ay):+.0f} graus para fora")
    # suaviza a fronteira entre mechas (media com vizinhos da malha, so nos livres)
    full = np.zeros((n, 3)); full[livre] = D
    E = np.empty(len(me.edges) * 2, dtype=np.int64); me.edges.foreach_get("vertices", E); E = E.reshape(-1, 2)
    grau = np.zeros(n); np.add.at(grau, E[:, 0], 1); np.add.at(grau, E[:, 1], 1)
    for _ in range(6):
        soma = np.zeros((n, 3)); np.add.at(soma, E[:, 0], full[E[:, 1]]); np.add.at(soma, E[:, 1], full[E[:, 0]])
        full = np.where((W > 0.02)[:, None], 0.5 * full + 0.5 * soma / np.maximum(grau, 1)[:, None], 0)
    P2 = P + full
    # empurrao final pequeno so no que sobrou dentro
    idx = livre; s = _amostrar(G, P2[idx]); b = s < margem * 0.5
    if b.any():
        j = idx[b]; xs = P2[j]; e = SDF_PASSO
        gr = np.stack([_amostrar(G, xs + d) - _amostrar(G, xs - d) for d in np.eye(3) * e], 1)
        gr /= np.linalg.norm(gr, axis=1, keepdims=True) + 1e-9
        P2[j] += gr * (margem * 0.5 - s[b])[:, None]
    me.vertices.foreach_set("co", P2.astype(np.float32).ravel()); me.update()
    dentro = int((_amostrar(G, P2[livre]) < 0).sum())
    log(f"Mechas ajustadas; {dentro:,} vertices ainda encostando por dentro.".replace(",", "."))

# ---------------------------------------------------------------- textura tingivel
def textura_tingivel(cab):
    """Converte a cor base para tons de cinza (o jogo aplica a cor da paleta por cima)."""
    for slot in cab.material_slots:
        m = slot.material
        if not m or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and n.image.colorspace_settings.name == 'sRGB':
                img = n.image
                px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
                img.pixels.foreach_get(px)
                px = px.reshape(-1, 4)
                lum = px[:, 0] * 0.299 + px[:, 1] * 0.587 + px[:, 2] * 0.114
                # normaliza para usar a faixa toda (o tint do GTA gosta de cinza claro)
                lo, hi = np.percentile(lum, 2), np.percentile(lum, 98)
                lum = np.clip((lum - lo) / max(hi - lo, 1e-4), 0, 1) * 0.85 + 0.1
                px[:, 0] = px[:, 1] = px[:, 2] = lum
                img.pixels.foreach_set(px.ravel())
                img.update()
                log(f"Textura '{img.name}' convertida para tons de cinza.")

# ---------------------------------------------------------------- exportar glb da previa
def exportar_glb(objs, caminho, cores=True, formato_img='JPEG'):
    for o in bpy.data.objects:
        o.select_set(o in objs)
    bpy.ops.export_scene.gltf(filepath=caminho, export_format='GLB', use_selection=True,
                              export_apply=True, export_vertex_color='ACTIVE' if cores else 'NONE',
                              export_all_vertex_colors=cores, export_image_format=formato_img,
                              export_jpeg_quality=88)
