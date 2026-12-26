// Tercera persona: sigue con suavidad, evita muros y recibe los impactos.
import * as THREE from 'three';
const O = new THREE.Vector3(), D = new THREE.Vector3(), R = new THREE.Vector3();
export class Camara {
  constructor() { this.c = new THREE.PerspectiveCamera(46, 1, .12, 420); this.az = 0; this.el = .12; this.foco = new THREE.Vector3(0, 1.4, 0); this.dist = 4.9; this.temblor = 0; this.empuje = 0; this.zoom = 0; this.dir = new THREE.Vector3(); this.t = 0; this.quieto = 9; }
  medida(w, h) { this.c.aspect = w / h; this.vert = h > w; this.base = this.vert ? 58 : 44; this.c.updateProjectionMatrix(); }
  impacto(dir, f = 1) { this.temblor = Math.max(this.temblor, .85 * f); this.empuje = 1; this.dir.copy(dir); }
  actualizar(dt, heroe, giro, escena, carga) {
    const p = heroe.raiz.position; this.az -= giro.x; this.el = THREE.MathUtils.clamp(this.el + giro.y * .7, -.10, .95); this.quieto = giro.x || giro.y ? 0 : this.quieto + dt;
    if (heroe.rapidez > 1 && this.quieto > .7 && !heroe.ocupado) { let d = heroe.rumbo + Math.PI - this.az; d = Math.atan2(Math.sin(d), Math.cos(d)); if (Math.abs(d) < 2.5) this.az += d * (1 - Math.exp(-.85 * dt)) * Math.min(1, heroe.rapidez / 5); }
    const k = 1 - Math.exp(-11 * dt); this.foco.x += (p.x - this.foco.x) * k; this.foco.z += (p.z - this.foco.z) * k; this.foco.y += (p.y + 1.36 - this.foco.y) * (1 - Math.exp(-7 * dt));
    this.zoom += (carga - this.zoom) * (1 - Math.exp(-9 * dt)); this.empuje *= Math.exp(-6.5 * dt); this.temblor *= Math.exp(-7.5 * dt); this.t += dt;
    const ce = Math.cos(this.el), quiereD = this.dist * (this.vert ? 1.04 : 1) - this.zoom * .75 + this.empuje * .9; D.set(Math.sin(this.az) * ce, Math.sin(this.el), Math.cos(this.az) * ce); R.set(Math.cos(this.az), 0, -Math.sin(this.az)); O.copy(this.foco).addScaledVector(R, this.vert ? .22 : .50);
    let d = quiereD; for (let i = 1; i <= 12; i++) { const e = quiereD * i / 12; V.copy(O).addScaledVector(D, e); if (escena.chocar(V, .28, true)) { d = quiereD * (i - 1) / 12; break; } } this.dReal = (this.dReal ?? d) + (d - (this.dReal ?? d)) * (d < (this.dReal ?? d) ? .6 : 1 - Math.exp(-5 * dt));
    const c = this.c; c.position.copy(O).addScaledVector(D, Math.max(1.2, this.dReal)); c.position.y = Math.max(c.position.y, .42);
    const s = this.temblor * this.temblor, t = this.t; c.position.x += Math.sin(t * 71) * .11 * s; c.position.y += Math.sin(t * 83 + 1) * .13 * s; c.lookAt(V.copy(O).addScaledVector(this.dir, this.empuje * .22)); c.rotation.z += Math.sin(t * 62 + 2) * .020 * s;
    const f = this.base - this.zoom * 3.5 + this.empuje * 7.5; if (Math.abs(f - c.fov) > .01) { c.fov = f; c.updateProjectionMatrix(); } c.updateMatrixWorld();
  }
}
const V = new THREE.Vector3();
