// Plaza: asigna materiales, cielo, sombra dinámica y consultas de colisión.
import * as THREE from 'three';
import { sectores } from './lod.js';
import { U, matEscenario, matFollaje, matCielo, matProfundidad } from './materiales.js';

export const CAPA_SOMBRA = 1;
export class Escena {
  constructor(R) {
    this.scene = new THREE.Scene(); this.datos = R.datos; this.sol = R.mapaSol; U.uSol.value.fromArray(R.datos.sol).normalize(); const T = R.tex;
    const tipo = { vidrio: 'vidrio', farol: 'farol', madera: 'madera', lejos: 'lejos' }, mapas = { adoquin: T.adoquin, acera: T.acera, asfalto: T.asfalto, ladrillo: T.ladrillo, revoque: T.revoque, mosaico: T.mosaico, letreros: T.letreros, madera: T.revoque };
    R.plaza.scene.updateMatrixWorld(true); const mallas = []; R.plaza.scene.traverse(o => o.isMesh && mallas.push(o)); const cache = {};
    for (const o of mallas) {
      const n = o.material.name; let raiz = o; while (raiz.parent && raiz.parent !== R.plaza.scene) raiz = raiz.parent; const grupo = raiz.name;
      const luz = grupo === 'suelo' ? T.luz_suelo : grupo === 'edificios' ? T.luz_edificios : null, k = n + '|' + (luz ? grupo : '');
      o.material = cache[k] ??= n === 'hojas' ? matFollaje(T.hojas) : matEscenario({ mapa: mapas[n] ?? null, luz, tipo: tipo[n] ?? 'liso' });
      if (n === 'hojas') { this.hojas = o; o.frustumCulled = false; this.totalHojas = (o.geometry.index ?? o.geometry.attributes.position).count; this.#barajar(o.geometry); }
      if (grupo === 'edificios' || grupo === 'lejos') sectores(o); else o.matrixAutoUpdate = false;
    }
    this.scene.add(R.plaza.scene);
    const cielo = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), matCielo(T.cielo)); cielo.frustumCulled = false; cielo.renderOrder = 5; this.scene.add(cielo);
    // sombra dinámica propia: solo la proyectan el héroe y los objetos, sigue al jugador
    this.camS = new THREE.OrthographicCamera(-4.2, 4.2, 4.2, -4.2, .5, 34); this.camS.layers.set(CAPA_SOMBRA); this.centroS = new THREE.Vector3();
  }
  #barajar(g) {       // reordena las hojas para poder dibujar solo una fracción sin dejar huecos visibles
    const i = g.index.array, q = i.length / 6, a = Array.from({ length: q }, (_, k) => k); let s = 7; for (let k = q - 1; k > 0; k--) { s = (s * 16807) % 2147483647; const j = s % (k + 1);[a[k], a[j]] = [a[j], a[k]]; }
    const n = new i.constructor(i.length); a.forEach((v, k) => { for (let z = 0; z < 6; z++) n[k * 6 + z] = i[v * 6 + z]; }); g.index.array.set(n); g.index.needsUpdate = true;
  }
  calidad(p) {
    this.rt?.dispose(); const n = p.sombra, d = new THREE.DepthTexture(n, n, THREE.UnsignedIntType); d.minFilter = d.magFilter = THREE.NearestFilter;
    this.rt = new THREE.WebGLRenderTarget(n, n, { depthTexture: d, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false }); U.uSombraTex.value = d; U.uSombraPx.value = 1 / n;
    this.hojas.geometry.setDrawRange(0, Math.floor(this.totalHojas * p.follaje / 6) * 6);
  }
  sombra(renderer, foco) {
    // se ancla a texeles enteros para que el borde de la sombra no tiemble al andar
    const c = this.camS, s = U.uSol.value; c.position.copy(foco).addScaledVector(s, 16); c.lookAt(foco); c.updateMatrixWorld(); const t = 8.4 / this.rt.width, m = c.matrixWorld.elements, x = c.position.dot(V.set(m[0], m[1], m[2])), y = c.position.dot(W.set(m[4], m[5], m[6]));
    c.position.addScaledVector(V, Math.round(x / t) * t - x).addScaledVector(W, Math.round(y / t) * t - y); c.updateMatrixWorld(); U.uSombraMat.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
    const sc = this.scene; sc.overrideMaterial = matProfundidad; renderer.setRenderTarget(this.rt); renderer.clear(); renderer.render(sc, c); renderer.setRenderTarget(null); sc.overrideMaterial = null;
  }
  enSol(x, z) {       // 0 = a la sombra de un edificio, 1 = a pleno sol
    const { w, h, d } = this.sol, [ax, az] = this.datos.mapa_sol, u = (x / ax + .5) * w - .5, v = (z / az + .5) * h - .5, i = Math.floor(u), j = Math.floor(v), f = u - i, g = v - j, q = (a, b) => d[(Math.min(h - 1, Math.max(0, b)) * w + Math.min(w - 1, Math.max(0, a))) * 4] / 255;
    return (q(i, j) * (1 - f) + q(i + 1, j) * f) * (1 - g) + (q(i, j + 1) * (1 - f) + q(i + 1, j + 1) * f) * g;
  }
  altura(x, z) { const a = Math.abs(z), b = Math.abs(x); return b > 15.5 || a < 13.05 || a > 20.15 && !(z < 0 && b < 4.2) ? this.datos.suelo : 0; }
  /** Empuja un círculo fuera de los obstáculos fijos. Devuelve true si chocó. */
  chocar(p, r, soloMuros = false) {
    const [x0, z0, x1, z1] = this.datos.limites; let t = false; const c = (k, a, b) => { const v = Math.min(b, Math.max(a, p[k])); if (v !== p[k]) { p[k] = v; t = true; } }; c('x', x0 + r, x1 - r); c('z', z0 + r, z1 - r);
    for (const [a, b, d, e] of this.datos.cajas) {
      if (p.x < a - r || p.x > d + r || p.z < b - r || p.z > e + r) continue; const qx = Math.min(d, Math.max(a, p.x)), qz = Math.min(e, Math.max(b, p.z)), dx = p.x - qx, dz = p.z - qz, l = Math.hypot(dx, dz);
      if (l > 1e-5) { if (l < r) { p.x = qx + dx / l * r; p.z = qz + dz / l * r; t = true; } } else { const m = [p.x - a, d - p.x, p.z - b, e - p.z], i = m.indexOf(Math.min(...m)); if (i === 0) p.x = a - r; else if (i === 1) p.x = d + r; else if (i === 2) p.z = b - r; else p.z = e + r; t = true; }
    }
    if (!soloMuros) for (const [a, b, q] of this.datos.circulos) { const dx = p.x - a, dz = p.z - b, l = Math.hypot(dx, dz), R = q + r; if (l < R && l > 1e-5) { p.x = a + dx / l * R; p.z = b + dz / l * R; t = true; } }
    return t;
  }
}
const V = new THREE.Vector3(), W = new THREE.Vector3();
