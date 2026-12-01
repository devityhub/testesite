import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];

// Blender (Z para cima, frente = -Y)  ->  three.js (Y para cima, frente = +Z)
const b2t = (x, y, z) => new THREE.Vector3(x, z, -y);
const CRANIO = b2t(0.0, -0.012, 0.70);
const PIVO = b2t(0.0, 0.029, 0.532);

// ------------------------------------------------------------------ cena
const vp = $("#viewport");
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
vp.prepend(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x3a3a3a);
const camera = new THREE.PerspectiveCamera(28, 1, 0.01, 50);
const orbit = new OrbitControls(camera, renderer.domElement);
orbit.target.set(0, 0.64, 0);
orbit.enableDamping = true;

scene.add(new THREE.HemisphereLight(0xffffff, 0x404040, 1.6));
const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(-1.2, 2, 1.8); scene.add(key);
const rim = new THREE.DirectionalLight(0xbfd8ff, 1.4); rim.position.set(0.8, 1.6, -2); scene.add(rim);
const grid = new THREE.GridHelper(2, 20, 0x555555, 0x444444); grid.position.y = 0.3; scene.add(grid);

// hierarquia: corpo fixo; cabeca + cabelo giram no pescoco (para o teste de balanco)
const corpo = new THREE.Group(); scene.add(corpo);
const pivoCabeca = new THREE.Group(); pivoCabeca.position.copy(PIVO); pivoCabeca.rotation.order = "YXZ"; scene.add(pivoCabeca);
const offCabeca = new THREE.Group(); offCabeca.position.copy(PIVO).negate(); pivoCabeca.add(offCabeca);
const ajuste = new THREE.Group(); ajuste.position.copy(CRANIO); offCabeca.add(ajuste);   // escala/posicao/giro do cabelo
const offCabelo = new THREE.Group(); offCabelo.position.copy(CRANIO).negate(); ajuste.add(offCabelo);
const pedGrupo = new THREE.Group(); offCabeca.add(pedGrupo);

const tc = new TransformControls(camera, renderer.domElement);
tc.setSize(0.8);
tc.addEventListener("dragging-changed", (e) => (orbit.enabled = !e.value));
tc.addEventListener("objectChange", () => {
  if (tc.getMode() === "scale") { const s = ajuste.scale.x; ajuste.scale.set(s, s, s); }
  if (tc.getMode() === "rotate") { ajuste.rotation.x = 0; ajuste.rotation.z = 0; }
  slidersDoObjeto();
});
scene.add(tc);

function resize() {
  const r = vp.getBoundingClientRect();
  renderer.setSize(r.width, r.height, false);
  camera.aspect = r.width / Math.max(1, r.height);
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(vp);

// ------------------------------------------------------------------ shader de balanco
const U = {
  uDelta: { value: new THREE.Matrix4() },
  uShowW: { value: 0 },
  uRemap: { value: new THREE.Vector2(0, 1) },
};
function shaderBalanco(mat) {
  mat.vertexColors = false;
  mat.side = THREE.DoubleSide;
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader
      .replace("#include <common>", `#include <common>
        attribute vec4 swingW; uniform mat4 uDelta; uniform vec2 uRemap; varying float vW;`)
      .replace("#include <project_vertex>", `
        float w = clamp((swingW.r - uRemap.x) / max(uRemap.y - uRemap.x, 1e-4), 0.0, 1.0);
        w = w * w * (3.0 - 2.0 * w); vW = w;
        vec4 wp = modelMatrix * vec4(transformed, 1.0);
        wp = mix(wp, uDelta * wp, w);
        vec4 mvPosition = viewMatrix * wp;
        gl_Position = projectionMatrix * mvPosition;`);
    sh.fragmentShader = sh.fragmentShader
      .replace("#include <common>", `#include <common>
        uniform float uShowW; varying float vW;
        vec3 heat(float t){ return t < .33 ? mix(vec3(.16,.36,.84), vec3(.15,.76,.5), t/.33)
          : t < .66 ? mix(vec3(.15,.76,.5), vec3(.95,.77,.06), (t-.33)/.33) : mix(vec3(.95,.77,.06), vec3(.9,.3,.24), (t-.66)/.34); }`)
      .replace("#include <dithering_fragment>", `#include <dithering_fragment>
        if (uShowW > 0.5) gl_FragColor.rgb = heat(vW);`);
  };
  mat.customProgramCacheKey = () => "balanco";
  mat.needsUpdate = true;
}

// ------------------------------------------------------------------ carregar modelos
const loader = new GLTFLoader();
let pedCarregado = false, cabeloObj = null, versaoCabelo = -1, trisCabelo = 0;

async function carregarPed() {
  const g = await loader.loadAsync("/dados/ped.glb?" + Date.now());
  g.scene.traverse((o) => {
    if (!o.isMesh) return;
    o.material = new THREE.MeshStandardMaterial({ color: 0xc9a796, roughness: 0.6 });
  });
  const cab = g.scene.getObjectByName("ped_cabeca");
  const cor = g.scene.getObjectByName("ped_corpo");
  if (cab) pedGrupo.add(cab);
  if (cor) corpo.add(cor);
  pedCarregado = true;
  vista("34");
}

async function carregarCabelo() {
  const g = await loader.loadAsync("/dados/cabelo.glb?" + Date.now());
  if (cabeloObj) offCabelo.remove(cabeloObj);
  cabeloObj = g.scene;
  matsCabelo = [];
  trisCabelo = 0;
  cabeloObj.traverse((o) => {
    if (!o.isMesh) return;
    const geo = o.geometry;
    const cor = geo.getAttribute("color");
    if (cor) geo.setAttribute("swingW", cor);
    else geo.setAttribute("swingW", new THREE.Float32BufferAttribute(new Float32Array(geo.attributes.position.count * 4), 4));
    trisCabelo += (geo.index ? geo.index.count : geo.attributes.position.count) / 3;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    mats.forEach((m) => {
      const touca = /touca/i.test(m.name);
      m.transparent = false;
      m.alphaTest = touca ? 0 : 0.3;
      m.alphaToCoverage = !touca;          // bordas suaves dos fios (usa o antisserrilhamento)
      m.userData.touca = touca;
      m.roughness = touca ? 0.8 : 0.55;
      shaderBalanco(m);
      matsCabelo.push(m);
    });
  });
  offCabelo.add(cabeloObj);
  $("#vazio").hidden = true;
  $("#st-tris").textContent = `${Math.round(trisCabelo).toLocaleString("pt-BR")} triângulos`;
  aplicado = lerAjuste();            // a previa ja vem com este encaixe
  objetoDosSliders();
  pintar(corAtual);
}

// ------------------------------------------------------------------ cor da previa (a textura e cinza)
let matsCabelo = [], corAtual = "#3b2417";
function pintar(hex) {
  corAtual = hex;
  const c = new THREE.Color(hex);
  // a textura cinza escurece a cor; compensa para a cor escolhida aparecer fiel
  matsCabelo.forEach((m) => m.color.copy(c).multiplyScalar(m.userData.touca ? 1.5 : 1.6));
  $$("#cores button").forEach((b) => b.classList.toggle("ativo", b.dataset.c === hex));
  $("#cor-livre").value = hex;
}
$$("#cores button").forEach((b) => (b.onclick = () => pintar(b.dataset.c)));
$("#cor-livre").oninput = (e) => pintar(e.target.value);

// ------------------------------------------------------------------ penteado
let lado = "frente";
$$("#seg-lado button").forEach((b) => (b.onclick = () => {
  lado = b.dataset.v; $$("#seg-lado button").forEach((x) => x.classList.toggle("ativo", x === b));
}));
[["#p-comp", "#o-comp", (v) => v + "%"], ["#p-ondas", "#o-ondas", (v) => v], ["#p-vol", "#o-vol", (v) => v]].forEach(([i, o, f]) =>
  ($(i).oninput = (e) => ($(o).textContent = f(e.target.value))));
function paramsPenteado() {
  return { comprimento: +$("#p-comp").value / 100, lado, ondas: +$("#p-ondas").value / 100, volume: +$("#p-vol").value / 100,
    tris: +$("#e-tris").value, textura: +$("#e-tex").value, ajuste: lerAjuste() };
}
async function reconstruir() {
  if (!cabeloObj) { alert("Abra um modelo primeiro."); return; }
  try { await api("/api/reconstruir", JSON.stringify(paramsPenteado()), { "Content-Type": "application/json" }); }
  catch (e) { alert(e.message); }
}
$("#btn-reconstruir").onclick = reconstruir;

// ------------------------------------------------------------------ ajuste manual
const sl = { s: $("#a-s"), x: $("#a-x"), y: $("#a-y"), z: $("#a-z"), rz: $("#a-rz") };
function lerAjuste() {
  return { s: +sl.s.value / 100, x: +sl.x.value / 1000, y: +sl.y.value / 1000, z: +sl.z.value / 1000, rz: +sl.rz.value };
}
let aplicado = { s: 1, x: 0, y: 0, z: 0, rz: 0 };
function objetoDosSliders() {
  // a previa ja tem o encaixe 'aplicado'; mostra so a diferenca
  const a = lerAjuste();
  ajuste.scale.setScalar(a.s / aplicado.s);
  ajuste.position.copy(CRANIO).add(b2t(a.x - aplicado.x, a.y - aplicado.y, a.z - aplicado.z));
  ajuste.rotation.set(0, THREE.MathUtils.degToRad(a.rz - aplicado.rz), 0);
  rotulos();
}
function slidersDoObjeto() {
  const d = ajuste.position.clone().sub(CRANIO);       // three -> blender: x=x, y=-z, z=y
  sl.s.value = (ajuste.scale.x * aplicado.s * 100).toFixed(1);
  sl.x.value = ((d.x + aplicado.x) * 1000).toFixed(1);
  sl.y.value = ((-d.z + aplicado.y) * 1000).toFixed(1);
  sl.z.value = ((d.y + aplicado.z) * 1000).toFixed(1);
  sl.rz.value = (THREE.MathUtils.radToDeg(ajuste.rotation.y) + aplicado.rz).toFixed(1);
  rotulos();
}
function rotulos() {
  const a = lerAjuste();
  $("#o-s").textContent = `${(a.s * 100).toFixed(1)}%`;
  $("#o-x").textContent = `${(a.x * 1000).toFixed(1)} mm`;
  $("#o-y").textContent = `${(a.y * 1000).toFixed(1)} mm`;
  $("#o-z").textContent = `${(a.z * 1000).toFixed(1)} mm`;
  $("#o-rz").textContent = `${a.rz.toFixed(1)}°`;
}
function resetAjuste() { Object.entries({ s: 100, x: 0, y: 0, z: 0, rz: 0 }).forEach(([k, v]) => (sl[k].value = v)); objetoDosSliders(); }
Object.values(sl).forEach((i) => i.addEventListener("input", objetoDosSliders));
$("#btn-reset").onclick = resetAjuste;
$("#btn-aplicar").onclick = () => reconstruir();

// ------------------------------------------------------------------ balanco
const PRESETS = {
  nenhum:   { k: 0, c: 0, remap: [2, 3] },
  pouco:    { k: 160, c: 22, remap: [0.45, 1] },
  medio:    { k: 55, c: 7, remap: [0, 1] },
  bastante: { k: 22, c: 2.6, remap: [0, 0.6] },
};
let balanco = "medio";
function setBalanco(v) {
  balanco = v;
  $$("#seg-balanco button").forEach((b) => b.classList.toggle("ativo", b.dataset.v === v));
  U.uRemap.value.set(...PRESETS[v].remap);
}
$$("#seg-balanco button").forEach((b) => (b.onclick = () => setBalanco(b.dataset.v)));
setBalanco("medio");

// roteiro do teste: vira para um lado, para o outro, acena e para (para ver o cabelo assentar)
const ROTEIRO = [[0, 0, 0], [0.35, 38, 0], [1.25, -38, 0], [2.15, 38, 0], [2.9, 0, 0], [3.4, 0, 16], [3.9, 0, -6], [4.3, 0, 0], [7, 0, 0]];
let teste = null; // {t, lag:{y,p,vy,vp}}
function cabecaEm(t) {
  for (let i = 0; i < ROTEIRO.length - 1; i++) {
    const [t0, y0, p0] = ROTEIRO[i], [t1, y1, p1] = ROTEIRO[i + 1];
    if (t <= t1) { let u = (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u); return [y0 + (y1 - y0) * u, p0 + (p1 - p0) * u]; }
  }
  return [0, 0];
}
function testar() {
  if (!cabeloObj) return;
  teste = { t: 0, y: 0, p: 0, vy: 0, vp: 0 };
  $("#btn-testar").textContent = "■ Parar";
}
function pararTeste() {
  teste = null; pivoCabeca.rotation.set(0, 0, 0); U.uDelta.value.identity();
  $("#btn-testar").textContent = "▶ Testar movimento";
}
$("#btn-testar").onclick = () => (teste ? pararTeste() : testar());

const _m = new THREE.Matrix4(), _r = new THREE.Matrix4(), _ri = new THREE.Matrix4(), _e = new THREE.Euler(0, 0, 0, "YXZ");
function passoTeste(dt) {
  if (!teste) return;
  teste.t += dt;
  const [hy, hp] = cabecaEm(teste.t);
  const P = PRESETS[balanco];
  // mola amortecida: o cabelo "atrasa" em relacao a cabeca
  const sub = 4, h = dt / sub;
  for (let i = 0; i < sub; i++) {
    if (P.k === 0) { teste.y = hy; teste.p = hp; break; }
    const ay = P.k * (hy - teste.y) - P.c * teste.vy, ap = P.k * (hp - teste.p) - P.c * teste.vp;
    teste.vy += ay * h; teste.vp += ap * h; teste.y += teste.vy * h; teste.p += teste.vp * h;
  }
  const d2r = THREE.MathUtils.degToRad;
  pivoCabeca.rotation.set(d2r(hp), d2r(hy), 0);
  // uDelta = T(pivo) * R(atrasado) * R(cabeca)^-1 * T(-pivo)
  _r.makeRotationFromEuler(_e.set(d2r(teste.p), d2r(teste.y), 0, "YXZ"));
  _ri.makeRotationFromEuler(_e.set(d2r(hp), d2r(hy), 0, "YXZ")).invert();
  U.uDelta.value.makeTranslation(PIVO.x, PIVO.y, PIVO.z).multiply(_r).multiply(_ri)
    .multiply(_m.makeTranslation(-PIVO.x, -PIVO.y, -PIVO.z));
  if (teste.t > ROTEIRO[ROTEIRO.length - 1][0]) pararTeste();
}

function setPesos(on) {
  U.uShowW.value = on ? 1 : 0;
  $("#c-pesos").checked = on;
  $("#legenda-pesos").hidden = !on;
  $$('.tool[data-tool="pesos"]').forEach((b) => b.classList.toggle("ativo", on));
}
$("#c-pesos").onchange = (e) => setPesos(e.target.checked);

// ------------------------------------------------------------------ vistas
const VISTAS = { frente: [0, 0, 1, "Frente"], tras: [0, 0, -1, "Trás"], lado: [1, 0, 0, "Lado"], "34": [0.72, 0.08, 0.72, "3/4"] };
function vista(v) {
  const [x, y, z, nome] = VISTAS[v];
  orbit.target.set(0, 0.64, 0);
  camera.position.set(x, y, z).normalize().multiplyScalar(1.25).add(orbit.target);
  $("#vista-rotulo").textContent = nome;
}

// ------------------------------------------------------------------ ferramentas
const OPT = {
  camera: "Girar câmera: arraste com o botão esquerdo · roda do mouse = zoom · botão direito = mover",
  mover: "Mover cabelo: arraste as setas. Os valores aparecem no painel Encaixe.",
  escala: "Escalar cabelo: arraste qualquer alça (a escala é sempre proporcional).",
  girar: "Girar cabelo: arraste o anel verde (giro em volta da cabeça).",
};
function ferramenta(t) {
  if (t === "balanco") { teste ? pararTeste() : testar(); return; }
  if (t === "pesos") { setPesos(U.uShowW.value < 0.5); return; }
  $$(".tool").forEach((b) => b.dataset.tool !== "pesos" && b.classList.toggle("ativo", b.dataset.tool === t));
  $("#opt-texto").textContent = OPT[t];
  if (t === "camera" || !cabeloObj) { tc.detach(); return; }
  tc.attach(ajuste);
  tc.setMode({ mover: "translate", escala: "scale", girar: "rotate" }[t]);
  tc.showX = tc.showZ = t !== "girar";
  tc.showY = true;
}
$$(".tool").forEach((b) => (b.onclick = () => ferramenta(b.dataset.tool)));

// ------------------------------------------------------------------ camadas
$$(".olho").forEach((b) => (b.onclick = () => {
  const alvo = b.dataset.camada === "ped" ? [pedGrupo, corpo] : [offCabelo];
  const vis = !alvo[0].visible; alvo.forEach((o) => (o.visible = vis));
  b.classList.toggle("off", !vis);
}));

// ------------------------------------------------------------------ servidor
async function api(rota, corpo, headers = {}) {
  const r = await fetch(rota, { method: "POST", body: corpo, headers });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.erro || r.statusText);
  return j;
}
async function abrirArquivo(f) {
  if (!f) return;
  if (!/\.glb$/i.test(f.name)) { alert("Use um arquivo .glb (no Meshy: Download → GLB)."); return; }
  $("#titulo-doc").textContent = f.name;
  $("#e-nome").value = f.name.replace(/\.glb$/i, "").replace(/[^a-z0-9_-]+/gi, "_").toLowerCase().slice(0, 40);
  try { await api("/api/abrir", f, { "X-Nome": encodeURIComponent(f.name) }); } catch (e) { alert(e.message); }
}
$("#arquivo").onchange = (e) => abrirArquivo(e.target.files[0]);

async function exportar() {
  if (!cabeloObj) { alert("Abra um modelo primeiro."); return; }
  try {
    await api("/api/exportar", JSON.stringify({ ...paramsPenteado(), nome: $("#e-nome").value, balanco }),
      { "Content-Type": "application/json" });
  } catch (e) { alert(e.message); }
}
$("#btn-exportar").onclick = exportar;
$("#e-tris").oninput = (e) => ($("#o-tris").textContent = (+e.target.value).toLocaleString("pt-BR"));

// configuracoes
async function abrirConfig() {
  const st = await (await fetch("/api/estado")).json();
  $("#cfg-prov").value = st.config.provador_blend || "";
  $("#cfg-chave").value = "";
  $("#cfg-chave-status").textContent = st.config.tem_chave_meshy ? "Já existe uma chave salva (deixe vazio para manter)." : "Nenhuma chave salva.";
  $("#dlg-config").showModal();
}
$("#cfg-salvar").onclick = () => api("/api/config", JSON.stringify({ provador_blend: $("#cfg-prov").value, meshy_chave: $("#cfg-chave").value }),
  { "Content-Type": "application/json" }).catch((e) => alert(e.message));

// meshy
let mzImagem = null;
$("#mz-img").onchange = (e) => {
  const f = e.target.files[0]; if (!f) return;
  const rd = new FileReader();
  rd.onload = () => { mzImagem = rd.result; $("#mz-prev").src = mzImagem; $("#mz-prev").hidden = false; };
  rd.readAsDataURL(f);
};
$("#mz-poli").oninput = (e) => ($("#o-mzp").textContent = (+e.target.value).toLocaleString("pt-BR"));
$("#mz-gerar").onclick = () => {
  if (!mzImagem) { alert("Escolha uma imagem."); return; }
  $("#titulo-doc").textContent = "Gerando no Meshy…";
  api("/api/meshy", JSON.stringify({ imagem: mzImagem, poligonos: +$("#mz-poli").value }), { "Content-Type": "application/json" })
    .catch((e) => alert(e.message));
};

// menus
const ACOES = {
  abrir: () => $("#arquivo").click(), meshy: () => $("#dlg-meshy").showModal(), exportar, config: abrirConfig,
  pasta: () => api("/api/abrir_pasta", "{}").then((j) => logLocal("Pasta: " + j.pasta)).catch(() => {}),
  "vista-frente": () => vista("frente"), "vista-tras": () => vista("tras"), "vista-lado": () => vista("lado"), "vista-34": () => vista("34"),
  "toggle-pesos": () => setPesos(U.uShowW.value < 0.5), "toggle-corpo": () => $('.olho[data-camada="ped"]').click(),
  ajuda: () => $("#dlg-ajuda").showModal(),
};
$$(".menu").forEach((m) => m.addEventListener("click", (e) => {
  const aberto = m.classList.contains("aberto");
  $$(".menu").forEach((x) => x.classList.remove("aberto"));
  if (!aberto && !e.target.closest(".dropdown")) m.classList.add("aberto");
}));
$$(".menu").forEach((m) => m.addEventListener("mouseenter", () => {
  if ($$(".menu.aberto").length) { $$(".menu").forEach((x) => x.classList.remove("aberto")); m.classList.add("aberto"); }
}));
document.addEventListener("click", (e) => {
  const a = e.target.closest("[data-acao]");
  if (a) { e.preventDefault(); $$(".menu").forEach((x) => x.classList.remove("aberto")); ACOES[a.dataset.acao]?.(); return; }
  if (!e.target.closest(".menu")) $$(".menu").forEach((x) => x.classList.remove("aberto"));
});
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, select") || document.querySelector("dialog[open]")) return;
  const k = e.key.toLowerCase();
  if (e.ctrlKey && k === "o") { e.preventDefault(); ACOES.abrir(); }
  else if (e.ctrlKey && k === "e") { e.preventDefault(); exportar(); }
  else if (!e.ctrlKey) ({ 1: () => vista("frente"), 2: () => vista("tras"), 3: () => vista("lado"), 4: () => vista("34"),
    v: () => ferramenta("camera"), m: () => ferramenta("mover"), s: () => ferramenta("escala"), r: () => ferramenta("girar"),
    b: () => ferramenta("balanco"), p: () => ferramenta("pesos") })[k]?.();
});

// arrastar e soltar
vp.addEventListener("dragover", (e) => { e.preventDefault(); vp.classList.add("drop"); });
vp.addEventListener("dragleave", () => vp.classList.remove("drop"));
vp.addEventListener("drop", (e) => { e.preventDefault(); vp.classList.remove("drop"); abrirArquivo(e.dataTransfer.files[0]); });

// status
const logEl = $("#painel-log");
$("#st-log").onclick = () => (logEl.hidden = !logEl.hidden);
let ultimoLog = [];
function logLocal(m) { ultimoLog.push(m); logEl.textContent = ultimoLog.join("\n"); }
let configPedida = false;
async function sondar() {
  try {
    const st = await (await fetch("/api/estado")).json();
    const nomes = { pronto: "Pronto", erro: "Erro", t_abrir: "Processando modelo", t_reconstruir: "Reconstruindo", t_exportar: "Exportando", t_meshy: "Meshy", t_preparar_ped: "Preparando ped" };
    $("#st-etapa").textContent = st.ocupado ? (nomes[st.etapa] || "Processando") : (st.erro ? "Erro" : "Pronto");
    $("#st-etapa").classList.toggle("erro", !!st.erro);
    $("#st-barra i").style.width = `${Math.round((st.ocupado ? st.progresso : 1) * 100)}%`;
    const ult = st.log[st.log.length - 1] || "";
    $("#st-log").textContent = ult.replace(/^\S+ /, "");
    $("#st-log").classList.toggle("erro", !!st.erro);
    ultimoLog = st.log; logEl.textContent = st.log.join("\n");
    ["#btn-exportar", "#btn-reconstruir", "#btn-aplicar"].forEach((b) => ($(b).disabled = st.ocupado));
    if (!st.tem_ped && !st.ocupado && !configPedida) { configPedida = true; abrirConfig(); }
    if (st.tem_ped && !pedCarregado) await carregarPed();
    const s = st.sessao || {};
    if (!st.ocupado && s.versao_cabelo && s.versao_cabelo !== versaoCabelo) {
      versaoCabelo = s.versao_cabelo;
      await carregarCabelo();
      if (s.auto) $("#info-encaixe").innerHTML = `Encaixe automático: escala <b>${(s.auto.escala * 100).toFixed(1)}%</b> do original, folga média <b>${s.auto.folga_mm.toFixed(1)} mm</b> até a pele.`;
      if (s.nome) $("#titulo-doc").textContent = decodeURIComponent(s.nome);
    }
  } catch (e) {
    $("#st-etapa").textContent = "Sem conexão";
    $("#st-log").textContent = "O servidor (janela preta do Blender) está aberto?";
  }
  setTimeout(sondar, 700);
}

// ------------------------------------------------------------------ loop
const relogio = new THREE.Clock();
function loop() {
  const dt = Math.min(relogio.getDelta(), 1 / 20);
  passoTeste(dt);
  orbit.update();
  renderer.render(scene, camera);
  requestAnimationFrame(loop);
}
resize(); vista("34"); rotulos(); loop(); sondar();
