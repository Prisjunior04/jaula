// Coreografía del puñetazo: anticipación -> salida -> impacto (pausa) -> seguimiento.
import * as THREE from 'three';
import { T_GOLPE } from './heroe.js';
import { U } from './materiales.js';
const P = new THREE.Vector3(), D = new THREE.Vector3();
export class Golpe {
  constructor(j) { this.j = j; this.pausa = 0; this.previo = -1; this.pol = 0; }
  iniciar(dir) {
    const { heroe: h, objetos: o, sonido: s } = this.j; if (Math.hypot(dir.x, dir.z) > .2) h.rumbo = Math.atan2(dir.x, dir.z); const obj = o.buscar(h.raiz.position, h.rumbo); if (!h.golpear()) return; this.obj = obj; if (obj) h.rumbo0 = Math.atan2(obj.p.x - h.raiz.position.x, obj.p.z - h.raiz.position.z); else h.rumbo0 = h.rumbo; this.previo = 0; s.carga();
  }
  /** Devuelve la escala de tiempo de este fotograma. */
  ritmo(real) { if (this.pausa > 0) { this.pausa -= real; return .03; } return 1; }
  carga() { const t = this.j.heroe.tGolpe; return t >= 0 && t < T_GOLPE.salida ? THREE.MathUtils.smoothstep(t, .04, .30) : 0; }
  actualizar(dt) {
    const { heroe: h, fx, camara, sonido, objetos, escena } = this.j, t = h.tGolpe, a = this.previo; h.mat.uniforms.uCarga.value = this.carga() * .8; if (t < 0) { this.previo = -1; return; } const p = h.raiz.position;
    if (t < T_GOLPE.impacto) { let d = h.rumbo0 - h.rumbo; d = Math.atan2(Math.sin(d), Math.cos(d)); h.rumbo += d * (1 - Math.exp(-16 * dt)); } D.set(Math.sin(h.rumbo), 0, Math.cos(h.rumbo));
    if (t > .06 && t < .30) { this.pol -= dt; if (this.pol <= 0) { this.pol = .045; fx.carga(p); } }
    const cruza = k => a < k && t >= k;
    if (cruza(T_GOLPE.salida)) { fx.salida(p, D); sonido.silbido(); const l = this.obj ? Math.hypot(this.obj.p.x - p.x, this.obj.p.z - p.z) - 1.28 : 1.0; this.avance = THREE.MathUtils.clamp(l, -.35, 2.3); this.hecho = 0; }
    if (t >= T_GOLPE.salida && a < T_GOLPE.impacto) { const k = Math.min(1, (t - T_GOLPE.salida) / (T_GOLPE.impacto - T_GOLPE.salida)), e = 1 - (1 - k) ** 2; p.addScaledVector(D, (e - this.hecho) * this.avance); this.hecho = e; }
    if (t > T_GOLPE.salida - .02 && t < .60) fx.estela(h.puno(P), camara.c);
    if (cruza(T_GOLPE.impacto)) {
      h.puno(P); P.addScaledVector(D, .12); const n = objetos.impacto(P, D, this.obj), lleno = !!this.obj; fx.impacto(P, D, escena.altura(p.x, p.z), lleno, camara.c); camara.impacto(D, lleno ? 1.1 : .85); sonido.impacto(lleno); this.pausa = lleno ? .10 : .065; try { navigator.vibrate?.(lleno ? [18, 30, 45] : 30); } catch { /* no disponible */ }
    }
    this.previo = t;
  }
}
