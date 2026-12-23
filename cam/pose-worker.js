// Detección de pose en segundo plano (MediaPipe Pose Landmarker).
// Recibe fotogramas de la cámara como ImageBitmap y devuelve solo números (puntos del cuerpo).
// Las imágenes nunca salen del dispositivo: no se guardan ni se envían a ningún sitio.
import {PoseLandmarker} from './vision_bundle.mjs';

let lm = null, busy = false, pend = null, files = null, model = null, n = 0, avg = 0, triedGPU = false;
const opts = d => ({
  baseOptions: {modelAssetBuffer: new Uint8Array(model), delegate: d},
  runningMode: 'VIDEO', numPoses: 1,
  minPoseDetectionConfidence: .5, minPosePresenceConfidence: .5, minTrackingConfidence: .5
});
// si el procesador va justo, prueba la tarjeta gráfica con imágenes reales y se queda con la más rápida
let gpu = null, phase = 'cpu', gN = 0, gAvg = 0, cAvg = 0;
async function startGPU() {
  triedGPU = true;
  try { gpu = await PoseLandmarker.createFromOptions(files, opts('GPU')); phase = 'gpu-test'; gN = 0; gAvg = 0; cAvg = avg; }
  catch (e) { gpu = null; phase = 'cpu'; postMessage({t: 'dev', dev: 'CPU', why: 'sin GPU'}); }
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

async function run(m) {
    const b = m.b;
    busy = true;
    let d = null, ms = 0;
    const use = phase === 'gpu-test' || phase === 'gpu' ? gpu : lm;
    try { const t0 = performance.now(); d = pack(use.detectForVideo(b, m.ts)); ms = performance.now() - t0; }
    catch (err) { postMessage({t: 'warn', e: String(err && err.message || err)}); if (use === gpu) { phase = 'cpu'; try { gpu.close(); } catch (e) {} gpu = null; } }
    b.close && b.close();
    if (phase === 'gpu-test' && use === gpu) {
      gN++; if (gN > 3) gAvg += (ms - gAvg) * (gN < 7 ? .5 : .15);
      if (gN >= 18) {
        if (gAvg < cAvg * .85) { phase = 'gpu'; try { lm.close(); } catch (e) {} lm = gpu; avg = gAvg; postMessage({t: 'dev', dev: 'GPU'}); }
        else { phase = 'cpu'; try { gpu.close(); } catch (e) {} gpu = null; postMessage({t: 'dev', dev: 'CPU'}); }
      }
    } else if (use === lm) { n++; avg += (ms - avg) * (n < 5 ? .5 : .1); }
    busy = false;
    postMessage({t: 'r', ts: m.ts, d, ms}, d ? [d.buffer] : []);
    // solo si el procesador no llega a unos 30 fps: la tarjeta gráfica ya está ocupada dibujando el juego y usarla sin necesidad da tirones
    if (!triedGPU && n > 12 && avg > 33) { busy = true; await startGPU(); busy = false; }
}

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
    // si llega una imagen mientras se procesa otra, se guarda solo la más nueva (sin retraso acumulado)
    if (!lm) { m.b.close && m.b.close(); postMessage({t: 'r', ts: m.ts, d: null, skip: 1}); return; }
    if (busy) { if (pend) { pend.b.close && pend.b.close(); postMessage({t: 'r', ts: pend.ts, d: null, skip: 1}); } pend = m; return; }
    await run(m);
    while (pend && !busy) { const q = pend; pend = null; await run(q); }
  } else if (m.t === 'close') {
    try { lm && lm.close(); } catch (err) {}
    try { gpu && gpu !== lm && gpu.close(); } catch (err) {}
    lm = null;
    close();
  }
};
