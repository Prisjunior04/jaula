// Banco de pruebas de la captura de movimiento (modo cámara).
// Carga el juego en un navegador sin pantalla, le da poses corporales sintéticas conocidas
// (como si vinieran del detector de la cámara) y compara, fotograma a fotograma:
//   1) el movimiento "real" (la pose sintética),
//   2) los puntos corporales que recibe el juego (con temblor añadido, como el detector real),
//   3) el esqueleto 3D del peleador.
// Mide retraso, estabilidad (temblor) y diferencia de trayectoria (ángulo de cada hueso).
//
// Uso: node pruebas/mocap.js                  (sirve el juego en un puerto local y lo prueba)
//      node pruebas/mocap.js --json           (salida en JSON)
//      node pruebas/mocap.js --modo=asistido  (el control antiguo, para comparar)
//      node pruebas/mocap.js --foto=directo --salida=foto.png   (foto del juego con el panel de medidas;
//                                              poses: directo, gancho, brazos, inclinado, pierna)
// Opciones: --lat=45 (ms de retraso del detector), --fps=30 (fotogramas del detector), --ruido=0.006 (m),
//           --solo=N (solo la prueba N), --traza (posición de la muñeca izquierda, real | peleador),
//           --set=clave:valor,... (ajustes de WC para probar filtros: fmc, fb, fdc, rmc, rb, rcap, pk, ph, pv0, pv1)
const http = require('http'), fs = require('fs'), path = require('path');
const {chromium} = require('playwright');
const arg = (k, d) => { const a = process.argv.find(s => s.startsWith('--' + k + '=')); return a ? +a.split('=')[1] : d; };
const SET = Object.fromEntries(((process.argv.find(s => s.startsWith('--set=')) || '--set=').slice(6)).split(',').filter(Boolean).map(kv => { const [k, v] = kv.split(':'); return [k, +v]; }));
const ONLY = arg('solo', -1);
const MODO = (process.argv.find(s => s.startsWith('--modo=')) || '--modo=fiel').split('=')[1];
const ROOT = path.join(__dirname, '..'), LAT = arg('lat', 45), DFPS = arg('fps', 30), NOISE = arg('ruido', 0.006), JSONOUT = process.argv.includes('--json');
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm', '.task': 'application/octet-stream'};

function serve() {
  return new Promise(res => {
    const s = http.createServer((q, r) => {
      const f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0]));
      if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); r.end(); return; }
      r.writeHead(200, {'content-type': MIME[path.extname(f)] || 'application/octet-stream'}); fs.createReadStream(f).pipe(r);
    });
    s.listen(0, () => res(s));
  });
}

// ---------- todo lo que sigue corre dentro de la página ----------
function inPage(cfg) {
  const {LAT, DFPS, NOISE, MODO} = cfg, W = JAULA.wc, WC = W.WC;
  W.CFG.wcf = MODO == 'asistido' ? 0 : 1; Object.assign(WC, cfg.SET); if (cfg.SET.dbgs) WC.dbgS = [];
  // generador de números pseudoaleatorios (repetible)
  let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const gauss = () => { let u = 0; for (let i = 0; i < 6; i++) u += rnd(); return (u - 3) / Math.sqrt(.5); };
  const V = {a: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], s: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], m: (a, k) => [a[0] * k, a[1] * k, a[2] * k],
    d: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], l: a => Math.hypot(a[0], a[1], a[2]), n: a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
    x: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], mix: (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k]};
  const ry = (p, a) => [p[0] * Math.cos(a) + p[2] * Math.sin(a), p[1], -p[0] * Math.sin(a) + p[2] * Math.cos(a)];
  const rx = (p, a) => [p[0], p[1] * Math.cos(a) - p[2] * Math.sin(a), p[1] * Math.sin(a) + p[2] * Math.cos(a)];
  const rz = (p, a) => [p[0] * Math.cos(a) - p[1] * Math.sin(a), p[0] * Math.sin(a) + p[1] * Math.cos(a), p[2]];
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  // dos huesos: hombro A, objetivo T, largos l1 y l2, polo (hacia dónde apunta el codo)
  const ik = (A, T, l1, l2, pole) => { const v = V.s(T, A), D = V.n(v), d = Math.min(V.l(v), (l1 + l2) * .999), c = Math.max(-1, Math.min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))), pp = V.n(V.s(pole, V.m(D, V.d(pole, D)))); return [V.a(A, V.a(V.m(D, c * l1), V.m(pp, Math.sqrt(1 - c * c) * l1))), V.a(A, V.m(D, d))]; };

  // ---------- cuerpo sintético del jugador (metros; x = su izquierda, y = arriba, z = hacia la cámara) ----------
  const UA = .30, FA = .27, TH = .45, SH = .43;
  function body(q) {
    // q: py (giro cadera), cy (giro hombros), ln (inclinación adelante), sd (inclinación lateral), cr (agacharse, m), hy/hp/hr (cabeza), arms [{w:[x,y,z] relativo al hombro, pole}], legs
    const P = new Array(33);
    const hipC = [0, -q.cr, 0];
    const hipL = V.a(hipC, ry([.1, 0, 0], q.py)), hipR = V.a(hipC, ry([-.1, 0, 0], q.py));
    // tronco: inclinación en el marco de la cadera girada, luego giro de hombros
    const sp = p => { let r = rx(p, q.ln); r = rz(r, -q.sd); return ry(r, q.cy); };
    const neck = V.a(hipC, sp([0, .52, 0]));
    const shL = V.a(hipC, sp(ry([.19, .5, 0], 0))), shR = V.a(hipC, sp([-.19, .5, 0]));
    const head = p => V.a(neck, sp(ry(rx(rz(p, -q.hr), q.hp), q.hy)));
    P[0] = head([0, .11, .1]); P[2] = head([.035, .14, .08]); P[5] = head([-.035, .14, .08]); P[1] = head([.02, .14, .085]); P[3] = head([.05, .14, .075]); P[4] = head([-.02, .14, .085]); P[6] = head([-.05, .14, .075]);
    P[7] = head([.075, .12, -.01]); P[8] = head([-.075, .12, -.01]); P[9] = head([.025, .08, .09]); P[10] = head([-.025, .08, .09]);
    P[11] = shL; P[12] = shR;
    for (const s of [0, 1]) {
      const S = s ? shR : shL, a = q.arms[s], T = V.a(S, a.w), [E, Wr] = ik(S, T, UA, FA, a.pole || [s ? -1 : 1, -1, -.2]);
      P[13 + s] = E; P[15 + s] = Wr;
      const fd = V.n(V.s(Wr, E)), side = V.n(V.x(fd, a.palm || [0, 0, 1]));
      const k = V.a(Wr, V.m(fd, .08));
      P[17 + s] = V.a(k, V.m(side, s ? .03 : -.03)); P[19 + s] = V.a(k, V.m(side, s ? -.03 : .03)); P[21 + s] = V.a(Wr, V.a(V.m(fd, .03), [0, .03, 0]));
    }
    P[23] = hipL; P[24] = hipR;
    for (const s of [0, 1]) {
      const H = s ? hipR : hipL, g = q.legs[s], A = [g[0], -.93 + .09, g[1]], [K, An] = ik(H, A, TH, SH, [0, 0, 1]);
      P[25 + s] = K; P[27 + s] = An; P[29 + s] = V.a(An, [0, -.06, -.05]); P[31 + s] = V.a(An, [0, -.08, .15]);
    }
    return P;
  }
  // postura de guardia
  const G0 = () => ({py: -.25, cy: -.3, ln: .12, sd: 0, cr: 0, hy: 0, hp: .1, hr: 0,
    arms: [{w: [-.07, .17, .22], pole: [1, -1, -.3]}, {w: [.08, .15, .16], pole: [-1, -1, -.3]}], legs: [[.14, .18], [-.16, -.2]]});
  const clone = o => JSON.parse(JSON.stringify(o));
  // cada movimiento devuelve la pose a los t segundos
  const punch = (s, ext, Tout, Thold, Tback, mod) => t => { const q = G0(), a = q.arms[s], w0 = a.w;
    const u = t < Tout ? ss(0, 1, t / Tout) : t < Tout + Thold ? 1 : 1 - ss(0, 1, (t - Tout - Thold) / Tback);
    a.w = V.mix(w0, ext, u); if (mod) mod(q, u, a); return q; };
  const hookF = Tg => t => { const q = G0(), a = q.arms[0], u = t < Tg ? ss(0, 1, t / Tg) : 1 - ss(0, 1, (t - Tg - .09) / .25), ang = -1.3 * u;
      a.w = V.mix([-.07, .17, .22], [-.2 * Math.cos(ang * 1.2) - .05, .1, .25 + .1 * Math.sin(-ang)], u); a.pole = V.n(V.mix([1, -1, -.3], [.2, 1, -.4], u)); q.cy = -.3 - .5 * u; q.py = -.25 - .3 * u; return q; };
  const TESTS = [
    {n: 'Quieto en guardia (temblor)', T: 2.5, f: t => G0()},
    {n: 'Jab explosivo (100 ms)', T: 1.2, f: punch(0, [-.02, .14, .55], .1, .05, .18, (q, u) => { q.cy = -.3 - .12 * u; })},
    {n: 'Jab lento (800 ms)', T: 2.4, f: punch(0, [-.02, .14, .55], .8, .1, .8, (q, u) => { q.cy = -.3 - .12 * u; })},
    {n: 'Directo con giro de cadera', T: 1.4, f: punch(1, [.12, .13, .56], .14, .05, .22, (q, u) => { q.cy = -.3 + .75 * u; q.py = -.25 + .45 * u; q.ln = .12 + .1 * u; })},
    {n: 'Gancho de izquierda', T: 1.4, f: hookF(.16)},
    {n: 'Uppercut de derecha', T: 1.4, f: t => { const q = G0(), a = q.arms[1], u = t < .18 ? ss(0, 1, t / .18) : 1 - ss(0, 1, (t - .26) / .25);
      a.w = V.mix([.08, .15, .16], [.12, .22, .34], u); a.w[1] -= .25 * Math.sin(Math.min(1, t / .1) * Math.PI) * (t < .1 ? 1 : 0); a.pole = [-1, -1, .3]; q.cy = -.3 + .5 * u; q.cr = .05 * Math.sin(u * Math.PI); return q; }},
    {n: 'Brazo extendido quieto', T: 2.5, f: t => { const q = G0(); q.arms[0].w = V.mix([-.07, .17, .22], [-.02, .05, .56], ss(0, .4, t)); return q; }},
    {n: 'Bajar los brazos', T: 2.5, f: t => { const q = G0(), u = ss(0, .6, t); q.arms[0].w = V.mix([-.07, .17, .22], [.04, -.55, .05], u); q.arms[1].w = V.mix([.08, .15, .16], [-.04, -.55, .05], u); q.arms[0].pole = q.arms[1].pole = [0, 0, -1]; return q; }},
    {n: 'Inclinarse adelante y a un lado', T: 3, f: t => { const q = G0(); q.ln = .12 + .35 * Math.sin(Math.min(1, t / 1.5) * Math.PI); q.sd = .3 * Math.sin(Math.max(0, t - 1.5) / 1.5 * Math.PI); return q; }},
    {n: 'Agacharse (rodillas)', T: 2.5, f: t => { const q = G0(); q.cr = .22 * Math.sin(Math.min(1, t / 2) * Math.PI); return q; }},
    {n: 'Girar e inclinar la cabeza', T: 3, f: t => { const q = G0(); q.hy = .7 * Math.sin(Math.min(1, t / 1.5) * Math.PI); q.hp = .1 + .4 * Math.sin(Math.max(0, t - 1.5) / 1.5 * Math.PI); q.hr = .3 * Math.sin(Math.max(0, t - 1.5) / 1.5 * Math.PI); return q; }},
    {n: 'Paso con la pierna adelantada', T: 2.5, f: t => { const q = G0(), u = Math.sin(Math.min(1, t / 1.6) * Math.PI); q.legs[0] = [.14, .18 + .25 * u]; q.cr = .03 * u; return q; }},
    {n: 'Subir la guardia desde abajo', T: 2.2, guard: .3, f: t => { const q = G0(), u = 1 - ss(.05, .3, t); q.arms[0].w = V.mix([-.07, .17, .22], [.04, -.55, .05], u); q.arms[1].w = V.mix([.08, .15, .16], [-.04, -.55, .05], u); if (u > .5) q.arms[0].pole = q.arms[1].pole = [0, 0, -1]; return q; }},
    {n: 'Guardia cerrada (manos delante de la cara)', T: 2, guard: 0, f: t => { const q = G0(); q.arms[0].w = [-.16, .2, .2]; q.arms[1].w = [.16, .2, .2]; return q; }},
    {n: 'Guardia baja (manos a la barbilla)', T: 2, guard: 0, f: t => { const q = G0(); q.arms[0].w = [-.08, .05, .22]; q.arms[1].w = [.09, .04, .18]; return q; }},
    {n: 'Gancho rápido (120 ms)', T: 1.4, f: t => { const q = G0(), a = q.arms[0], u = t < .12 ? ss(0, 1, t / .12) : 1 - ss(0, 1, (t - .2) / .25);
      a.w = [-.07 + .05 * u - .3 * u * u, .17 - .02 * u, .22 + .16 * Math.sin(u * Math.PI / 2)]; a.pole = V.n(V.mix([1, -1, -.3], [.3, 1, -.3], u)); q.cy = -.3 - .55 * u; q.py = -.25 - .3 * u; return q; }},
  ];

  // ---------- paquete como el del detector: 33 puntos x (x,y,z,visibilidad de imagen + x,y,z de mundo) ----------
  // --real: imita los defectos del detector de verdad (profundidad aplastada y con más ruido, muñeca borrosa en golpes rápidos)
  let prevP = null;
  const pack = (P, noise) => { const d = new Float32Array(33 * 7);
    const hc = V.m(V.a(P[23], P[24]), .5), R = cfg.REAL;
    for (let i = 0; i < 33; i++) { const p = P[i], n = noise ? [gauss() * noise, gauss() * noise, gauss() * noise * (R ? 4 : 1.6)] : [0, 0, 0], q = V.a(p, n), w = V.s(q, hc), k = i * 7;
      if (R) w[2] *= R;
      const sp = prevP ? V.l(V.s(p, prevP[i])) * DFPS : 0, vis = R && (i == 15 || i == 16) && sp > 2.5 ? .35 : R && (i == 13 || i == 14) && sp > 3 ? .55 : .99;
      d[k] = .5 + q[0] * .42; d[k + 1] = .45 - q[1] * .42; d[k + 2] = -q[2]; d[k + 3] = vis; d[k + 4] = w[0]; d[k + 5] = -w[1]; d[k + 6] = -w[2]; }
    prevP = P; return d; };
  // ---------- reloj virtual ----------
  const clock = window.__vt;
  const F = () => JAULA.F[0];
  const local = (f, p) => { const a = f.yaw, x = p[0] - f.x, z = p[2] - f.z; return [x * Math.cos(a) - z * Math.sin(a), p[1], x * Math.sin(a) + z * Math.cos(a)]; };
  const gp = (f, i) => local(f, [f.jp[i * 3], f.jp[i * 3 + 1], f.jp[i * 3 + 2]]);
  const ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, V.d(V.n(a), V.n(b))))) * 180 / Math.PI;
  // huesos a comparar: [nombre, índices jugador, índices peleador]
  const BONES = [['brazo izq', [11, 13], [4, 5]], ['antebrazo izq', [13, 15], [5, 6]], ['brazo der', [12, 14], [7, 8]], ['antebrazo der', [14, 16], [8, 9]],
    ['muslo izq', [23, 25], [10, 11]], ['pierna izq', [25, 27], [11, 12]], ['muslo der', [24, 26], [13, 14]], ['pierna der', [26, 28], [14, 15]],
    ['hombros', [12, 11], [7, 4]], ['caderas', [24, 23], [13, 10]], ['columna', [[23, 24], [11, 12]], [0, 2]], ['cabeza (mirada)', [[7, 8], 0], [3, 16]]];
  const pt = (P, i) => Array.isArray(i) ? V.m(V.a(P[i[0]], P[i[1]]), .5) : P[i];
  const truthDir = (P, a, b) => V.s(pt(P, b), pt(P, a));
  // el rival se queda quieto y no ataca (el código del juego está en un bloque: se le fija la posición y el temporizador de la IA)
  let PIN = null;
  const step = dt => { const r1 = JAULA.F[1]; if (r1 && r1.ai && PIN) { r1.ai.t = 99; r1.ai.bl = 0; r1.ai.q = []; } clock.t += dt * 1000; JAULA.step(1, dt);
    if (PIN && r1) { r1.x = PIN[0]; r1.z = PIN[1]; r1.vx = r1.vz = 0; } };

  // inicia una pelea de entrenamiento con tu peleador de carrera; el rival no ataca ni se mueve
  JAULA.stop(); JAULA.start(0, !cfg.PELEA); JAULA.csMe();
  for (let i = 0; i < 900 && JAULA.s.mode != 'fight'; i++) step(1 / 60);
  const pin = d => { const f0 = F(); PIN = [f0.x + Math.sin(f0.yaw) * d, f0.z + Math.cos(f0.yaw) * d]; };
  pin(2.4);
  WC.on = true; WC.ready = true; WC.vis = 1;
  // calibración: guardia quieta
  W.wcCalStart();
  let tf = clock.t;
  for (let i = 0; i < 90 && WC.calN > 0; i++) { step(1 / 60); if (clock.t - tf >= 1000 / DFPS) { tf = clock.t; W.wcResult(pack(body(G0()), NOISE * .3), clock.t - LAT); } }
  if (!WC.cal) return {error: 'no calibró'};
  // asienta la postura un segundo
  const PS = new Set();
  const runSeq = (fn, T, rec) => {
    const queue = []; let nextF = clock.t, t0 = clock.t, out = [];
    while (clock.t - t0 < T * 1000) {
      // la cámara captura en nextF; el resultado llega LAT ms después
      while (clock.t >= nextF) { const tt = (nextF - t0) / 1000; queue.push({ts: nextF, at: nextF + LAT, P: body(fn(Math.max(0, tt)))}); nextF += 1000 / DFPS; }
      while (queue.length && queue[0].at <= clock.t) { const q = queue.shift(); W.wcResult(pack(q.P, NOISE), q.ts); }
      step(1 / 60); if (F().p) PS.add(F().p);
      if (rec) { const t = (clock.t - t0) / 1000, P = body(fn(t)), f = F(); out.push({t, P, J: Array.from({length: 19}, (_, i) => gp(f, i)), p: f.p ? f.p.k : null, dg: f.dg > 0, blk: f.block}); }
    }
    return out;
  };
  runSeq(t => G0(), 1.2, false);
  // fotos: mantiene una pose, dibuja un fotograma real del juego y deja que la página haga la captura
  if (cfg.FOTO) { const poses = {
      directo: t => TESTS[3].f(Math.min(t, .14)), brazos: t => TESTS[7].f(Math.min(t, 1)),
      inclinado: t => { const q = G0(); q.ln = .45; q.sd = .25; q.cr = .15; q.hy = .5; q.arms[0].w = [.1, .3, .35]; return q; },
      gancho: t => TESTS[4].f(Math.min(t, .12)), pierna: t => TESTS[11].f(Math.min(t, .8))};
    W.CFG.wcd = 1; runSeq(poses[cfg.FOTO], 1.4, false); pin(1.3); runSeq(t => poses[cfg.FOTO](t + 1.4), .3, false); return {foto: true}; }
  const res = [];
  // --pelea: el rival ataca de verdad; daño que te hace con la guardia puesta frente a con los brazos bajados
  if (cfg.PELEA) { const out = {}; const r1 = JAULA.F[1];
    const down = t => { const q = G0(); q.arms[0].w = [.04, -.55, .05]; q.arms[1].w = [-.04, -.55, .05]; q.arms[0].pole = q.arms[1].pole = [0, 0, -1]; return q; };
    for (const [nm, fn] of [['con guardia', t => G0()], ['brazos bajados', down]]) { PIN = null; if (r1.ai) r1.ai.t = 0; runSeq(fn, 1, false); const d0 = r1.dm || 0, h0 = r1.lan || 0; let bt = 0, n = 0;
      const t0 = clock.t; while (clock.t - t0 < 25000) { const fr = runSeq(fn, .5, true); bt += fr.filter(r => r.blk).length; n += fr.length; }
      out[nm] = {danoRecibido: +((r1.dm || 0) - d0).toFixed(1), golpesQueEntran: (r1.lan || 0) - h0, guardiaPct: Math.round(100 * bt / n)}; }
    return {pelea: out}; }
  for (const T of TESTS.filter((_, i) => cfg.ONLY < 0 || i == cfg.ONLY)) {
    runSeq(t => G0(), .6, false);
    const rec = runSeq(T.f, T.T, true);
    // error de ángulo por hueso: hueso del peleador frente al hueso real en el mismo instante
    const e = {}; let tot = 0, nT = 0, mx = 0;
    for (const [nm, a, b] of BONES) { let s = 0, m = 0; for (const r of rec) { const v = ang(truthDir(r.P, a[0], a[1]), V.s(r.J[b[1]], r.J[b[0]])); s += v; m = Math.max(m, v); } e[nm] = [s / rec.length, m]; tot += s / rec.length; nT++; mx = Math.max(mx, m); }
    // retraso: correlación cruzada de la posición de cada muñeca (respecto a su hombro) real vs peleador
    const lagOf = (a, b) => { const sr = rec.map(r => V.s(r.P[a[1]], r.P[a[0]])), sf = rec.map(r => V.s(r.J[b[1]], r.J[b[0]]));
      // cada componente normalizada (media 0, desviación 1); se busca el desplazamiento (pasos de 4 ms, interpolado) que mejor las alinea
      const norm = x => { const m = [0, 1, 2].map(k => x.reduce((s, v) => s + v[k], 0) / x.length), d = [0, 1, 2].map(k => Math.sqrt(x.reduce((s, v) => s + (v[k] - m[k]) ** 2, 0) / x.length)); return {x: x.map(v => v.map((c, k) => d[k] > 1e-3 ? (c - m[k]) / d[k] : 0)), d}; };
      const A = norm(sr), B = norm(sf); if (Math.max(...A.d) < .02) return null;
      const at = (X, f) => { const i = Math.floor(f), k = f - i; if (i < 0 || i + 1 >= X.length) return null; return X[i].map((c, j) => c + (X[i + 1][j] - c) * k); };
      let best = 0, bv = 1e9; for (let L = 0; L <= .3; L += .004) { let e = 0, n = 0; for (let i = 0; i < A.x.length; i++) { const y = at(B.x, i + L * 60); if (!y) continue; for (let j = 0; j < 3; j++) if (A.d[j] > .02) e += (A.x[i][j] - y[j]) ** 2; n++; } if (n > 20 && e / n < bv) { bv = e / n; best = L; } }
      return best * 1000; };
    const lagL = lagOf([11, 15], [4, 6]), lagR = lagOf([12, 16], [7, 9]);
    // temblor: cuánto se mueve la muñeca del peleador fotograma a fotograma cuando la real está quieta
    // temblor en mm: desviación de la muñeca del peleador respecto a su media cuando la real está quieta (solo pruebas sin movimiento)
    let sd = null; if (rec.every(r => V.l(V.s(r.P[15], rec[0].P[15])) < 1e-6 && V.l(V.s(r.P[16], rec[0].P[16])) < 1e-6)) { sd = 0; for (const b of [6, 9]) { const m = [0, 1, 2].map(k => rec.reduce((s, r) => s + r.J[b][k], 0) / rec.length); sd += Math.sqrt(rec.reduce((s, r) => s + V.d(V.s(r.J[b], m), V.s(r.J[b], m)), 0) / rec.length) * 500; } }
    let jit = 0, jn = 0; for (let i = 2; i < rec.length; i++) for (const [a, b] of [[15, 6], [16, 9]]) { const rv = V.l(V.s(rec[i].P[a], rec[i - 1].P[a])); if (rv < 1e-4) { const fv = V.l(V.s(V.s(rec[i].J[b], rec[i - 1].J[b]), V.s(rec[i - 1].J[b], rec[i - 2].J[b]))); jit += fv; jn++; } }
    // velocidad máxima de la muñeca: real frente a peleador (m/s, en escala del jugador)
    const vmax = (idx, fi, j0) => { let m = 0; for (let i = 1; i < rec.length; i++) { const d = V.l(V.s(idx === 'r' ? rec[i].P[fi] : rec[i].J[fi], idx === 'r' ? rec[i - 1].P[fi] : rec[i - 1].J[fi])) * 60; m = Math.max(m, d); } return m; };
    if (cfg.TRAZA == 2) res.push({traza: rec.map((r, i) => i ? [r.t.toFixed(3), (V.l(V.s(r.J[cfg.SIDE ? 9 : 6], rec[i - 1].J[cfg.SIDE ? 9 : 6])) * 60).toFixed(2), (V.l(V.s(r.P[cfg.SIDE ? 16 : 15], rec[i - 1].P[cfg.SIDE ? 16 : 15])) * 60).toFixed(2), r.J[cfg.SIDE ? 9 : 6].map(v => v.toFixed(3)).join(','), r.J[cfg.SIDE ? 7 : 4].map(v => v.toFixed(3)).join(','), r.p || '-'].join(' ') : '').filter(x => x && +x.split(' ')[1] > 1)});
    else if (cfg.TRAZA) res.push({traza: rec.filter((_, i) => i % 2 == 0).map(r => [r.t.toFixed(3), ...V.s(r.P[15], r.P[11]).map(v => v.toFixed(3)), '|', ...V.s(r.J[6], r.J[4]).map(v => v.toFixed(3)), r.p || '-'].join(' '))});
    const evs = [...new Set(rec.map(r => r.p).filter(Boolean))];
    res.push({test: T.n, errMedio: +(tot / nT).toFixed(1), errMax: +mx.toFixed(1), huesos: Object.fromEntries(Object.entries(e).map(([k, v]) => [k, [+v[0].toFixed(1), +v[1].toFixed(1)]])),
      retrasoMs: [lagL, lagR].map(v => v == null ? null : Math.round(v)), temblorMm: jn ? +(jit / jn * 1000).toFixed(2) : null, temblorDesv: sd == null ? null : +sd.toFixed(2),
      vMuneca: {real: +Math.max(vmax('r', 15), vmax('r', 16)).toFixed(2), peleador: +Math.max(vmax('f', 6), vmax('f', 9)).toFixed(2)}, eventos: evs, esquiva: rec.some(r => r.dg), guardia: T.guard != null ? (() => { const g = rec.filter(r => r.t >= T.guard), fb = rec.find(r => r.t >= T.guard && r.blk); return {pct: Math.round(100 * g.filter(r => r.blk).length / g.length), ms: fb ? Math.round((fb.t - T.guard) * 1000) : null}; })() : rec.filter(r => r.blk).length ? {pct: Math.round(100 * rec.filter(r => r.blk).length / rec.length)} : null});
  }
  // impacto real: el rival quieto delante; el daño solo debe llegar si tu guante lo alcanza y si hubo un golpe de verdad
  const imp = [];
  if (cfg.ONLY < 0) for (const [nm, fn, T] of [['Jab explosivo', TESTS[1].f, 1.2], ['Directo con giro', TESTS[3].f, 1.4], ['Gancho', TESTS[4].f, 1.4], ['Gancho rápido', TESTS[15].f, 1.4], ['Uppercut', TESTS[5].f, 1.4], ['Jab lento (empujar despacio)', TESTS[2].f, 2.4], ['Brazo extendido quieto', TESTS[6].f, 2.5]]) for (const d of [.8, 1.0, 1.3]) {
    const r1 = JAULA.F[1]; runSeq(t => G0(), .8, false); const f = F(); pin(d); f.vx = f.vz = 0;
    runSeq(t => G0(), .5, false); PS.clear(); const hp0 = F().dm || 0; runSeq(fn, T, false); runSeq(t => G0(), .4, false); const dmg = (F().dm || 0) - hp0;
    imp.push({golpe: nm, distancia: d, eventos: [...PS].map(p => p.k + (p.cw ? ' (conecta)' : p.hit ? ' (falla, a ' + (p.md * 100).toFixed(1) + ' cm)' : ' (sin resolver)')).join(', ') || 'ningún golpe', dmg}); }
  if (cfg.SET.dbgs) res.push({traza: WC.dbgS});
  return {res, imp};
}

(async () => {
  const srv = await serve(), port = srv.address().port;
  const b = await chromium.launch(), p = await b.newPage({viewport: {width: 1000, height: 620}});
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await p.addInitScript(() => { const vt = window.__vt = {t: 1000, real: false}; const o = performance.now.bind(performance); performance.now = () => vt.real ? o() : vt.t; });
  await p.goto(`http://localhost:${port}/index.html`);
  await p.waitForFunction(() => window.JAULA && JAULA.wc);
  const r = await p.evaluate(inPage, {LAT, DFPS, NOISE, MODO, SET, ONLY, TRAZA: process.argv.includes('--traza2') ? 2 : process.argv.includes('--traza'), SIDE: process.argv.includes('--der'), REAL: arg('real', 0), PELEA: process.argv.includes('--pelea'), FOTO: (process.argv.find(s => s.startsWith('--foto=')) || '').slice(7)});
  if (r.foto) { await p.waitForTimeout(400); await p.evaluate(() => { const c = window.__vt; for (let i = 0; i < 8; i++) { c.t += 16.7; JAULA.step(1, 1 / 60); } JAULA.draw(); }); await p.screenshot({path: (process.argv.find(s => s.startsWith('--salida=')) || '--salida=' + path.join(__dirname, 'foto.png')).slice(9)}); await b.close(); srv.close(); console.log('foto lista'); return; }
  await b.close(); srv.close();
  if (errs.length) console.error('Errores en la página:', errs.slice(0, 5));
  if (r.pelea) { console.log('Pelea con el rival atacando (25 s cada una):'); for (const [k, v] of Object.entries(r.pelea)) console.log(`  ${k}: daño recibido ${v.danoRecibido}, golpes que entran ${v.golpesQueEntran}, guardia puesta ${v.guardiaPct}% del tiempo`); return; }
  if (JSONOUT) { console.log(JSON.stringify(r, null, 1)); return; }
  if (r.error) { console.error(r.error); process.exit(1); }
  console.log(`Modo: ${MODO} · detector simulado: ${DFPS} fps, ${LAT} ms de retraso, temblor ${NOISE * 1000} mm\n`);
  for (const x of r.res) {
    if (x.traza) { console.log(x.traza.join('\n')); continue; }
    console.log(`${x.test}\n  error medio ${x.errMedio}°, máx ${x.errMax}° · retraso izq/der ${x.retrasoMs.map(v => v == null ? '—' : v + ' ms').join(' / ')} · temblor ${x.temblorMm ?? '—'} mm/f²${x.temblorDesv != null ? ' (desviación ' + x.temblorDesv + ' mm)' : ''} · v muñeca real ${x.vMuneca.real} m/s, peleador ${x.vMuneca.peleador} m/s${x.eventos.length ? ' · golpe: ' + x.eventos.join(',') : ''}${x.esquiva ? ' · esquiva' : ''}${x.guardia ? ' · guardia ' + x.guardia.pct + '% del tiempo' + (x.guardia.ms != null ? ', puesta a los ' + x.guardia.ms + ' ms' : '') : ''}`);
    console.log('  ' + Object.entries(x.huesos).map(([k, v]) => `${k} ${v[0]}°`).join(' · '));
  }
  if (r.imp && r.imp.length) { console.log('\nImpacto contra el rival (quieto delante):'); for (const x of r.imp) console.log(`  ${x.golpe} a ${x.distancia} m: ${x.eventos}${x.dmg > 0 ? ' · daño ' + x.dmg.toFixed(1) : ''}`); }
  const m = r.res.reduce((s, x) => s + x.errMedio, 0) / r.res.length;
  console.log(`\nError medio global: ${m.toFixed(1)}°`);
})();
