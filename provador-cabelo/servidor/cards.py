"""Hair cards: transforma os fios-guia em tiras com textura de fios (o formato que o GTA usa).

- atlas_de_fios: desenha (numpy) uma textura 1024x1024 em tons de cinza com transparencia,
  dividida em colunas; cada coluna e um "tufo" de fios diferente.
- construir_cards: uma tira por guia escolhida, deitada sobre a cabeca/ombro (usa o mapa do
  corpo para saber a direcao "para fora"), afinando na ponta, com ondas opcionais.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector
import pipeline as P

COLUNAS = 8

# ------------------------------------------------------------------ textura
def atlas_de_fios(res=1024, seed=11):
    rng = np.random.default_rng(seed)
    H = W = res
    cw = W // COLUNAS
    cor = np.zeros((H, W), np.float32)
    alfa = np.zeros((H, W), np.float32)
    v = np.linspace(0, 1, H)[:, None]                 # 0 = raiz (embaixo da imagem no UV do Blender)
    for c in range(COLUNAS):
        densa = c < COLUNAS // 2
        n = 95 if densa else 45
        x0 = c * cw
        xs = np.arange(cw)[None, :].astype(np.float32)
        col_c = np.zeros((H, cw), np.float32); col_a = np.zeros((H, cw), np.float32)
        for _ in range(n):
            base = rng.uniform(0.06, 0.94) * cw
            junta = rng.uniform(0.1, 0.45)                 # quanto converge para o centro na ponta
            fim = rng.uniform(0.75, 1.0) if densa else rng.uniform(0.55, 1.0)
            esp = rng.uniform(0.7, 1.7) * res / 1024
            amp = rng.uniform(0.5, 2.5) * res / 1024; fr = rng.uniform(2, 6); ph = rng.uniform(0, 6.3)
            brilho = rng.uniform(0.35, 1.0)
            cx = base + (cw / 2 - base) * junta * v ** 1.5 + amp * np.sin(fr * 6.28 * v + ph)
            perfil = np.exp(-((xs - cx) ** 2) / (2 * (esp * (1 - 0.5 * v)) ** 2))
            ao_longo = np.clip((fim - v) / 0.15, 0, 1) * np.clip(v / 0.08, 0, 1)
            a = perfil * ao_longo
            raiz = 0.65 + 0.35 * np.clip(v / 0.15, 0, 1)
            col_c = np.maximum(col_c, a * brilho * raiz)
            col_a = np.maximum(col_a, a)
        borda = np.clip(np.minimum(xs, cw - 1 - xs) / (cw * 0.16), 0, 1) ** 1.5    # laterais
        cor[:, x0:x0 + cw] = col_c / np.maximum(col_a, 1e-3)
        alfa[:, x0:x0 + cw] = col_a * borda
    # imagem do Blender: linha 0 = embaixo = v 0
    rgba = np.zeros((H, W, 4), np.float32)
    g = np.clip(cor, 0, 1)
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = np.where(alfa > 0.02, g, 0.6)
    rgba[..., 3] = np.clip(alfa * 1.25, 0, 1)
    return rgba

def imagem_blender(rgba, nome="atlas_fios", caminho=None):
    H, W, _ = rgba.shape
    img = bpy.data.images.get(nome) or bpy.data.images.new(nome, W, H, alpha=True)
    if img.size[0] != W:
        img.scale(W, H)
    img.pixels.foreach_set(rgba.ravel())
    img.alpha_mode = 'STRAIGHT'
    if caminho:
        img.filepath_raw = caminho; img.file_format = 'PNG'; img.save()
    img.pack()
    return img

def material_cards(img, nome="cabelo_cards"):
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.45
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    try:
        m.surface_render_method = 'DITHERED'
    except Exception:
        pass
    try:
        m.blend_method = 'CLIP'
    except Exception:
        pass
    m.use_backface_culling = False
    return m

# ------------------------------------------------------------------ cards
def _reamostrar(f, m):
    f = np.asarray(f)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(f, axis=0), axis=1))])
    t = np.linspace(0, L[-1], m)
    return np.stack([np.interp(t, L, f[:, k]) for k in range(3)], 1), L[-1]

def _norm(V):
    return V / (np.linalg.norm(V, axis=-1, keepdims=True) + 1e-12)

def escolher_guias(guias, n, seed=2):
    """Escolhe n guias bem espalhadas (raiz + meio + ponta), para os cards nao se amontoarem."""
    rng = np.random.default_rng(seed)
    F = np.array([g[0] for g in guias])          # so a raiz: espalha por igual no couro cabeludo
    if n >= len(guias):
        return list(range(len(guias)))
    esc = [int(rng.integers(len(F)))]
    d = np.linalg.norm(F - F[esc[0]], axis=1)
    for _ in range(n - 1):
        i = int(np.argmax(d)); esc.append(i)
        d = np.minimum(d, np.linalg.norm(F - F[i], axis=1))
    return esc

def construir_cards_por_fio(guias, G, cabeca, n_cards=900, segs=16, largura=0.014, ondas=0.0, volume=0.5,
                    seed=4, nome="cabelo"):
    rng = np.random.default_rng(seed)
    idx = escolher_guias(guias, n_cards)
    HEAD = P.bvh_de(cabeca)
    m = segs + 1
    # espaco entre fios vizinhos em cada altura do fio -> largura do card ali
    TODAS = np.array([_reamostrar(g, m)[0] for g in guias])            # (ng, m, 3)
    ESPACO = np.zeros((len(idx), m))
    for i in range(m):
        Q = TODAS[idx, i]; A_ = TODAS[:, i]
        d = np.sqrt(((Q[:, None, :] - A_[None, :, :]) ** 2).sum(-1))
        d.sort(axis=1)
        ESPACO[:, i] = d[:, 1:9].mean(1)                                # media dos 8 vizinhos
    ESPACO = np.minimum.accumulate(ESPACO[:, ::-1], axis=1)[:, ::-1] * 0 + ESPACO
    verts = []; faces = []; uvs = []; pesos = []; feitos = 0
    for k, gi in enumerate(idx):
        C, L = _reamostrar(guias[gi], m)
        if L < 0.02:
            continue
        feitos += 1
        t = np.linspace(0, 1, m)
        T = _norm(np.gradient(C, axis=0))
        e = P.SDF_PASSO
        N = _norm(np.stack([P._amostrar(G, C + d) - P._amostrar(G, C - d) for d in np.eye(3) * e], 1))
        S = _norm(np.cross(T, N))
        # ondas: depois do primeiro terco, de lado
        if ondas > 0:
            lam = rng.uniform(0.045, 0.07); ph = rng.uniform(0, 6.28)
            s = t * L
            C = C + S * (ondas * 0.008 * np.clip((t - 0.25) / 0.25, 0, 1) * np.sin(2 * np.pi * s / lam + ph))[:, None]
        # camada: as primeiras ficam coladas (cobrem o couro), as outras um pouco mais para fora
        camada = 0.0015 + (k / len(idx)) * 0.004 * (0.5 + volume)
        C = C + N * camada
        w = largura * rng.uniform(0.75, 1.25) * (0.7 + 0.6 * volume)
        # nunca mais largo que ~2.5x o espaco entre fios vizinhos (estreita no elastico)
        lim = np.clip(ESPACO[k] * (2.0 + 1.5 * volume), 0.0025, w)
        perfil = np.minimum(w, lim) * (1 - 0.55 * t ** 1.3) * np.clip(0.35 + t / 0.05, 0, 1)
        A = C - S * perfil[:, None] / 2; B = C + S * perfil[:, None] / 2
        base = len(verts)
        col = rng.integers(0, COLUNAS) if k > len(idx) * 0.35 else rng.integers(0, COLUNAS // 2)
        u0, u1 = col / COLUNAS + 0.002, (col + 1) / COLUNAS - 0.002
        # peso de balanco: preso perto da cabeca, solto longe dela (e nunca diminui ao longo do card)
        dist = []
        for p in C:
            loc, nor, _, d = HEAD.find_nearest(Vector(p))
            dist.append(d if loc is not None else 0.2)
        wb = np.clip((np.array(dist) - 0.025) / 0.05, 0, 1)
        wb = np.maximum.accumulate(wb * wb * (3 - 2 * wb))
        for i in range(m):
            verts += [A[i], B[i]]
            uvs += [(u0, t[i]), (u1, t[i])]
            pesos += [wb[i], wb[i]]
            if i < m - 1:
                a = base + 2 * i
                faces.append((a, a + 1, a + 3, a + 2))
    me = bpy.data.meshes.new(nome)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    uv = me.uv_layers.new(name="UVMap")
    loop_v = np.empty(len(me.loops), dtype=np.int64); me.loops.foreach_get("vertex_index", loop_v)
    U = np.array(uvs, np.float32)
    uv.data.foreach_set("uv", U[loop_v].ravel())
    ob = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(ob)
    # pesos
    W = np.array(pesos, np.float32)
    vg = ob.vertex_groups.new(name="balanco")
    for i, x in enumerate(W):
        vg.add([i], float(x), 'REPLACE')
    hv = ob.vertex_groups.new(name="SKEL_Head")
    hv.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    attr = me.color_attributes.new("balanco", 'BYTE_COLOR', 'POINT')
    cols = np.repeat(W[:, None], 4, 1); cols[:, 3] = 1
    attr.data.foreach_set("color", cols.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.active_color_index
    tris = len(faces) * 2
    ob["n_cards"] = feitos
    P.log(f"{feitos:,} hair cards, {tris:,} triangulos.".replace(",", "."))
    return ob


def touca(cabeca, G, g=None, occ=None, nome="touca", folga=0.0012):
    """Camada fina na cor do cabelo por cima do couro cabeludo (esconde a pele entre os cards).
    Copia as faces da cabeca do ped onde ha cabelo no molde."""
    import reconstruir as R
    me = cabeca.data
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(cabeca.matrix_world)
    bm.normal_update()
    apagar = []
    for f in bm.faces:
        c = f.calc_center_median(); n = f.normal
        ok = True
        if occ is not None:
            teste = np.array([c + n * k for k in (0.004, 0.009, 0.015, 0.022)])
            ok = g.amostrar(occ, teste).max() > 0.2
        d = (c - P.CRANIO).normalized()
        rosto = d.y < -0.45 and d.z < 0.62          # testa/rosto: nunca
        if not ok or rosto or c.z < 0.62:
            apagar.append(f)
    bmesh.ops.delete(bm, geom=apagar, context='FACES')
    for v in bm.verts:
        v.co += v.normal * folga
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for l in f.loops:
            p = l.vert.co - P.CRANIO
            l[uv].uv = (0.02 + 0.06 * (math.atan2(p.x, -p.y) / math.pi * 0.5 + 0.5), 0.3 + 0.4 * (p.z + 0.1) / 0.25)
    m2 = bpy.data.meshes.new(nome); bm.to_mesh(m2)
    ob = bpy.data.objects.new(nome, m2); bpy.context.scene.collection.objects.link(ob)
    hv = ob.vertex_groups.new(name="SKEL_Head"); hv.add(list(range(len(m2.vertices))), 1.0, 'REPLACE')
    attr = m2.color_attributes.new("balanco", 'BYTE_COLOR', 'POINT')
    attr.data.foreach_set("color", np.tile([0, 0, 0, 1], len(m2.vertices)).astype(np.float32))
    m2.color_attributes.active_color = attr
    P.log(f"Touca: {len(m2.polygons)} faces.")
    return ob


def material_touca(nome="touca"):
    """Opaco, cinza um pouco mais escuro que o cabelo (o tint do jogo pinta por cima)."""
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.32, 0.32, 0.32, 1)
    b.inputs["Roughness"].default_value = 0.7
    return m


# ------------------------------------------------------------------ cards por MECHA (padrao)
def _suavizar(C, vezes=3):
    for _ in range(vezes):
        C[1:-1] = 0.5 * C[1:-1] + 0.25 * (C[:-2] + C[2:])
    return C

def mechas(guias, n_mechas, m=17, seed=6):
    """Agrupa fios-guia que saem perto E vao para o mesmo lugar. Devolve (centro, largura, membros)."""
    rng = np.random.default_rng(seed)
    GU = np.array([_reamostrar(g, m)[0] for g in guias])            # (ng, m, 3)
    LG = np.array([_reamostrar(g, m)[1] for g in guias])
    feat = np.concatenate([GU[:, 0], GU[:, m // 3] * 1.3, GU[:, 2 * m // 3] * 1.3, GU[:, -1] * 1.0], 1)
    k = min(n_mechas, len(guias))
    C = feat[rng.choice(len(feat), k, replace=False)]
    for _ in range(10):
        d = ((feat[:, None, :] - C[None, :, :]) ** 2).sum(-1)
        lab = np.argmin(d, 1)
        for c in range(k):
            sel = lab == c
            if sel.any(): C[c] = feat[sel].mean(0)
    out = []
    for c in range(k):
        mem = np.where(lab == c)[0]
        if len(mem) == 0:
            continue
        cen = _suavizar(GU[mem].mean(0))
        # largura = quanto os fios da mecha se espalham (perpendicular ao centro)
        spread = np.linalg.norm(GU[mem] - cen[None], axis=2).mean(0) if len(mem) > 1 else np.zeros(m)
        out.append((cen, spread, LG[mem].mean(), len(mem)))
    # espaco entre fios vizinhos (todas as guias) em cada altura -> limita a largura no elastico
    lim = []
    for cen, *_ in out:
        d = np.sqrt(((GU - cen[None]) ** 2).sum(-1))               # (ng, m)
        d.sort(axis=0)
        lim.append(d[1:9].mean(0))
    return [(c, s, L, n, l) for (c, s, L, n), l in zip(out, lim)]

def construir_cards(guias, G, cabeca, n_cards=900, segs=16, largura=0.014, ondas=0.0, volume=0.5,
                    seed=4, nome="cabelo"):
    """Um card por mecha, em duas camadas: base (cobre) + por cima (solta, mais estreita)."""
    rng = np.random.default_rng(seed)
    HEAD = P.bvh_de(cabeca)
    m = segs + 1
    n_base = int(n_cards * 0.62); n_cima = n_cards - n_base
    camadas = [(mechas(guias, n_base, m, seed=6), 0.0015, 1.0, (0, COLUNAS // 2)),
               (mechas(guias, n_cima, m, seed=9), 0.0045 + 0.004 * volume, 0.75, (COLUNAS // 2, COLUNAS))]
    verts = []; faces = []; uvs = []; pesos = []; feitos = 0
    for lista, offset, escala_w, (c0, c1) in camadas:
        for (C, spread, L, nm, esp) in lista:
            if L < 0.02:
                continue
            feitos += 1
            C = C.copy(); t = np.linspace(0, 1, m)
            T = _norm(np.gradient(C, axis=0))
            e = P.SDF_PASSO
            N = _norm(np.stack([P._amostrar(G, C + d) - P._amostrar(G, C - d) for d in np.eye(3) * e], 1))
            S = _norm(np.cross(T, N))
            if ondas > 0:
                lam = rng.uniform(0.05, 0.075); ph = rng.uniform(0, 6.28)
                C = C + S * (ondas * 0.007 * np.clip((t - 0.3) / 0.2, 0, 1) * np.sin(2 * np.pi * t * L / lam + ph))[:, None]
            C = C + N * (offset + rng.uniform(0, 0.0015))
            # largura: o espalhamento real da mecha (+ folga), limitada e afinando na ponta
            w = np.clip(np.minimum(spread * 2.5 + 0.003, esp * (1.6 + volume)), 0.0025, 0.011 * (0.8 + 0.6 * volume)) * escala_w
            w = _suavizar(w.copy(), 2) * (1 - 0.45 * t ** 1.4) * np.clip(0.45 + t / 0.05, 0, 1)
            A = C - S * w[:, None] / 2; B = C + S * w[:, None] / 2
            base = len(verts)
            col = rng.integers(c0, c1)
            u0, u1 = col / COLUNAS + 0.002, (col + 1) / COLUNAS - 0.002
            dist = []
            for p in C:
                loc, nor, _, d = HEAD.find_nearest(Vector(p))
                dist.append(d if loc is not None else 0.2)
            wb = np.clip((np.array(dist) - 0.025) / 0.05, 0, 1)
            wb = np.maximum.accumulate(wb * wb * (3 - 2 * wb))
            for i in range(m):
                verts += [A[i], B[i]]
                uvs += [(u0, t[i]), (u1, t[i])]
                pesos += [wb[i], wb[i]]
                if i < m - 1:
                    a = base + 2 * i
                    faces.append((a, a + 1, a + 3, a + 2))
    me = bpy.data.meshes.new(nome)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    uv = me.uv_layers.new(name="UVMap")
    loop_v = np.empty(len(me.loops), dtype=np.int64); me.loops.foreach_get("vertex_index", loop_v)
    U = np.array(uvs, np.float32)
    uv.data.foreach_set("uv", U[loop_v].ravel())
    ob = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(ob)
    W = np.array(pesos, np.float32)
    vg = ob.vertex_groups.new(name="balanco")
    for i, x in enumerate(W):
        vg.add([i], float(x), 'REPLACE')
    hv = ob.vertex_groups.new(name="SKEL_Head")
    hv.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    attr = me.color_attributes.new("balanco", 'BYTE_COLOR', 'POINT')
    cols = np.repeat(W[:, None], 4, 1); cols[:, 3] = 1
    attr.data.foreach_set("color", cols.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.active_color_index
    ob["n_cards"] = feitos
    P.log(f"{feitos:,} hair cards (mechas, 2 camadas), {len(faces) * 2:,} triangulos.".replace(",", "."))
    return ob


# ------------------------------------------------------------------ atlas v2: fios desenhados com iluminacao de cabelo
def atlas_desenhado(res=1024, ondas=0.4, seed=12):
    """Cada coluna e uma mecha com 3-5 sub-mechas. Cada fio e tracado com:
    raiz mais escura, sombra nas bordas da sub-mecha (volume), faixa de brilho (reflexo
    tipico de cabelo) e sobreposicao por profundidade. Saida: cinza + alfa (tingivel)."""
    rng = np.random.default_rng(seed)
    H = W = res; cw = W // COLUNAS; s = res / 1024
    cor = np.zeros((H, W), np.float32); alfa = np.zeros((H, W), np.float32)
    v = np.linspace(0, 1, H)[:, None]
    xs = np.arange(cw)[None, :].astype(np.float32)
    for c in range(COLUNAS):
        densa = c < COLUNAS // 2
        n_sub = int(rng.integers(3, 6)) if densa else int(rng.integers(2, 4))
        centros = np.sort(rng.uniform(0.18, 0.82, n_sub)) * cw
        larg_sub = cw / n_sub * rng.uniform(0.55, 0.8, n_sub)
        fase = rng.uniform(0, 6.3)
        cc = np.zeros((H, cw), np.float32); ca = np.zeros((H, cw), np.float32)
        n = 260 if densa else 120
        # ordem: de tras para frente (os de cima cobrem os de baixo)
        for j in range(n):
            k = int(rng.integers(n_sub))
            off = rng.normal(0, 0.42)                      # posicao dentro da sub-mecha (-1..1)
            base = centros[k] + off * larg_sub[k]
            ponta = centros[k] + off * larg_sub[k] * rng.uniform(0.15, 0.45)   # fecha na ponta
            fim = rng.uniform(0.80, 1.0) if densa else rng.uniform(0.5, 1.0)
            onda = ondas * 5 * s * np.sin(2 * np.pi * v / rng.uniform(0.24, 0.30) + fase + k * 0.6) * np.clip((v - 0.15) / 0.2, 0, 1)
            cx = base + (ponta - base) * v ** 1.6 + onda + rng.normal(0, 0.6) * s * np.sin(2 * np.pi * v / rng.uniform(0.07, 0.14) + rng.uniform(0, 6.3))
            esp = rng.uniform(0.9, 1.7) * s * (1 - 0.45 * v)
            perfil = np.clip(1.0 - np.abs(xs - cx) / esp, 0, 1) ** 1.2
            ao_longo = np.clip((fim - v) / 0.10, 0, 1) * np.clip(v / 0.06, 0, 1)
            a = perfil * ao_longo
            # iluminacao
            brilho = rng.uniform(0.45, 0.85)
            raiz = 0.55 + 0.45 * np.clip(v / 0.16, 0, 1)
            borda = 1 - 0.45 * np.clip(abs(off), 0, 1.3) ** 2                 # sombra na borda da sub-mecha
            faixa = 0.45 * np.exp(-((v - 0.40 - 0.03 * np.sin(cx / (6 * s))) / 0.05) ** 2) * rng.uniform(0.6, 1.0)
            meio = 0.12 * np.exp(-((v - 0.72) / 0.08) ** 2)
            col = np.clip(brilho * raiz * borda + faixa + meio, 0, 1)
            cc = a * col + (1 - a) * cc
            ca = a + (1 - a) * ca
        cor[:, c * cw:(c + 1) * cw] = cc / np.maximum(ca, 1e-3)
        lado = np.clip(np.minimum(xs, cw - 1 - xs) / (cw * 0.12), 0, 1) ** 1.5
        alfa[:, c * cw:(c + 1) * cw] = ca * lado
    rgba = np.zeros((H, W, 4), np.float32)
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = np.where(alfa > 0.02, np.clip(cor, 0, 1), 0.5)
    rgba[..., 3] = np.clip(alfa * 1.15, 0, 1)
    return rgba
