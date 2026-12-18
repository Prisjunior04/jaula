// Detección de pose en segundo plano (MediaPipe Pose Landmarker).
// Recibe fotogramas de la cámara como ImageBitmap y devuelve solo números (puntos del cuerpo).
// Las imágenes nunca salen del dispositivo: no se guardan ni se envían a ningún sitio.
import {PoseLandmarker} from './vision_bundle.mjs';

let lm = null, busy = false, files = null, model = null, n = 0, avg = 0, triedGPU = false;
const opts = d => ({
  baseOptions: {modelAssetBuffer: new Uint8Array(model), delegate: d},
  runningMode: 'VIDEO', numPoses: 1,
  minPoseDetectionConfidence: .5, minPosePresenceConfidence: .5, minTrackingConfidence: .5
});
// si el procesador va justo (>22 ms por imagen), prueba la tarjeta gráfica y se queda con lo más rápido
async function tryGPU() {
  triedGPU = true;
  try {
    const g = await PoseLandmarker.createFromOptions(files, opts('GPU'));
    const c = new OffscreenCanvas(256, 192), x = c.getContext('2d'); x.fillStyle = '#777'; x.fillRect(0, 0, 256, 192);
    let t = 0; const T0 = 1;
    for (let i = 0; i < 6; i++) { const t0 = performance.now(); g.detectForVideo(c, T0 + i * 40); if (i > 1) t += performance.now() - t0; }
    if (t / 4 < avg * .8) { const old = lm; lm = g; n = 0; avg = t / 4; try { old.close(); } catch (e) {} postMessage({t: 'gpu'}); } else g.close();
  } catch (e) {}
}

const pack = r => {
  const a = r && r.landmarks && r.landmarks[0], w = r && r.worldLandmarks && r.worldLandmarks[0];
  if (!a || !w) return null;
  // 33 puntos: x,y,z,visibilidad de imagen + x,y,z de mundo (metros, centrado en la cadera)
  const o = new Float32Array(33 * 7);
  for (let i = 0; i < 33; i++) {
    const p = a[i], q = w[i], k = i * 7;
    o[k] = p.x; o[k + 1] = p.y; o[k + 2] = p.z; o[k + 3] = p.visibility ?? 1;
    o[k + 4] = q.x; o[k + 5] = q.y; o[k + 6] = q.z;
  }
  return o;
};

onmessage = async e => {
  const m = e.data;
  if (m.t === 'init') {
    try {
      const base = new URL('./', import.meta.url).href;
      files = {wasmLoaderPath: base + 'vision_wasm_module_internal.js', wasmBinaryPath: base + 'vision_wasm_module_internal.wasm'};
      model = m.model;
      lm = await PoseLandmarker.createFromOptions(files, opts('CPU'));
      postMessage({t: 'ready'});
    } catch (err) {
      postMessage({t: 'err', e: String(err && err.message || err)});
    }
  } else if (m.t === 'f') {
    const b = m.b;
    if (!lm || busy) { b.close && b.close(); postMessage({t: 'r', ts: m.ts, d: null, skip: 1}); return; }
    busy = true;
    let d = null, ms = 0;
    try { const t0 = performance.now(); d = pack(lm.detectForVideo(b, m.ts)); ms = performance.now() - t0; n++; avg += (ms - avg) * (n < 5 ? .5 : .1); } catch (err) { postMessage({t: 'warn', e: String(err && err.message || err)}); }
    b.close && b.close();
    busy = false;
    postMessage({t: 'r', ts: m.ts, d, ms}, d ? [d.buffer] : []);
    if (!triedGPU && n > 30 && avg > 22 && typeof OffscreenCanvas !== 'undefined') { busy = true; await tryGPU(); busy = false; }
  } else if (m.t === 'close') {
    try { lm && lm.close(); } catch (err) {}
    lm = null;
    close();
  }
};
