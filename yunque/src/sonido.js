// Sonido sintetizado con WebAudio: sin archivos. Se activa con el primer toque.
export class Sonido {
  constructor() { this.si = true; }
  iniciar() { if (this.x) { if (this.x.state === 'suspended') this.x.resume(); return; } const C = window.AudioContext || window.webkitAudioContext; if (!C) return; const x = this.x = new C(); this.m = x.createGain(); this.m.gain.value = this.si ? .8 : 0; const k = x.createDynamicsCompressor(); this.m.connect(k).connect(x.destination); const n = x.sampleRate * 1.5 | 0, b = this.r = x.createBuffer(1, n, x.sampleRate), d = b.getChannelData(0); for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1; }
  alternar() { this.si = !this.si; if (this.m) this.m.gain.value = this.si ? .8 : 0; return this.si; }
  #ruido(t, dur, tipo, f0, f1, g, q = 1) { const x = this.x, s = x.createBufferSource(), f = x.createBiquadFilter(), v = x.createGain(); s.buffer = this.r; s.loop = true; f.type = tipo; f.Q.value = q; f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(f1, t + dur); v.gain.setValueAtTime(g, t); v.gain.exponentialRampToValueAtTime(.001, t + dur); s.connect(f).connect(v).connect(this.m); s.start(t, Math.random()); s.stop(t + dur); }
  #tono(t, dur, f0, f1, g, tipo = 'sine') { const x = this.x, o = x.createOscillator(), v = x.createGain(); o.type = tipo; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + dur); v.gain.setValueAtTime(g, t); v.gain.exponentialRampToValueAtTime(.001, t + dur); o.connect(v).connect(this.m); o.start(t); o.stop(t + dur); }
  carga() { if (!this.x) return; const t = this.x.currentTime; this.#ruido(t, .34, 'bandpass', 220, 900, .16, 2.5); this.#tono(t, .34, 55, 95, .22); }
  silbido() { if (!this.x) return; this.#ruido(this.x.currentTime, .16, 'bandpass', 2600, 500, .5, 1.2); }
  impacto(lleno) { if (!this.x) return; const t = this.x.currentTime; this.#ruido(t, .06, 'highpass', 1800, 900, .55); this.#tono(t, .62, 130, 30, 1.0); this.#tono(t, .16, 260, 70, .5, 'triangle'); this.#ruido(t + .01, .9, 'lowpass', 1500, 90, lleno ? .75 : .5); if (lleno) for (let i = 0; i < 6; i++) this.#ruido(t + .16 + Math.random() * .6, .07, 'bandpass', 900 + Math.random() * 1400, 500, .16, 3); }
  paso(f) { if (!this.x) return; this.#ruido(this.x.currentTime, .07, 'lowpass', 520, 160, .10 * f); }
}
