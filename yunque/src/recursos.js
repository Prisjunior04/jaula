// Carga de recursos con progreso.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const RUTA = new URL('../assets/', import.meta.url);
export const url = n => (globalThis.YUNQUE_RECURSOS?.[n]) ?? new URL(n, RUTA).href;
export async function cargarTodo(renderer, progreso) {
  const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), tl = new THREE.TextureLoader(); let n = 0;
  const TEX = ['adoquin', 'acera', 'asfalto', 'ladrillo', 'revoque', 'mosaico', 'letreros', 'hojas', 'luz_suelo', 'luz_edificios', 'cielo', 'humo', 'grieta'];
  const total = TEX.length + 4, listo = v => { progreso(++n / total); return v; }, R = { tex: {} };
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const textura = async k => {
    const t = await tl.loadAsync(url(k + '.webp')); t.colorSpace = THREE.NoColorSpace; t.flipY = k === 'cielo';
    const rep = ['adoquin', 'acera', 'asfalto', 'ladrillo', 'revoque'].includes(k); t.wrapS = t.wrapT = rep ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
    if (k === 'cielo') { t.wrapS = THREE.RepeatWrapping; t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; }
    if (k.startsWith('luz')) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; } else t.anisotropy = aniso;
    R.tex[k] = t; listo();
  };
  const [h, p, o, j] = await Promise.all([gltf.loadAsync(url('heroe.glb')).then(listo), gltf.loadAsync(url('plaza.glb')).then(listo), gltf.loadAsync(url('objetos.glb')).then(listo), fetch(url('plaza.json')).then(r => r.json()).then(listo), ...TEX.map(textura)]);
  R.heroe = h; R.plaza = p; R.objetos = o; R.datos = j;
  // mapa de sol en memoria de CPU: se consulta en cada paso del héroe
  const im = await new Promise((ok, mal) => { const i = new Image(); i.onload = () => ok(i); i.onerror = mal; i.src = url('mapa_sol.png'); }), c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
  const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); R.mapaSol = { w: c.width, h: c.height, d: g.getImageData(0, 0, c.width, c.height).data }; return R;
}
