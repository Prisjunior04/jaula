// Héroe: modelo, expresiones, mezcla de animaciones, tela y pelo con muelles, y el golpe.
import * as THREE from 'three';
import { matHeroe, matContorno, matRostro } from './materiales.js';
import { CAPA_SOMBRA } from './escena.js';

const V = new THREE.Vector3(), V2 = new THREE.Vector3(), V3 = new THREE.Vector3(), Q = new THREE.Quaternion(), Q2 = new THREE.Quaternion();
export const T_GOLPE = { carga: .10, salida: .37, impacto: .465, fin: 1.25 };      // segundos dentro del clip "golpe"

export class Heroe {
  constructor(gltf, lod) {
    this.raiz = new THREE.Group(); const m = this.modelo = gltf.scene; this.raiz.add(m); this.vel = new THREE.Vector3(); this.rumbo = Math.PI; this.raiz.rotation.y = this.rumbo; this.enSol = 1;
    const mallas = []; m.traverse(o => o.isMesh && mallas.push(o));
    for (const o of mallas) {
      const t = o.material.map; t.colorSpace = THREE.NoColorSpace; t.anisotropy = 4; t.needsUpdate = true; o.frustumCulled = false; const n = o.name || o.parent.name;
      if (/ojos|cejas|boca/.test(n)) { o.material = matRostro(t); this[n.match(/ojos|cejas|boca/)[0]] = o.material; o.renderOrder = n.includes('cejas') ? 4 : 3; }
      else {
        o.material = this.mat = matHeroe(t); this.cuerpo = o; this.geo = { alta: o.geometry, medio: lod.medio }; const gemela = (g, m) => { const c = new THREE.SkinnedMesh(g, m); c.bind(o.skeleton, o.bindMatrix); c.frustumCulled = false; c.position.copy(o.position); c.quaternion.copy(o.quaternion); c.scale.copy(o.scale); o.parent.add(c); return c; };
        this.contorno = gemela(o.geometry, matContorno(t)); gemela(lod.sombra, o.material).layers.set(CAPA_SOMBRA);      // sombra con malla reducida
      }
    }
    this.h = {}; m.traverse(o => { if (o.isBone) this.h[o.name] = o; });
    this.mixer = new THREE.AnimationMixer(m); this.a = {};
    for (const c of gltf.animations) { c.tracks = c.tracks.filter(t => !/^(faja|coleta)/.test(t.name) && !(t.name.endsWith('.scale')) && !(t.name.endsWith('.position') && !t.name.startsWith('pelvis'))); this.a[c.name] = this.mixer.clipAction(c); }
    for (const k of ['reposo', 'caminar', 'correr']) { this.a[k].play(); this.a[k].setEffectiveWeight(k === 'reposo' ? 1 : 0); }
    this.a.golpe.setLoop(THREE.LoopOnce).clampWhenFinished = true; this.peso = { r: 1, c: 0, k: 0, g: 0 }; this.tGolpe = -1; this.parp = 2; this.cara('sereno');
    this.muelles = [this.#cadena(['coleta_1', 'coleta_2'], 150, 9, .55), this.#cadena(['faja_a1', 'faja_a2', 'faja_a3'], 95, 6.5, 1), this.#cadena(['faja_b1', 'faja_b2', 'faja_b3'], 105, 6.5, 1)];
  }
  calidad(p) { const g = this.geo[p.mallaHeroe]; this.cuerpo.geometry = this.contorno.geometry = g; const d = this.mat.defines; if (p.autosombra) d.AUTOSOMBRA = 1; else delete d.AUTOSOMBRA; this.mat.needsUpdate = true; }
  // ---- expresiones: celdas del atlas dibujado
  cara(e) { if (this.expr === e) return; this.expr = e; const [o, c, b] = { sereno: [0, 0, 0], decidido: [1, 1, 0], tenso: [1, 1, 1], grito: [1, 1, 2] }[e]; this.ojoBase = o; this.cejas.uniforms.uCelda.value.set(c * .25, .25); this.boca.uniforms.uCelda.value.set(b * .25, .5); }
  #parpadeo(dt) { this.parp -= dt; const p = this.parp, o = this.expr === 'sereno' || this.expr === 'decidido' ? (p < 0 ? 3 : p < .05 ? 2 : this.ojoBase) : this.ojoBase; if (p < -.07) this.parp = 1.6 + Math.random() * 3.4; this.ojos.uniforms.uCelda.value.set(o * .25, 0); }
  // ---- muelles: cada hueso persigue su pose con inercia, gravedad y viento
  #cadena(n, rig, amort, peso) {
    const b = n.map(k => this.h[k]); b.forEach(o => { o.userData.rep = o.quaternion.clone(); });
    return { rig, amort, peso, n: b.map((o, i) => { const sig = b[i + 1], loc = sig ? sig.position.clone() : b[i].position.clone().multiplyScalar(1).setLength(b[i - 1] ? b[i].position.length() : .15); return { o, loc, L: 0, p: new THREE.Vector3(), v: new THREE.Vector3(), ini: false }; }) };
  }
  #muelle(c, dt, t) {
    for (const e of c.n) {
      const o = e.o, pa = o.parent; o.quaternion.copy(o.userData.rep); o.updateWorldMatrix(false, false); const cab = V.setFromMatrixPosition(o.matrixWorld), pun = V2.copy(e.loc).applyMatrix4(o.matrixWorld); if (!e.ini || e.p.distanceTo(pun) > 1.6) { e.p.copy(pun); e.v.set(0, 0, 0); e.ini = true; e.L = cab.distanceTo(pun); }
      const F = V3.copy(pun).sub(e.p).multiplyScalar(c.rig); F.y -= 2.2 * c.peso; F.x += Math.sin(t * 1.7 + e.L * 30) * 1.1 * c.peso; F.z += Math.sin(t * 2.3 + 1) * .7 * c.peso; e.v.addScaledVector(F, dt).multiplyScalar(Math.exp(-c.amort * dt)); e.p.addScaledVector(e.v, dt);
      // las colas no atraviesan las piernas: se quedan detrás de la cadera
      const d = V3.copy(e.p).sub(cab); if (c.peso === 1) { const fx = Math.sin(this.rumbo), fz = Math.cos(this.rumbo), k = d.x * fx + d.z * fz; if (k > -.02) { d.x -= fx * (k + .02); d.z -= fz * (k + .02); } } d.setLength(e.L); e.p.copy(cab).add(d);
      const r = V2.sub(cab).normalize(); Q.setFromUnitVectors(r, d.normalize()); pa.getWorldQuaternion(Q2); o.quaternion.premultiply(Q2).premultiply(Q).premultiply(Q2.invert()); o.updateWorldMatrix(false, false);
    }
  }
  get ocupado() { return this.tGolpe >= 0 && this.tGolpe < 1.0; }
  golpear() { if (this.tGolpe >= 0 && this.tGolpe < .92) return false; this.tGolpe = 0; const g = this.a.golpe; g.reset(); g.play(); g.setEffectiveWeight(this.peso.g); return true; }
  /** quiere = dirección deseada (mundo, módulo 0..1). dt ya viene escalado por la pausa de impacto. */
  actualizar(dt, quiere, escena, t) {
    const p = this.raiz.position, m = Math.min(1, Math.hypot(quiere.x, quiere.z)), P = this.peso, lerp = (a, b, k) => a + (b - a) * (1 - Math.exp(-k * dt));
    const meta = this.ocupado ? 0 : m < .08 ? 0 : m < .55 ? 1.75 : 1.75 + (m - .55) / .45 * 4.05, v = Math.hypot(this.vel.x, this.vel.z), nv = lerp(v, meta, meta > v ? 9 : 13);
    if (m > .08 && !this.ocupado) { const o = Math.atan2(quiere.x, quiere.z); let d = o - this.rumbo; d = Math.atan2(Math.sin(d), Math.cos(d)); this.rumbo += d * (1 - Math.exp(-12 * dt)); this.giro = d; } else this.giro = 0;
    this.vel.set(Math.sin(this.rumbo) * nv, 0, Math.cos(this.rumbo) * nv); p.addScaledVector(this.vel, dt); this.rapidez = nv;
    // golpe
    if (this.tGolpe >= 0) { this.tGolpe += dt; const g = this.tGolpe; this.cara(g < .33 ? 'tenso' : g < .82 ? 'grito' : 'decidido'); if (g > T_GOLPE.fin) { this.tGolpe = -1; this.cara('sereno'); } }
    const enG = this.tGolpe >= 0 && this.tGolpe < (m > .08 ? 1.0 : 1.12); P.g = lerp(P.g, enG ? 1 : 0, enG ? 26 : 11);
    const cor = THREE.MathUtils.smoothstep(nv, 1.9, 5.2), and = THREE.MathUtils.smoothstep(nv, .05, 1.2) * (1 - cor); P.k = lerp(P.k, cor, 14); P.c = lerp(P.c, and, 14); P.r = Math.max(0, 1 - P.k - P.c); const q = 1 - P.g;
    this.a.reposo.setEffectiveWeight(P.r * q); this.a.caminar.setEffectiveWeight(P.c * q); this.a.correr.setEffectiveWeight(P.k * q); this.a.golpe.setEffectiveWeight(P.g);
    // caminar y correr comparten fase: las piernas no se cruzan al acelerar
    this.fase = ((this.fase ?? 0) + dt * (P.k > .02 || P.c > .02 ? nv / THREE.MathUtils.lerp(1.133, 2.70, cor) : 0)) % 1; this.a.caminar.time = this.fase * this.a.caminar.getClip().duration; this.a.correr.time = this.fase * this.a.correr.getClip().duration; this.a.caminar.timeScale = this.a.correr.timeScale = 0;
    this.mixer.update(dt); escena.chocar(p, .38);
    p.y = lerp(p.y, escena.altura(p.x, p.z), 16); this.raiz.rotation.y = this.rumbo; this.modelo.rotation.z = lerp(this.modelo.rotation.z, THREE.MathUtils.clamp(-(this.giro ?? 0) * .22 * cor, -.2, .2), 9); this.raiz.updateMatrixWorld(true);
    if (dt > 1e-5) { const n = dt > .02 ? 2 : 1; for (let i = 0; i < n; i++) for (const c of this.muelles) this.#muelle(c, Math.min(dt, .04) / n, t); }
    this.#parpadeo(dt); this.enSol = lerp(this.enSol, escena.enSol(p.x, p.z), 10); this.mat.uniforms.uEnSol.value = this.enSol; const f = V.set(0, 0, 1).applyQuaternion(this.h.head.getWorldQuaternion(Q)); 
    for (const k of ['ojos', 'cejas', 'boca']) { this[k].uniforms.uEnSol.value = this.enSol; this[k].uniforms.uFrente.value.set(Math.sin(this.rumbo), .3, Math.cos(this.rumbo)).normalize(); }
  }
  puno(v) { return this.h.middle_01_r.getWorldPosition(v); }
}
