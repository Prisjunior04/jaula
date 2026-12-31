// Idioma del juego. El juego está escrito en español; si se elige inglés, este archivo
// cambia los textos justo antes de mostrarlos, con las frases de idioma/en.js.
// En español no hace nada: ni lee el diccionario ni vigila la página.
//
//   IDIOMA            'es' o 'en'
//   traduce(texto)   devuelve el texto en el idioma elegido
//   ponIdioma('en')   guarda el idioma y vuelve a abrir el juego
//
// Para añadir o corregir una frase: idioma/en.js. {0}, {1}… son partes que cambian (nombres, números).
(() => {
  const CLAVE = 'jaulaIdioma';
  const lee = k => { try { return localStorage.getItem(k) } catch (e) { return null } };
  // Sin elección guardada: quien ya jugaba sigue en español; quien llega nuevo usa el idioma de su teléfono.
  const elegido = lee(CLAVE);
  const idioma = elegido === 'en' || elegido === 'es' ? elegido
    : lee('jaula1') || /^es/i.test(navigator.language || 'es') ? 'es' : 'en';
  window.IDIOMA = idioma;
  window.traduce = s => s;
  window.ponIdioma = i => { try { localStorage.setItem(CLAVE, i) } catch (e) { } if (i !== idioma) location.reload() };
  if (idioma !== 'en') return;

  document.documentElement.lang = 'en';
  // el diccionario se carga antes que el resto de la página
  document.write('<script src="idioma/en.js"><\/script>');

  let exacto, mayus, frases, memoria = new Map();
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  function prepara() {
    exacto = new Map(); mayus = new Map(); frases = [];
    for (const [es, en] of Object.entries(window.TEXTOS_EN)) {
      if (!/\{\d\}/.test(es)) { exacto.set(es, en); mayus.set(es.toUpperCase(), en.toUpperCase()); continue }
      const trozos = es.split(/\{\d+\}/), orden = [...es.matchAll(/\{(\d+)\}/g)].map(m => +m[1]);
      frases.push({ en, orden, ancla: trozos.reduce((a, b) => b.length > a.length ? b : a), fijo: trozos.join('').length,
        re: new RegExp('^' + trozos.map(esc).join('([^]*?)') + '$') });
    }
    // primero las frases con más texto propio: son las que menos se confunden
    frases.sort((a, b) => b.fijo - a.fijo);
  }
  const parte = (s, sep, nivel) => {
    const a = s.split(sep); if (a.length < 2) return null;
    let algo = false;
    const b = a.map(x => { if (sep.test(x)) return x; const y = busca(x, nivel + 1); if (y !== x) algo = true; return y });
    return algo ? b.join('') : null;
  };
  // devuelve el texto en inglés, o el mismo si no lo conoce (nombres propios, por ejemplo)
  function busca(s, nivel = 0) {
    if (!/[a-záéíóúñ]{2}/i.test(s) && !s.includes('N.º')) return s;
    const ini = s.match(/^\s*/)[0], fin = s.slice(ini.length).match(/\s*$/)[0], t = s.trim().replace(/\s+/g, ' ');
    const poner = r => ini + r + fin;
    if (exacto.has(t)) return poner(exacto.get(t));
    if (mayus.has(t)) return poner(mayus.get(t));
    const cita = /^«([^«»]*)»(.*)$/.exec(t); // frases entre comillas
    if (cita && nivel < 5) return poner('“' + busca(cita[1], nivel + 1) + '”' + busca(cita[2], nivel + 1));
    if (/^[a-záéíóúñ]/.test(t)) { // «peso pluma» también vale por «Peso pluma»
      const g = exacto.get(t[0].toUpperCase() + t.slice(1)); if (g) return poner(g[0].toLowerCase() + g.slice(1));
    }
    if (nivel > 5) return s;
    const simb = /^([★▶◀▼✓+‹] ?)(\D.*)$/.exec(t);
    if (simb) return poner(simb[1] + busca(simb[2], nivel + 1));
    const r = etiqueta(t, nivel)                             // «Tu entrenador: » y una frase conocida
      || conFrases(t, nivel, f => f.fijo >= 13, true)        // frases con bastante texto propio
      || sinSigno(t, nivel)                                  // la misma frase con otro signo final
      || conFrases(t, nivel, f => f.ancla.length >= 20)      // frase larga con otra frase dentro
      || parte(t, /( [·|] )/, nivel)                         // «Semana 3 · Amateur»
      || oraciones(t, nivel)                                 // una oración detrás de otra
      || conFrases(t, nivel, f => f.en.includes(': '))
      || dosPuntos(t, nivel)                                 // «Color: Rojo»
      || conFrases(t, nivel, f => f.en.includes(', '))
      || parte(t, /(, )/, nivel)
      || conFrases(t, nivel, () => true);                    // frases cortas: «Contra {0}»
    return r ? poner(r) : s;
  }
  const ORACION = /((?<=[.!?»]) (?=[A-ZÁÉÍÓÚÑ¡¿«0-9+$]))/;
  function oraciones(t, nivel) {
    const a = t.split(ORACION).filter(x => x !== ' '); if (a.length < 2) return null;
    const r = []; let algo = false;
    for (let i = 0; i < a.length;) { // junta las que el diccionario tiene escritas juntas
      let j = a.length; while (j > i + 1 && !exacto.has(a.slice(i, j).join(' '))) j--;
      const x = a.slice(i, j).join(' '), y = busca(x, nivel + 1); if (y !== x) algo = true; r.push(y); i = j;
    }
    return algo ? r.join(' ') : null;
  }
  function etiqueta(t, nivel) {
    const m = /^([^:]{1,60}): (.*)$/.exec(t); return m && exacto.has(m[2]) ? busca(m[1], nivel + 1) + ': ' + exacto.get(m[2]) : null;
  }
  function sinSigno(t, nivel) {
    const m = /^(.*[^.])([.!:…])$/.exec(t); if (!m || ORACION.test(t)) return null;
    const q = busca(m[1], nivel + 1); return q !== m[1] ? q + m[2] : null;
  }
  function dosPuntos(t, nivel) {
    const m = /^([^:]{1,60}): (.*)$/.exec(t); if (!m) return null;
    const a = busca(m[1], nivel + 1), b = busca(m[2], nivel + 1); return a !== m[1] || b !== m[2] ? a + ': ' + b : null;
  }
  function conFrases(t, nivel, vale, simple) {
    for (const f of frases) {
      if (!vale(f) || !t.includes(f.ancla)) continue;
      const m = f.re.exec(t); if (!m || simple && m.slice(1).some(x => ORACION.test(x))) continue;
      const v = {}; f.orden.forEach((n, i) => v[n] = busca(m[i + 1], nivel + 1));
      const r = f.en.replace(/\{(\d+)\}/g, (_, n) => v[n]);
      return /^[A-ZÁÉÍÓÚÑ]/.test(t) ? r[0].toUpperCase() + r.slice(1) : r;
    }
    return null;
  }
  const T = window.traduce = s => {
    if (typeof s !== 'string' || s.length < 2 || !window.TEXTOS_EN) return s;
    if (!exacto) prepara();
    let r = memoria.get(s);
    if (r === undefined) { r = busca(s); if (memoria.size > 4000) memoria.clear(); memoria.set(s, r) }
    return r;
  };

  // ---------- página: se traduce lo que aparece o cambia, antes de que se dibuje
  const ATR = ['aria-label', 'title', 'placeholder', 'alt'], SALTA = /^(SCRIPT|STYLE|TEXTAREA|NOSCRIPT)$/;
  const texto = n => { if (n.parentNode && SALTA.test(n.parentNode.nodeName)) return; const v = n.nodeValue, r = T(v); if (r !== v) n.nodeValue = r };
  const atributos = e => { for (const a of ATR) { const v = e.getAttribute(a); if (v) { const r = T(v); if (r !== v) e.setAttribute(a, r) } } };
  const recorre = n => {
    if (n.nodeType === 3) return texto(n);
    if (n.nodeType !== 1) return;
    atributos(n);
    if (!SALTA.test(n.nodeName)) for (let h = n.firstChild; h; h = h.nextSibling) recorre(h);
  };
  const vigia = new MutationObserver(L => {
    for (const m of L) {
      if (m.type === 'childList') m.addedNodes.forEach(recorre);
      else if (m.type === 'attributes') atributos(m.target);
      else texto(m.target);
    }
    vigia.takeRecords();
  });
  vigia.observe(document, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATR });

  // ---------- textos pintados (cinturones, premios, fotos), números y fechas
  const P = CanvasRenderingContext2D.prototype;
  for (const k of ['fillText', 'strokeText', 'measureText']) { const f = P[k]; P[k] = function (t, ...a) { return f.call(this, T(t), ...a) } }
  const num = Number.prototype.toLocaleString, fec = Date.prototype.toLocaleDateString;
  Number.prototype.toLocaleString = function (l, o) { return num.call(this, 'en-US', o) };
  Date.prototype.toLocaleDateString = function (l, o) { return fec.call(this, 'en-US', o) };
})();
