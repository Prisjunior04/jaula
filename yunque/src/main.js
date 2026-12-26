// YUNQUE · etapa 1: demo visual. Punto de entrada y bucle principal.
import * as THREE from 'three';
import { cargarTodo } from './recursos.js';
import { PERFILES, perfilInicial, recordar } from './calidad.js';
import { U } from './materiales.js';
import { Escena } from './escena.js';
import { reducir } from './lod.js';
import { Heroe } from './heroe.js';
import { Camara } from './camara.js';
import { Controles } from './controles.js';
import { Objetos } from './objetos.js';
import { Efectos } from './efectos.js';
import { Golpe } from './golpe.js';
import { Sonido } from './sonido.js';

const $ = s => document.querySelector(s), params = new URLSearchParams(location.search), lienzo = $('#juego'), carga = $('#carga');
const fallo = m => { carga.querySelector('span').textContent = m; carga.classList.remove('fuera'); };
async function iniciar() {
  let renderer; try { renderer = new THREE.WebGLRenderer({ canvas: lienzo, antialias: true, powerPreference: 'high-performance', stencil: false }); } catch { return fallo('Este navegador no tiene WebGL 2 disponible.'); }
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.info.autoReset = false;
  const R = await cargarTodo(renderer, k => { carga.querySelector('i').style.width = k * 100 + '%'; });
  let cuerpo; R.heroe.scene.traverse(o => { if (o.isSkinnedMesh && o.material.name === 'heroe') cuerpo = o; }); const lod = await reducir(cuerpo.geometry);
  const escena = new Escena(R), heroe = new Heroe(R.heroe, lod), camara = new Camara(), control = new Controles(lienzo), sonido = new Sonido(), objetos = new Objetos(escena.scene, R.objetos, R.tex, R.datos), fx = new Efectos(escena.scene, R.tex, objetos); objetos.fx = fx;
  const j = { renderer, escena, heroe, camara, control, sonido, objetos, fx }, golpe = j.golpe = new Golpe(j); escena.scene.add(heroe.raiz); heroe.raiz.position.set(0, R.datos.suelo, 2.2); camara.foco.copy(heroe.raiz.position).setY(1.5);
  let perfil = perfilInicial(), W = 0, H = 0; const bCal = $('#calidad'), bSon = $('#sonido');
  const medir = () => { W = innerWidth; H = innerHeight; const p = PERFILES[perfil], pr = Math.min(devicePixelRatio || 1, p.pixeles); renderer.setPixelRatio(pr); renderer.setSize(W, H, false); U.uResol.value.set(W * pr, H * pr); camara.medida(W, H); };
  const aplicar = n => { perfil = n; const p = PERFILES[n]; escena.calidad(p); fx.calidad(p); objetos.calidad(p); heroe.calidad(p); bCal.textContent = 'Calidad: ' + p.nombre; medir(); };
  aplicar(perfil); addEventListener('resize', medir); bCal.onclick = () => { const n = perfil === 'alta' ? 'rendimiento' : 'alta'; aplicar(n); recordar(n); $('#aviso').hidden = true; bCal.blur(); }; bSon.onclick = () => { sonido.iniciar(); const s = sonido.alternar(); bSon.textContent = 'Sonido: ' + (s ? 'Sí' : 'No'); bSon.setAttribute('aria-pressed', s); bSon.blur(); };
  addEventListener('pointerdown', () => sonido.iniciar()); addEventListener('keydown', () => sonido.iniciar(), { once: true });
  lienzo.addEventListener('webglcontextlost', e => { e.preventDefault(); fallo('Se perdió el contexto gráfico. Recarga la página.'); });
  const quiere = new THREE.Vector3(), dir = new THREE.Vector3(), foco = new THREE.Vector3(), verFps = params.has('fps') ? $('#fps') : null; if (verFps) verFps.hidden = false; let faseP = 0;
  j.paso = real => {
    const e = control.leer(), s = Math.sin(camara.az), c = Math.cos(camara.az); quiere.set(e.x * c + e.y * s, 0, -e.x * s + e.y * c); if (e.golpe) golpe.iniciar(quiere);
    const dt = real * golpe.ritmo(real); U.uTiempo.value += dt; heroe.actualizar(dt, quiere, escena, U.uTiempo.value); objetos.chocar(heroe.raiz.position, .34); golpe.actualizar(dt); objetos.actualizar(dt, escena, heroe.raiz.position);
    const f = Math.floor(heroe.fase * 2 + .15); if (f !== faseP && heroe.rapidez > 1) { faseP = f; const k = heroe.rapidez / 5.8; sonido.paso(k); if (k > .7) fx.polvoPaso(heroe.raiz.position, dir.set(Math.sin(heroe.rumbo), 0, Math.cos(heroe.rumbo))); }
    fx.humoM.material.uniforms.uLuz.value = heroe.enSol; camara.actualizar(real, heroe, e.giro, escena, golpe.carga()); fx.actualizar(dt, real, camara.c);
  };
  j.dibujar = () => { renderer.info.reset(); foco.copy(heroe.raiz.position).add(dir.set(-Math.sin(camara.az) * 1.4, .6, -Math.cos(camara.az) * 1.4)); escena.sombra(renderer, foco); renderer.render(escena.scene, camara.c); };
  // compila todo antes de mostrar la escena: el primer golpe no se traba
  const oc = [...fx.gr, fx.suelo, fx.aire, fx.aire2, fx.dest, fx.traz, fx.est, fx.lin, ...Object.values(objetos.frag).flat().flatMap(s => s.l.map(f => f.g))], v = oc.map(o => o.visible); oc.forEach(o => { o.visible = true; }); j.paso(1 / 60); renderer.compile(escena.scene, camara.c); j.dibujar(); oc.forEach((o, i) => { o.visible = v[i]; });
  carga.classList.add('fuera'); setTimeout(() => { carga.hidden = true; carga.style.display = 'none'; }, 600);
  let ant = performance.now(), n = 0, ac = 0, lentos = 0, avisado = false;
  const bucle = a => {
    const d = Math.min(.05, (a - ant) / 1000), bruto = a - ant; ant = a; j.paso(d); j.dibujar(); n++; ac += bruto;
    if (ac >= 1000) { const fps = n * 1000 / ac; if (verFps) verFps.textContent = `${fps.toFixed(0)} FPS · ${renderer.info.render.calls} dibujos · ${(renderer.info.render.triangles / 1000).toFixed(0)}k`; n = ac = 0; lentos = fps < 40 && document.visibilityState === 'visible' ? lentos + 1 : 0; if (lentos >= 6 && !avisado && perfil === 'alta') { avisado = true; sugerir(); } }
  };
  const sugerir = () => { const a = $('#aviso'); a.innerHTML = '<span>El juego va por debajo de 40 FPS.</span><button type="button">Usar Rendimiento</button><button type="button" style="background:transparent">Seguir en Alta</button>'; a.hidden = false; const [s, no] = a.querySelectorAll('button'); s.onclick = () => bCal.click(); no.onclick = () => { a.hidden = true; }; };
  globalThis.yunque = j; if (!params.has('prueba')) renderer.setAnimationLoop(bucle); document.documentElement.dataset.listo = '1';
}
iniciar().catch(e => { console.error(e); fallo('No se pudo cargar la demo: ' + e.message); });
