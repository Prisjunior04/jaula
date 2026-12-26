// Sombreado anime. Todo se calcula en espacio de pantalla (sRGB) a propósito: las texturas
// están pintadas a mano y así los colores finales son exactamente los de la paleta.
import * as THREE from 'three';

export const U = {                      // uniforms compartidos por todos los materiales
  uSol: { value: new THREE.Vector3(-.6, .7, .38).normalize() },
  uTiempo: { value: 0 },
  uSombraTex: { value: null }, uSombraMat: { value: new THREE.Matrix4() }, uSombraPx: { value: 1 / 1024 },
  uOnda: { value: new THREE.Vector4(0, 0, 0, 0) },       // centro y radio de la onda (mueve follaje)
  uResol: { value: new THREE.Vector2(1, 1) },
};
const NIEBLA = /* glsl */`
  uniform vec3 uSol;
  vec3 niebla(vec3 c, vec3 mundo) {
    vec3 v = mundo - cameraPosition; float d = length(v); v /= d;
    float f = 1. - exp(-max(d - 9., 0.) * .0118); f = min(f, .93) * mix(1., .62, smoothstep(2., 60., mundo.y));
    float s = pow(max(dot(v, uSol), 0.), 3.);
    vec3 aire = mix(vec3(.66, .82, .93), vec3(1., .93, .80), s * .75 + .12);
    return mix(c, aire, f);
  }`;
const SOMBRA = /* glsl */`
  uniform sampler2D uSombraTex; uniform mat4 uSombraMat; uniform float uSombraPx;
  float sombraDin(vec3 mundo, float sesgo) {
    vec4 p = uSombraMat * vec4(mundo, 1.); vec3 q = p.xyz * .5 + .5;
    if (q.x < .01 || q.x > .99 || q.y < .01 || q.y > .99 || q.z > 1.) return 1.;
    // 4 muestras con filtrado bilineal manual: borde limpio y barato
    vec2 t = q.xy / uSombraPx - .5; vec2 b = (floor(t) + .5) * uSombraPx; vec2 f = fract(t); float z = q.z - sesgo;
    vec4 s = vec4(step(z, texture2D(uSombraTex, b).r), step(z, texture2D(uSombraTex, b + vec2(uSombraPx, 0.)).r), step(z, texture2D(uSombraTex, b + vec2(0., uSombraPx)).r), step(z, texture2D(uSombraTex, b + vec2(uSombraPx)).r));
    return mix(mix(s.x, s.y, f.x), mix(s.z, s.w, f.x), f.y);
  }`;
const comunes = (...n) => Object.fromEntries(n.map(k => [k, U[k]]));

// ------------------------------------------------------------------ escenario
export function matEscenario({ mapa = null, luz = null, tipo = 'liso', dinamico = false } = {}) {
  const d = {}; if (mapa) d.CON_MAPA = 1; if (luz) d.CON_LUZ = 1; d['TIPO_' + tipo.toUpperCase()] = 1; if (dinamico) d.DINAMICO = 1;
  return new THREE.ShaderMaterial({
    defines: d, uniforms: { ...comunes('uSol', 'uTiempo', 'uSombraTex', 'uSombraMat', 'uSombraPx'), uMapa: { value: mapa }, uLuz: { value: luz } },
    vertexShader: /* glsl */`
      attribute vec3 color; attribute vec2 uv1; varying vec2 vUv, vUv1; varying vec3 vCol, vN, vM;
      void main() {
        vUv = uv; vUv1 = uv1; vCol = color;
        #ifdef USE_INSTANCING
          mat4 m = modelMatrix * instanceMatrix;
        #else
          mat4 m = modelMatrix;
        #endif
        vN = normalize(mat3(m) * normal); vec4 w = m * vec4(position, 1.); vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w;
      }`,
    fragmentShader: /* glsl */`
      uniform sampler2D uMapa, uLuz; uniform float uTiempo; varying vec2 vUv, vUv1; varying vec3 vCol, vN, vM;
      ${NIEBLA} ${SOMBRA}
      void main() {
        vec3 base = vCol; vec3 N = normalize(vN); vec3 V = normalize(cameraPosition - vM);
        #ifdef CON_MAPA
          #ifdef TIPO_MADERA
            base *= mix(.80, 1.08, texture2D(uMapa, vUv * vec2(3.2, .35)).g);
          #else
            base *= texture2D(uMapa, vUv).rgb;
          #endif
        #endif
        #ifdef CON_LUZ
          vec3 L = texture2D(uLuz, vUv1).rgb; float sol = smoothstep(.10, .24, L.r); float nl = L.r; float ao = L.g; float reb = L.b;
        #else
          float nl = max(dot(N, uSol), 0.); float sol = smoothstep(.02, .10, nl); float ao = .80 + .20 * N.y; float reb = .22;
        #endif
        sol *= sombraDin(vM, .0022);
        // sombra fría y luminosa, sol cálido; el rebote templa las zonas cerradas
        vec3 amb = mix(vec3(.36, .37, .56), vec3(.60, .65, .86), smoothstep(.05, .95, ao));
        vec3 c = base * (amb + vec3(.56, .46, .22) * sol * (.86 + .22 * smoothstep(.35, .95, nl)) + vec3(.42, .30, .20) * reb * (1. - .5 * sol));
        c = mix(c, c * c * 1.12, .16 * (1. - sol));                 // sombras un punto más saturadas
        #ifdef TIPO_VIDRIO
          vec3 r = reflect(-V, N); vec3 ci = mix(vec3(.84, .92, .94), vec3(.33, .58, .82), smoothstep(-.05, .55, r.y));
          float raya = smoothstep(.47, .5, abs(fract(vUv.x * .9 + vUv.y * .55 + dot(V, vec3(.5, .2, .4))) - .5)); raya += .6 * smoothstep(.465, .48, abs(fract(vUv.x * .9 + vUv.y * .55 + .16 + dot(V, vec3(.5, .2, .4))) - .5));
          vec3 dentro = mix(vec3(.13, .19, .27), vec3(.24, .33, .41), vUv.y); float fr = .42 + .5 * pow(1. - max(dot(N, V), 0.), 2.);
          c = mix(dentro, ci * vCol * 1.35, fr) * mix(.68, 1.06, sol) + raya * .13 * mix(.4, 1., sol);
        #endif
        #ifdef TIPO_FAROL
          c = vCol * (.90 + .16 * sol);
        #endif
        #ifdef TIPO_LEJOS
          vec2 q = vUv / vec2(1.9, 3.1); vec2 f = fract(q); float h = fract(sin(dot(floor(q), vec2(12.9, 78.2))) * 43758.5); float v = step(.25, f.x) * step(f.x, .75) * step(.28, f.y) * step(f.y, .78) * step(abs(N.y), .5);
          c = vCol * mix(vec3(.62, .66, .86), vec3(1.10, 1.02, .92), smoothstep(-.05, .12, dot(N, uSol))); c = mix(c, c * vec3(.62, .74, .88), v * (.5 + .3 * h));
        #endif
        gl_FragColor = vec4(niebla(c, vM), 1.);
      }`,
  });
}
export function matFollaje(mapa) {
  return new THREE.ShaderMaterial({
    side: THREE.DoubleSide, uniforms: { ...comunes('uSol', 'uTiempo', 'uOnda', 'uSombraTex', 'uSombraMat', 'uSombraPx'), uMapa: { value: mapa } },
    vertexShader: /* glsl */`
      attribute vec4 color; uniform float uTiempo; uniform vec4 uOnda; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM;
      void main() {
        vUv = uv; vCol = color; vN = normalize(mat3(modelMatrix) * normal); vec4 w = modelMatrix * vec4(position, 1.);
        float a = smoothstep(.2, 5., w.y); float f = uTiempo * 1.3 + w.x * .55 + w.z * .4; w.xyz += vec3(sin(f) * .05 + sin(f * 2.7 + w.y * 2.) * .022, sin(f * 1.9 + w.x) * .018, cos(f * .9) * .04) * (.25 + a);
        vec2 d = w.xz - uOnda.xy; float l = length(d); w.xz += d / max(l, .1) * uOnda.w * exp(-pow((l - uOnda.z) / 1.6, 2.)) * (.3 + a) * .55;     // la onda expansiva sacude las copas
        vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w;
      }`,
    fragmentShader: /* glsl */`
      uniform sampler2D uMapa; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${NIEBLA} ${SOMBRA}
      void main() {
        vec4 t = texture2D(uMapa, vUv); if (t.a < .48) discard; vec3 N = normalize(vN); vec3 V = normalize(cameraPosition - vM);
        float s = dot(N, uSol) * .55 + .45 + (t.r - .8) * .55; s *= mix(.55, 1., vCol.a);
        vec3 b = vCol.rgb; vec3 c = b * vec3(.40, .45, .68); c = mix(c, b * vec3(.70, .74, .84), smoothstep(.30, .34, s)); c = mix(c, b * vec3(1.10, 1.06, .92), smoothstep(.50, .55, s)); c = mix(c, b * vec3(1.26, 1.20, .96) + .045, smoothstep(.76, .80, s));
        c += vec3(.20, .17, .05) * smoothstep(.72, .95, 1. - abs(dot(N, V))) * smoothstep(.1, .6, dot(-V, uSol) * .5 + .5) * .6;       // borde translúcido
        gl_FragColor = vec4(niebla(c, vM), 1.);
      }`,
  });
}
export function matCielo(mapa) {
  return new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { ...comunes('uSol', 'uTiempo'), uMapa: { value: mapa } },
    vertexShader: `varying vec3 vD; void main() { vD = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.); gl_Position = p.xyww; }`,
    fragmentShader: /* glsl */`uniform sampler2D uMapa; uniform vec3 uSol; uniform float uTiempo; varying vec3 vD;
      void main() { vec3 d = normalize(vD); float el = asin(clamp(d.y, -1., 1.)) / 1.22; vec2 uv = vec2(atan(d.x, -d.z) / 6.28318 + .5175 + uTiempo * .00035, clamp(el, .004, .996));
        vec3 c = texture2DLodEXT(uMapa, uv, 0.).rgb; float s = max(dot(d, uSol), 0.); c += vec3(1., .86, .58) * (pow(s, 6.) * .20 + pow(s, 60.) * .35) + vec3(1.) * smoothstep(.9975, .9985, s); c = mix(c, vec3(.80, .90, .94), smoothstep(.02, -.06, d.y));
        gl_FragColor = vec4(c, 1.); }`.replace('texture2DLodEXT', 'textureLod') });
}
// ------------------------------------------------------------------ personaje
const PIEL_VERT = /* glsl */`
  #include <skinning_pars_vertex>
  vec3 vPos, vNor;
  void posar() { vec3 objectNormal = normal; vec3 transformed = position;
    #ifdef USE_SKINNING
      #include <skinbase_vertex>
      #include <skinnormal_vertex>
      #include <skinning_vertex>
    #endif
    vPos = transformed; vNor = objectNormal; }`;
export function matHeroe(mapa) {
  return new THREE.ShaderMaterial({ side: THREE.DoubleSide, defines: { AUTOSOMBRA: 1 },
    uniforms: { ...comunes('uSol', 'uSombraTex', 'uSombraMat', 'uSombraPx'), uMapa: { value: mapa }, uEnSol: { value: 1 }, uCarga: { value: 0 } },
    vertexShader: /* glsl */`attribute vec4 color; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${PIEL_VERT}
      void main() { posar(); vUv = uv; vCol = color; vN = normalize(mat3(modelMatrix) * vNor); vec4 w = modelMatrix * vec4(vPos, 1.); vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D uMapa; uniform float uEnSol, uCarga; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${NIEBLA} ${SOMBRA}
      void main() {
        vec3 b = texture2D(uMapa, vUv).rgb; b = mix(b, b * 1.35 + vec3(.015, .03, .035), step(.7, vCol.g) * step(vCol.g, .9)); vec3 N = normalize(vN); if (!gl_FrontFacing) N = -N; vec3 V = normalize(cameraPosition - vM); float ao = vCol.r, bri = vCol.g;
        float nl = dot(N, uSol); float s = nl * .5 + .5; s = s * mix(.62, 1.06, smoothstep(.25, .85, ao));
        float dir = 1.;
        #ifdef AUTOSOMBRA
          dir = mix(1., sombraDin(vM + N * .022, .0035), smoothstep(-.02, .18, nl));
        #endif
        float luz = smoothstep(.485, .515, s) * smoothstep(.35, .65, dir) * uEnSol;
        // tono de sombra propio de cada material: la piel se enrojece, la tela se enfría
        float piel = smoothstep(.12, .30, b.r - b.b) * smoothstep(.62, .50, b.r - b.b) * step(b.g, b.r * .80) * step(.5, b.r);
        vec3 so = b * mix(vec3(.60, .60, .82), vec3(.80, .60, .64), piel); vec3 lu = b * vec3(1.09, 1.035, .955);
        vec3 c = mix(so, lu, luz); float ter = smoothstep(.485, .515, s) * (1. - smoothstep(.515, .60, s)) * uEnSol * smoothstep(.35, .65, dir); c = mix(c, b * vec3(1.04, .86, .76), ter * .42);          // penumbra cálida en el límite
        c = mix(c, c * vec3(.60, .56, .74), (1. - smoothstep(.20, .46, ao)) * .85);                                       // segunda sombra en pliegues profundos
        if (!gl_FrontFacing) c = so * .62;
        vec3 H = normalize(uSol + V); float nh = max(dot(N, H), 0.);
        float pelo = step(.7, bri) * step(bri, .9); float metal = step(.92, bri);
        float banda = smoothstep(.0, .035, .085 - abs(dot(N, normalize(V + vec3(0., 1.05, 0.))) - .93 + (b.g - .25) * .22)); c += vec3(.20, .36, .40) * banda * pelo * mix(.30, 1., luz) * .72;
        c = mix(c, mix(c * .62, vec3(1., .86, .62), smoothstep(.90, .93, nh)), metal * .55 * smoothstep(.0, .3, nh)); c += vec3(1., .92, .8) * smoothstep(.955, .975, nh) * bri * (1. - pelo) * .34 * luz;
        float fr = 1. - max(dot(N, V), 0.); float ra = smoothstep(.64, .74, fr); c += (vec3(.62, .50, .32) * smoothstep(-.10, .35, nl) * uEnSol + vec3(.14, .20, .28) * smoothstep(.2, .9, N.y * .5 + .5)) * ra * mix(.35, .75, ao) * (.35 + b);
        c += vec3(1., .55, .22) * uCarga * smoothstep(.45, 1., fr) * .55;
        gl_FragColor = vec4(niebla(c, vM), 1.);
      }` });
}
export function matContorno(mapa, grosor = 1) {
  return new THREE.ShaderMaterial({ side: THREE.BackSide, uniforms: { ...comunes('uSol', 'uResol'), uMapa: { value: mapa }, uGrosor: { value: grosor } }, defines: mapa ? { CON_MAPA: 1 } : {},
    vertexShader: /* glsl */`attribute vec4 color; uniform vec2 uResol; uniform float uGrosor; varying vec2 vUv; varying vec3 vM, vCol; ${PIEL_VERT}
      #ifndef CON_MAPA
        attribute vec3 suave;
      #endif
      void main() { posar(); vUv = uv; vCol = color.rgb; vec4 w = modelMatrix * vec4(vPos, 1.); vM = w.xyz; vec4 p = projectionMatrix * viewMatrix * w;
        #ifdef CON_MAPA
          vec3 n = vNor; float g = color.b;
        #else
          vec3 n = suave; float g = 1.;
        #endif
        vec3 nv = normalize(mat3(viewMatrix) * mat3(modelMatrix) * n); vec2 d = normalize(nv.xy + 1e-5) * min(1., length(nv.xy) * 1.5);
        float px = uGrosor * g * clamp(5.2 / p.w, .34, 1.7) * uResol.y / 1080. * 2.05; p.xy += d * px / uResol * 2. * p.w; p.z += .0006 * p.w; gl_Position = p; }`,
    fragmentShader: /* glsl */`uniform sampler2D uMapa; varying vec2 vUv; varying vec3 vM, vCol; ${NIEBLA}
      void main() {
        #ifdef CON_MAPA
          vec3 b = texture2D(uMapa, vUv).rgb;
        #else
          vec3 b = vCol;
        #endif
        gl_FragColor = vec4(niebla(b * b * vec3(.30, .20, .26) + vec3(.045, .03, .055), vM), 1.); }` });
}
export function matRostro(mapa) {
  return new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { ...comunes('uSol'), uMapa: { value: mapa }, uCelda: { value: new THREE.Vector2() }, uEnSol: { value: 1 }, uFrente: { value: new THREE.Vector3(0, 0, 1) } },
    vertexShader: `uniform vec2 uCelda; varying vec2 vUv; varying vec3 vM; ${PIEL_VERT} void main() { posar(); vUv = uv + uCelda; vec4 w = modelMatrix * vec4(vPos, 1.); vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D uMapa; uniform float uEnSol; uniform vec3 uFrente; varying vec2 vUv; varying vec3 vM; ${NIEBLA}
      void main() { vec4 t = texture2D(uMapa, vUv); if (t.a < .02) discard; float l = smoothstep(-.25, .15, dot(uFrente, uSol)) * uEnSol; gl_FragColor = vec4(niebla(t.rgb * mix(vec3(.74, .66, .80), vec3(1.03, 1., .97), l), vM), t.a); }` });
}
export const matProfundidad = new THREE.ShaderMaterial({ side: THREE.DoubleSide, vertexShader: `${PIEL_VERT} void main() { posar();
  #ifdef USE_INSTANCING
    vPos = (instanceMatrix * vec4(vPos, 1.)).xyz;
  #endif
  gl_Position = projectionMatrix * modelViewMatrix * vec4(vPos, 1.); }`, fragmentShader: `void main() { gl_FragColor = vec4(1.); }`, colorWrite: false });
