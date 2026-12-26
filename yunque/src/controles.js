// Entrada táctil, ratón y teclado -> { mover:{x,y}, girar:{x,y}, golpe }
export class Controles {
  constructor(lienzo) {
    this.mover = { x: 0, y: 0 }; this.girar = { x: 0, y: 0 }; this.golpe = false; this.teclas = new Set(); this.pal = null; this.cam = null; const caja = document.getElementById('palanca'), perilla = caja.firstElementChild, R = 52;
    const fin = () => { this.pal = null; this.mover.x = this.mover.y = 0; perilla.style.transform = ''; caja.classList.remove('activa'); caja.style.cssText = ''; };
    lienzo.addEventListener('pointerdown', e => {
      try { lienzo.setPointerCapture(e.pointerId); } catch { /* puntero sintético */ }
      if (e.pointerType !== 'mouse' && e.clientX < innerWidth * .48 && !this.pal) { this.pal = { id: e.pointerId, x: e.clientX, y: e.clientY }; caja.style.cssText = `left:${e.clientX}px;top:${e.clientY}px;bottom:auto`; caja.classList.add('activa'); }
      else if (!this.cam) this.cam = { id: e.pointerId, x: e.clientX, y: e.clientY };
    });
    lienzo.addEventListener('pointermove', e => {
      if (this.pal?.id === e.pointerId) { let x = e.clientX - this.pal.x, y = e.clientY - this.pal.y; const l = Math.hypot(x, y); if (l > R) { x *= R / l; y *= R / l; } this.mover.x = x / R; this.mover.y = y / R; perilla.style.transform = `translate(${x}px,${y}px)`; }
      else if (this.cam?.id === e.pointerId) { const k = 5.2 / Math.min(innerWidth, innerHeight * 1.4); this.girar.x += (e.clientX - this.cam.x) * k; this.girar.y += (e.clientY - this.cam.y) * k; this.cam.x = e.clientX; this.cam.y = e.clientY; }
    });
    const sube = e => { if (this.pal?.id === e.pointerId) fin(); if (this.cam?.id === e.pointerId) this.cam = null; }; for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) lienzo.addEventListener(n, sube);
    const b = document.getElementById('golpe'); b.addEventListener('pointerdown', e => { e.preventDefault(); this.golpe = true; b.classList.add('activa'); }); for (const n of ['pointerup', 'pointercancel', 'pointerleave']) b.addEventListener(n, () => b.classList.remove('activa'));
    addEventListener('keydown', e => { if (e.repeat) return; this.teclas.add(e.code); if (e.code === 'Space' || e.code === 'KeyJ') { if (e.target.closest?.('#barra')) return; e.preventDefault(); this.golpe = true; } }); addEventListener('keyup', e => this.teclas.delete(e.code)); addEventListener('blur', () => { this.teclas.clear(); fin(); this.cam = null; }); addEventListener('contextmenu', e => e.preventDefault());
  }
  leer() { const t = this.teclas, k = (a, b) => t.has(a) || t.has(b); let x = this.mover.x + (k('KeyD', 'ArrowRight') ? 1 : 0) - (k('KeyA', 'ArrowLeft') ? 1 : 0), y = this.mover.y + (k('KeyS', 'ArrowDown') ? 1 : 0) - (k('KeyW', 'ArrowUp') ? 1 : 0); const l = Math.hypot(x, y); if (l > 1) { x /= l; y /= l; } if (t.has('ShiftLeft')) { x *= .5; y *= .5; } const g = this.golpe, r = { x: this.girar.x, y: this.girar.y }; this.golpe = false; this.girar.x = this.girar.y = 0; return { x, y, giro: r, golpe: g }; }
}
