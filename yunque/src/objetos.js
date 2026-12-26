// Objetos de prueba: se empujan, vuelan, se rompen en fragmentos reales y reaparecen.
import * as THREE from 'three';
import { matEscenario, matContorno } from './materiales.js';
import { CAPA_SOMBRA } from './escena.js';

const DEF = { bloque: { r: .56, h: .5, m: 1.6, rompe: 'bloque_roto' }, caja: { r: .50, h: .435, m: .8, rompe: 'caja_rota' }, barril: { r: .33, h: .45, m: .7 }, cono: { r: .22, h: .35, m: .3 } };
const V = new THREE.Vector3(), Q = new THREE.Quaternion(), az = (a, b) => a + Math.random() * (b - a);
/** Geometría en metros, centrada, con normales suavizadas por posición para un contorno sin grietas. */
function preparar(o, centrar) {
  o.updateWorldMatrix(true, false); const g = new THREE.BufferGeometry(), s = o.geometry; for (const k of ['position', 'normal', 'uv', 'color']) { const a = s.attributes[k]; if (!a) continue; const n = k === 'color' ? 3 : a.itemSize, f = new Float32Array(a.count * n); for (let i = 0; i < a.count; i++) for (let j = 0; j < n; j++) f[i * n + j] = a.getComponent(i, j); g.setAttribute(k, new THREE.BufferAttribute(f, n)); }
  g.setIndex(s.index?.clone() ?? null); g.applyMatrix4(o.matrixWorld); g.computeBoundingBox(); const c = g.boundingBox.getCenter(new THREE.Vector3()); if (centrar) g.translate(-c.x, -c.y, -c.z); const p = g.attributes.position, n = g.attributes.normal, m = new Map(), key = i => `${p.getX(i) * 400 | 0},${p.getY(i) * 400 | 0},${p.getZ(i) * 400 | 0}`;
  for (let i = 0; i < p.count; i++) { const k = key(i), v = m.get(k) ?? m.set(k, new THREE.Vector3()).get(k); v.add(V.fromBufferAttribute(n, i)); } const f = new Float32Array(p.count * 3); for (let i = 0; i < p.count; i++) V.copy(m.get(key(i))).normalize().toArray(f, i * 3); g.setAttribute('suave', new THREE.BufferAttribute(f, 3)); g.computeBoundingSphere(); return { g, c };
}
export class Objetos {
  constructor(scene, gltf, tex, datos, efectos) {
    this.scene = scene; this.fx = null; this.y0 = datos.suelo; const src = {}; gltf.scene.traverse(o => { if (o.isMesh) { let r = o; while (r.parent && r.parent !== gltf.scene) r = r.parent; (src[r.name] ??= []).push(o); } });
    this.mat = { revoque: matEscenario({ mapa: tex.revoque, dinamico: true }), madera: matEscenario({ mapa: tex.revoque, tipo: 'madera', dinamico: true }), liso: matEscenario({ dinamico: true }) }; this.cont = matContorno(null, .95); this.contornos = [];
    this.geo = {}; for (const [n, l] of Object.entries(src)) this.geo[n] = l.map(o => ({ ...preparar(o, /_\d+$/.test(n)), m: this.mat[o.material.name] ?? this.mat.liso }));
    this.escombro = this.geo.escombro[0].g; this.lista = datos.pruebas.map(([t, x, z, piso]) => { const d = DEF[t], g = this.#malla(t), y = this.y0 + d.h + piso * d.h * 2; const giro = piso ? .3 : az(-.12, .12), o = { t, d, g, ini: new THREE.Vector3(x, y, -z), giro, p: g.position, v: new THREE.Vector3(), w: new THREE.Vector3(), duerme: true, vida: 1, espera: 0, golpes: 0 }; g.position.copy(o.ini); g.rotation.y = giro; scene.add(g); return o; });
    // dos juegos de fragmentos por tipo: basta para golpes seguidos
    this.frag = {}; for (const n of ['bloque_roto', 'caja_rota']) this.frag[n] = [0, 1].map(() => ({ t: 99, l: Object.keys(this.geo).filter(k => k.startsWith(n + '_')).map(k => { const g = this.#malla(k), c = this.geo[k][0].c; g.visible = false; scene.add(g); return { g, c, v: new THREE.Vector3(), w: new THREE.Vector3(), r: Math.max(.07, this.geo[k][0].g.boundingSphere.radius * .52) }; }) }));
  }
  #malla(n) { const G = new THREE.Group(); for (const { g, m } of this.geo[n]) { const a = new THREE.Mesh(g, m); a.layers.enable(CAPA_SOMBRA); G.add(a); const c = new THREE.Mesh(g, this.cont); G.add(c); this.contornos.push(c); } return G; }
  calidad(p) { for (const c of this.contornos) c.visible = p.contornoObjetos; }
  /** Objetivo más natural delante del héroe (para acercarse y golpear de lleno). */
  buscar(p, rumbo, alcance = 3.6) { let m = null, mp = 1e9; const fx = Math.sin(rumbo), fz = Math.cos(rumbo); for (const o of this.lista) { if (o.vida <= 0 || !o.duerme || o.p.y > this.y0 + 1.1) continue; const dx = o.p.x - p.x, dz = o.p.z - p.z, l = Math.hypot(dx, dz), c = (dx * fx + dz * fz) / (l || 1); if (l > alcance || c < .45) continue; const s = l * (1.7 - c); if (s < mp) { mp = s; m = o; } } return m; }
  impacto(p, dir, objetivo) {
    let dio = 0; for (const o of this.lista) {
      if (o.vida <= 0) continue; const dx = o.p.x - p.x + dir.x * .5, dz = o.p.z - p.z + dir.z * .5, l = Math.hypot(dx, dz) || .01, c = (dx * dir.x + dz * dir.z) / l; const directo = o === objetivo || (l < 1.55 && c > .55); if (!directo && (l > 6.2 || c < .35 && l > 2.6)) continue; dio++;
      if (directo && o.d.rompe) { this.#romper(o, dir); continue; }
      const f = (directo ? 21 : 13 * (1 - l / 8.2) * (.55 + .45 * Math.max(0, c))) / Math.sqrt(o.d.m); o.v.set(dir.x * f * .75 + dx / l * f * .45, f * (directo ? .42 : .34) + 1, dir.z * f * .75 + dz / l * f * .45); o.w.set(dir.z * f * .8 + az(-2, 2), az(-4, 4), -dir.x * f * .8 + az(-2, 2)); o.duerme = false; o.quieto = 0;
    } this.#despertar(); return dio;
  }
  #romper(o, dir) {
    const S = this.frag[o.d.rompe], s = S[0].t > S[1].t ? S[0] : S[1]; s.t = 0; s.vivo = true; for (const f of s.l) { f.g.visible = true; f.g.scale.setScalar(1); f.g.quaternion.copy(o.g.quaternion); V.copy(f.c).applyQuaternion(o.g.quaternion); f.g.position.copy(o.p).add(V); const k = az(5, 15); f.v.set(dir.x * k + V.x * 9, 1.5 + V.y * 6 + az(0, 4.5), dir.z * k + V.z * 9); f.w.set(az(-11, 11), az(-11, 11), az(-11, 11)); }
    o.vida = 0; o.espera = 7; o.g.visible = false;
  }
  #despertar() { for (const o of this.lista) if (o.duerme && o.vida > 0 && o.p.y > this.y0 + o.d.h + .1 && !this.lista.some(b => b !== o && b.vida > 0 && b.duerme && b.p.y < o.p.y - .2 && Math.hypot(b.p.x - o.p.x, b.p.z - o.p.z) < .75)) { o.duerme = false; o.quieto = 0; } }
  chocar(p, r) { for (const o of this.lista) { if (o.vida <= 0 || !o.duerme || o.p.y > this.y0 + 1.6) continue; const dx = p.x - o.p.x, dz = p.z - o.p.z, l = Math.hypot(dx, dz), R = r + o.d.r; if (l < R && l > 1e-4) { p.x = o.p.x + dx / l * R; p.z = o.p.z + dz / l * R; } } }
  #paso(b, r, h, dt, escena) {
    b.v.y -= 20 * dt; const p = b.g.position; p.addScaledVector(b.v, dt); const l = b.w.length(); if (l > .02) b.g.quaternion.premultiply(Q.setFromAxisAngle(V.copy(b.w).divideScalar(l), l * dt)).normalize();
    const x = p.x, z = p.z; if (escena.chocar(p, r)) { if (Math.abs(p.x - x) > 1e-4) b.v.x *= -.4; if (Math.abs(p.z - z) > 1e-4) b.v.z *= -.4; } const y = escena.altura(p.x, p.z) + h; if (p.y < y) { p.y = y; if (b.v.y < -1.6) { b.v.y *= -.34; b.w.multiplyScalar(.62); b.v.x *= .8; b.v.z *= .8; return true; } b.v.y = 0; const k = Math.exp(-6 * dt); b.v.x *= k; b.v.z *= k; b.w.multiplyScalar(Math.exp(-9 * dt)); } return false;
  }
  actualizar(dt, escena, heroe) {
    for (const o of this.lista) {
      if (o.vida <= 0 || o.volver) { o.espera -= dt; if (o.espera <= 0 && Math.hypot(heroe.x - o.ini.x, heroe.z - o.ini.z) > 1.3) { o.volver = false; o.vida = 1; o.duerme = true; o.v.set(0, 0, 0); o.p.copy(o.ini); o.g.rotation.set(0, o.giro, 0); o.g.visible = true; o.crece = 0; this.fx?.anilloPolvo(V.copy(o.ini).setY(o.ini.y - o.d.h).clone(), .3, 6, 1.6, .24); } continue; }
      if (o.crece < 1) { o.crece = Math.min(1, o.crece + dt * 4); const k = o.crece, e = 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2; o.g.scale.setScalar(Math.max(.01, e)); }
      if (o.duerme) continue; if (this.#paso(o, o.d.r * .8, o.d.h * .92, dt, escena) && Math.hypot(o.v.x, o.v.z) > 2) this.fx?.anilloPolvo(V.copy(o.p).setY(o.p.y - o.d.h).clone(), .2, 3, 1.5, .22);
      // al frenarse se endereza sobre la cara más cercana y vuelve a dormir
      if (o.v.lengthSq() < .5) { o.quieto += dt; this.#asentar(o.g.quaternion, dt); o.p.y += (escena.altura(o.p.x, o.p.z) + o.d.h - o.p.y) * Math.min(1, dt * 10); if (o.quieto > .7) { o.duerme = true; o.v.set(0, 0, 0); if (o.p.distanceTo(o.ini) > 1.2) { o.lejos = 9; } } } else o.quieto = 0;
    }
    for (const o of this.lista) if (o.lejos > 0 && o.duerme && o.vida > 0) { o.lejos -= dt; if (o.lejos <= 0) { this.fx?.anilloPolvo(V.copy(o.p).setY(o.p.y - o.d.h).clone(), .2, 5, 1.4, .24); o.g.visible = false; o.vida = 0; o.espera = .3; } }
    for (const S of Object.values(this.frag)) for (const s of S) { s.t += dt; if (!s.vivo) continue; for (const f of s.l) { this.#paso(f, f.r, f.r, dt, escena); if (s.t > 4) f.g.scale.setScalar(Math.max(.001, 5 - s.t)); } if (s.t > 5) { s.vivo = false; for (const f of s.l) f.g.visible = false; } }
  }
  #asentar(q, dt) { let m = -2, a = null; for (const [x, y, z] of EJES) { V.set(x, y, z).applyQuaternion(q); if (V.y > m) { m = V.y; a = [x, y, z]; } } V.set(...a).applyQuaternion(q); Q.setFromUnitVectors(V, ARRIBA); Q2.identity().slerp(Q, Math.min(1, dt * 9)); q.premultiply(Q2); }
}
const EJES = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], ARRIBA = new THREE.Vector3(0, 1, 0), Q2 = new THREE.Quaternion();
