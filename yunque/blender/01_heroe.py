"""Paso 1: modela, viste, pinta y pesa al héroe. Salida: datos/heroe_partes.pkl

    blender -b -P 01_heroe.py        (o  python 01_heroe.py  con el módulo bpy)
"""
import os, sys, pickle
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bpy, numpy as np
from scipy.spatial import cKDTree
from malla import *
rng = np.random.default_rng(7)

d = np.load(f"{AQUI}/datos/cuerpo_base.npz"); GR = list(d["grupos"])
H = [str(h) for h in d["huesos"]]; PAD = [str(x) for x in d["padres"]]; CAB, COLA = d["cabeza"].astype(float), d["cola"].astype(float)
EXTRA = {}   # huesos añadidos: nombre -> (padre, cabeza, cola)
ix = lambda n: H.index(n); hb = lambda n: CAB[ix(n)]; hc = lambda n: COLA[ix(n)]
BV, BW = d["V"].astype(float), d["W"].astype(float)
BF = [tuple(dict.fromkeys(f)) for f in d["F"][d["G"] == GR.index("body")].tolist()]
cuerpo = compacta(Pieza("cuerpo", BV, BF, W=BW)); cuerpo.V[:, 0] = cuerpo.V[:, 0]
ARBOL = cKDTree(cuerpo.V)
def w(n, W): return W[:, ix(n)]
def suma(W, *pref): return sum(W[:, i] for i, h in enumerate(H) if h.startswith(pref))
def pesos_cercanos(V, k=6, solo=None):
    dist, i = ARBOL.query(V, k=k); q = 1 / (dist + .01) ** 2; q /= q.sum(1, keepdims=True); return (cuerpo.W[i] * q[..., None]).sum(1)
def rigido(n, **mez):
    W = np.zeros((n, len(H)))
    for k, v in mez.items(): W[:, ix(k)] = v
    return W
def solo(p, mascara, nombre, mat):
    m = np.asarray(mascara); q = Pieza(nombre, p.V, [f for f in p.F if all(m[i] for i in f)], p.P, p.W, mat); return compacta(q)
PARTES = []
def agrega(*ps): PARTES.extend(ps)

# ------------------------------------------------------------------ CABEZA
Z0 = 1.583                       # barbilla
C0 = np.array([0, -.030, 1.70])  # centro interior desde el que se proyecta
def adelante(z): return curva(z, [1.55, 1.583, 1.598, 1.625, 1.645, 1.668, 1.690, 1.712, 1.745, 1.79, 1.83], [.060, .094, .1005, .0985, .099, .096, .0925, .0985, .097, .080, .045])
def ancho(z):    return curva(z, [1.55, 1.583, 1.592, 1.606, 1.630, 1.660, 1.690, 1.725, 1.77, 1.83], [.010, .0215, .030, .0425, .0590, .0695, .0745, .0770, .072, .04])
def sdf_cabeza(p):
    x, y, z = np.abs(p[..., 0]), -(p[..., 1] - C0[1]), p[..., 2]
    e = np.sqrt((x / .0800) ** 2 + ((y + .006) / .100) ** 2 + ((z - 1.722) / .0985) ** 2); craneo = (e - 1) * .088
    w_, f = ancho(z), adelante(z); yy = np.where(y > 0, y / f, y / .062)
    n = 2.0 + .45 * smoothstep(1.60, 1.68, z); r = ((x / w_) ** n + np.abs(yy) ** n) ** (1 / n); lado = (r - 1) * np.minimum(w_, .06)
    base = (Z0 + .036 * smoothstep(.085, .0, y) + .010 * smoothstep(0.01, .05, x) * smoothstep(.1, .05, y)) - z
    k = .010; cara = np.log(np.exp(np.clip(lado / k, -60, 60)) + np.exp(np.clip(base / k, -60, 60))) * k
    cara = np.maximum(cara, z - 1.765); k = .016
    return -np.log(np.exp(-craneo / k) + np.exp(-cara / k)) * k
def radial(D):
    lo, hi = np.full(D.shape[:-1], .02), np.full(D.shape[:-1], .20)
    for _ in range(28):
        m = (lo + hi) / 2; q = sdf_cabeza(C0 + D * m[..., None]) < 0; lo, hi = np.where(q, m, lo), np.where(q, hi, m)
    return C0 + D * lo[..., None]
def rasgos(P):
    """Desplazamientos de rostro: cuencas, ceño, nariz, labios, pómulos."""
    x, z = P[..., 0], P[..., 2]; ax = np.abs(x); fr = smoothstep(-.055, -.085, P[..., 1])
    s = np.zeros_like(x)
    s -= .0050 * gauss(ax - .034, .020) * gauss(z - 1.6885, .013)
    s += .0032 * gauss(ax - .030, .026) * gauss(z - 1.7125, .009)
    s += .0030 * gauss(ax - .050, .016) * gauss(z - 1.664, .014)
    t = np.clip((1.703 - z) / (1.703 - 1.6545), 0, 1); perfil = np.where(z > 1.6545, .30 * t + .70 * t ** 2.2, np.clip(1 - (1.6545 - z) / .0085, 0, 1))
    s += .0180 * perfil * np.exp(-(ax / (.0062 + .0042 * t)) ** 2.0) * (z < 1.705)
    s += .0030 * gauss(ax - .0105, .0048) * gauss(z - 1.6535, .0055)          # aletas
    s += .0022 * gauss(ax, .018) * (gauss(z - 1.6335, .0040) + 1.1 * gauss(z - 1.6245, .0045)); s -= .0022 * gauss(ax, .02) * gauss(z - 1.6165, .005)
    s += .0025 * gauss(ax, .016) * gauss(z - 1.598, .010)
    Q = P.copy(); Q[..., 1] -= s * fr; return Q
na, ne_ = 60, 50
t = np.linspace(-1, 1, na, endpoint=False); az = np.pi * (.42 * t + .58 * t ** 3)          # más densidad al frente
s = np.linspace(-1, 1, ne_); el = np.pi / 2 * (.62 * s + .38 * s ** 3) * .985 - .10 * (1 - s ** 2)
D = np.stack([np.cos(el)[:, None] * np.sin(az), -np.cos(el)[:, None] * np.cos(az), np.sin(el)[:, None] * np.ones(na)], -1)
base_cab = radial(D); X = rasgos(base_cab)
V, F, P = rejilla(X, True, True, True); cab = Pieza("cabeza", V, F, P, rigido(len(V), head=1.), "piel")
cab = orientar(cab, C0); bc = bvh(cab)
# normales limpias para el sombreado anime: mezcla con un óvalo suave salvo en la nariz
N = cab.normales(); E_ = unit((cab.V - np.array([0, -.02, 1.69])) / np.array([.080, .115, .13]) ** 2)
nar = np.clip(gauss(np.abs(cab.V[:, 0]), .020) * gauss(cab.V[:, 2] - 1.660, .024) * 1.0, 0, .8)[:, None]
jaw = smoothstep(1.625, 1.600, cab.V[:, 2])[:, None]
cab.N = unit(N * (.35 + .65 * np.maximum(nar, jaw)) + E_ * (.65 - .65 * np.maximum(nar, jaw))); cab.grosor = .8
agrega(cab)
# orejas: concha con reborde
for sx in (1, -1):
    a = np.linspace(0, 2 * np.pi, 18, endpoint=False); R = []
    for r, off in ((1.0, 0.0), (1.12, .010), (.98, .0165), (.80, .0150), (.62, .0085), (.30, .0060)):
        yo = np.cos(a) * (.0165 + .003 * np.sin(a)) * r; zo = np.sin(a) * .029 * r
        R.append(np.stack([np.full(18, off) + yo * .32, -.010 + yo + zo * .22, 1.683 + zo], 1))
    R = np.array(R); R[..., 0] = sx * (R[..., 0] + .0715); V, F, P = rejilla(R, True, False, True)
    o = Pieza("oreja", V, F, P, rigido(len(V), head=1.), "piel", .6)
    if sx > 0: o.F = [f[::-1] for f in o.F]
    n = o.normales()
    if (n[:, 0] * sx).mean() < 0: o.F = [f[::-1] for f in o.F]
    agrega(o)

# calcomanías de rostro: ojos, cejas, boca (planos que siguen la superficie)
def calcomania(nombre, x0, x1, z0, z1, nx, nz, sep, uv):
    R = np.zeros((nz, nx, 3)); suaves = Pieza("t", base_cab.reshape(-1, 3), rejilla(base_cab, True)[1]); b = bc
    for i, z in enumerate(np.linspace(z1, z0, nz)):
        for j, x in enumerate(np.linspace(x0, x1, nx)):
            h = rayo(b, (x, -.4, z), (0, 1, 0)); R[i, j] = (x, h[1] - sep if h is not None else -.05, z)
    V, F, _ = rejilla(R); u, v = np.meshgrid(np.linspace(uv[0], uv[2], nx), np.linspace(uv[1], uv[3], nz))
    p = Pieza(nombre, V, F, np.stack([u.ravel(), v.ravel()], 1), rigido(len(V), head=1.), "rostro")
    if p.normales()[:, 1].mean() > 0: p.F = [f[::-1] for f in p.F]
    return p
for sx in (1, -1):
    uv = (0, 0, 1, 1) if sx > 0 else (1, 0, 0, 1)       # el ojo derecho refleja la textura
    a, b_ = (.0095, .0640) if sx > 0 else (-.0640, -.0095)
    agrega(calcomania("ojo", a, b_, 1.6690, 1.7075, 11, 7, .0011, uv if sx > 0 else (1, 0, 0, 1)))
    a, b_ = (.0060, .0660) if sx > 0 else (-.0660, -.0060)
    agrega(calcomania("ceja", a, b_, 1.6980, 1.7300, 10, 5, .0024, uv))
agrega(calcomania("boca", -.026, .026, 1.6120, 1.6440, 10, 6, .0010, (0, 0, 1, 1)))

# ------------------------------------------------------------------ PELO
CP = np.array([0, -.026, 1.722])
def cuero(az, el):
    """Punto del cuero cabelludo. az: 0 = frente, + = izquierda del héroe; grados."""
    a, e = np.radians(az), np.radians(el); D = np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])
    lo, hi = .02, .2
    for _ in range(24):
        m = (lo + hi) / 2; lo, hi = (m, hi) if sdf_cabeza((C0 + D * m)[None])[0] < 0 else (lo, m)
    return C0 + D * lo, unit((D * lo + C0 - CP) / np.array([.08, .1, .098]) ** 2)
def mechon(puntos, ancho_, grosor_, n=9, perfil=None, nombre="pelo", tono=.5, ref=None, W=None, cresta=.55, punta=1.0):
    """Mechón de sección de hoja con cresta, afilado en la punta."""
    C = np.asarray(puntos, float); k = len(C); t = np.linspace(0, 1, n)
    from scipy.interpolate import CubicSpline
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); C = CubicSpline(L / L[-1], C)(t)
    T = unit(np.gradient(C, axis=0)); R = unit(C - CP) if ref is None else np.broadcast_to(ref, C.shape)
    S = unit(np.cross(T, R)); N_ = np.cross(S, T)
    pw = (np.interp(t, [0, .12, .4, .75, 1], [.62, .85, 1, .66, .0]) if perfil is None else np.interp(t, *perfil))
    pw = np.maximum(pw, .012); sec = np.array([(-1, 0), (-.55, .62), (0, 1), (.55, .62), (1, 0), (.45, -.45), (-.45, -.45)])
    X = C[:, None] + ancho_ * pw[:, None, None] * sec[None, :, 0, None] * S[:, None] + grosor_ * (pw ** .8)[:, None, None] * sec[None, :, 1, None] * N_[:, None]
    V, F, P = rejilla(X, True, False, False); P = np.stack([np.full(len(V), tono), np.repeat(t, 7)], 1)
    p = Pieza(nombre, V, F, P, rigido(len(V), head=1.) if W is None else W(t.repeat(7)), "pelo", .9)
    if (p.normales() * np.repeat(N_, 7, 0) * np.tile(sec[:, 1], n)[:, None]).sum() < 0: p.F = [f[::-1] for f in p.F]
    n_ = p.normales(); p.N = unit(n_ * .62 + unit(p.V - CP) * .38); return p
def guia(az, el, *pasos, hundir=.010):
    """Raíz en el cuero cabelludo + desplazamientos (dx,dy,dz) en cm acumulados."""
    r, n = cuero(az, el); C = [r - n * hundir]; q = r.copy()
    for p in pasos: q = q + np.array(p) / 100; C.append(q)
    return C
# casquete
el_, az_ = np.linspace(8, 89, 12), np.linspace(-180, 180, 30, endpoint=False); R = []
for e in el_:
    fila = []
    for a in az_:
        # línea del pelo: más alta en la frente, baja en la nuca
        fr = .5 + .5 * np.cos(np.radians(a)); e0 = 34 * fr ** 1.6 + (-16) * (1 - fr) + 10 * gauss(abs(a) - 62, 22) - 4 * gauss(abs(a) - 100, 14)
        p_, n_ = cuero(a, e0 + (89 - e0) * (e - 8) / 81); fila.append(p_ + n_ * (.0015 + .0085 * smoothstep(8, 24, e) + .014 * smoothstep(30, 60, e) * (.5 + .5 * np.cos(np.radians(a + 10)))))
    R.append(fila)
V, F, P = rejilla(np.array(R), True, False, True); P[:, 0] = .12; P[:, 1] = .25
cq = orientar(Pieza("pelo", V, F, P, rigido(len(V), head=1.), "pelo", .6), CP); cq.N = unit(cq.V - CP); agrega(cq)
# 1) proa: gran masa asimétrica que nace a la derecha, sube y cae hacia la izquierda
for a, e, c, an, gr, to in [
    (-30, 45, [(-.8, -2.2, 2.6), (1.8, -2.6, 2.0), (4.2, -1.5, .2), (4.3, .2, -2.6), (1.6, .8, -2.2)], .0235, .0150, .55),
    (-12, 43, [(.6, -2.5, 1.7), (2.9, -1.9, .4), (3.3, -.5, -2.0), (1.6, .3, -2.9)], .0205, .0140, .50),
    (  8, 41, [(1.2, -2.2, 1.0), (2.7, -1.0, -.9), (1.8, .1, -2.8), (.6, .6, -2.3)], .0180, .0120, .58),
    ( 28, 39, [(1.5, -1.4, .6), (1.9, -.1, -1.9), (.8, .6, -3.2), (.0, .7, -2.4)], .0170, .0110, .50),
    (-38, 56, [(-1.0, -1.0, 2.8), (2.2, -1.2, 2.2), (4.8, .2, .6), (4.4, 1.6, -1.6), (1.6, 1.4, -2.2)], .0270, .0170, .60),
    (-18, 60, [(.6, -.6, 2.4), (3.4, -.2, 1.0), (4.4, 1.2, -.9), (2.4, 1.9, -2.6)], .0260, .0160, .52),
    ( 12, 58, [(1.6, -.6, 1.7), (3.2, .5, -.2), (2.4, 1.9, -2.4), (.6, 1.6, -2.4)], .0230, .0140, .47),
    (-52, 50, [(-1.4, -.9, 2.0), (-.6, 1.0, 2.2), (.8, 3.4, 1.0), (.6, 3.6, -1.0)], .0220, .0140, .62),
    (-30, 72, [(-.2, .4, 2.3), (2.0, 2.4, 1.2), (2.4, 3.2, -.6), (1.0, 2.8, -1.8)], .0270, .0150, .56),
    ( 10, 74, [(1.0, .8, 1.8), (2.0, 2.6, .2), (1.4, 3.0, -1.4), (.2, 2.4, -2.0)], .0250, .0140, .50),
]: agrega(mechon(guia(a, e, *c), an, gr, 10, tono=to))
# mecha cobriza, seña de identidad
agrega(mechon(guia(-24, 48, (-.4, -2.7, 3.0), (2.4, -2.7, 1.5), (3.9, -1.2, -.9), (3.4, .2, -3.0), (.9, .6, -1.8)), .0085, .0175, 10, tono=1.5))
# flequillo corto a la derecha de la frente
for a, e, c, an, to in [(-40, 36, [(-.9, -1.2, .4), (-.9, -.1, -1.9), (-.2, .4, -1.9)], .0125, .42), (-24, 37, [(-.5, -1.7, .5), (-.9, -.7, -1.8), (-.7, .1, -1.5)], .0110, .48),
                        (-60, 34, [(-.9, -.7, 0), (-.6, .5, -2.2), (.0, .7, -2.4)], .0130, .40), (48, 36, [(1.1, -.8, -.2), (.7, .4, -2.4), (.0, .6, -2.8)], .0135, .44)]:
    agrega(mechon(guia(a, e, *c), an, .0075, 7, tono=to))
# 2) todo lo demás se peina hacia atrás, pegado al cráneo, hasta el nudo de la coleta
NUDO = (180, 8)
def peinado(a0, e0, sube, an, gr, to, corta=1.0, suelta=None):
    C = []; s_ = 1 if a0 >= 0 else -1; m = 6
    for i, t_ in enumerate(np.linspace(0, corta, m)):
        k = t_ ** 1.0; a = a0 + (s_ * 180 - a0) * k; e = e0 + (NUDO[1] - e0) * k + 16 * np.sin(np.pi * k) * (1 if e0 < 35 else .3)
        q, n_ = cuero(a, e); C.append(q + n_ * (sube * np.sin(np.pi * (.12 + .80 * k)) + .003 - (.010 if i == 0 else 0)))
    if suelta is not None: C.append(C[-1] + np.array(suelta) / 100)
    agrega(mechon(C, an, gr, 10, tono=to, perfil=([0, .15, .5, .85, 1], [.55, .85, 1, .62, .10] if suelta is None else [.55, .85, 1, .6, 0])))
for sx in (1, -1):
    for a, e, sb, an, to in [(64, 30, .013, .0150, .42), (62, 44, .018, .0190, .50), (66, 60, .021, .0220, .57), (84, 22, .010, .0140, .38), (92, 36, .016, .0185, .47), (100, 54, .019, .0210, .54), (126, 74, .018, .0220, .50)]:
        peinado(sx * a, e, sb * (1.1 if sx > 0 else .9), an, .0125, to + rng.uniform(-.04, .04))
    for a, e, to in [(118, 6, .40), (134, -6, .45), (150, -14, .42)]: peinado(sx * a, e, .010, .0150, .0095, to)
peinado(180, 80, .020, .0230, .0140, .52)
# 4) coleta corta con huesos propios
b0 = cuero(180, 6)[0]; pts = [b0 + np.array(o) / 100 for o in [(0, -1.2, .3), (0, 1.6, .5), (0, 3.6, -1.0), (0, 5.4, -4.6), (0, 5.2, -9.2), (0, 6.4, -13.8)]]
EXTRA["coleta_1"] = ("head", pts[1], pts[3]); EXTRA["coleta_2"] = ("coleta_1", pts[3], pts[5])
EXTRA["faja_a1"] = EXTRA["faja_a2"] = EXTRA["faja_a3"] = EXTRA["faja_b1"] = EXTRA["faja_b2"] = EXTRA["faja_b3"] = None
for n in EXTRA: H.append(n)
cuerpo.W = np.concatenate([cuerpo.W, np.zeros((len(cuerpo.W), len(EXTRA)))], 1)
for p in PARTES:
    if p.W.shape[1] < len(H): p.W = np.concatenate([p.W, np.zeros((len(p.W), len(H) - p.W.shape[1]))], 1)
def w_coleta(t):
    W = np.zeros((len(t), len(H))); a = smoothstep(.12, .35, t); b = smoothstep(.45, .72, t)
    W[:, ix("head")] = 1 - a; W[:, ix("coleta_1")] = a * (1 - b); W[:, ix("coleta_2")] = a * b; return W
for dx, an, to, lz in [(0, .0230, .5, 1.05), (1.0, .0180, .58, .84), (-1.0, .0180, .44, .94), (.3, .0150, .62, 1.18)]:
    q = [p + np.array([dx * .012 * k / 3, .004 * abs(dx) * k / 3, (1 - lz) * .02 * k]) for k, p in enumerate(pts)]
    agrega(mechon(q, an, .0150, 11, ref=(0, 1, .25), W=w_coleta, tono=to, perfil=([0, .15, .3, .55, .8, 1], [.55, .5, .7, 1, .62, 0])))
a = np.linspace(0, 2 * np.pi, 14, endpoint=False); c = pts[1]
for k in range(3):
    V, F, P = tubo(np.stack([c[0] + .0135 * np.cos(a), np.full(14, c[1] + .0045 * k - .003), c[2] - .002 * k + .0135 * np.sin(a)], 1), .0040, 6, True, (0, 1, 0))
    agrega(orientar(Pieza("cordon", V, F, P, w_coleta(np.full(len(V), .2)), "coral", .5), None))

# ------------------------------------------------------------------ BRAZOS, MANOS Y CUELLO
def eje(p, a, b): u = unit(b - a); return (p - a) @ u, np.linalg.norm(np.cross(p - a, u), axis=1)
cu = cuerpo.V; brazos = suma(cuerpo.W, "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "clavicle")
def campo_hombro(V):
    """<0 hacia el torso, >0 hacia el brazo: plano de la sisa."""
    s = np.zeros(len(V)) - 1
    for sx, l in ((1, "l"), (-1, "r")):
        a = hb(f"upperarm_{l}"); n = unit(np.array([sx * .93, 0, -.12])); s = np.where(V[:, 0] * sx > 0, (V - a) @ n + .012, s)
    return s
piel = cortar(solo(cuerpo, (brazos > .02) | (cu[:, 2] > 1.30), "piel", "piel"), -(campo_hombro(cuerpo.V[(lambda m: np.unique([i for f in cuerpo.F if all(m[j] for j in f) for i in f]))((brazos > .02) | (cu[:, 2] > 1.30))]) + .03))
mano_r = suma(piel.W, "hand_r", "thumb_01_r", "index_01_r", "middle_01_r", "ring_01_r", "pinky_01_r")
piel = cortar(piel, np.where((piel.V[:, 2] < 1.36) & (np.abs(piel.V[:, 0]) < .20), 1, -1))
agrega(piel)
hs = np.linspace(0, 1, 9); th = np.linspace(0, 2 * np.pi, 26, endpoint=False); R = []
for h in hs:       # cuello propio: columna inclinada con los esternocleidomastoideos marcados
    z = 1.500 + .150 * h; cy = -.004 - .028 * h; r = np.interp(h, [0, .2, .45, 1], [.066, .066, .0640, .0610])
    m = 1 + .050 * (gauss(np.abs(np.angle(np.exp(1j * (th - np.pi * (1 - .16 - .16 * h))))), .22) + gauss(np.abs(np.angle(np.exp(1j * (th + np.pi * (1 - .16 - .16 * h))))), .22)) + .035 * gauss(np.angle(np.exp(1j * (th - np.pi))), .16) * gauss(h - .5, .2)
    R.append(np.stack([r * m * np.sin(th), cy + r * m * np.cos(th) * 1.0, np.full(26, z)], 1))
V, F, P = rejilla(np.array(R), True); W = np.zeros((len(V), len(H))); k = smoothstep(.1, .55, P[:, 1]); k2 = smoothstep(.6, 1, P[:, 1])
W[:, ix("spine_03")] = 1 - k; W[:, ix("neck_01")] = k * (1 - .6 * k2); W[:, ix("head")] = k * .6 * k2
agrega(orientar(Pieza("cuello", V, F, P, W, "piel"), np.array([0, 0, 1.55])))

# ------------------------------------------------------------------ TORSO: camiseta + chaqueta corta
tor = solo(cuerpo, (cu[:, 2] > .98) & (cu[:, 2] < 1.60) & (suma(cuerpo.W, "lowerarm", "hand") < .02), "camiseta", "camiseta")
cam = tor.copia("camiseta"); N = cam.normales(); cam.V += N * .004; cam = cortar(cam, cam.V[:, 2] - 1.535 - .10 * cam.V[:, 1]); cam = cortar(cam, campo_hombro(cam.V) + .035); cam = cortar(cam, 1.0 - cam.V[:, 2])
suavizar(cam, 3, .4); agrega(cam)
ch = subdividir(tor.copia("chaqueta", mat="chaqueta"))
suavizar(ch, 14, .5); N = ch.normales(); z = ch.V[:, 2]; y = ch.V[:, 1]
ch.V += N * (.017 + .012 * smoothstep(1.32, 1.17, z))[:, None]
ch = cortar(ch, campo_hombro(ch.V)); ch = cortar(ch, ch.V[:, 2] - 1.548 - .12 * ch.V[:, 1])
z, x, y = ch.V[:, 2], ch.V[:, 0], ch.V[:, 1]
ch = cortar(ch, (1.165 + .035 * smoothstep(.05, -.12, y) + .05 * np.abs(x) * (y < 0)) - z)
z, x, y = ch.V[:, 2], ch.V[:, 0], ch.V[:, 1]
aper = (-.002 + .105 * smoothstep(1.255, 1.53, z) + .040 * smoothstep(1.245, 1.16, z)) - np.abs(x - (-.050 + .055 * smoothstep(1.22, 1.52, z)))
ch = cortar(ch, np.where(y < .0, aper, -1)); suavizar_borde(ch, 6)
def pliegues_chaqueta(p):
    x, y, z = p.V.T; ax = np.abs(x); N = p.normales()
    # tensión desde la axila y arrugas sobre el dobladillo
    s = .0042 * np.sin((z * 1.0 + ax * .9) * 92 + 2.2 * np.sin(x * 21 + 1)) * smoothstep(.08, .20, ax) * smoothstep(1.46, 1.36, z)
    s += .0050 * np.sin((z - .35 * ax) * 105 + 2 * np.sin(x * 14)) * smoothstep(1.27, 1.19, z)
    s += .0030 * np.sin((x * 1.3 + z) * 60) * smoothstep(.02, .10, y) * smoothstep(1.48, 1.42, z)
    fijo = np.ones(len(x))
    for l, _ in bordes(p.F): fijo[l] = .3
    p.V += N * (s * fijo)[:, None]; return p
pliegues_chaqueta(ch); borde_ch = [(remuestrear(ch.V[l], .014, c), c) for l, c in bordes(ch.F) if len(l) > 12]
ch = grueso(ch, .012); agrega(ch)
for C, c in borde_ch:        # vivo crema por todo el contorno
    V, F, P = tubo(C, .0050, 5, c, unit(C - np.array([0, .02, 1.33]))); p = Pieza("vivo", V, F, P, pesos_cercanos(V), "crema", .7)
    ctr = np.repeat(np.concatenate([C, C[:1]]) if c else C, 5, 0); ctr = np.concatenate([ctr, C[[0, -1]]]) if not c else ctr
    if (p.normales()[:len(ctr)] * (p.V[:len(ctr)] - ctr[:len(p.V)])).sum() < 0: p.F = [f[::-1] for f in p.F]
    agrega(p)
# cuello alto asimétrico
bt = bvh(cuerpo); ang = np.radians(np.linspace(-138, 138, 44)); R = []
for k, h in enumerate(np.linspace(0, 1, 7)):
    fila = []
    for a in ang:      # a=0 es la nuca
        c = np.array([0, -.004 - .012 * h, 0]); d_ = np.array([np.sin(a), np.cos(a), 0]); delante = smoothstep(.2, -1, np.cos(a))
        r = .082 + .010 * abs(np.sin(a)) + .020 * h ** 1.4 + .016 * delante * h
        alto = .066 + .018 * np.sin(a) * delante - .020 * delante ** 3
        z = 1.500 - .035 * delante - .012 * abs(np.sin(a)) + alto * h; fila.append(c + d_ * r * np.array([1, 1.02, 1]) + (0, 0, z))
    R.append(fila)
R = np.array(R); V, F, P = rejilla(R); co = Pieza("solapa", V, F, P, None, "chaqueta"); co = orientar(co, np.array([0, 0, 1.52])); sup = R[-1]
co = grueso(co, .009)
V, F, P = rejilla(R * 1); inn = Pieza("forro", V, F, P, None, "forro"); inn = orientar(inn, np.array([0, 0, 1.52])); inn.V -= inn.normales() * .009; inn.F = [f[::-1] for f in inn.F]
def w_cuello(V):
    W = np.zeros((len(V), len(H))); W[:, ix("spine_03")] = .82; W[:, ix("neck_01")] = .18; return W
for p in (co, inn): p.W = w_cuello(p.V); agrega(p)
contorno = np.concatenate([R[:, 0], R[-1, 1:-1], R[::-1, -1]]); C = remuestrear(contorno, .013, False); V, F, P = tubo(C, .0050, 5, False, unit(C - np.array([0, 0, 1.50])))
v = Pieza("vivo", V, F, P, w_cuello(V), "crema", .7)
if (v.normales()[:len(C) * 5] * (v.V[:len(C) * 5] - np.repeat(C, 5, 0))).sum() < 0: v.F = [f[::-1] for f in v.F]
agrega(v)

# ------------------------------------------------------------------ PANTALÓN (simulación de tela)
pan = solo(cuerpo, (cu[:, 2] > .20) & (cu[:, 2] < 1.08) & (suma(cuerpo.W, "lowerarm", "hand", "upperarm", "index", "middle", "ring", "pinky", "thumb") < .01), "pantalon", "pantalon")
pan = cortar(pan, .322 - pan.V[:, 2]); pan = cortar(pan, pan.V[:, 2] - 1.045)
def eje_pierna(V):
    s = np.where(V[:, 0] >= 0, 1, -1); z = V[:, 2]
    h, k, t = hb("thigh_l"), hb("calf_l"), hc("calf_l"); c = np.stack([np.interp(z, [t[2], k[2], h[2]], [t[i], k[i], h[i]]) for i in (0, 1)], 1); c[:, 0] *= s; return c
suavizar(pan, 10, .5, borde_fijo=False); z = pan.V[:, 2]; c = eje_pierna(pan.V); dxy = pan.V[:, :2] - c; mez = smoothstep(.98, .82, z)
esc = np.interp(z, [.322, .340, .375, .43, .54, .66, .80, .95, 1.05], [1.0, 1.06, 1.52, 1.68, 1.60, 1.42, 1.24, 1.08, 1.05])[:, None]
nueva = c + dxy * esc; sg = np.sign(pan.V[:, 0]); nueva[:, 0] = np.where((mez > .2) & (nueva[:, 0] * sg < .006), .006 * sg, nueva[:, 0]); pan.V[:, :2] = nueva
N = pan.normales(); pan.V += N * .008; pan = subdividir(pan)
def tela(p, fijo, expande, cuadros=45, colision=None, presion=0, nombre="tela"):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    def obj(q, n):
        m = bpy.data.meshes.new(n); m.from_pydata(q.V.tolist(), [], q.F); o = bpy.data.objects.new(n, m); sc.collection.objects.link(o); return o
    o = obj(p, nombre); g = o.vertex_groups.new(name="fijo")
    for i, v in enumerate(fijo):
        if v > .01: g.add([i], float(v), "REPLACE")
    if colision is not None:
        co = obj(colision, "cuerpo"); co.modifiers.new("c", "COLLISION"); co.collision.thickness_outer = .004
    m = o.modifiers.new("tela", "CLOTH"); s = m.settings; s.quality = 8; s.mass = .25; s.vertex_group_mass = "fijo"; s.pin_stiffness = 1
    s.tension_stiffness = s.compression_stiffness = 22; s.shear_stiffness = 8; s.bending_stiffness = .12; s.shrink_min = -expande; s.time_scale = 1
    s.air_damping = 4; s.tension_damping = s.compression_damping = 15
    if presion: s.use_pressure = True; s.uniform_pressure_force = presion
    m.collision_settings.use_collision = colision is not None; m.collision_settings.collision_quality = 3; m.collision_settings.distance_min = .005
    sc.frame_start, sc.frame_end = 1, cuadros; m.point_cache.frame_end = cuadros
    for f in range(1, cuadros + 1): sc.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); V = np.array([v.co[:] for v in e.data.vertices]); return V
z = pan.V[:, 2]; fijo = np.maximum(smoothstep(.985, 1.005, z), smoothstep(.350, .338, z)); piernas = solo(cuerpo, (cu[:, 2] < 1.12) & (suma(cuerpo.W, "lowerarm", "hand", "upperarm", "index", "middle", "ring", "pinky", "thumb") < .01), "c", "x")
ant = pan.V.copy(); pan.V = tela(pan, fijo, .17, 55, piernas, .6); print("tela: desplazamiento medio", np.abs(pan.V - ant).mean(), "max", np.abs(pan.V - ant).max())
suavizar(pan, 1, .3); pan.W = pesos_cercanos(pan.V, 8)
sg = pan.V[:, 0] > 0            # que ninguna pierna robe pesos de la otra
for h in ("thigh", "calf", "foot", "ball"):
    a, b = ix(h + "_l"), ix(h + "_r"); f = smoothstep(.93, .80, pan.V[:, 2]); tot = pan.W[:, a] + pan.W[:, b]; an_ = np.interp(pan.V[:, 2], [.66, .76], [.004, .050]); q = smoothstep(-an_, an_, pan.V[:, 0]); pan.W[:, a] = tot * q; pan.W[:, b] = tot * (1 - q)
agrega(pan)

# ------------------------------------------------------------------ FAJA DE CARGADOR
cintura = bvh(pan); R = []; na_ = 60; ang = np.linspace(0, 2 * np.pi, na_, endpoint=False)
tb = bvh(solo(cuerpo, (cu[:, 2] > .90) & (cu[:, 2] < 1.25) & (suma(cuerpo.W, "lowerarm", "hand", "upperarm", "index", "middle", "ring", "pinky", "thumb") < .01), "c", "x"))
for k, h in enumerate(np.linspace(0, 1, 15)):
    fila = []
    for a in ang:
        dz = .012 * np.sin(a + .6); z = .985 + .122 * h + dz; o = np.array([.6 * np.sin(a), .6 * np.cos(a) + .0, z]); q = rayo(tb, o, -unit(np.array([np.sin(a), np.cos(a), 0])))
        r = np.linalg.norm(q[:2]) if q is not None else .15
        vuelta = (h * 4 + a / (2 * np.pi)) % 1; labio = .0075 * (1 - vuelta) ** 1.2 + .0022 * np.sin(a * 9 + h * 22 + 2 * np.sin(a * 3)); r = r + .020 + labio - .010 * (h in (0, 1))
        fila.append([r * np.sin(a), r * np.cos(a), z])
    R.append(fila)
R = np.array(R)
R[:, :, :2] = sum(np.roll(R[:, :, :2], k, 1) for k in (-1, 0, 1)) / 3
V, F, P = rejilla(R, True); fj = orientar(Pieza("faja", V, F, P, pesos_cercanos(V, 12), "coral"), np.array([0, 0, 1.04]));  agrega(grueso(fj, .014))
# nudo y dos colas atrás a la izquierda, visibles desde la cámara de juego
a = np.radians(38); q = rayo(bvh(fj), (.6 * np.sin(a), .6 * np.cos(a), 1.035), (-np.sin(a), -np.cos(a), 0)); fuera = np.array([np.sin(a), np.cos(a), 0]); lado = np.array([np.cos(a), -np.sin(a), 0])
W_ = pesos_cercanos(q[None], 12)[0]
u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 14, endpoint=False), np.linspace(-1, 1, 8))
rr = np.sqrt(np.clip(1 - v ** 2, 0, 1)) ** .7 * (1 + .10 * np.sin(u * 3 + v * 4)); X = q + fuera * .010 + (np.cos(u) * rr)[..., None] * lado * .034 + v[..., None] * np.array([.1, 0, 1]) * .036 + (np.sin(u) * rr)[..., None] * fuera * .026
V, F, P = rejilla(X, True); agrega(orientar(Pieza("nudo", V, F, P, np.tile(W_, (len(V), 1)), "coral")))
for id_, dl, largo, an in (("a", -.020, .56, .052), ("b", .026, .43, .046)):
    n = 15; t = np.linspace(0, 1, n); caida = np.array([0, 0, -1.])
    C = q + fuera * (.022 + .050 * np.sin(t * 1.9))[:, None] + lado * (dl + (dl * 2.4) * t)[:, None] + caida * (largo * t)[:, None]
    an_ = an * np.interp(t, [0, .12, .5, 1], [.42, .75, .95, 1.12]); m = 7; s_ = np.linspace(-1, 1, m)
    onda = .009 * np.sin(s_[None] * 4.2 + t[:, None] * 5 + (1 if id_ == "a" else 3)) * (1.2 - .5 * t[:, None])
    corte = np.zeros((n, m)); corte[-1] = .030 * s_ * (1 if id_ == "a" else -1)
    cara = [C[:, None] + (an_[:, None] * s_[None])[..., None] * lado + (onda + g_)[..., None] * fuera + corte[..., None] * caida for g_ in (.0028, -.0028)]
    X = np.concatenate([cara[0], cara[1][:, ::-1]], 1); V, F, P = rejilla(X, True, False, True); P = np.zeros((len(V), 2)); P[:-1, 0] = np.tile(np.r_[s_, s_[::-1]] * .5 + .5, n); P[:-1, 1] = np.repeat(t, 2 * m); P[-1] = (.5, 1)
    pt = [np.interp(k, t, np.arange(n)) for k in (0, .33, .66, 1)]; J = [C[int(round(k))] for k in pt]
    for k in range(3): EXTRA[f"faja_{id_}{k+1}"] = ("pelvis" if k == 0 else f"faja_{id_}{k}", J[k], J[k + 1])
    W = np.zeros((len(V), len(H))); tt = P[:, 1]; b1, b2, b3 = smoothstep(0, .16, tt), smoothstep(.22, .46, tt), smoothstep(.55, .80, tt)
    W[:, ix(f"faja_{id_}1")] = b1 * (1 - b2); W[:, ix(f"faja_{id_}2")] = b1 * b2 * (1 - b3); W[:, ix(f"faja_{id_}3")] = b1 * b2 * b3; W += (1 - b1)[:, None] * W_
    p = Pieza("cola", V, F, P, W, "coral"); nn = p.normales()[:-1].reshape(n, 2 * m, 3)
    if (nn[:, :m] @ fuera).mean() < 0: p.F = [f[::-1] for f in p.F]
    agrega(p)

# ------------------------------------------------------------------ BOTAS
pie = bvh(solo(cuerpo, (cu[:, 2] < .45), "c", "x"))
for sx, l in ((1, "l"), (-1, "r")):
    k, t = hb(f"calf_{l}"), hb(f"foot_{l}"); WB = lambda V: pesos_cercanos(V, 6)
    # caña
    na_ = 28; ang = np.linspace(0, 2 * np.pi, na_, endpoint=False); R = []; hs = np.linspace(.055, .330, 17)
    for i, z in enumerate(hs):
        c = np.interp(z, [t[2], k[2]], [0, 1]) * (k - t) + t; c = np.array([c[0], c[1], z]); fila = []
        for a in ang:
            d_ = np.array([np.sin(a), np.cos(a), 0]); h = rayo(pie, c + d_ * .25, -d_); r = np.linalg.norm(h[:2] - c[:2]) if h is not None else .05
            fila.append(min(r, .075 if z < .12 else .09))
        r = np.array(fila); r = (r + np.roll(r, 1) + np.roll(r, -1)) / 3; q = (z - .055) / .275
        r = r + .026 + .012 * smoothstep(.3, 1, q) + .0032 * np.sin(q * 34 + np.sin(ang * 2) * 1.5) * smoothstep(.75, .1, q) - .012 * (i == 16)
        R.append(np.stack([c[0] + r * np.sin(ang), c[1] + r * np.cos(ang), np.full(na_, z) + .012 * np.cos(ang + np.pi) * (q > .8)], 1))
    V, F, P = rejilla(np.array(R), True); agrega(orientar(Pieza("cana", V, F, P, WB(V), "bota"), np.array([t[0], t[1], .2])))
    # vuelta de cuero superior
    sup = np.array(R[-3]); cen = sup.mean(0); X = np.array([cen + (sup - cen) * e + (0, 0, zz) for e, zz in ((1.02, -.036), (1.12, -.034), (1.17, -.004), (1.17, .024), (1.10, .032), (.90, .020))])
    V, F, P = rejilla(X, True); agrega(orientar(Pieza("vuelta", V, F, P, WB(V), "crema"), cen))
    # empeine + puntera
    x0 = t[0] + sx * .004; ys = 1.08 * np.array([.056, .049, .027, -.005, -.04, -.08, -.12, -.16, -.20, -.232, -.250, -.257]) + t[1] + .012; u = np.linspace(0, 1, len(ys))
    an = 1.13 * np.array([.018, .036, .045, .046, .047, .050, .0555, .0595, .0580, .048, .032, .010]); al = np.array([.070, .120, .140, .142, .130, .110, .096, .091, .088, .078, .062, .038]); th = np.linspace(0, np.pi, 13); R = []
    for y, a_, h in zip(ys, an, al):
        ex = .80; R.append(np.stack([x0 + sx * .006 * smoothstep(t[1], t[1] - .2, y) + a_ * np.sign(np.cos(th)) * np.abs(np.cos(th)) ** ex, np.full(13, y), .026 + (h - .026) * np.sin(th) ** .85], 1))
    V, F, P = rejilla(np.array(R)); P = np.stack([np.tile(th / np.pi, len(ys)), np.repeat(u, 13)], 1)
    e = Pieza("empeine", V, F, P, WB(V), "bota"); e = subdividir(orientar(e, np.array([x0, t[1] - .09, .03]))); e.W = WB(e.V); agrega(e)
    # suela con tacón
    con = [];
    for y, a_ in zip(ys, an): con.append((a_ + .0075, y))
    izq = [(x0 + sx * .006 * smoothstep(t[1], t[1] - .2, y) + a_, y) for a_, y in con]; der = [(x0 + sx * .006 * smoothstep(t[1], t[1] - .2, y) - a_, y) for a_, y in con]; con = np.array(izq + der[::-1]); con[[0, -1], 1] += .006; con[[11, 12], 1] -= .008
    con = remuestrear(np.c_[con, np.zeros(len(con))], .016, True)[:, :2]; cc = con.mean(0); X = []
    for e_, z in ((.97, .0005), (1.0, .004), (1.0, .030), (.985, .037), (.90, .039)): X.append(np.c_[cc + (con - cc) * e_, np.full(len(con), z)])
    X = np.array(X); arco = gauss(con[:, 1] - (t[1] - .055), .022); X[:2, :, 2] += .010 * arco
    V, F, P = rejilla(X, True, True, False); agrega(orientar(Pieza("suela", V, F, P, WB(V), "suela"), np.array([*cc, .016])))
    # correas con hebilla
    for yy, zz, inc in ((-.035, .118, .5), (.0, .175, .12)):
        C = []
        for a in np.linspace(-np.pi * .98, np.pi * .98, 26):
            d_ = np.array([np.sin(a), -np.cos(a), 0]); o = np.array([x0, t[1], zz + inc * .05 * (-np.cos(a) * 1.0)]);
            h = rayo(bvh(PARTES[-4]), o + d_ * .3, -d_) if len(C) == -1 else None; C.append((a, d_, o))
        bb = BVHTree.FromPolygons([Vector(v) for v in np.concatenate([PARTES[i].V for i in (-4 if yy == -.035 else -5, -2 if yy == -.035 else -3)])],
            PARTES[-4 if yy == -.035 else -5].F + [tuple(i + len(PARTES[-4 if yy == -.035 else -5].V) for i in f) for f in PARTES[-2 if yy == -.035 else -3].F])
        C = [(lambda h: h if h is not None else o + d_ * .05)(rayo(bb, o + d_ * .3, -d_)) + d_ * .003 for a, d_, o in C]; C = np.array(C); C = remuestrear(C, .014, False)
        for _ in range(2): C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
        V, F, P = tubo(C, .0125, 6, False, unit(C * [1, 1, 0] - np.array([x0, t[1], 0]) ), .32); p = Pieza("correa", V, F, P, WB(V), "cuero", .7); cc_ = np.repeat(C, 6, 0)
        if (p.normales()[:len(cc_)] * (p.V[:len(cc_)] - cc_)).sum() < 0: p.F = [f[::-1] for f in p.F]
        agrega(p)

# ------------------------------------------------------------------ BRAZO DERECHO: vendaje, aro y hombrera
bp = bvh(cuerpo)
def funda(hueso, t0, t1, n, m, extra, nombre, mat, ref=(0, -1, 0)):
    a, b = hb(hueso), hc(hueso); T = unit(b - a); S = unit(np.cross(T, ref)); N_ = np.cross(S, T); L = np.linalg.norm(b - a); R = []
    for i, t in enumerate(np.linspace(t0, t1, n)):
        c = a + T * L * t; r = []
        for g in np.linspace(0, 2 * np.pi, m, endpoint=False):
            d_ = np.cos(g) * S + np.sin(g) * N_; h = rayo(bp, c + d_ * .14, -d_); r.append(np.linalg.norm(h - c) if h is not None else .04)
        r = np.array(r); r = np.minimum(r, np.median(r) * 1.35); r = (np.roll(r, 1) + r + np.roll(r, -1)) / 3; g = np.linspace(0, 2 * np.pi, m, endpoint=False)
        r = r + extra(t, g, i / (n - 1)); R.append(c + (np.cos(g) * r)[:, None] * S + (np.sin(g) * r)[:, None] * N_)
    V, F, P = rejilla(np.array(R), True); p = Pieza(nombre, V, F, P, pesos_cercanos(V, 8), mat); c = np.repeat(np.array(R).mean(1), m, 0)
    if (p.normales() * (p.V - c)).sum() < 0: p.F = [f[::-1] for f in p.F]
    return p
agrega(funda("lowerarm_r", .16, 1.03, 34, 22, lambda t, g, k: .0085 + .0045 * np.sin(np.pi * k) + .0070 * (1 - ((k * 8.5 + g / (2 * np.pi)) % 1)) - .010 * (k < .01 or k > .99), "venda", "venda"))
agrega(funda("lowerarm_r", .07, .21, 9, 24, lambda t, g, k: .0130 + .0100 * np.sin(np.pi * k) ** .5 + .003 * (abs(k - .5) < .2), "aro", "cobre"))
agrega(funda("lowerarm_r", .885, .985, 6, 22, lambda t, g, k: .0150 + .0070 * np.sin(np.pi * k) ** .5, "aro", "cobre"))
agrega(funda("lowerarm_l", .72, 1.0, 9, 22, lambda t, g, k: .0050 + .0060 * (k > .75) + .0050 * (k < .2) - .008 * (k < .01 or k > .99), "guante", "cuero"))
# hombrera acolchada de tres capas
sh = hb("upperarm_r") + np.array([-.006, .004, .0]); ej = unit(hc("upperarm_r") - hb("upperarm_r")); fuera = unit(np.array([-1, 0, .42])); ade = np.array([0, -1., 0])
for k, (off, esc, mat, cub) in enumerate([(.100, .078, "crema", 1.12), (.060, .089, "coral", 1.10), (.012, .099, "hombrera", 1.12)]):
    c = sh + ej * off - fuera * .016 - np.array([-.006, 0, .004]); T = unit(fuera - ej * .28 * (k == 0)); B = unit(np.cross(ade, T)); R = []
    for i, v in enumerate(np.linspace(0, 1, 9)):       # v: de arriba (cuello) hacia abajo del brazo
        fila = []
        for u in np.linspace(-1, 1, 17):
            a1 = u * 1.12 * cub; a2 = (-1.28 + 1.95 * v); 
            if k < 2: a2 = -.25 + .95 * v
            r = esc * (1 + .055 * np.cos(u * 2.2) + .10 * v) * (1.0 + (.018 if k == 2 else .012) * np.cos(v * np.pi * 6) * (0 < i < 8))
            p_ = c + r * (np.cos(a1) * np.cos(a2) * T + np.sin(a1) * 1.02 * ade * (1 - .10 * abs(a2)) + np.cos(a1) * np.sin(a2) * (-B if (B @ ej) < 0 else B)); fila.append(p_)
        R.append(fila)
    V, F, P = rejilla(np.array(R)); p = Pieza("hombrera", V, F, P, None, mat)
    if (p.normales() * (p.V - c)).sum() < 0: p.F = [f[::-1] for f in p.F]
    bd = [(p.V[l].copy(), c_) for l, c_ in bordes(p.F)]; p = grueso(p, .013); fw = [.55, .72, .85][2 - k]
    p.W = rigido(len(p.V), clavicle_r=1 - fw, upperarm_r=fw); agrega(p)
    for C, cc in bd:
        C = remuestrear(C, .012, cc); V, F, P = tubo(C, .0048, 5, cc, unit(C - c)); v = Pieza("vivo", V, F, P, rigido(len(V), clavicle_r=1 - fw, upperarm_r=fw), "cobre" if k == 2 else "chaqueta", .7); cc_ = np.repeat(np.r_[C, C[:1]], 5, 0)
        if (v.normales() * (v.V - cc_)).sum() < 0: v.F = [f[::-1] for f in v.F]
        agrega(v)

# ------------------------------------------------------------------ CIERRE
PIV = np.array([0, -.035, 1.595])
for p in PARTES:
    if p.W.shape[1] < len(H): p.W = np.concatenate([p.W, np.zeros((len(p.W), len(H) - p.W.shape[1]))], 1)
    top = np.sort(p.W, 1)[:, -4][:, None]; p.W = np.where(p.W >= top, p.W, 0); p.W /= np.maximum(p.W.sum(1, keepdims=True), 1e-9)
for p in PARTES:                      # cabeza un 8 % mayor: proporción anime heroica (7 cabezas)
    if p.nombre in ("cabeza", "oreja", "ojo", "ceja", "boca", "pelo", "cordon"): p.V = PIV + (p.V - PIV) * 1.08
for k in ("coleta_1", "coleta_2"): EXTRA[k] = (EXTRA[k][0], *(PIV + (np.array(q) - PIV) * 1.08 for q in EXTRA[k][1:]))
for p in PARTES:
    it = {"pantalon": 4, "chaqueta": 5, "camiseta": 6, "piel": 1, "faja": 1}.get(p.nombre, 0)
    if it:
        Nn = p.normales(); E = vecinos(p.F, len(p.V))
        for _ in range(it): m_ = Nn.copy(); np.add.at(m_, E[:, 0], Nn[E[:, 1]] * .6); np.add.at(m_, E[:, 1], Nn[E[:, 0]] * .6); Nn = unit(m_)
        p.N = Nn
tri = {}
for p in PARTES: tri[p.nombre] = tri.get(p.nombre, 0) + sum(len(f) - 2 for f in p.F)
print("triángulos", sum(tri.values()), tri)
esq = [(h, PAD[i] if i < len(PAD) else EXTRA[h][0], (CAB[i] if i < len(PAD) else EXTRA[h][1]), (COLA[i] if i < len(PAD) else EXTRA[h][2])) for i, h in enumerate(H)]
pickle.dump({"partes": [p.__dict__ for p in PARTES], "huesos": esq}, open(f"{AQUI}/datos/heroe_partes.pkl", "wb"))
