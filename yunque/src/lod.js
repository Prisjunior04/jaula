// Versiones ligeras de una malla que comparten los mismos vértices: solo cambia el índice.
import * as THREE from 'three';
import { MeshoptSimplifier as MS } from 'three/addons/libs/meshopt_simplifier.module.js';

const plano = (a, n = a.itemSize) => { const f = new Float32Array(a.count * n); for (let i = 0; i < a.count; i++) for (let j = 0; j < n; j++) f[i * n + j] = a.getComponent(i, j); return f; };
function compartir(g, idx) { const r = new THREE.BufferGeometry(); for (const [k, a] of Object.entries(g.attributes)) r.setAttribute(k, a); r.setIndex(new THREE.BufferAttribute(g.attributes.position.count > 65535 ? new Uint32Array(idx) : new Uint16Array(idx), 1)); r.boundingSphere = g.boundingSphere?.clone() ?? null; return r; }
/** medio: respeta costuras de textura (se ve). sombra: suelda por posición (solo proyecta). */
export async function reducir(g, { medio = .5, sombra = .16 } = {}) {
  await MS.ready; const I = new Uint32Array(g.index.array), P = plano(g.attributes.position), N = plano(g.attributes.normal, 3), m = MS.simplifyWithAttributes(I, P, 3, N, 3, [.4, .4, .4], null, Math.floor(I.length * medio / 3) * 3, .02, ['Permissive'])[0], r = MS.generatePositionRemap(P, 3), s = MS.simplify(I.map(i => r[i]), P, 3, Math.floor(I.length * sombra / 3) * 3, .05)[0];
  return { medio: compartir(g, m), sombra: compartir(g, s) };
}
/** Parte una malla estática en sectores para que la cámara descarte lo que no se ve. */
export function sectores(malla) {
  const g = malla.geometry, I = g.index.array, p = g.attributes.position, m = malla.matrixWorld, v = new THREE.Vector3(), G = new Map();
  for (let i = 0; i < I.length; i += 3) { v.fromBufferAttribute(p, I[i]).applyMatrix4(m); const k = v.z < -27 ? 'fondo' : Math.abs(v.x) > Math.abs(v.z) ? (v.x > 0 ? 'este' : 'oeste') : (v.z > 0 ? 'sur' : 'norte'); let a = G.get(k); if (!a) G.set(k, a = []); a.push(I[i], I[i + 1], I[i + 2]); }
  const padre = malla.parent, caja = new THREE.Box3(); if (G.size < 2) return [malla];
  const r = [...G.values()].map(idx => { const q = compartir(g, idx); caja.makeEmpty(); for (const i of idx) caja.expandByPoint(v.fromBufferAttribute(p, i)); q.boundingSphere = caja.getBoundingSphere(new THREE.Sphere()); const o = new THREE.Mesh(q, malla.material); o.position.copy(malla.position); o.quaternion.copy(malla.quaternion); o.scale.copy(malla.scale); o.updateMatrix(); o.matrixAutoUpdate = false; padre.add(o); o.updateMatrixWorld(true); return o; });
  padre.remove(malla); return r;
}
