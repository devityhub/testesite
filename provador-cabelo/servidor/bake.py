"""EXPERIMENTAL (nao usado pelo app): bake da textura dos cards renderizando fios no Cycles.

O app usa cards.atlas_desenhado, que da fios mais definidos. Mantido para testes.

Bake da textura dos cards a partir dos fios reais.

Pega mechas do cabelo reconstruido, "desenrola" cada uma numa tira plana (raiz embaixo,
ponta em cima, mantendo ondas/cruzamentos/profundidade) e renderiza as tiras no Cycles
com shader de cabelo, de frente para uma camera ortografica. Resultado: atlas em tons de
cinza com transparencia, uma coluna por mecha - o mesmo layout que cards.py usa.
"""
import bpy, os, math
import numpy as np
import pipeline as P
import reconstruir as R
import cards as K

def _reamostrar(f, m):
    return K._reamostrar(f, m)[0]

def _mecha_desenrolada(centro, fios, G, m=40):
    """Coordenadas (u em -1..1 na largura, v 0..1 no comprimento, prof) de cada fio da mecha."""
    C = _reamostrar(centro, m)
    T = K._norm(np.gradient(C, axis=0))
    e = P.SDF_PASSO
    N = K._norm(np.stack([P._amostrar(G, C + d) - P._amostrar(G, C - d) for d in np.eye(3) * e], 1))
    S = K._norm(np.cross(T, N))
    Lc = np.linalg.norm(np.diff(np.asarray(centro), axis=0), axis=1).sum() + 1e-6
    out = []
    for f in fios:
        F = _reamostrar(f, m)
        Lf = np.linalg.norm(np.diff(np.asarray(f), axis=0), axis=1).sum()
        # compara cada ponto com o ponto do centro na MESMA distancia da raiz
        idx = np.clip(np.round(np.linspace(0, 1, m) * min(Lf / Lc, 1.0) * (m - 1)).astype(int), 0, m - 1)
        d = F - C[idx]
        out.append(np.stack([(d * S[idx]).sum(1), np.linspace(0, 1, m) * min(Lf / Lc, 1.0), (d * N[idx]).sum(1)], 1))
    if not out:
        return []
    A = np.array(out)
    # normaliza a largura EM CADA ALTURA (o card ja tem a largura real da mecha)
    larg = np.percentile(np.abs(A[:, :, 0]), 90, axis=0) + 1e-4          # (m,)
    for _ in range(4):
        larg[1:-1] = 0.5 * larg[1:-1] + 0.25 * (larg[:-2] + larg[2:])
    A[:, :, 0] /= larg[None, :]
    A[:, :, 2] /= larg[None, :]
    return A

def _mechas_penteadas(colunas, rng, ondas=0.4):
    """Fios em 2D (x,y em 0..1 do atlas, z = profundidade) penteados em sub-mechas por coluna."""
    todas = []; m = 48
    v = np.linspace(0, 1, m)
    for c in range(colunas):
        densa = c < colunas // 2
        x0 = (c + 0.5) / colunas; meia = 0.44 / colunas
        n_sub = rng.integers(3, 6) if densa else rng.integers(2, 4)
        centros = np.sort(rng.uniform(-0.75, 0.75, n_sub))
        n = 230 if densa else 110
        for _ in range(n):
            k = rng.integers(n_sub)
            base = np.clip(centros[k] + rng.normal(0, 0.35), -1, 1)
            junta = rng.uniform(0.45, 0.9)                         # quanto o fio fecha na sub-mecha
            ponta_sub = centros[k] * 0.85
            fim = rng.uniform(0.82, 1.0) if densa else rng.uniform(0.55, 1.0)
            lam = rng.uniform(0.22, 0.32); ph = rng.uniform(0, 6.3)
            amp_sub = ondas * 0.25
            x = base + (ponta_sub - base) * junta * v ** 1.4
            x = x + amp_sub * np.sin(2 * np.pi * v / lam + c * 1.7) * np.clip((v - 0.15) / 0.2, 0, 1)
            x = x + rng.normal(0, 0.02) * np.sin(2 * np.pi * v / rng.uniform(0.08, 0.15) + ph)
            nn = max(6, int(m * fim))
            pts = np.stack([x0 + np.clip(x[:nn], -1.05, 1.05) * meia, 0.004 + v[:nn] * 0.992,
                            np.full(nn, rng.normal(0, 0.004) + 0.003 * (k % 2))], 1)
            todas.append(pts)
    return todas

def bake_atlas(guias=None, cabeca=None, G=None, g=None, occ=None, res=1024, colunas=K.COLUNAS, caminho=None,
               seed=21, amostras=48, ondas=0.4):
    rng = np.random.default_rng(seed)
    sc = bpy.data.scenes.new("bake_atlas")
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
    sc.cycles.samples = amostras; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2; sc.cycles.transparent_max_bounces = 12
    sc.cycles.denoising_prefilter = 'ACCURATE'
    sc.render.resolution_x = res; sc.render.resolution_y = res
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    w = bpy.data.worlds.new("bake_mundo"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    sc.world = w
    mat = bpy.data.materials.new("bake_fio"); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled"); hb.parametrization = 'COLOR'
    hb.inputs["Roughness"].default_value = 0.26; hb.inputs["Radial Roughness"].default_value = 0.4
    if "Random Roughness" in hb.inputs: hb.inputs["Random Roughness"].default_value = 0.15
    info = nt.nodes.new("ShaderNodeHairInfo"); ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.28, 0.28, 0.28, 1)
    ramp.color_ramp.elements[1].position = 0.22; ramp.color_ramp.elements[1].color = (0.62, 0.62, 0.62, 1)
    nt.links.new(info.outputs["Intercept"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs[0], hb.inputs["Color"])
    nt.links.new(hb.outputs[0], out.inputs[0])
    px = 1.0 / res
    todas = _mechas_penteadas(colunas, rng, ondas)
    P.log(f"Bake: renderizando {len(todas):,} fios penteados no atlas ({res}px)...".replace(",", "."))
    cv = bpy.data.hair_curves.new("bake_fios")
    cv.add_curves([len(p) for p in todas])
    cv.position_data.foreach_set("vector", np.concatenate(todas).astype(np.float32).ravel())
    raio = np.concatenate([px * rng.uniform(1.0, 1.6) * (1 - 0.65 * np.linspace(0, 1, len(p)) ** 2) for p in todas]).astype(np.float32)
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", 'FLOAT', 'POINT'); ra.data.foreach_set("value", raio)
    cv.materials.append(mat)
    ob = bpy.data.objects.new("bake_fios", cv); sc.collection.objects.link(ob)
    cam_d = bpy.data.cameras.new("bake_cam"); cam_d.type = 'ORTHO'; cam_d.ortho_scale = 1.0
    cam = bpy.data.objects.new("bake_cam", cam_d); sc.collection.objects.link(cam)
    cam.location = (0.5, 0.5, 2.0); cam.rotation_euler = (0, 0, 0); sc.camera = cam
    for nome, rot, en in (("bake_luz1", (math.radians(-35), 0, 0), 3.2), ("bake_luz2", (math.radians(40), math.radians(20), 0), 1.2)):
        ld = bpy.data.lights.new(nome, 'SUN'); ld.energy = en; ld.angle = math.radians(8)
        lo = bpy.data.objects.new(nome, ld); lo.rotation_euler = rot; sc.collection.objects.link(lo)
    destino = caminho or os.path.join(bpy.app.tempdir, "atlas_bake.png")
    sc.render.filepath = destino
    bpy.ops.render.render(write_still=True, scene=sc.name)
    img = bpy.data.images.load(destino, check_existing=False)
    img.name = "atlas_fios"
    pxs = np.empty(res * res * 4, np.float32); img.pixels.foreach_get(pxs); pxs = pxs.reshape(-1, 4)
    lum = pxs[:, :3] @ np.array([0.299, 0.587, 0.114])
    a = pxs[:, 3]
    lum = np.where(a > 0.01, lum / np.maximum(a, 1e-3), 0.5)
    lum = np.clip(lum / max(np.percentile(lum[a > 0.3], 97), 1e-3) * 0.9, 0, 1)
    pxs[:, 0] = pxs[:, 1] = pxs[:, 2] = lum
    img.pixels.foreach_set(pxs.ravel()); img.update()
    img.filepath_raw = destino; img.file_format = 'PNG'; img.save()
    img.pack()
    for o in list(sc.collection.objects):
        bpy.data.objects.remove(o)
    bpy.data.scenes.remove(sc)
    P.log("Bake da textura pronto.")
    return img
