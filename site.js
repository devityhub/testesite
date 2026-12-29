document.body.dataset.home = '1';
// fundo: o mesmo mundo de pontos com chuva de códigos do Início do Roblox UGC
const homeBg = (() => {
  const cv = document.getElementById('bg'), g = cv.getContext('2d'), still = matchMedia('(prefers-reduced-motion: reduce)');
  const GLY = '01{}[]<>/=+*#$_;:xyzuv'.split(''), FONT = '500 12px "JetBrains Mono",ui-monospace,"Cascadia Mono",Consolas,monospace', STEP = 22;
  // contornos aproximados dos continentes (longitude, latitude): o bastante para o mundo ser reconhecido em pontos
  const LAND = [
    [[-168, 66], [-140, 70], [-110, 72], [-85, 70], [-75, 62], [-60, 52], [-66, 45], [-75, 38], [-81, 30], [-82, 25], [-90, 29], [-97, 26], [-97, 20], [-90, 18], [-83, 10], [-78, 8], [-85, 12], [-95, 16], [-105, 20], [-110, 24], [-117, 32], [-124, 40], [-124, 48], [-135, 58], [-150, 60], [-165, 60]],
    [[-78, 8], [-62, 10], [-50, 0], [-35, -6], [-39, -15], [-48, -26], [-58, -38], [-66, -46], [-70, -54], [-74, -48], [-72, -30], [-70, -18], [-80, -5]],
    [[-17, 21], [-10, 30], [0, 36], [11, 37], [25, 32], [33, 31], [43, 12], [51, 11], [41, -2], [40, -15], [35, -24], [27, -34], [19, -34], [12, -18], [9, -2], [8, 4], [-8, 5], [-17, 12]],
    [[-9, 37], [-9, 43], [-1, 44], [-4, 48], [3, 51], [8, 54], [11, 58], [5, 60], [12, 66], [25, 71], [40, 68], [60, 68], [60, 55], [50, 45], [40, 42], [28, 41], [23, 37], [15, 40], [12, 44], [3, 42], [-5, 36]],
    [[60, 68], [75, 73], [105, 77], [140, 73], [170, 69], [180, 66], [170, 60], [160, 53], [142, 54], [135, 43], [128, 38], [122, 31], [120, 23], [109, 20], [105, 10], [100, 13], [98, 8], [94, 17], [89, 22], [80, 15], [78, 8], [73, 18], [67, 25], [57, 26], [52, 16], [43, 13], [35, 28], [36, 36], [28, 41], [40, 42], [50, 45], [60, 55]],
    [[114, -22], [122, -17], [131, -12], [137, -16], [142, -11], [146, -19], [153, -27], [150, -37], [141, -38], [131, -32], [116, -34]],
    [[-52, 62], [-42, 60], [-22, 70], [-20, 80], [-40, 83], [-60, 81], [-70, 77], [-55, 70]],
    [[-6, 50], [1, 51], [0, 55], [-3, 58], [-6, 57], [-4, 53]], [[131, 32], [136, 34], [141, 36], [142, 43], [140, 43], [137, 37]], [[44, -25], [47, -16], [50, -15], [49, -24]],
    [[96, 4], [104, -2], [106, -6], [115, -8], [118, -3], [117, 5], [110, 2], [102, 2]], [[166, -46], [172, -41], [178, -38], [174, -42], [169, -47]], [[120, 18], [122, 13], [126, 7], [125, 12]],
  ];
  const inPoly = (poly, x, y) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const xi = poly[i][0], yi = poly[i][1], xj = poly[j][0], yj = poly[j][1]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
  const land = [], sea = [], lines = [];
  for (let i = 0, N = 12000; i < N; i++) { // pontos espalhados por igual na esfera; os que caem em terra ficam, do mar fica um em cada sete
    const y = 1 - (i + 0.5) / (N / 2), r = Math.sqrt(Math.max(0, 1 - y * y)), a = i * 2.399963, x = Math.sin(a) * r, z = Math.cos(a) * r;
    const lat = Math.asin(y) * 57.29578, lon = Math.atan2(x, z) * 57.29578;
    if (lat < -72 || LAND.some((pl) => inPoly(pl, lon, lat))) land.push(x, y, z); else if (i % 10 === 0) sea.push(x, y, z);
  }
  for (let k = -2; k <= 2; k++) { const la = k * 0.5236, ln = []; for (let i = 0; i <= 72; i++) { const a = i / 72 * 6.28319; ln.push(Math.sin(a) * Math.cos(la), Math.sin(la), Math.cos(a) * Math.cos(la)); } lines.push(ln); } // paralelos
  for (let k = 0; k < 6; k++) { const lo = k * 0.5236, ln = []; for (let i = 0; i <= 72; i++) { const a = i / 72 * 6.28319; ln.push(Math.sin(lo) * Math.cos(a), Math.sin(a), Math.cos(lo) * Math.cos(a)); } lines.push(ln); } // meridianos
  let raf = 0, W = 0, H = 0, dpr = 1, cols = [], rows = 0, base = null, t0 = 0, glyph = [];
  function size() {
    dpr = Math.min(2, devicePixelRatio || 1); W = Math.max(1, innerWidth); H = Math.max(1, innerHeight); cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    rows = Math.ceil(H / STEP) + 1; cols = []; glyph = [];
    for (let x = STEP / 2; x < W; x += STEP) { cols.push({ x, head: Math.random() * rows * 2, v: 2.5 + Math.random() * 6, len: 9 + Math.random() * 14 }); const col = []; for (let r = 0; r < rows; r++) col.push(GLY[(Math.random() * GLY.length) | 0]); glyph.push(col); }
    base = null;
  }
  function drawBase() { // os códigos parados, bem apagados, desenhados uma vez; por quadro só entra a chuva
    base = document.createElement('canvas'); base.width = cv.width; base.height = cv.height; const b = base.getContext('2d'); b.setTransform(dpr, 0, 0, dpr, 0, 0);
    b.font = FONT; b.textAlign = 'center'; b.textBaseline = 'middle'; b.fillStyle = 'rgba(255,255,255,.055)';
    cols.forEach((c, i) => { for (let r = 0; r < rows; r++) b.fillText(glyph[i][r], c.x, r * STEP + STEP / 2); });
  }
  function frame(now) {
    const t = (now - t0) / 1000, M = window.mapT, e = M ? M.e : 0, RW = window.railW || 0, C0 = (W + RW) / 2, R0 = Math.min((W - RW) * 0.44, H * 0.62), vis = M ? M.vis : 1, cx = C0 + ((M ? M.x : 0) - C0) * e, cy = H * 0.54 + ((M ? M.y : 0) - H * 0.54) * e, R = R0 + ((M ? M.r : R0) - R0) * e, box = M && M.box; // ao rolar, o mundo encolhe e vai para dentro da tela do computador
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
    if (!base) drawBase(); g.drawImage(base, 0, 0, W, H);
    // chuva de códigos: cada coluna tem uma cabeça clara que desce e um rastro que apaga; dentro do mundo ela fica mais fraca
    g.font = FONT; g.textAlign = 'center'; g.textBaseline = 'middle';
    cols.forEach((c, i) => {
      const span = rows + c.len + 6, head = (c.head + t * c.v) % span, dxr = (c.x - cx) / R;
      for (let k = 0; k < c.len; k++) { const r = Math.floor(head - k); if (r < 0 || r >= rows) continue;
        const y = r * STEP + STEP / 2, inside = dxr * dxr + ((y - cy) / R) ** 2 < 1, f = 1 - k / c.len, a = (k === 0 ? 0.85 : 0.42 * f * f) * (inside ? 1 - 0.7 * vis : 1) * (box && c.x > box[0] && c.x < box[2] && y > box[1] && y < box[3] ? 0.16 : 1);
        if (k === 0 && Math.random() < 0.06) glyph[i][r] = GLY[(Math.random() * GLY.length) | 0];
        g.fillStyle = k === 0 ? `rgba(255,255,255,${a.toFixed(3)})` : `rgba(190,190,196,${a.toFixed(3)})`; g.fillText(glyph[i][r], c.x, y); }
    });
    // o mundo
    if (vis > 0.01) { g.globalAlpha = vis;
    const body = g.createRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R); body.addColorStop(0, 'rgba(40,40,43,.55)'); body.addColorStop(1, 'rgba(12,9,14,.78)');
    g.fillStyle = body; g.beginPath(); g.arc(cx, cy, R, 0, 6.2832); g.fill();
    const air = g.createRadialGradient(cx, cy, R * 0.9, cx, cy, R * 1.16); air.addColorStop(0, 'rgba(255,255,255,0)'); air.addColorStop(0.42, 'rgba(235,235,240,.22)'); air.addColorStop(0.5, 'rgba(235,235,240,.11)'); air.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = air; g.beginPath(); g.arc(cx, cy, R * 1.16, 0, 6.2832); g.fill();
    const ry = t * 0.16 + 0.9, sy = Math.sin(ry), cyy = Math.cos(ry), st = Math.sin(0.41), ct = Math.cos(0.41); // gira para o leste, inclinado como a Terra
    const P = (x, y, z) => { const x1 = x * cyy + z * sy, z1 = -x * sy + z * cyy; return [x1, y * ct - z1 * st, y * st + z1 * ct]; };
    g.lineWidth = 1; g.strokeStyle = 'rgba(255,255,255,.07)';
    for (const ln of lines) { g.beginPath(); let pen = false; for (let i = 0; i < ln.length; i += 3) { const q = P(ln[i], ln[i + 1], ln[i + 2]); if (q[2] <= 0) { pen = false; continue; } const X = cx + q[0] * R, Y = cy - q[1] * R; if (pen) g.lineTo(X, Y); else { g.moveTo(X, Y); pen = true; } } g.stroke(); }
    for (let i = 0; i < sea.length; i += 3) { const q = P(sea[i], sea[i + 1], sea[i + 2]); if (q[2] <= 0.02) continue; g.fillStyle = `rgba(170,170,178,${(0.05 + 0.13 * q[2]).toFixed(3)})`; g.fillRect(cx + q[0] * R - 0.6, cy - q[1] * R - 0.6, 1.2, 1.2); }
    const ds = Math.max(1.4, R / 210);
    for (let i = 0; i < land.length; i += 3) { const q = P(land[i], land[i + 1], land[i + 2]); if (q[2] <= 0.02) continue; { const v = (185 + 70 * q[2]) | 0; g.fillStyle = `rgba(${v},${v},${v},${(0.2 + 0.75 * q[2]).toFixed(3)})`; } g.fillRect(cx + q[0] * R - ds / 2, cy - q[1] * R - ds / 2, ds, ds); }
    // satélite numa órbita inclinada: some quando passa por trás do mundo
    const oa = t * 0.5, ox = Math.cos(oa) * 1.2, oz = Math.sin(oa) * 1.2, sxp = cx + (ox * 0.94 + 0) * R, syp = cy - (ox * 0.34 - oz * 0.12) * R;
    g.strokeStyle = 'rgba(255,255,255,.09)'; g.beginPath(); for (let i = 0; i <= 64; i++) { const a = i / 64 * 6.2832, X = cx + Math.cos(a) * 1.2 * 0.94 * R, Y = cy - (Math.cos(a) * 1.2 * 0.34 - Math.sin(a) * 1.2 * 0.12) * R; if (i) g.lineTo(X, Y); else g.moveTo(X, Y); } g.stroke();
    if (oz > 0 || Math.hypot(sxp - cx, syp - cy) > R) { g.fillStyle = '#fff'; g.beginPath(); g.arc(sxp, syp, 2.6, 0, 6.2832); g.fill(); g.fillStyle = 'rgba(255,255,255,.28)'; g.beginPath(); g.arc(sxp, syp, 7, 0, 6.2832); g.fill(); }
    g.globalAlpha = 1; }
    if (!still.matches) raf = requestAnimationFrame(frame);
  }
  if (document.fonts && document.fonts.load) document.fonts.load('500 12px "JetBrains Mono"').then(() => { base = null; }).catch(() => {});
  return {
    start() { cancelAnimationFrame(raf); size(); t0 = t0 || performance.now(); raf = requestAnimationFrame(frame); },
    stop() { cancelAnimationFrame(raf); raf = 0; },
    scroll() { if (still.matches) frame(t0); },
    resize() { if (document.body.dataset.home) { size(); if (still.matches) frame(performance.now()); } },
  };
})();
homeBg.start();
addEventListener('resize', () => homeBg.resize());
addEventListener('scroll', () => homeBg.scroll(), { passive: true });
document.addEventListener('visibilitychange', () => (document.hidden ? homeBg.stop() : homeBg.start()));
// hora de São Paulo no topo
const fmt = new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' });
const tick = () => { document.getElementById('clock').textContent = fmt.format(new Date()); }; tick(); setInterval(tick, 15000);
// escolha de horas da encomenda: de 1 a 25, a R$ 20 a hora, num medidor de volume que se arrasta (ou setas do teclado)
const vol = document.getElementById('vol'), volBars = document.getElementById('volBars'), hrsRange = document.getElementById('hrs-range'); let hrs = 5;
for (let i = 0; i < 25; i++) { const b = document.createElement('i'); b.style.setProperty('--k', (i / 24).toFixed(3)); b.style.setProperty('--c', `hsl(${(330 + i * 11) % 360} 90% 86%)`); volBars.append(b); }
const setHrs = (n) => {
  hrs = Math.min(25, Math.max(1, Math.round(n))); const word = hrs === 1 ? 'hora' : 'horas';
  document.getElementById('hrs-n').textContent = String(hrs).padStart(2, '0') + ' / 25 H';
  document.getElementById('hrs-big').textContent = 'R$ ' + hrs * 20; document.getElementById('hrs-big-h').textContent = hrs + ' ' + word;
  document.getElementById('hrs-go').textContent = 'Agendar ' + hrs + ' ' + word;
  [...volBars.children].forEach((b, i) => { b.classList.toggle('on', i < hrs); b.classList.toggle('top', i === hrs - 1); });
  hrsRange.value = hrs; hrsRange.setAttribute('aria-valuetext', hrs + ' ' + word + ', R$ ' + hrs * 20);
};
const volAt = (e) => { const r = volBars.getBoundingClientRect(); setHrs(1 + Math.floor((e.clientX - r.left) / r.width * 25)); };
vol.addEventListener('pointerdown', (e) => { vol.setPointerCapture(e.pointerId); vol.classList.add('drag'); vol.classList.remove('kb'); volAt(e); hrsRange.focus({ preventScroll: true }); e.preventDefault(); });
vol.addEventListener('pointermove', (e) => { if (vol.classList.contains('drag')) volAt(e); });
for (const ev of ['pointerup', 'pointercancel']) vol.addEventListener(ev, () => vol.classList.remove('drag'));
hrsRange.addEventListener('input', () => setHrs(+hrsRange.value));
hrsRange.addEventListener('keydown', () => vol.classList.add('kb')); hrsRange.addEventListener('blur', () => vol.classList.remove('kb'));
setHrs(5);

// computador da seção Mundo: escreve o código do rádio, inicia o recurso no terminal e começa de novo
(() => {
  const code = document.getElementById('pcCode'); if (!code) return;
  const term = document.getElementById('pcTerm'), out = document.getElementById('pcOut'), map = document.getElementById('pcMap'), keys = document.getElementById('pcKeys'), pos = document.getElementById('pcPos');
  const SRC = ["local Radio = { freq = 0, on = false }", "", "RegisterCommand('radio', function(_, args)", "    local freq = tonumber(args[1])", "    if not freq then return end", "    Radio.freq, Radio.on = freq, true",
    "    TriggerServerEvent('devity:radio:join', freq)", "end)", "", "CreateThread(function()", "    while Radio.on do", "        DrawRadioHud(Radio.freq)", "        Wait(0)", "    end", "end)"];
  const CMD = '> ensure devity-radio', DONE = '[devity-radio] Started resource devity-radio', KW = /^(local|function|if|not|then|return|end|while|do|true|false)$/;
  const tokens = (line) => { const t = [], re = /('[^']*')|(\b\d+\b)|([A-Za-z_][\w.:]*)(?=\()|([A-Za-z_]\w*)|(\s+|.)/g; let m;
    while ((m = re.exec(line))) t.push([m[0], m[1] ? 's' : m[2] ? 'n' : KW.test(m[3] || m[4] || '') ? 'k' : m[3] ? 'f' : '']); return t; };
  const TOK = SRC.map(tokens), still = matchMedia('(prefers-reduced-motion: reduce)');
  const caret = () => { const c = document.createElement('span'); c.className = 'pc-caret'; return c; };
  const draw = (el, toks, n, cur) => { el.textContent = ''; let left = n;
    for (const [t, c] of toks) { if (left <= 0) break; const part = t.slice(0, left); left -= part.length; if (c) { const sp = document.createElement('span'); sp.className = c; sp.textContent = part; el.append(sp); } else el.append(part); }
    if (cur) el.append(caret()); };
  code.style.minHeight = SRC.length * 1.75 + 'em';
  // teclado de verdade: cada linha soma 60 colunas (uma tecla comum ocupa 4); a tecla que acende é a da letra escrita
  const ROWS = [[['esc', 6], 'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'F12', ['del', 6]],
    ['`', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '-', '=', ['⌫', 8, 'back']],
    [['tab', 6], 'Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P', '[', ']', ['\\', 6]],
    [['caps', 7], 'A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', ';', "'", ['enter', 9]],
    [['shift', 9], 'Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '.', '/', ['shift', 11, 'shift2']],
    [['ctrl', 5], ['win', 5], ['alt', 5], ['', 25, 'space'], ['alt', 5, 'alt2'], ['fn', 5], ['menu', 5], ['ctrl', 5, 'ctrl2']]];
  const KEY = {};
  for (const row of ROWS) for (const k of row) { const [label, span, id] = Array.isArray(k) ? k : [k, 4]; const i = document.createElement('i'); i.textContent = label; i.style.gridColumn = 'span ' + span; keys.append(i); KEY[id || label] = i; }
  const SHIFTED = { '{': '[', '}': ']', '(': '9', ')': '0', '_': '-', ':': ';', '"': "'", '<': ',', '>': '.', '+': '=', '?': '/', '|': '\\', '!': '1', '@': '2', '#': '3', '$': '4', '%': '5', '*': '8', '&': '7' };
  const press = (k) => { if (!k) return; k.classList.add('hit'); setTimeout(() => k.classList.remove('hit'), 110); };
  const hit = (ch) => { if (ch === ' ') return press(KEY.space); if (ch === '\n') return press(KEY.enter); if (ch === '\t') return press(KEY.tab);
    const base = SHIFTED[ch]; if (base || (ch >= 'A' && ch <= 'Z')) press(KEY.shift); press(KEY[base || ch.toUpperCase()]); };
  SRC.forEach(() => map.append(document.createElement('i')));
  let lines = [], li = 0, ci = 0, phase = 'code', timer = 0, seen = false;
  const reset = () => { code.textContent = ''; term.textContent = ''; out.textContent = ''; lines = []; li = 0; ci = 0; phase = 'code'; [...map.children].forEach((m) => { m.style.transform = ''; }); code.classList.remove('out'); term.parentNode.classList.remove('out'); };
  const newLine = () => { const el = document.createElement('span'); el.className = 'pc-ln cur'; lines.forEach((l) => l.classList.remove('cur')); code.append(el); lines.push(el); return el; };
  function full() { reset(); SRC.forEach((src, i) => { const el = newLine(); draw(el, TOK[i], src.length, false); map.children[i].style.transform = `scaleX(${Math.min(1, src.length / 46)})`; }); lines.forEach((l) => l.classList.remove('cur')); term.textContent = CMD; out.textContent = DONE; pos.textContent = `Ln ${SRC.length}, Col 5`; }
  function step() {
    timer = 0; if (!seen) return; let wait = 34 + Math.random() * 46;
    if (phase === 'code') {
      const src = SRC[li], el = lines[li] || newLine();
      if (ci < src.length) { const ch = src[ci], jump = ch === ' ' && src.slice(0, ci + 1).trim() === ''; ci += jump ? src.length - src.trimStart().length : 1; draw(el, TOK[li], ci, true); hit(jump ? '\t' : ch); if (/[,(]/.test(ch)) wait += 90; }
      else { draw(el, TOK[li], ci, false); map.children[li].style.transform = `scaleX(${Math.min(1, src.length / 46)})`; li++; ci = 0; hit('\n'); wait = src ? 260 : 110; if (li >= SRC.length) { phase = 'term'; wait = 700; lines.forEach((l) => l.classList.remove('cur')); } else draw(newLine(), [], 0, true); }
      pos.textContent = `Ln ${Math.min(li + 1, SRC.length)}, Col ${ci + 1}`;
    } else if (phase === 'term') {
      if (ci < CMD.length) { ci++; term.textContent = CMD.slice(0, ci); term.append(caret()); hit(CMD[ci - 1]); wait = 60 + Math.random() * 50; }
      else { term.textContent = CMD; phase = 'done'; wait = 650; }
    } else if (phase === 'done') { out.textContent = DONE; phase = 'hold'; wait = 3600; }
    else if (phase === 'hold') { code.classList.add('out'); term.parentNode.classList.add('out'); phase = 'clear'; wait = 500; }
    else { reset(); wait = 400; }
    timer = setTimeout(step, wait);
  }
  if (still.matches) { full(); return; }
  window.pcPower = (on) => { if (on === seen) return; seen = on; if (on) { if (!timer) step(); } else { clearTimeout(timer); timer = 0; reset(); } };
})();

// transição do topo para o computador, ligada à rolagem.
// entrada: os quadros do topo apagam e o mundo, sem apagar, encolhe até caber na tela; a moldura do monitor se fecha em volta dele e o código começa.
// saída: o teclado e o pé descem, a câmera entra na tela (o monitor cresce até passar da janela e se desfaz) e os produtos sobem por cima.
(() => {
  const sec = document.getElementById('mundo'), wrap = sec.querySelector('.pcwrap'), pc = sec.querySelector('.pc'), scr = sec.querySelector('.pc-screen'), hero = document.querySelector('#topo > section');
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { sec.classList.add('flat'); return; }
  const cl = (x) => Math.min(1, Math.max(0, x)), seg = (p, a, b) => cl((p - a) / (b - a)), ease = (x) => x * x * (3 - 2 * x), set = (k, v) => sec.style.setProperty(k, v);
  let raf = 0;
  const fit = () => { set('--fit', Math.min(1, (innerHeight - 36) / Math.max(1, wrap.offsetHeight)).toFixed(3)); pc.style.transformOrigin = `50% ${scr.offsetHeight / 2}px`; };
  function update() {
    raf = 0; if (document.body.dataset.page === 'docs') { window.mapT = { e: 0, x: 0, y: 0, r: 0, vis: 0.5, box: null }; if (window.pcPower) window.pcPower(false); return; }
    const H = innerHeight, y = scrollY - Math.max(0, sec.offsetTop), p = cl(y / (H * 0.9)), q = cl((y - H * 1.4) / (H * 0.7));
    set('--o', ease(seg(p, 0.3, 0.56)).toFixed(3)); set('--fs', (1.16 - 0.16 * ease(seg(p, 0.3, 0.6))).toFixed(4)); set('--ui', ease(seg(p, 0.56, 0.8)).toFixed(3));
    set('--rise', Math.min(ease(seg(p, 0.62, 0.94)), 1 - ease(seg(q, 0, 0.3))).toFixed(3)); set('--zoom', (1 + 2.6 * q * q).toFixed(4)); set('--out', (1 - ease(seg(q, 0.4, 0.96))).toFixed(3));
    const r = scr.getBoundingClientRect(), on = r.bottom > 0 && q < 0.97;
    // o mundo: do lugar do topo até o centro da tela do monitor; depois acompanha a tela, crescendo com ela, e apaga junto
    window.mapT = { e: ease(seg(p, 0, 0.58)), x: r.left + r.width / 2, y: r.top + r.height / 2, r: Math.min(r.height, r.width) * 0.36, vis: (1 - 0.18 * ease(seg(p, 0.6, 0.86))) * (1 - ease(seg(q, 0.35, 0.92))), box: p > 0.5 && q < 0.9 ? [r.left, r.top, r.right, r.bottom] : null };
    hero.style.opacity = (1 - ease(seg(p, 0.02, 0.4))).toFixed(3); hero.style.transform = p > 0 ? `scale(${(1 - 0.04 * p).toFixed(4)})` : ''; hero.style.pointerEvents = p > 0.38 ? 'none' : '';
    if (window.pcPower) window.pcPower(p >= 0.8 && on);
  }
  const ask = () => { if (!raf) raf = requestAnimationFrame(update); };
  addEventListener('scroll', ask, { passive: true }); addEventListener('resize', () => { fit(); ask(); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { fit(); ask(); });
  fit(); update();
})();

// quadros do topo: cada quadro flutua de leve junto com a sua linha e o seu ponto, como uma peça só; o ponto pulsa.
// em janela estreita os quadros do início encolhem junto com a área, para não se atropelarem
(() => { const st = document.querySelector('.stage'); if (!st) return; const fit = () => st.style.setProperty('--hz', Math.max(0.7, Math.min(1, st.clientWidth / 880)).toFixed(3)); fit(); if ('ResizeObserver' in window) new ResizeObserver(fit).observe(st); else addEventListener('resize', fit); })();
// o mouse empurra um pouco cada quadro, em medidas diferentes, para dar profundidade
(() => {
  const stage = document.querySelector('.stage'), svg = stage && stage.querySelector(':scope > svg'), groups = svg ? svg.querySelectorAll('.hudl') : []; if (groups.length < 2) return;
  const lines = [...groups[0].querySelectorAll('polyline')], dots = [...groups[1].querySelectorAll('circle')], huds = [...stage.querySelectorAll(':scope > .hud')];
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || dots.length < lines.length * 2 || huds.length < lines.length + 1) return;
  const NS = 'http://www.w3.org/2000/svg';
  const parts = lines.map((l, k) => { const ring = document.createElementNS(NS, 'circle'); ring.setAttribute('cx', dots[k * 2].getAttribute('cx')); ring.setAttribute('cy', dots[k * 2].getAttribute('cy')); ring.setAttribute('r', 5); ring.setAttribute('class', 'ping'); ring.style.animationDelay = k * 0.7 + 's'; groups[1].append(ring);
    return { box: huds[k + 1], svg: [l, dots[k * 2], dots[k * 2 + 1], ring], amp: 5 + (k % 2) * 2, sp: 0.5 + k * 0.09, ph: k * 1.7, depth: 5 + k * 2.5 }; });
  let mx = 0, my = 0, tx = 0, ty = 0;
  addEventListener('pointermove', (e) => { tx = e.clientX / innerWidth - 0.5; ty = e.clientY / innerHeight - 0.5; }, { passive: true });
  function tick(now) {
    requestAnimationFrame(tick); const r = svg.getBoundingClientRect(); if (r.width < 10 || r.bottom < 0) return; // no celular as linhas ficam escondidas; fora da tela não precisa mexer
    const t = now / 1000, sc = Math.max(r.width / 1200, r.height / 760); mx += (tx - mx) * 0.06; my += (ty - my) * 0.06;
    for (const p of parts) { const dx = Math.sin(t * p.sp + p.ph) * p.amp + mx * p.depth * 2, dy = Math.cos(t * p.sp * 0.8 + p.ph) * p.amp * 0.8 + my * p.depth * 2;
      p.box.style.translate = dx.toFixed(2) + 'px ' + dy.toFixed(2) + 'px'; const tr = `translate(${(dx / sc).toFixed(2)} ${(dy / sc).toFixed(2)})`; for (const el of p.svg) el.setAttribute('transform', tr); }
  }
  requestAnimationFrame(tick);
})();



// menu do site: troca de página (início / documentação), leva às seções, troca o tipo de produto e marca onde a pessoa está
(() => {
  const rail = document.getElementById('rail'); if (!rail) return;
  const links = [...rail.querySelectorAll('.rail-a')], ind = rail.querySelector('.rail-ind'), grp = rail.querySelector('[data-go="fivem"]');
  const by = (q) => rail.querySelector(q), secS = document.getElementById('scripts'), secD = document.getElementById('docs'), secE = document.getElementById('encomendas');
  const panels = { scripts: 'painel-scripts', roupas: 'painel-roupas' }, wide = matchMedia('(min-width:640px)');
  let cat = 'scripts', cur = null, lock = 0, raf = 0, page = 'home', item = '', homeY = 0;
  const ITEMS = { radio: 'Rádio', 'painel-ilegal': 'Painel Ilegal' };
  const LEGAL = { termos: 'Termos', reembolso: 'Reembolso', privacidade: 'Privacidade' }, inLegal = () => { const m = /^#\/?([a-z]+)$/.exec(location.hash); return m && Object.hasOwn(LEGAL, m[1]) ? m[1] : ''; };
  const inDocs = () => /^#\/?documentacao/.test(location.hash), inItem = () => { const m = /^#\/?([a-z-]+)$/.exec(location.hash); return m && ITEMS[m[1]] ? m[1] : ''; };
  const place = () => { window.railW = wide.matches ? rail.offsetWidth : 0; if (!cur) return;
    const r = cur.getBoundingClientRect(), o = rail.getBoundingClientRect();
    if (wide.matches) { ind.style.height = r.height + 'px'; ind.style.transform = `translateY(${r.top - o.top}px)`; ind.classList.add('on'); }
    else rail.scrollTo({ left: rail.scrollLeft + r.left - o.left - (rail.clientWidth - r.width) / 2 }); };
  const mark = (a) => { if (a === cur) return; cur = a; for (const x of links) { if (x === a) x.setAttribute('aria-current', 'true'); else x.removeAttribute('aria-current'); } grp.classList.toggle('in', !!a.dataset.cat); place(); };
  const setCat = (c) => { cat = c; for (const k in panels) document.getElementById(panels[k]).hidden = k !== c; };
  const top = (el) => el.getBoundingClientRect().top + scrollY;
  const jump = (y) => scrollTo({ top: y, behavior: 'instant' });
  const spy = () => { raf = 0; if (page === 'docs') return mark(by('[data-go="docs"]')); if (page === 'legal') { if (cur) cur.removeAttribute('aria-current'); cur = null; ind.classList.remove('on'); grp.classList.remove('in'); return; } if (page === 'item') return mark(by('[data-cat="scripts"]')); if (performance.now() < lock) return; const y = scrollY + innerHeight * 0.45;
    mark(y >= top(secE) ? by('[data-go="encomendas"]') : y >= top(secS) ? by(`[data-cat="${cat}"]`) : by('[data-go="inicio"]')); };
  // mostra uma das páginas (início, documentação ou a de um script); "url" grava o endereço para o botão Voltar do navegador funcionar
  const show = (pg, url, it) => { it = pg === 'item' || pg === 'legal' ? it : ''; if (pg === page && it === item) return false; if (page === 'home') homeY = scrollY; page = pg; item = it;
    if (pg === 'home') delete document.body.dataset.page; else document.body.dataset.page = pg;
    document.querySelector(`[data-pt="${pg}"]`).append(document.getElementById('ptOpen')); // o botão de pontos fica no topo de qualquer página
    if (pg === 'legal') for (const k in LEGAL) { const t = document.getElementById('ls-' + k); t.setAttribute('aria-selected', String(k === it)); t.tabIndex = k === it ? 0 : -1; document.getElementById('lp-' + k).hidden = k !== it; } else if (it) for (const x of document.querySelectorAll('#item .it')) x.hidden = x.id !== 'it-' + it;
    document.title = pg === 'docs' ? 'Documentação | Devity' : it ? (LEGAL[it] || ITEMS[it]) + ' | Devity' : 'Devity | Scripts para FiveM';
    if (url) { try { history.pushState(null, '', pg === 'docs' ? '#documentacao' : it ? '#' + it : location.pathname + location.search); } catch (e) {} }
    dispatchEvent(new Event('resize')); return true; };
  const openDocs = (url) => { if (show('docs', url)) { jump(0); const h = document.getElementById('docs-h'); if (h) h.focus({ preventScroll: true }); } spy(); };
  const openItem = (it, url) => { if (show('item', url, it)) { jump(0); const h = document.getElementById('it-' + it + '-h'); if (h) h.focus({ preventScroll: true }); } spy(); };
  const openLegal = (it, url) => { if (show('legal', url, it)) { jump(0); document.getElementById('legal-h').focus({ preventScroll: true }); } spy(); };
  for (const a of document.querySelectorAll('a[data-legal]')) a.addEventListener('click', (e) => { e.preventDefault(); openLegal(a.dataset.legal, true); });
  // trocar de aba acerta o endereço, para dar para mandar o link de cada assunto
  for (const k in LEGAL) document.getElementById('ls-' + k).addEventListener('click', () => { if (page !== 'legal' || item === k) return; item = k; document.title = LEGAL[k] + ' | Devity'; try { history.replaceState(null, '', '#' + k); } catch (e) {} });
  // vai para um ponto do início; se estava em outra página, troca antes e pula direto para lá
  const go = (a, el) => { const sw = show('home', true); mark(a); const y = el ? top(el) : 0;
    if (sw) { jump(y); dispatchEvent(new Event('scroll')); } else { lock = performance.now() + 1100; setTimeout(spy, 1150); scrollTo({ top: y }); } };
  const route = (c, g) => { if (c) { setCat(c); go(by(`[data-cat="${c}"]`), secS); } else if (g === 'docs') openDocs(true); else if (g === 'fivem') go(by(`[data-cat="${cat}"]`), secS); else if (g === 'encomendas') go(by('[data-go="encomendas"]'), secE); else go(by('[data-go="inicio"]'), null); };
  for (const a of links) a.addEventListener('click', (e) => { e.preventDefault(); route(a.dataset.cat, a.dataset.go); });
  by('.rail-brand').addEventListener('click', (e) => { e.preventDefault(); route(null, 'inicio'); });
  // link que abre a documentação já num assunto
  for (const a of document.querySelectorAll('a[data-doc]')) a.addEventListener('click', (e) => { e.preventDefault(); openDocs(true); const t = document.getElementById('ds-' + a.dataset.doc); if (t) t.click(); });
  for (const a of document.querySelectorAll('a[data-item]')) a.addEventListener('click', (e) => { e.preventDefault(); openItem(a.dataset.item, true); });
  // o desenho da página do script é o mesmo do cartão dele
  for (const box of document.querySelectorAll('.it-art[data-art]')) { const a = document.querySelector(`#scripts a[data-item="${box.dataset.art}"]`), art = a && a.closest('article').querySelector('.scd-art'), img = art && art.querySelector('img'), svg = art && art.querySelector('svg');
    if (img) { box.classList.add('photo'); box.removeAttribute('aria-hidden'); box.firstElementChild.append(img.cloneNode(true)); continue; }
    if (!svg) continue; const c = svg.cloneNode(true);
    for (const d of c.querySelectorAll('[id]')) { const o = d.id, n = o + '-' + box.dataset.art; d.id = n; for (const u of c.querySelectorAll('[fill],[stroke]')) for (const at of ['fill', 'stroke']) if (u.getAttribute(at) === `url(#${o})`) u.setAttribute(at, `url(#${n})`); } // ids próprios: os do cartão ficam escondidos junto com o início
    box.firstElementChild.append(c); }
  for (const a of document.querySelectorAll('a[data-ir]')) a.addEventListener('click', (e) => { e.preventDefault(); route(null, a.dataset.ir); });
  // botões Voltar e Avançar do navegador, ou endereço digitado
  const sync = () => { const it = inItem(); if (inDocs()) openDocs(false); else if (inLegal()) openLegal(inLegal(), false); else if (it) openItem(it, false); else if (show('home', false)) { jump(homeY); requestAnimationFrame(() => { if (page === 'home' && Math.abs(scrollY - homeY) > 1) jump(homeY); }); dispatchEvent(new Event('scroll')); spy(); } };
  addEventListener('popstate', sync); addEventListener('hashchange', sync);
  addEventListener('scroll', () => { if (!raf) raf = requestAnimationFrame(spy); }, { passive: true });
  addEventListener('resize', place); wide.addEventListener('change', place);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(place);
  place(); if (inDocs()) openDocs(false); else if (inLegal()) openLegal(inLegal(), false); else if (inItem()) openItem(inItem(), false); else spy();
})();

// página do Rádio: cada função mostra a tela dela (no celular todas ficam abertas, uma embaixo da outra)
(() => {
  for (const f of document.querySelectorAll('.fn')) {
    const bs = [...f.querySelectorAll('.fn-b')];
    for (const b of bs) b.addEventListener('click', () => { for (const x of bs) { x.setAttribute('aria-pressed', x === b); x.parentElement.classList.toggle('on', x === b); } });
  }
})();

// documentação: escolhe o assunto e o tópico (clique ou setas) e copia os comandos
(() => {
  for (const list of document.querySelectorAll('#docs [role="tablist"], #legal [role="tablist"]')) {
    const tabs = [...list.children].filter((x) => x.getAttribute('role') === 'tab');
    const pick = (t, focus) => { for (const x of tabs) { const on = x === t; x.setAttribute('aria-selected', String(on)); x.tabIndex = on ? 0 : -1; document.getElementById(x.getAttribute('aria-controls')).hidden = !on; } if (focus) t.focus(); };
    tabs.forEach((t, i) => { t.addEventListener('click', () => pick(t));
      t.addEventListener('keydown', (e) => { const d = (e.key === 'ArrowRight' || e.key === 'ArrowDown') ? 1 : (e.key === 'ArrowLeft' || e.key === 'ArrowUp') ? -1 : 0; if (d) { e.preventDefault(); pick(tabs[(i + d + tabs.length) % tabs.length], true); } }); });
  }
  for (const b of document.querySelectorAll('#docs .doc-copy')) b.addEventListener('click', async () => { const pre = b.parentElement.querySelector('pre'); let msg = 'Copiado';
    try { await navigator.clipboard.writeText(pre.textContent); } catch { const r = document.createRange(); r.selectNodeContents(pre); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); msg = 'Ctrl+C'; }
    b.textContent = msg; setTimeout(() => { b.textContent = 'Copiar'; }, 1800); });
})();

// pontos: o cliente entra com o Discord e o site soma os cargos "Pontos" que o bot dá a ele (bot: pontos.js)
(() => {
  const LIGADO = true; // false esconde o login de pontos do site
  const APP = '1586555913337053248', SERVIDOR = '1533291142588793026', CARGOS = { '1586901406961369270': 10, '1586901407993168023': 20, '1586901408928497867': 40, '1586901410199376025': 80, '1586901410895765758': 160, '1586901412640456854': 320 }, API = 'https://discord.com/api/v10', VOLTA = location.origin + '/', CHAVE = 'devity-discord';
  const $ = (id) => document.getElementById(id), box = $('pt');
  const ler = (a, k) => { try { return JSON.parse(a.getItem(k)); } catch { return null; } };
  const guardar = (a, k, v) => { try { v ? a.setItem(k, JSON.stringify(v)) : a.removeItem(k); } catch { /* navegador sem armazenamento */ } };
  const b64 = (b) => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const sorteia = () => b64(crypto.getRandomValues(new Uint8Array(32)));
  const COMO = 'Deixe um feedback no Discord sobre o que você comprou e ganhe 10 pontos. Cada 10 pontos valem R$ 5 de desconto, até 20% da compra.';
  let conta = ler(localStorage, CHAVE);
  if (conta && !(conta.fim > Date.now())) { conta = null; guardar(localStorage, CHAVE); }

  function tela(e) { // e: fora, lendo, dentro, semServidor, erro
    const n = conta?.pontos ?? 0, tem = e === 'dentro';
    $('ptU').hidden = !conta?.nome; if (conta?.nome) { $('ptNome').textContent = conta.nome; $('ptA').src = conta.foto; }
    $('ptN').hidden = !tem; $('ptN').innerHTML = `${n}<small>pontos</small>`;
    $('ptT').textContent = { fora: `Entre com o Discord para ver os seus pontos. ${COMO}`, lendo: 'Lendo os seus pontos...', dentro: n ? `Valem ${(n / 2).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })} de desconto, até 20% de cada compra. Para usar, peça no ticket do Discord. Cada novo feedback de compra vale mais 10.` : COMO, semServidor: 'Você ainda não está no Discord da Devity. Entre no servidor para comprar e juntar pontos.', erro: 'Não consegui ler os seus pontos agora. Tente de novo em alguns segundos.' }[e];
    $('ptGo').hidden = e === 'lendo'; $('ptGo').textContent = { fora: 'Entrar com o Discord', dentro: 'Abrir o Discord', semServidor: 'Entrar no servidor', erro: 'Tentar de novo' }[e] || ''; $('ptGo').dataset.e = e;
    $('ptOut').hidden = !conta; $('ptMenu').textContent = tem ? `${n} pontos` : 'Pontos';
    $('ptMini').hidden = !conta?.nome; $('ptOpen').querySelector('.pt-i').toggleAttribute('hidden', !!conta?.nome); if (conta?.nome) $('ptMini').src = conta.foto; // no topo, a foto entra no lugar da estrela
  }
  const sair = () => { conta = null; guardar(localStorage, CHAVE); tela('fora'); };
  async function pedir(rota) {
    const r = await fetch(API + rota, { headers: { Authorization: `Bearer ${conta.token}` } });
    if (r.status === 401) { sair(); return null; }
    if (r.status === 404) return { fora: true };
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }
  async function carregar() {
    tela(conta.pontos === undefined ? 'lendo' : 'dentro');
    try {
      const m = await pedir(`/users/@me/guilds/${SERVIDOR}/member`);
      if (!m) return;
      const u = m.fora ? await pedir('/users/@me') : m.user;
      if (!u) return;
      conta.nome = m.nick || u.global_name || u.username;
      conta.foto = u.avatar ? `https://cdn.discordapp.com/avatars/${u.id}/${u.avatar}.png?size=80` : 'https://cdn.discordapp.com/embed/avatars/0.png';
      if (m.fora) delete conta.pontos; else conta.pontos = m.roles.reduce((t, c) => t + (CARGOS[c] || 0), 0);
      guardar(localStorage, CHAVE, conta); tela(m.fora ? 'semServidor' : 'dentro');
    } catch { tela('erro'); }
  }
  async function entrar() { // login do Discord com PKCE: o site não guarda senha nem segredo
    const prova = sorteia(), estado = sorteia(), desafio = b64(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(prova)));
    guardar(sessionStorage, CHAVE, { prova, estado, hash: location.hash });
    location.href = 'https://discord.com/oauth2/authorize?' + new URLSearchParams({ client_id: APP, response_type: 'code', redirect_uri: VOLTA, scope: 'identify guilds.members.read', state: estado, code_challenge: desafio, code_challenge_method: 'S256' });
  }
  async function voltou(q) {
    const ida = ler(sessionStorage, CHAVE); guardar(sessionStorage, CHAVE);
    if (!ida || ida.estado !== q.get('state')) return false; // resposta que não saiu desta aba
    history.replaceState(null, '', '/' + (ida.hash || ''));
    if (!q.get('code')) { tela('fora'); return true; }
    tela('lendo'); box.showModal();
    try {
      const r = await fetch(API + '/oauth2/token', { method: 'POST', body: new URLSearchParams({ client_id: APP, grant_type: 'authorization_code', code: q.get('code'), redirect_uri: VOLTA, code_verifier: ida.prova }) });
      if (!r.ok) throw new Error(r.status);
      const t = await r.json(); conta = { token: t.access_token, fim: Date.now() + (t.expires_in - 60) * 1000 };
      guardar(localStorage, CHAVE, conta); await carregar();
    } catch { conta = null; tela('erro'); }
    return true;
  }
  $('ptOpen').hidden = !LIGADO;
  if (!LIGADO) return;
  $('ptOpen').addEventListener('click', () => { box.showModal(); if (conta) carregar(); });
  $('ptX').addEventListener('click', () => box.close());
  box.addEventListener('click', (e) => { if (e.target === box) box.close(); });
  $('ptOut').addEventListener('click', sair);
  $('ptGo').addEventListener('click', () => { const e = $('ptGo').dataset.e; if (e === 'fora') entrar(); else if (e === 'erro') conta ? carregar() : entrar(); else open('https://discord.gg/dw8XwUX7pq', '_blank', 'noopener'); });
  tela('fora');
  const q = new URLSearchParams(location.search);
  if (q.get('state') && (q.get('code') || q.get('error'))) voltou(q).then((ok) => { if (!ok) { history.replaceState(null, '', '/' + location.hash); if (conta) carregar(); } });
  else if (conta) carregar();
})();
// carrinho: o ID leva o código de cada produto e a versão (hoje só existe a 2, Open Source); o bot do Discord lê esse mesmo código
(() => {
  const PRODUTOS = { radio: { nome: 'Rádio', img: 'img/radio.webp', cod: 'R', preco: 210 }, painel: { nome: 'Painel Ilegal', img: 'img/painel-ilegal.webp', cod: 'P', preco: null } };
  const DISCORD = 'https://discord.gg/dw8XwUX7pq', AVISO = 'No Discord, cole o ID no canal <b>id</b>. O ticket abre sozinho com o seu pedido. Nada é cobrado aqui no site.';
  const $ = (id) => document.getElementById(id), box = $('cart'), reais = (v) => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
  let cesta = {}, fim = '', novo = '', relogio = 0;
  const sorteia = () => [...crypto.getRandomValues(new Uint8Array(4))].map((n) => '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'[n % 32]).join('');
  try { const g = JSON.parse(localStorage.getItem('devity-carrinho')); for (const k in g.cesta) if (PRODUTOS[k]) cesta[k] = 2; if (/^[2-9A-Z]{4}$/.test(g.fim)) fim = g.fim; } catch { /* sem carrinho salvo */ }
  const itens = () => Object.keys(PRODUTOS).filter((k) => cesta[k]);
  const codigo = () => `DVT-${itens().map((k) => PRODUTOS[k].cod + cesta[k]).join('')}-${fim}`;
  const mudou = () => { fim = sorteia(); salvar(); desenhar(); };
  const salvar = () => { try { localStorage.setItem('devity-carrinho', JSON.stringify({ cesta, fim })); } catch { /* navegador sem armazenamento */ } };
  // o preço das páginas sai daqui: para mudar, basta mexer em PRODUTOS (e no bot.js)
  for (const e of document.querySelectorAll('[data-price]')) e.textContent = PRODUTOS[e.dataset.price].preco ? reais(PRODUTOS[e.dataset.price].preco) : 'A combinar';
  function desenhar() {
    const l = itens(); $('cartL').replaceChildren(...l.map((k) => {
      const p = PRODUTOS[k], li = document.createElement('li');
      li.innerHTML = `<div class="cart-r"><b>${p.nome}</b><span>${p.preco ? reais(p.preco) : 'A combinar'}</span></div><div class="cart-v"><span>Open Source</span><button type="button" class="cart-d" aria-label="Tirar ${p.nome} do carrinho">Tirar</button></div>`;
      li.querySelector('.cart-d').addEventListener('click', () => { delete cesta[k]; mudou(); $('cartX').focus(); });
      return li; }));
    const com = l.filter((k) => PRODUTOS[k].preco), sem = l.filter((k) => !PRODUTOS[k].preco), soma = com.reduce((t, k) => t + PRODUTOS[k].preco, 0);
    $('cartT').textContent = [com.length ? reais(soma) : '', sem.length ? `${com.length ? '+ ' : ''}${sem.map((k) => PRODUTOS[k].nome).join(', ')} a combinar` : ''].filter(Boolean).join(' ');
    if (l.length) $('cartId').value = codigo();
    $('cartM').innerHTML = AVISO;
    $('cartE').hidden = !!l.length; $('cartL').hidden = $('cartF').hidden = !l.length; $('cartF').style.display = l.length ? '' : 'none';
    $('cartBar').hidden = !l.length; document.body.classList.toggle('has-cart', !!l.length); faixa();
    $('cartBarI').replaceChildren(...l.map((k) => Object.assign(new Image(), { src: PRODUTOS[k].img, alt: '' }))); $('cartBarV').textContent = com.length ? reais(soma) : 'A combinar'; $('cartBarN').textContent = com.length && sem.length ? '+ item a combinar' : '';
    for (const b of document.querySelectorAll('[data-add]')) b.querySelector('span').textContent = cesta[b.dataset.add] ? 'Ver no carrinho' : 'Pôr no carrinho';
  }
  // faixa de baixo: conta o que acabou de entrar e, depois, o resumo
  function faixa() {
    const l = itens(); if (!l.length) return;
    $('cartBarT').textContent = novo && cesta[novo] ? `${PRODUTOS[novo].nome} no carrinho` : l.length === 1 ? '1 item no carrinho' : `${l.length} itens no carrinho`;
    $('cartBarS').textContent = l.length === 1 && novo ? 'Open Source' : l.map((k) => PRODUTOS[k].nome).join(' e ');
  }
  const abrir = () => { if (!box.open) box.showModal(); };
  for (const b of document.querySelectorAll('[data-add]')) b.addEventListener('click', () => { const k = b.dataset.add; if (cesta[k]) return abrir(); cesta[k] = 2; novo = k; mudou(); clearTimeout(relogio); relogio = setTimeout(() => { novo = ''; faixa(); }, 4000); });
  $('cartOpen').addEventListener('click', abrir); $('cartX').addEventListener('click', () => box.close());
  box.addEventListener('click', (e) => { if (e.target === box && e.clientX < box.getBoundingClientRect().left) box.close(); });
  let okT;
  $('cartCopy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText($('cartId').value);
      $('cartM').innerHTML = 'ID copiado. No Discord, cole no canal <b>id</b> que o ticket abre sozinho.';
      $('cartCopy').classList.add('ok'); clearTimeout(okT); okT = setTimeout(() => $('cartCopy').classList.remove('ok'), 2000);
    } catch { getSelection().selectAllChildren($('cartId')); $('cartM').textContent = 'O ID está selecionado: copie com Ctrl+C.'; }
  });
  $('cartGo').addEventListener('click', () => {
    const id = codigo(); // copia e abre no mesmo clique, senão o navegador barra a aba nova
    const copia = navigator.clipboard ? navigator.clipboard.writeText(id) : Promise.reject();
    window.open(DISCORD, '_blank', 'noopener');
    copia.then(() => { $('cartM').innerHTML = 'ID copiado. No Discord, cole no canal <b>id</b> que o ticket abre sozinho.'; }, () => { getSelection().selectAllChildren($('cartId')); $('cartM').innerHTML = 'Copie o ID acima e cole no canal <b>id</b> do Discord.'; });
  });
  if (!fim) fim = sorteia();
  desenhar();
})();
