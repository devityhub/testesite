"""Provador de Cabelo FiveM - servidor local.

Roda DENTRO do Blender (sem janela):
    blender -b --factory-startup --python servidor/servidor.py -- [--porta 8765]

Serve a interface em http://localhost:8765 e executa o processamento com bpy
na thread principal (a thread HTTP so enfileira as tarefas).
"""
import bpy, os, sys, json, math, queue, threading, time, traceback, urllib.request
from mathutils import Matrix, Vector
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import pipeline as P

RAIZ = os.path.dirname(AQUI)
WEB = os.path.join(RAIZ, "web")
DADOS = os.path.join(RAIZ, "dados")            # arquivos de trabalho (fora do git)
SAIDA = os.path.join(RAIZ, "exportados")
CONFIG = os.path.join(RAIZ, "config.json")
os.makedirs(DADOS, exist_ok=True); os.makedirs(SAIDA, exist_ok=True)

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PORTA = int(args[args.index("--porta") + 1]) if "--porta" in args else 8765

def ler_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def salvar_config(c):
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(c, f, indent=2, ensure_ascii=False)

# estado da sessao atual
sessao = {"fonte": None, "nome": None, "auto": None, "params": None, "tris": 0, "versao_cabelo": 0}
tarefas = queue.Queue()

# ------------------------------------------------------------------ tarefas (thread principal)
def tarefa(fn):
    def wrap(*a, **k):
        P.estado.update(ocupado=True, erro=None, progresso=0.0, etapa=fn.__name__)
        try:
            fn(*a, **k)
            P.estado["etapa"] = "pronto"
        except Exception as e:
            traceback.print_exc()
            P.estado["erro"] = str(e)
            P.log("ERRO: " + str(e))
            P.estado["etapa"] = "erro"
        finally:
            P.estado["ocupado"] = False
            P.estado["progresso"] = 1.0
            P.estado["versao"] += 1
    return wrap

def garantir_ped():
    if os.path.exists(os.path.join(DADOS, "ped.glb")):
        return
    prov = ler_config().get("provador_blend")
    if not prov or not os.path.exists(prov):
        raise RuntimeError("Informe o caminho do Provador_FiveM.blend em Configuracoes.")
    P.extrair_ped(prov, DADOS)

@tarefa
def t_preparar_ped():
    garantir_ped()

@tarefa
def t_abrir(caminho_glb, nome):
    _abrir_direto(caminho_glb, nome)

PADRAO = {"comprimento": 1.0, "lado": "frente", "ondas": 0.4, "volume": 0.5, "tris": 22000, "textura": 1024,
          "ajuste": {"s": 1.0, "x": 0.0, "y": 0.0, "z": 0.0, "rz": 0.0}}

def _reconstruir(op):
    """Abre o molde encaixado (trabalho.blend), reconstroi os fios e gera cards + touca.
    Salva resultado.blend e a previa cabelo.glb."""
    import numpy as np
    import reconstruir as R, cards as K
    op = {**PADRAO, **(op or {})}
    bpy.ops.wm.open_mainfile(filepath=os.path.join(DADOS, "trabalho.blend"))
    molde = bpy.data.objects["cabelo"]; cabeca = bpy.data.objects["ped_cabeca"]; corpo = bpy.data.objects["ped_corpo"]
    a = op["ajuste"]; c = P.CRANIO
    M = (Matrix.Translation(Vector((a.get("x", 0), a.get("y", 0), a.get("z", 0))) + c)
         @ Matrix.Rotation(math.radians(a.get("rz", 0)), 4, 'Z')
         @ Matrix.Scale(a.get("s", 1.0), 4) @ Matrix.Translation(-c))
    molde.data.transform(M)
    G = P.mapa_distancia([corpo, cabeca], os.path.join(DADOS, "mapa_corpo.npy"))
    P.log("Lendo o penteado do molde...", 0.3)
    g, occ, T = R.campo_do_molde(molde)
    P.log("Crescendo os fios...", 0.45)
    guias = R.reconstruir(molde, cabeca, G, comprimento=float(op["comprimento"]), lado=op["lado"])
    P.log("Gerando os hair cards e a textura...", 0.65)
    rgba = K.atlas_desenhado(int(op["textura"]), ondas=float(op["ondas"]))
    img = K.imagem_blender(rgba, "atlas_fios", os.path.join(DADOS, "atlas_fios.png"))
    n_cards = max(150, int(int(op["tris"]) / 32 * 1.25))
    cards = K.construir_cards(guias, G, cabeca, n_cards=n_cards, ondas=float(op["ondas"]),
                              volume=float(op["volume"]), nome="cabelo_cards")
    cards.data.materials.append(K.material_cards(img))
    touca = K.touca(cabeca, G, g, occ, nome="cabelo_touca")
    touca.data.materials.append(K.material_touca())
    bpy.data.objects.remove(molde)
    P.exportar_glb([cards, touca], os.path.join(DADOS, "cabelo.glb"), formato_img='AUTO')
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(DADOS, "resultado.blend"), compress=True)
    tris = P.contar_tris(cards) + P.contar_tris(touca)
    sessao.update(params=op, tris=tris, versao_cabelo=sessao.get("versao_cabelo", 0) + 1)
    P.log(f"Pronto! {tris:,} triangulos (cards + touca).".replace(",", "."), 1.0)
    return cards, touca

@tarefa
def t_reconstruir(op):
    if not sessao["fonte"]:
        raise RuntimeError("Abra um modelo primeiro.")
    _reconstruir(op)

@tarefa
def t_exportar(op):
    """Reconstroi com os parametros atuais e grava .blend/.fbx/.glb + textura em exportados/<nome>."""
    if not sessao["fonte"]:
        raise RuntimeError("Abra um modelo primeiro.")
    cards, touca = _reconstruir(op)
    nome = "".join(ch for ch in (op.get("nome") or "cabelo") if ch.isalnum() or ch in "_-").lower() or "cabelo"
    pasta = os.path.join(SAIDA, nome)
    os.makedirs(pasta, exist_ok=True)
    for o in list(bpy.data.objects):
        if o not in (cards, touca):
            bpy.data.objects.remove(o)
    cards.name = nome; touca.name = nome + "_touca"
    img = bpy.data.images["atlas_fios"]
    img.unpack(method='REMOVE') if img.packed_file else None
    img.filepath_raw = os.path.join(pasta, nome + "_fios.png"); img.file_format = 'PNG'; img.save()
    img.pack()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(pasta, nome + ".blend"), compress=True)
    P.exportar_glb([cards, touca], os.path.join(pasta, nome + ".glb"), formato_img='AUTO')
    for o in bpy.data.objects:
        o.select_set(o in (cards, touca))
    bpy.ops.export_scene.fbx(filepath=os.path.join(pasta, nome + ".fbx"), use_selection=True, path_mode='COPY')
    p = sessao.get("params", {})
    info = {"nome": nome, "triangulos": sessao.get("tris"), "cards": int(cards.get("n_cards", 0)),
            "textura": os.path.basename(img.filepath_raw), "tingivel": True,
            "penteado": {k: p.get(k) for k in ("comprimento", "lado", "ondas", "volume")},
            "balanco": op.get("balanco"), "grupos_de_vertice": [g.name for g in cards.vertex_groups]}
    with open(os.path.join(pasta, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    P.log(f"Exportado em: {pasta}", 1.0)
    sessao["ultima_exportacao"] = pasta

# ------------------------------------------------------------------ Meshy (experimental)
MESHY = "https://api.meshy.ai/openapi/v1/image-to-3d"

def _meshy_req(url, chave, corpo=None):
    req = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo else None,
                                 headers={"Authorization": "Bearer " + chave, "Content-Type": "application/json"},
                                 method="POST" if corpo else "GET")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())

@tarefa
def t_meshy(imagem_dataurl, poligonos):
    chave = ler_config().get("meshy_chave")
    if not chave:
        raise RuntimeError("Coloque sua chave da API do Meshy em Configuracoes.")
    P.log("Enviando imagem para o Meshy...", 0.05)
    r = _meshy_req(MESHY, chave, {"image_url": imagem_dataurl, "enable_pbr": False, "should_texture": True,
                                  "should_remesh": True, "topology": "triangle", "target_polycount": int(poligonos)})
    tid = r.get("result")
    if not tid:
        raise RuntimeError(f"Resposta inesperada do Meshy: {r}")
    while True:
        time.sleep(5)
        t = _meshy_req(f"{MESHY}/{tid}", chave)
        st = t.get("status"); pr = t.get("progress", 0)
        P.log(f"Meshy: {st} {pr}%", 0.05 + 0.5 * pr / 100)
        if st == "SUCCEEDED":
            url = t["model_urls"]["glb"]; break
        if st in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"Meshy terminou com status {st}: {t.get('task_error')}")
    destino = os.path.join(DADOS, f"meshy_{tid}.glb")
    urllib.request.urlretrieve(url, destino)
    P.log("Modelo do Meshy baixado.", 0.6)
    _abrir_direto(destino, f"meshy_{tid}")

def _abrir_direto(caminho, nome):
    """Importa o GLB, encaixa na cabeca do ped (vira o 'molde') e reconstroi o cabelo."""
    garantir_ped()
    P.limpar_cena()
    cabeca = P.carregar_ped(DADOS)
    cab = P.importar_glb(caminho)
    P.reduzir(cab, 150000, 0.2)
    s, tx, ty, tz, folga = P.encaixar(cab, cabeca)
    P.aplicar_transformacao(cab, s, tx, ty, tz)
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)             # o molde so precisa da forma
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(DADOS, "trabalho.blend"), compress=True)
    sessao.update(fonte=caminho, nome=nome, auto={"escala": s, "folga_mm": folga})
    _reconstruir(sessao.get("params") or {})

# ------------------------------------------------------------------ HTTP
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=WEB, **k)

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(b)

    def _corpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        if self.path.startswith("/api/estado"):
            c = ler_config()
            return self._json({**P.estado, "log": P.estado["log"][-60:], "sessao": sessao,
                               "tem_ped": os.path.exists(os.path.join(DADOS, "ped.glb")),
                               "config": {"provador_blend": c.get("provador_blend", ""),
                                          "tem_chave_meshy": bool(c.get("meshy_chave"))}})
        if self.path.startswith("/dados/"):
            nome = os.path.basename(self.path.split("?")[0])
            p = os.path.join(DADOS, nome)
            if not os.path.isfile(p):
                return self.send_error(404)
            with open(p, "rb") as f:
                b = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "model/gltf-binary")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers(); self.wfile.write(b); return
        return super().do_GET()

    def do_POST(self):
        if P.estado["ocupado"] and self.path != "/api/config":
            return self._json({"erro": "Ainda processando a tarefa anterior."}, 409)
        if self.path == "/api/config":
            c = ler_config(); novo = json.loads(self._corpo() or b"{}")
            for k in ("provador_blend", "meshy_chave"):
                if novo.get(k):
                    c[k] = novo[k].strip().strip('"')
            salvar_config(c)
            if novo.get("provador_blend"):
                tarefas.put((t_preparar_ped, ()))
            return self._json({"ok": True})
        if self.path.startswith("/api/abrir"):
            nome = self.headers.get("X-Nome", "modelo.glb")
            destino = os.path.join(DADOS, "entrada.glb")
            n = int(self.headers.get("Content-Length") or 0)
            with open(destino, "wb") as f:
                while n > 0:
                    pedaco = self.rfile.read(min(n, 1 << 20))
                    if not pedaco: break
                    f.write(pedaco); n -= len(pedaco)
            P.estado["ocupado"] = True
            tarefas.put((t_abrir, (destino, nome)))
            return self._json({"ok": True})
        if self.path == "/api/reconstruir":
            op = json.loads(self._corpo() or b"{}")
            P.estado["ocupado"] = True
            tarefas.put((t_reconstruir, (op,)))
            return self._json({"ok": True})
        if self.path == "/api/exportar":
            op = json.loads(self._corpo() or b"{}")
            P.estado["ocupado"] = True
            tarefas.put((t_exportar, (op,)))
            return self._json({"ok": True})
        if self.path == "/api/meshy":
            op = json.loads(self._corpo() or b"{}")
            P.estado["ocupado"] = True
            tarefas.put((t_meshy, (op["imagem"], op.get("poligonos", 30000))))
            return self._json({"ok": True})
        if self.path == "/api/abrir_pasta":
            pasta = sessao.get("ultima_exportacao") or SAIDA
            if os.name == "nt":
                os.startfile(pasta)
            return self._json({"ok": True, "pasta": pasta})
        return self._json({"erro": "rota desconhecida"}, 404)

def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORTA), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"\n  Provador de Cabelo FiveM rodando em http://localhost:{PORTA}\n  (feche esta janela para encerrar)\n", flush=True)
    if os.path.exists(os.path.join(DADOS, "ped.glb")) is False and ler_config().get("provador_blend"):
        tarefas.put((t_preparar_ped, ()))
    while True:
        try:
            fn, a = tarefas.get(timeout=0.5)
        except queue.Empty:
            continue
        fn(*a)

main()
