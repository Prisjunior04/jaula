// Perfiles de calidad. "alta" es el valor por defecto; el juego nunca la baja por su cuenta:
// si detecta pocos FPS solo lo sugiere (ver main.js).
export const PERFILES = {
  alta:        { nombre: 'Alta',        pixeles: 2.0,  sombra: 1024, autosombra: true,  mallaHeroe: 'alta',  follaje: 1.0,  contornoObjetos: true,  polvo: 44, escombros: 34, petalos: 60 },
  rendimiento: { nombre: 'Rendimiento', pixeles: 1.15, sombra: 512,  autosombra: false, mallaHeroe: 'medio', follaje: 0.62, contornoObjetos: false, polvo: 22, escombros: 16, petalos: 0 },
};
const CLAVE = 'yunque.calidad';
export function perfilInicial() {
  const p = new URLSearchParams(location.search).get('calidad');
  if (PERFILES[p]) return p;
  try { const g = localStorage.getItem(CLAVE); if (PERFILES[g]) return g; } catch { /* almacenamiento bloqueado */ }
  return 'alta';
}
export function recordar(p) { try { localStorage.setItem(CLAVE, p); } catch { /* sin almacenamiento */ } }
