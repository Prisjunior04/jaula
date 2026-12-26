"""Paso 5: modela la plaza, hornea la luz con Cycles y exporta plaza.glb, objetos.glb y plaza.json.

    python 05_plaza.py            modela + hornea + exporta
    python 05_plaza.py --rapido   horneado de baja calidad para iterar
Coordenadas Blender: x derecha, y fondo (norte), z arriba. En el juego: (x, z, -y).
"""
import os, sys, math, json
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); SAL = f"{AQUI}/../assets"
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
RAPIDO = "--rapido" in sys.argv; rng = np.random.default_rng(4)
SOL = np.array([-.60, -.38, .70]); SOL = SOL / np.linalg.norm(SOL)       # dirección hacia el sol
hx = lambda h: np.array([int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]) / 255.

class Lote:
    """Acumula polígonos por material con UV en metros y color por vértice."""
    def __init__(s): s.m = {}
    def cara(s, mat, V, col, uv=None, n=None):
        V = np.asarray(V, float); L = s.m.setdefault(mat, dict(V=[], F=[], UV=[], C=[], N=[])); b = len(L["V"]); L["V"] += V.tolist(); L["F"].append(tuple(range(b, b + len(V))))
        if uv is None:
            no = np.cross(V[1] - V[0], V[2] - V[0]); k = np.argmax(np.abs(no)); uv = V[:, [1, 2]] if k == 0 else V[:, [0, 2]] if k == 1 else V[:, [0, 1]]
        L["UV"] += np.asarray(uv, float).tolist(); L["C"] += [tuple(col)] * len(V) if np.ndim(col) == 1 else [tuple(c) for c in col]; L["N"] += [None] * len(V) if n is None else [tuple(q) for q in n]
class Marco:
    """Sistema local: u a lo ancho, v profundidad hacia fuera, z arriba."""
    def __init__(s, o, ang=0): s.o = np.array(o, float); a = math.radians(ang); s.u = np.array([math.cos(a), math.sin(a), 0]); s.v = np.array([math.sin(a), -math.cos(a), 0])
    def __call__(s, u, v, z): return s.o + s.u * u + s.v * v + np.array([0, 0, z])
G = Lote(); E = Lote(); O = {}; COL = {"cajas": [], "circulos": []}
def var(c, k=.05): return np.clip(np.asarray(c) * (1 + rng.uniform(-k, k)), 0, 1)
def caja(L, mat, M, c, t, col, bisel=0, sin=(), uvk=1.0):
    """Caja en marco local. c = centro de la base, t = tamaños (u,v,z)."""
    a, b, h = t[0] / 2, t[1] / 2, t[2]; q = lambda u, v, z: M(c[0] + u, c[1] + v, c[2] + z)
    if bisel:
        k = bisel; r0 = [(-a + k, -b), (a - k, -b), (a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k)]; sup = [(u * (1 - k / a), v * (1 - k / b)) for u, v in r0]
        for i in range(8):
            j = (i + 1) % 8; L.cara(mat, [q(*r0[j], 0), q(*r0[i], 0), q(*r0[i], h - k), q(*r0[j], h - k)], col); L.cara(mat, [q(*r0[j], h - k), q(*r0[i], h - k), q(*sup[i], h), q(*sup[j], h)], np.clip(np.array(col) * 1.12, 0, 1))
        L.cara(mat, [q(*p, h) for p in sup][::-1], col)
        return
    C = {"f": [(-a, b, 0), (a, b, 0), (a, b, h), (-a, b, h)][::-1], "t": [(-a, -b, 0), (a, -b, 0), (a, -b, h), (-a, -b, h)], "d": [(a, -b, 0), (a, b, 0), (a, b, h), (a, -b, h)], "i": [(-a, -b, 0), (-a, b, 0), (-a, b, h), (-a, -b, h)][::-1], "s": [(-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)], "b": [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0)][::-1]}
    # marco (u, v fuera, z) es zurdo respecto al mundo: se invierte el orden
    for k, f in C.items():
        if k not in sin: L.cara(mat, [q(*p) for p in f][::-1], col)
def torno(L, mat, M, c, perfil, n, col, tapa=True):
    """Revolución: perfil = [(radio, z)...] de abajo hacia arriba."""
    A = [2 * math.pi * i / n for i in range(n)]
    for (r0, z0), (r1, z1) in zip(perfil, perfil[1:]):
        for i in range(n):
            a, b = A[i], A[(i + 1) % n]; p = [(r0, a, z0), (r0, b, z0), (r1, b, z1), (r1, a, z1)]; V = [M(c[0] + r * math.cos(t), c[1] - r * math.sin(t), c[2] + z) for r, t, z in p]
            nr = (z1 - z0), (r0 - r1); s_ = math.hypot(*nr) or 1; N = [M(math.cos(t) * nr[0] / s_, -math.sin(t) * nr[0] / s_, nr[1] / s_) - M.o for _, t, _ in p]
            if min(r0, r1) < 1e-4: V = V[:3] if r1 < 1e-4 else [V[0], V[2], V[3]]; N = N[:3] if r1 < 1e-4 else [N[0], N[2], N[3]]; uv = [(0, 0), (.3, 0), (.3, .3)]
            else: uv = [(r0 * a, z0 + r0), (r0 * (a if i == n else a + 2 * math.pi / n), z0 + r0), (r0 * (a + 2 * math.pi / n), z1 + r1), (r0 * a, z1 + r1)]
            L.cara(mat, V, col, uv, N)
    if tapa: r, z = perfil[-1]; L.cara(mat, [M(c[0] + r * math.cos(t), c[1] - r * math.sin(t), c[2] + z) for t in A], col) if r > 1e-3 else None
def varilla(L, mat, p0, p1, r, col, n=5):
    p0, p1 = np.array(p0, float), np.array(p1, float); T = (p1 - p0) / np.linalg.norm(p1 - p0); S = np.cross(T, [0, 0, 1.]); S = S / np.linalg.norm(S) if np.linalg.norm(S) > .01 else np.array([1., 0, 0]); B = np.cross(S, T)
    d = [math.cos(2 * math.pi * i / n) * S + math.sin(2 * math.pi * i / n) * B for i in range(n)]
    for i in range(n): a, b = d[i], d[(i + 1) % n]; L.cara(mat, [p0 + b * r, p0 + a * r, p1 + a * r, p1 + b * r], col, None, [b, a, a, b])
W0 = Marco((0, 0, 0))
CREMA, CORAL, PETROL, TINTA, HIERRO = hx("#efe3cc"), hx("#d9583d"), hx("#2b6a75"), hx("#2b3340"), hx("#39424f")

# =============================================================== SUELOS
def piso(mat, x0, x1, y0, y1, z, col=(1, 1, 1), esc=2.4, paso=4.):
    nx, ny = max(1, round((x1 - x0) / paso)), max(1, round((y1 - y0) / paso)); X, Y_ = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1)
    for i in range(nx):
        for j in range(ny): V = np.array([(X[i], Y_[j], z), (X[i + 1], Y_[j], z), (X[i + 1], Y_[j + 1], z), (X[i], Y_[j + 1], z)]); G.cara(mat, V, col, V[:, :2] / esc)
PX, PY, H = 15.5, 13.0, .16
piso("adoquin", -PX, PX, -PY, PY, H, (1, 1, 1), 3.2)
for s in (-1, 1): piso("acera", *sorted((s * PX, s * 20.6)), -27, 27, H, (.98, .97, .96), 2.6)
for s in (-1, 1): piso("asfalto", -PX, PX, *sorted((s * 13.0, s * 20.2)), .0, (1, 1, 1), 5); piso("acera", -PX, PX, *sorted((s * 20.2, s * 27)), H, (.98, .97, .96), 2.6) if s < 0 else None
piso("acera", -PX, -4.2, 20.2, 27, H, (.98, .97, .96), 2.6); piso("acera", 4.2, PX, 20.2, 27, H, (.98, .97, .96), 2.6); piso("asfalto", -4.2, 4.2, 20.2, 62, .0, (1, 1, 1), 5); 
for s in (-1, 1): piso("acera", *sorted((s * 4.2, s * 6.4)), 27, 62, H, (.98, .97, .96), 2.6)
BORDE = hx("#c9c3bb")
def bordillo(p, q, w=.26):
    p, q = np.array(p, float), np.array(q, float); L_ = np.linalg.norm(q - p); n = max(1, round(L_ / 1.6)); M = Marco((*p, 0), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))
    for i in range(n): caja(G, "revoque", M, ((i + .5) * L_ / n, 0, 0), (L_ / n - .012, w, H + .025), var(BORDE, .06), .03)
for y in (13, -13): bordillo((-PX, y), (PX, y))
bordillo((-PX, 20.2), (-4.2, 20.2)); bordillo((4.2, 20.2), (PX, 20.2)); bordillo((-PX, -20.2), (PX, -20.2))
for x in (-4.2, 4.2): bordillo((x, 20.3), (x, 60))
for s in (-1, 1): bordillo((s * PX, 13.1), (s * PX, 20.2)); bordillo((s * PX, -20.2), (s * PX, -13.1))
def marca(x0, x1, y0, y1): V = np.array([(x0, y0, .012), (x1, y0, .012), (x1, y1, .012), (x0, y1, .012)]); G.cara("revoque", V, hx("#e9e4d8"), V[:, :2] / 1.3)
for i in range(8): x = -3.4 + i * .97; marca(x - .28, x + .28, 13.6, 19.7)
for s in (-1, 1):
    for x in np.arange(5.5, 15, 2.6): marca(s * x - .7, s * x + .7, 16.55, 16.70); marca(s * x - .7, s * x + .7, -16.70, -16.55)
for y in np.arange(24, 60, 3.4): marca(-.08, .08, y, y + 1.6)
# mosaico central (5,2 m)
n = 48; A = [2 * math.pi * i / n for i in range(n)]; c = np.array([0, 0, H + .008])
for i in range(n):
    a, b = A[i], A[(i + 1) % n]; V = [c, c + 5.2 * np.array([math.cos(a), math.sin(a), 0]), c + 5.2 * np.array([math.cos(b), math.sin(b), 0])]; G.cara("mosaico", V, (1, 1, 1), [(.5 + .48 * (p - c)[0] / 5.2, .5 + .48 * (p - c)[1] / 5.2) for p in V])
# franjas de adoquín teñido que ordenan la plaza
def franja(x0, x1, y0, y1, col): V = np.array([(x0, y0, H + .004), (x1, y0, H + .004), (x1, y1, H + .004), (x0, y1, H + .004)]); G.cara("adoquin", V, col, V[:, :2] / 1.6)
for x in (-11.2, 11.2): franja(x - .4, x + .4, -PY + .2, PY - .2, (.62, .70, .74))
for y in (-9.4, 9.4): franja(-10.8, 10.8, y - .4, y + .4, (.62, .70, .74))

# =============================================================== FACHADAS
VID = [hx("#6fa9b8"), hx("#5b93a8"), hx("#86bcc2")]
def ventana(L, M, u0, u1, z0, z1, muro, cm, marco, prof=.20, estilo=None, arco=False):
    """Hueco real: derrames, marco, travesaños, vidrio hundido, alféizar."""
    q = M; d = -prof; du, dz = u1 - u0, z1 - z0; cs = np.array(cm) * .80
    L.cara(muro, [q(u0, 0, z0), q(u1, 0, z0), q(u1, d, z0), q(u0, d, z0)][::1], cs); L.cara(muro, [q(u0, d, z1), q(u1, d, z1), q(u1, 0, z1), q(u0, 0, z1)], cs * .9); L.cara(muro, [q(u0, 0, z0), q(u0, d, z0), q(u0, d, z1), q(u0, 0, z1)], cs); L.cara(muro, [q(u1, d, z0), q(u1, 0, z0), q(u1, 0, z1), q(u1, d, z1)], cs)
    cv = VID[rng.integers(3)]; L.cara("vidrio", [q(u0, d, z0), q(u1, d, z0), q(u1, d, z1), q(u0, d, z1)], cv, [(0, 0), (1, 0), (1, 1), (0, 1)]); f = .065; um = (u0 + u1) / 2
    B = lambda a, b, c_, d_: caja(L, "liso", M, ((a + b) / 2, d + .03, c_), (b - a, .06, d_ - c_), marco, sin=("t",)); B(u0, u1, z0, z0 + f); B(u0, u1, z1 - f, z1); B(u0, u0 + f, z0 + f, z1 - f); B(u1 - f, u1, z0 + f, z1 - f); B(um - .025, um + .025, z0 + f, z1 - f)
    if dz > 1.3: B(u0 + f, u1 - f, z0 + dz * .68, z0 + dz * .68 + .045)
    # cortinas interiores
    if rng.random() < .6:
        k = rng.uniform(.18, .34) * du; cc = var(CREMA, .1) if rng.random() < .7 else var(hx("#d99a7c"), .1)
        for a, b in ((u0 + f, u0 + k), (u1 - k, u1 - f)): L.cara("liso", [q(a, d + .012, z0 + f), q(b, d + .012, z0 + f), q(b * .6 + a * .4 if a < um else b, d + .012, z1 - f), q(a if a < um else a * .6 + b * .4, d + .012, z1 - f)], cc)
    caja(L, "liso", M, (um, .06, z0 - .09), (du + .26, .20, .09), marco * .97, sin=("t",))
def muro(L, M, W, z0, z1, huecos, mat, col):
    """Pared con huecos rectangulares, sin caras ocultas."""
    U = sorted({0, W, *[h[0] for h in huecos], *[h[1] for h in huecos]}); Z = sorted({z0, z1, *[h[2] for h in huecos], *[h[3] for h in huecos]})
    for a, b in zip(U, U[1:]):
        for c_, d in zip(Z, Z[1:]):
            m = ((a + b) / 2, (c_ + d) / 2)
            if any(h[0] < m[0] < h[1] and h[2] < m[1] < h[3] for h in huecos): continue
            k = lambda z: np.array(col) * (.84 + .16 * min(1, max(0, (z - .2) / 2.2)))     # base más sucia
            L.cara(mat, [M(a, 0, c_), M(b, 0, c_), M(b, 0, d), M(a, 0, d)], [k(c_), k(c_), k(d), k(d)], np.array([(a, c_), (b, c_), (b, d), (a, d)]) / (1.55 if mat == "ladrillo" else 4.0))
def letrero(M, u, z, i, an=3.4, al=.52): v0 = 1 - (i + 1) / 8; caja(E, "liso", M, (u, .13, z - .04), (an + .10, .10, al + .08), TINTA, sin=("t",)); E.cara("letreros", [M(u - an / 2, .19, z), M(u + an / 2, .19, z), M(u + an / 2, .19, z + al), M(u - an / 2, .19, z + al)], (1, 1, 1), [(.004, v0 + .003), (.996, v0 + .003), (.996, v0 + .122), (.004, v0 + .122)])
def toldo(M, u, z, an, c1, c2, sal=1.25, cai=.55):
    n = max(4, round(an / .38)); n += 1 - n % 2; w = an / n
    for i in range(n):
        a, b = u - an / 2 + i * w, u - an / 2 + (i + 1) * w; c_ = c1 if i % 2 == 0 else c2; P = [(.02, z), (sal * .55, z - cai * .42), (sal, z - cai)]
        for (v0, z0), (v1, z1) in zip(P, P[1:]): E.cara("liso", [M(a, v1, z1), M(b, v1, z1), M(b, v0, z0), M(a, v0, z0)], c_); E.cara("liso", [M(a, v0, z0 - .015), M(b, v0, z0 - .015), M(b, v1, z1 - .015), M(a, v1, z1 - .015)], c_ * .62)
        m = (a + b) / 2; E.cara("liso", [M(a, sal, z - cai - .16), M(m, sal, z - cai - .24), M(b, sal, z - cai - .16), M(b, sal, z - cai), M(a, sal, z - cai)], c_ * .95); E.cara("liso", [M(a, sal - .01, z - cai - .16), M(m, sal - .01, z - cai - .24), M(b, sal - .01, z - cai - .16), M(b, sal - .01, z - cai), M(a, sal - .01, z - cai)][::-1], c_ * .6)
    for s in (-1, 1): varilla(E, "liso", M(u + s * (an / 2 - .05), .03, z - cai - .1), M(u + s * (an / 2 - .05), sal - .03, z - cai), .016, HIERRO)
def balcon(M, u, z, an, col):
    caja(E, "liso", M, (u, .45, z - .14), (an, .90, .14), col * .95); r = HIERRO
    for v, a, b in ((.86, -an / 2 + .04, an / 2 - .04),): 
        caja(E, "liso", M, (u, v, z + .92), (an - .04, .05, .05), r); caja(E, "liso", M, (u, v, z + .08), (an - .04, .03, .03), r)
        for k in np.linspace(a, b, max(4, int(an / .17))): caja(E, "liso", M, (u + k, v, z), (.022, .022, .92), r, sin=("b", "s"))
    for s in (-1, 1):
        caja(E, "liso", M, (u + s * (an / 2 - .04), .43, z + .92), (.05, .86, .05), r)
        for k in np.linspace(.1, .74, 5): caja(E, "liso", M, (u + s * (an / 2 - .04), k, z), (.022, .022, .92), r, sin=("b", "s"))
    if rng.random() < .75: maceta(E, M(u + rng.uniform(-.25, .25) * an, .62, z), .17, .8)
TARJ = {}      # tarjetas de follaje por lote
def tarjeta(k, p, n, tam, col, celda, giro=None, rot=0., ao=1.):
    """Plano con textura de hojas; normal esférica para sombrear como una masa."""
    d = rng.normal(size=3) if giro is None else np.array(giro, float); d /= np.linalg.norm(d); s = np.cross(d, [0, 0, 1.]); s = s / max(np.linalg.norm(s), .01); t = np.cross(s, d); ca, sa = math.cos(rot), math.sin(rot); s, t = s * ca + t * sa, t * ca - s * sa; h = tam / 2
    x0, y0 = (celda % 2) * .5 + .004, .5 - (celda // 2) * .5 + .004; TARJ.setdefault(k, []).append(([p - s * h - t * h, p + s * h - t * h, p + s * h + t * h, p - s * h + t * h], [(x0, y0), (x0 + .492, y0), (x0 + .492, y0 + .492), (x0, y0 + .492)], n, col, ao))
def masa(k, c, r, n, tam, cols, celda=0, achata=1.):
    """Copa: tarjetas sobre una esfera irregular, color según altura y profundidad."""
    c = np.array(c, float)
    for _ in range(n):
        d = rng.normal(size=3); d /= np.linalg.norm(d); d[2] = d[2] if d[2] > -.5 else -d[2] * .4; f = rng.random() ** .35; p = c + d * r * f * np.array([1, 1, achata]); col = cols[rng.integers(len(cols))] * rng.uniform(.9, 1.1); tarjeta(k, p, d, tam * rng.uniform(.8, 1.25), col, celda, d * .6 + rng.normal(size=3) * .55, rng.uniform(0, 6.28), .35 + .65 * f * (.65 + .35 * d[2]))
VERDE = [hx("#5f9a4a"), hx("#79ad4d"), hx("#4f8a4c"), hx("#92bb58")]; LILA = [hx("#9a7fd0"), hx("#b296e0"), hx("#8468bf"), hx("#c7aeea")]; ROSA = [hx("#e8788a"), hx("#f29aa0"), hx("#5f9a4a")]
def maceta(L, p, r, k=1., flor=True):
    M = Marco(p); c_ = var(hx("#b8603f"), .1); torno(L, "revoque", M, (0, 0, 0), [(r * .72, 0), (r * .98, r * 1.5), (r * 1.10, r * 1.5), (r * 1.10, r * 1.8), (r * .92, r * 1.8), (r * .9, r * 1.6)], 10, c_, True); masa("hojas", np.array(p) + [0, 0, r * 2.5], r * 1.35, int(12 * k) + 4, r * 2.3, ROSA if flor and rng.random() < .6 else VERDE[:3], 0, .9)
def aire(M, u, z): caja(E, "liso", M, (u, .22, z), (.78, .36, .52), hx("#d9d6cf"), .03); [caja(E, "liso", M, (u - .10, .405, z + .10 + i * .075), (.44, .012, .03), hx("#7f858c"), sin=("t",)) for i in range(5)]; caja(E, "liso", M, (u, .2, z - .05), (.6, .34, .05), HIERRO)
def edificio(o, ang, W, D_, pisos, col, mat="revoque", marco=CREMA, alto=3.25, pb=4.1, tienda=None, vanos=None, balc=(), laterales=False, techo="agua", acento=CORAL):
    M = Marco((*o, H), ang); nv = vanos or max(2, round(W / 2.3)); aw = W / nv; tope = pb + pisos * alto; zoc = np.array(col) * .72
    # planta baja
    if tienda is not None:
        pu = nv // 2 * aw + aw / 2 if nv % 2 else W * .5; esc = [(.45, pu - .85), (pu + .85, W - .45)]; hu = [(a, b, .62, 2.85) for a, b in esc] + [(pu - .55, pu + .55, .02, 2.75)]; muro(E, M, W, 0, pb, hu, "madera", np.array(tienda[1])); 
        for a, b, c_, d in hu[:2]:
            ventana(E, M, a, b, c_, d, "madera", np.array(tienda[1]) * .9, marco, .28)
            for u_ in np.arange(a + .35, b - .2, .55): caja(E, "liso", M, (u_, -.16, c_ + .06), (rng.uniform(.18, .34), .16, rng.uniform(.18, .5)), var(rng.choice([CORAL, CREMA, PETROL, hx("#e0a64c")]), .1)) if rng.random() < .8 else None
            caja(E, "madera", M, ((a + b) / 2, .04, .02), (b - a - .3, .06, .46), np.array(tienda[1]) * 1.18)
        a, b, c_, d = hu[2]; ventana(E, M, a, b, c_, d, "madera", np.array(tienda[1]) * .8, var(hx("#8a4a35"), .1), .30); toldo(M, W / 2, 3.12, W - .7, tienda[2], CREMA); letrero(M, W / 2, 3.32, tienda[0], min(4.2, W - 1.2)); [maceta(E, M(u_, .55, 0), .24, 1.2) for u_ in (.7, W - .7)]
        for u_ in (.9, W - .9): caja(E, "liso", M, (u_, .10, 3.35), (.14, .2, .26), hx("#f7d58c"), .03)
    else:
        hu = [((i + .5) * aw - .62, (i + .5) * aw + .62, 1.0, 3.0) for i in range(nv)]; k = nv // 2; hu[k] = (hu[k][0], hu[k][1], .02, 2.85); muro(E, M, W, 0, pb, hu, mat, col); [ventana(E, M, *h, mat, col, marco if i != k else var(PETROL, .1), .24) for i, h in enumerate(hu)]; caja(E, "revoque", M, (W / 2, .05, 0), (W + .06, .14, .7), zoc, sin=("t",)) if False else None
        caja(E, "liso", M, ((hu[k][0] + hu[k][1]) / 2, .42, 3.0), (1.9, .84, .12), marco)
    caja(E, "liso", M, (W / 2, .10, pb - .16), (W + .24, .26, .20), marco, sin=("t",)); caja(E, "liso", M, (W / 2, .06, pb - .28), (W + .14, .16, .12), marco * .88, sin=("t",))
    for p in range(pisos):
        z = pb + p * alto; hu = [((i + .5) * aw - .56, (i + .5) * aw + .56, z + (.08 if (i, p) in balc else .85), z + 2.65) for i in range(nv)]; muro(E, M, W, z, z + alto, hu, mat, col)
        for i, h in enumerate(hu):
            ventana(E, M, *h, mat, col, marco); u_ = (h[0] + h[1]) / 2
            if (i, p) in balc: balcon(M, u_, z + .02, 1.75, marco)
            elif techo == "contra" or (i + p) % 3 == 0:
                cp = var(acento, .06)
                for s in (-1, 1):
                    uc = u_ + s * .87; caja(E, "madera", M, (uc, .035, h[2]), (.52, .06, h[3] - h[2]), cp, sin=("t",)); [caja(E, "liso", M, (uc, .072, h[2] + .12 + q * .155), (.40, .018, .06), cp * .78, sin=("t", "b")) for q in range(int((h[3] - h[2] - .2) / .155))]
            elif rng.random() < .28: aire(M, u_ + .1, z + .22)
            elif rng.random() < .35: caja(E, "madera", M, (u_, .20, h[2] - .02), (1.0, .22, .20), hx("#7a4a35")); masa("hojas", M(u_, .20, h[2] + .26), .30, 9, .42, ROSA, 0, .6)
        if p: caja(E, "liso", M, (W / 2, .035, z - .06), (W + .06, .09, .12), marco * .95, sin=("t",))
    for s in (0, 1):       # cadenas de sillares en las esquinas
        for k in range(int((tope - pb) / .5)): caja(E, "revoque", M, (s * W + (1 - 2 * s) * (.20 if k % 2 else .28) , .025, pb + k * .5 + .02), (.40 if k % 2 else .56, .07, .46), marco * .95, sin=("t",))
    # cornisa con ménsulas y pretil
    for v, zz, hh, cc in ((.16, 0, .16, .95), (.30, .16, .14, 1.), (.42, .30, .12, 1.04)): caja(E, "liso", M, (W / 2, v / 2 - .02, tope - .28 + zz), (W + v * 2, v + .04, hh), np.clip(marco * cc, 0, 1), sin=("t",))
    for u_ in np.arange(.4, W, .75): caja(E, "liso", M, (u_, .14, tope - .46), (.13, .24, .22), marco * .85, sin=("t",))
    caja(E, mat, M, (W / 2, -.12, tope + .14), (W, .24, .72), np.array(col) * .95); caja(E, "liso", M, (W / 2, -.12, tope + .86), (W + .12, .36, .09), marco)
    # laterales, fondo y azotea
    for lado, (a, b) in enumerate((((0, 0), (0, -D_)), ((W, -D_), (W, 0)))):
        ML = Marco(M(*a, 0), ang + (-90 if lado == 0 else 90)); 
        ML = Marco(M(0, -D_, 0), ang - 90) if lado == 0 else Marco(M(W, 0, 0), ang + 90)
        k = max(1, int(D_ / 3.2)); hu = [((i + .5) * D_ / k - .5, (i + .5) * D_ / k + .5, pb + p * alto + .9, pb + p * alto + 2.5) for i in range(k) for p in range(pisos)] if laterales else []; muro(E, ML, D_, 0, tope + .8, hu, mat, np.array(col) * .97); [ventana(E, ML, *h, mat, col, marco) for h in hu]
    E.cara("revoque", [M(0, 0, tope + .15), M(0, -D_, tope + .15), M(W, -D_, tope + .15), M(W, 0, tope + .15)][::-1], hx("#a59a92")); 
    c0 = M(W * .68, -D_ * .5, tope + .15); R_ = Marco(c0, ang)
    if techo == "agua":
        [varilla(E, "liso", R_(a, b, 0), R_(a * .9, b * .9, 1.5), .06, HIERRO) for a in (-.8, .8) for b in (-.8, .8)]; torno(E, "madera", R_, (0, 0, 1.5), [(1.15, 0), (1.18, 1.9), (1.28, 1.92), (0, 2.75)], 14, hx("#a8674a")); [torno(E, "liso", R_, (0, 0, 1.5 + q), [(1.19, 0), (1.19, .06)], 14, HIERRO, False) for q in (.35, 1.0, 1.6)]
    elif techo == "caseta": caja(E, mat, R_, (0, 0, 0), (2.8, 2.4, 2.3), np.array(col) * .92); caja(E, "liso", R_, (0, 0, 2.3), (3.1, 2.7, .16), marco); varilla(E, "liso", R_(-1, 0, 2.4), R_(-1, 0, 5.4), .035, HIERRO); [varilla(E, "liso", R_(-1.6 + q * .15, 0, 4.2 + q * .4), R_(-.4 - q * .15, 0, 4.2 + q * .4), .02, HIERRO) for q in range(3)]
    elif techo == "cartel": caja(E, "liso", R_, (0, D_ * .3, .9), (4.4, .14, 2.4), TINTA); q = [R_(-2.1, D_ * .3 + .08, 1.0), R_(2.1, D_ * .3 + .08, 1.0), R_(2.1, D_ * .3 + .08, 3.2), R_(-2.1, D_ * .3 + .08, 3.2)]; E.cara("letreros", q, (1, 1, 1), [(.255, .035), (.495, .035), (.495, .20), (.255, .20)]); [varilla(E, "liso", R_(s, D_ * .3 - .1, 0), R_(s, D_ * .3 - .1, 1.2), .06, HIERRO) for s in (-1.7, 1.7)]
    p1, p2 = M(0, 0, 0), M(W, -D_, 0); COL["cajas"].append([min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])]); return M
OCRE, TERRA, SALV, ROSADO, AZUL, HUESO = hx("#eac07c"), hx("#c8704f"), hx("#a9c3ae"), hx("#e8b09c"), hx("#93b4c4"), hx("#eadfca")
# norte: dos esquinas que enmarcan la calle del fondo   (ang 0 => la fachada mira a -Y)
edificio((-20.4, 24.2), 0, 7.2, 9, 3, OCRE, tienda=(1, hx("#8c4030"), CORAL), balc={(1, 0), (1, 1), (1, 2)}, techo="caseta", acento=PETROL)
edificio((-13.2, 24.2), 0, 7.6, 9, 2, var(hx("#b9614a"), 0), "ladrillo", tienda=(0, hx("#1f4b56"), PETROL), balc={(0, 1), (2, 1), (0, 2), (2, 2)}, techo="agua", laterales=True)
edificio((5.6, 24.2), 0, 7.0, 9, 2, SALV, tienda=(3, hx("#38604c"), hx("#4c8a66")), balc={(1, 0), (1, 2)}, techo="contra", acento=hx("#3f7466"), laterales=True)
edificio((12.6, 24.2), 0, 8.0, 9, 3, ROSADO, tienda=(4, hx("#33426a"), hx("#41588f")), balc={(0, 0), (2, 1), (0, 2), (2, 3)}, techo="cartel", acento=hx("#33426a"))
# este (mira a -X) y oeste (mira a +X)
edificio((20.4, 24.2), -90, 9.4, 8, 3, AZUL, tienda=(2, hx("#7c3322"), CORAL), balc={(1, 1), (2, 1)}, techo="agua", acento=hx("#33607a"))
edificio((20.4, 14.8), -90, 10.0, 8, 3, HUESO, balc={(0, 0), (3, 0), (1, 2), (2, 2)}, techo="caseta", acento=CORAL)
edificio((20.4, 4.8), -90, 9.6, 8, 2, var(hx("#b9614a"), 0), "ladrillo", tienda=(5, hx("#6d4420"), hx("#e2a13f")), techo="cartel", acento=PETROL)
edificio((20.4, -4.8), -90, 10.0, 8, 3, SALV, balc={(1, 0), (2, 1)}, techo="agua", acento=CORAL); edificio((20.4, -14.8), -90, 9.4, 8, 3, OCRE, balc={(1, 1)}, techo="caseta", acento=PETROL)
edificio((-20.4, -24.2), 90, 9.4, 8, 3, ROSADO, balc={(1, 1), (2, 1)}, techo="caseta", acento=PETROL); edificio((-20.4, -14.8), 90, 10.2, 8, 2, HUESO, tienda=(4, hx("#33426a"), hx("#41588f")), techo="agua", acento=hx("#33426a"))
edificio((-20.4, -4.6), 90, 9.4, 8, 3, var(hx("#a9573f"), 0), "ladrillo", tienda=(1, hx("#8c4030"), CORAL), balc={(1, 1), (2, 1)}, techo="cartel"); edificio((-20.4, 4.8), 90, 9.6, 8, 2, AZUL, balc={(1, 0), (2, 0)}, techo="agua", acento=CORAL); edificio((-20.4, 14.4), 90, 9.8, 8, 3, SALV, techo="caseta", acento=CORAL)
# sur (mira a +Y)
for x, w, p, c_, t, k in ((20.6, 9.0, 3, TERRA, None, "revoque"), (11.6, 8.0, 2, HUESO, (5, hx("#6d4420"), hx("#e2a13f")), "revoque"), (3.6, 7.6, 3, AZUL, (0, hx("#1f4b56"), PETROL), "revoque"), (-4.0, 8.2, 2, var(hx("#b9614a"), 0), None, "ladrillo"), (-12.2, 8.6, 3, OCRE, (3, hx("#38604c"), hx("#4c8a66")), "revoque")): edificio((x, -24.2), 180, w, 7, p, c_, k, tienda=t, balc={(1, 0), (1, 1)}, techo=["agua", "caseta", "cartel"][p % 3], acento=PETROL)
# calle del fondo
for s, L_ in ((-1, ((33.2, 9, 2, AZUL), (42.4, 9, 2, OCRE), (51.6, 10, 1, TERRA))), (1, ((33.2, 9, 3, HUESO), (42.4, 9, 2, ROSADO), (51.6, 10, 1, SALV)))):
    for y, w, p, c_ in L_: edificio((s * 6.4, y + (w if s > 0 else 0)), -90 * s, w, 6, p, c_, techo="caseta" if p == 3 else "agua", acento=CORAL if s > 0 else PETROL, balc={(1, 1), (2, 2)}, laterales=False)
for i, y in enumerate((27.5, 33.5, 40, 47)):      # banderines entre fachadas
    a, b = np.array([-6.2, y, 7.4]), np.array([6.2, y + .8, 7.2]); P = [a + (b - a) * t - np.array([0, 0, 1.0 * 4 * t * (1 - t)]) for t in np.linspace(0, 1, 17)]
    for p, q in zip(P, P[1:]): varilla(E, "liso", p, q, .012, TINTA, 3); m = (p + q) / 2; d = (q - p) * .36; c_ = [CORAL, CREMA, hx("#e5a94a"), PETROL][rng.integers(4)]; [E.cara("liso", ([m - d, m - [0, 0, .42], m + d])[::z], c_) for z in (1, -1)]

# =============================================================== MOBILIARIO
def farola(x, y, ang=0):
    M = Marco((x, y, H), ang); c_ = hx("#2f4a55"); torno(G, "liso", M, (0, 0, 0), [(.24, 0), (.24, .10), (.17, .16), (.15, .55), (.10, .64), (.065, .72), (.052, 3.5), (.085, 3.55), (.085, 3.62), (.045, 3.68), (.040, 4.0)], 10, c_)
    for s in (-1, 1):
        P = [M(s * t * .72, 0, 3.75 + .32 * math.sin(t * 2.7)) for t in np.linspace(0, 1, 7)]; [varilla(G, "liso", p, q, .026, c_) for p, q in zip(P, P[1:])]; b = P[-1] - np.array([0, 0, H]); K = Marco((b[0], b[1], b[2] - .56 + H)); torno(G, "liso", K, (0, 0, .42), [(.20, 0), (.17, .05), (.05, .14), (.02, .22)], 8, c_); torno(G, "farol", K, (0, 0, 0), [(.07, 0), (.15, .08), (.17, .42)], 8, hx("#fff0c9"), False); torno(G, "liso", K, (0, 0, -.03), [(.03, -.03), (.08, .03)], 8, c_)
    COL["circulos"].append([x, y, .28])
for x, y in ((-6.8, 11.4), (6.8, 11.4), (-6.8, -11.4), (6.8, -11.4), (-14.2, 0), (14.2, 0)): farola(x, y, 90 if abs(x) > 10 else 0)
for x, y in ((-5.3, 31), (5.3, 38), (-5.3, 46)): farola(x, y, 0)
def banco(x, y, ang):
    M = Marco((x, y, H), ang); m = hx("#a4653f")
    for s in (-.78, .78): caja(G, "liso", M, (s, 0, 0), (.09, .50, .40), HIERRO, .015); caja(G, "liso", M, (s, -.27, .40), (.07, .07, .50), HIERRO)
    for i in range(4): caja(G, "madera", M, (0, .19 - i * .125, .40), (2.0, .105, .05), var(m, .1), .012)
    for i in range(3): caja(G, "madera", M, (0, -.24 - i * .015, .53 + i * .135), (2.0, .045, .11), var(m, .1), .010)
    r = math.radians(ang); c_, s_ = abs(math.cos(r)), abs(math.sin(r)); COL["cajas"].append([x - c_ - .3 * s_, y - .3 * c_ - s_, x + c_ + .3 * s_, y + .3 * c_ + s_])
TRONCO = hx("#7d5b48")
def arbol(x, y, h, r, cols, celda, seed, jardinera=True):
    global rng; g = rng; rng = np.random.default_rng(seed); z0 = H
    if jardinera:
        M = Marco((x, y, H)); R = 1.55; torno(G, "revoque", M, (0, 0, 0), [(R, 0), (R, .40), (R + .10, .42), (R + .10, .52), (R - .30, .52), (R - .30, .40)], 20, hx("#d8cbb8"), False); torno(G, "ladrillo", M, (0, 0, .06), [(R + .012, 0), (R + .012, .28)], 20, hx("#c47a5e"), False); G.cara("revoque", [np.array([x, y, H + .42]) + (R - .29) * np.array([math.cos(a), math.sin(a), 0]) for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)], hx("#6b4a3a")); z0 += .42; COL["circulos"].append([x, y, R + .1])
        for _ in range(46): a, q = rng.uniform(0, 6.28), rng.uniform(.35, 1.18); p = np.array([x + q * math.cos(a), y + q * math.sin(a), z0 + .19]); d = rng.normal(size=3) * [1, 1, 0]; tarjeta("hojas", p, np.array([0, 0, 1.]), rng.uniform(.38, .55), VERDE[rng.integers(4)] * rng.uniform(.9, 1.15), 2, d, 0, .8)
        for _ in range(16): a, q = rng.uniform(0, 6.28), rng.uniform(.7, 1.2); masa("hojas", [x + q * math.cos(a), y + q * math.sin(a), z0 + .26], .13, 3, .30, ROSA[:2] if celda else [hx("#f2c25a"), hx("#fff1d0")], 1)
    else: COL["circulos"].append([x, y, .3])
    # tronco y ramas
    def rama(p, d, L_, ra, nivel):
        P = [np.array(p, float)]; d = np.array(d, float); n = 5
        for i in range(n): d = d + rng.normal(size=3) * .10 + [0, 0, .05]; d /= np.linalg.norm(d); P.append(P[-1] + d * L_ / n)
        for i in range(n): r0, r1 = ra * (1 - .55 * i / n), ra * (1 - .55 * (i + 1) / n); rama_t(P[i], P[i + 1], r0, r1)
        return P, d
    def rama_t(p0, p1, r0, r1, n=8):
        T_ = (p1 - p0) / np.linalg.norm(p1 - p0); S_ = np.cross(T_, [.3, .9, .1]); S_ /= np.linalg.norm(S_); B_ = np.cross(S_, T_)
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n; da, db = math.cos(a) * S_ + math.sin(a) * B_, math.cos(b) * S_ + math.sin(b) * B_; k = var(TRONCO, .05); G.cara("madera", [p0 + db * r0, p0 + da * r0, p1 + da * r1, p1 + db * r1], k, [(b * .3, p0[2]), (a * .3, p0[2]), (a * .3, p1[2]), (b * .3, p1[2])], [db, da, da, db])
    P, d = rama((x, y, z0 - .1), (rng.uniform(-.12, .12), rng.uniform(-.12, .12), 1), h * .46, .23 * r / 2.3, 0); top = P[-1]; rama_t(np.array([x, y, z0 - .1]), P[1], .34 * r / 2.3, .20 * r / 2.3); C = []
    for i in range(6):
        a = i * 1.047 + rng.uniform(-.3, .3); Q, _ = rama(P[3 + i % 3], (math.cos(a) * .85, math.sin(a) * .85, .75), r * rng.uniform(.75, 1.05), .11 * r / 2.3, 1); C.append(Q[-1])
    C.append(top + [0, 0, r * .85])
    for c_ in C: q = r * rng.uniform(.42, .56); masa("hojas", c_ + np.array([0, 0, q * .3]), q, 34, q * 1.12, cols, celda, .72)
    cen = np.mean(C, 0); masa("hojas", cen, r * .75, 34, r * .55, [c_ * .82 for c_ in cols], celda, .6); rng = g
arbol(-8.8, 6.0, 6.2, 2.7, LILA, 1, 21); arbol(8.8, 6.0, 5.6, 2.5, VERDE, 0, 22); arbol(8.8, -6.0, 6.0, 2.6, LILA, 1, 23); arbol(-8.8, -6.0, 5.6, 2.5, VERDE, 0, 24)
for x, y, s in ((-17.4, 9.5, 31), (17.4, 9.5, 32), (-17.4, -9.5, 33), (17.4, -9.5, 34)): arbol(x, y, 4.8, 1.8, VERDE, 0, s, False)
for x, y, s, c_ in ((-5.5, 36, 41, VERDE), (5.5, 30, 42, LILA), (5.5, 45, 43, VERDE)): arbol(x, y, 4.6, 1.5, c_, 1 if c_ is LILA else 0, s, False)
for x, y, a in ((-8.8, 10.6, 0), (8.8, 10.6, 0), (-8.8, -10.6, 180), (8.8, -10.6, 180), (-12.9, 5.6, -90 + 180), (12.9, -5.6, -90)): banco(x, y, a)
def bolardo(x, y): torno(G, "liso", Marco((x, y, H)), (0, 0, 0), [(.11, 0), (.11, .06), (.075, .1), (.07, .72), (.10, .76), (.10, .84), (.05, .92)], 8, hx("#2f4a55")); COL["circulos"].append([x, y, .14])
for x in (-5.2, -4.4, 4.4, 5.2, -11.5, 11.5): [bolardo(x, s * 12.5) for s in (-1, 1)]
def papelera(x, y): torno(G, "liso", Marco((x, y, H)), (0, 0, 0), [(.21, 0), (.25, .75), (.28, .76), (.28, .82), (.20, .82), (.19, .6)], 12, PETROL); COL["circulos"].append([x, y, .3])
papelera(-10.9, 10.7); papelera(10.9, -10.7)
def buzon(x, y, a): M = Marco((x, y, H), a); caja(G, "liso", M, (0, 0, 0), (.5, .42, 1.05), CORAL, .05); caja(G, "liso", M, (0, .215, .78), (.32, .01, .05), TINTA); COL["circulos"].append([x, y, .36])
buzon(-16.4, 12.3, 90)
def kiosco(x, y, a):
    M = Marco((x, y, H), a); caja(G, "madera", M, (0, 0, 0), (3.0, 1.9, 1.05), hx("#2b6a75"), .03); caja(G, "liso", M, (0, .06, 1.05), (3.2, 2.1, .08), CREMA, .02); caja(G, "madera", M, (0, -.88, 1.1), (3.0, .12, 1.5), hx("#235864"))
    for s in (-1, 1): caja(G, "liso", M, (s * 1.42, .86, 1.1), (.09, .09, 1.5), CREMA); caja(G, "madera", M, (s * 1.44, -.3, 1.1), (.08, 1.1, 1.5), hx("#235864"))
    n = 9; w = 3.7 / n
    for i in range(n):
        u, c_ = -1.85 + i * w, CORAL if i % 2 == 0 else CREMA
        for z in (1, -1): G.cara("liso", [M(u, 1.55, 2.45), M(u + w, 1.55, 2.45), M(u + w, 0, 3.15), M(u, 0, 3.15)][::z], c_ if z > 0 else c_ * .6); G.cara("liso", [M(u, 0, 3.15), M(u + w, 0, 3.15), M(u + w, -1.3, 2.55), M(u, -1.3, 2.55)][::z], c_ if z > 0 else c_ * .6); G.cara("liso", [M(u, 1.55, 2.27), M(u + w / 2, 1.55, 2.19), M(u + w, 1.55, 2.27), M(u + w, 1.55, 2.45), M(u, 1.55, 2.45)][::z], c_ if z > 0 else c_ * .6)
    for i in range(4): x0 = i * .25; u = -1.15 + i * .77; G.cara("letreros", [M(u - .3, .96, .28), M(u + .3, .96, .28), M(u + .3, .96, .92), M(u - .3, .96, .92)], (1, 1, 1), [(x0 + .005, .005), (x0 + .245, .005), (x0 + .245, .245), (x0 + .005, .245)])
    for i in range(9): caja(G, "liso", M, (-1.2 + i * .3, .4 + .2 * (i % 2), 1.13), (.20, .24, rng.uniform(.10, .30)), var([CORAL, CREMA, hx("#e0a64c"), PETROL][i % 4], .1), .015)
    r = math.radians(a); c_, s_ = abs(math.cos(r)), abs(math.sin(r)); COL["cajas"].append([x - 1.5 * c_ - s_, y - c_ - 1.5 * s_, x + 1.5 * c_ + s_, y + c_ + 1.5 * s_])
kiosco(-13.2, -8.4, 90)
for x, y in ((13.6, 9.0), (13.3, 3.2)):      # mesas del café
    M = Marco((x, y, H)); torno(G, "liso", M, (0, 0, 0), [(.24, 0), (.24, .03), (.03, .05), (.03, .70), (.42, .71), (.42, .75)], 14, CREMA); varilla(G, "liso", M(0, 0, .7), M(0, 0, 2.35), .022, CREMA); COL["circulos"].append([x, y, .5])
    for i in range(8):
        a, b = i * math.pi / 4, (i + 1) * math.pi / 4; q = lambda t, r_, z: M(r_ * math.cos(t), -r_ * math.sin(t), z); c_ = CORAL if i % 2 else CREMA; [G.cara("liso", [q(a, 1.35, 2.1), q(b, 1.35, 2.1), q(0, 0, 2.62)][::z], c_ if z > 0 else c_ * .62) for z in (1, -1)]; [G.cara("liso", [q(a, 1.35, 1.94), q(b, 1.35, 1.94), q(b, 1.35, 2.1), q(a, 1.35, 2.1)][::z], c_ if z > 0 else c_ * .62) for z in (1, -1)]
    for s in (-1, 1): caja(G, "madera", M, (s * .85, 0, .42), (.42, .42, .05), hx("#a4653f"), .01); caja(G, "madera", M, (s * 1.04, 0, .47), (.05, .42, .42), hx("#a4653f"), .01); [caja(G, "liso", M, (s * .85 + a, b, 0), (.035, .035, .42), HIERRO) for a in (-.17, .17) for b in (-.17, .17)]
# pétalos caídos
for x, y in ((-8.8, 6.0), (8.8, -6.0)):
    for _ in range(230):
        a, q = rng.uniform(0, 6.28), abs(rng.normal(0, 2.6)) + .4; p = np.array([x + q * math.cos(a), y + q * math.sin(a)]); 
        if 1.35 > q > 1.0 or abs(p[0]) > 15: continue
        z = H + (.014 if q > 1.7 else .54); t = rng.uniform(0, 6.28); r_ = rng.uniform(.035, .06); G.cara("liso", [(p[0] + r_ * math.cos(t + k) * (1 if k_ % 2 else .55), p[1] + r_ * math.sin(t + k) * (1 if k_ % 2 else .55), z) for k_, k in enumerate((0, 1.57, 3.14, 4.71))], LILA[rng.integers(4)])
# horizonte lejano: torres simples que la niebla convierte en siluetas
F_ = Lote()
for i in range(64):
    a = 2 * math.pi * i / 64 + rng.uniform(-.03, .03); R = rng.uniform(70, 135); x, y = R * math.sin(a), R * math.cos(a)
    if abs(x) < 24 and y > 0: x += 26 * (1 if x >= 0 else -1)
    w, d, h = rng.uniform(9, 18), rng.uniform(9, 16), rng.uniform(15, 27) + (14 if rng.random() < .14 else 0); M = Marco((x, y, 0), math.degrees(-a)); c_ = var([OCRE, AZUL, ROSADO, HUESO, SALV][i % 5], .08); caja(F_, "lejos", M, (0, 0, 0), (w, d, h), c_, sin=("b",)); caja(F_, "lejos", M, (0, 0, h), (w * .5, d * .5, rng.uniform(1.5, 5)), c_ * .95, sin=("b",))
for x, y, h, w in ((-20, 128, 34, 11), (19, 150, 40, 12), (5.5, 190, 44, 7)): M = Marco((x, y, 0)); caja(F_, "lejos", M, (0, 0, 0), (w, w, h), AZUL, sin=("b",)); caja(F_, "lejos", M, (0, 0, h), (w * .62, w * .62, h * .16), HUESO, sin=("b",)); caja(F_, "lejos", M, (0, 0, h * 1.16), (w * .12, w * .12, h * .2), HUESO, sin=("b",))

# =============================================================== CONSTRUCCIÓN EN BLENDER
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; MATS = {}
ALB = {"adoquin": "adoquin", "acera": "acera", "asfalto": "asfalto", "ladrillo": "ladrillo", "revoque": "revoque", "mosaico": "mosaico", "letreros": "letreros", "hojas": "hojas"}
def imagen(n): return bpy.data.images.get(f"tex_{n}.png") or bpy.data.images.load(f"{AQUI}/datos/tex_{n}.png")
def material(n):
    if n in MATS: return MATS[n]
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 1
    if n in ALB:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = imagen(ALB[n]); nt.links.new(t.outputs[0], b.inputs["Base Color"])
        if n == "hojas": nt.links.new(t.outputs[1], b.inputs["Alpha"])
    MATS[n] = m; return m
def objeto(nombre, lote, mats=None):
    V, F, UV, C, N, MI, ms = [], [], [], [], [], [], []
    for k, L in lote.m.items():
        if mats and k not in mats: continue
        b = len(V); V += L["V"]; F += [tuple(i + b for i in f) for f in L["F"]]; UV += L["UV"]; C += L["C"]; N += L["N"]; MI += [len(ms)] * len(L["F"]); ms.append(k)
    me = bpy.data.meshes.new(nombre); me.from_pydata(V, [], F); u = me.uv_layers.new(name="UVMap"); li = [i for f in F for i in f]; u.data.foreach_set("uv", np.array(UV)[li].ravel()); a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[np.array(C), np.ones(len(V))].ravel()); me.color_attributes.active_color = a; [me.materials.append(material(k)) for k in ms]; me.polygons.foreach_set("material_index", MI); me.update()
    fn = [p.normal.copy() for p in me.polygons]; NN = [None] * len(V)
    for f, q in zip(F, fn):
        for i in f: NN[i] = tuple(q) if N[i] is None else N[i]
    me.normals_split_custom_set_from_vertices(NN); o = bpy.data.objects.new(nombre, me); sc.collection.objects.link(o); return o
def objeto_tarjetas(nombre, L):
    V = np.array([p for t in L for p in t[0]]); F = [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(len(L))]; me = bpy.data.meshes.new(nombre); me.from_pydata(V.tolist(), [], F); me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array([q for t in L for q in t[1]]).ravel()); a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.array([(*np.clip(t[3], 0, 1), np.clip(t[4], 0, 1)) for t in L for _ in range(4)]).ravel()); me.color_attributes.active_color = a; me.materials.append(material("hojas")); me.normals_split_custom_set_from_vertices([tuple(np.array(t[2]) + 1e-5) for t in L for _ in range(4)]); o = bpy.data.objects.new(nombre, me); sc.collection.objects.link(o); return o
suelo = objeto("suelo", G); edif = objeto("edificios", E); lejos = objeto("lejos", F_); hojas = objeto_tarjetas("hojas", TARJ["hojas"])
print("caras", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sc.objects})
# UV de luz
def uv_luz(o, tam, peso=None):
    me = o.data; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; me.uv_layers.new(name="Luz"); me.uv_layers.active = me.uv_layers["Luz"]; me.uv_layers["UVMap"].active_render = True
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=1e-6) if False else None; bpy.ops.uv.smart_project(angle_limit=math.radians(40), island_margin=0, scale_to_bounds=False); bpy.ops.object.mode_set(mode="OBJECT"); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=1.6 / tam, margin_method="FRACTION", rotate=True, scale=True, shape_method="AABB"); bpy.ops.object.mode_set(mode="OBJECT")
def fusionar_suelos(o):
    """Las losas contiguas comparten borde: una sola isla de luz, sin costuras."""
    bm = bmesh.new(); bm.from_mesh(o.data); mi = {i for i, m in enumerate(o.data.materials) if m.name in ("adoquin", "acera", "asfalto", "mosaico")}; vs = [v for v in bm.verts if v.link_faces and all(f.material_index in mi for f in v.link_faces)]; bmesh.ops.remove_doubles(bm, verts=vs, dist=1e-5); bm.to_mesh(o.data); bm.free()
fusionar_suelos(suelo); TL = 1024 if RAPIDO else 2048
import time; t0 = time.time(); [uv_luz(o, TL) for o in (suelo, edif)]; print("uv luz", round(time.time() - t0, 1), "s")
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = False; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
su = bpy.data.lights.new("sol", "SUN"); su.energy = math.pi; su.angle = .006; so = bpy.data.objects.new("sol", su); sc.collection.objects.link(so); so.rotation_euler = Vector(SOL).to_track_quat("Z", "Y").to_euler(); lejos.hide_render = True
bk = sc.render.bake; bk.margin = 6; bk.use_clear = True
def hornear(o, tipo, spp):
    im = bpy.data.images.new(f"{o.name}_{tipo}", TL, TL, float_buffer=True); im.colorspace_settings.name = "Non-Color"; NOD = []
    for m in o.data.materials: n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; uvn = m.node_tree.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "Luz"; m.node_tree.links.new(uvn.outputs[0], n.inputs[0]); m.node_tree.nodes.active = n; NOD += [(m, n), (m, uvn)]
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; sc.cycles.samples = spp; t = time.time()
    if tipo == "SOL": w.node_tree.nodes["Background"].inputs[1].default_value = 0; so.hide_render = False; bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = True, False, False; bpy.ops.object.bake(type="DIFFUSE")
    elif tipo == "REBOTE": w.node_tree.nodes["Background"].inputs[1].default_value = 0; so.hide_render = False; bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = False, True, False; sc.cycles.max_bounces = 3; bpy.ops.object.bake(type="DIFFUSE")
    else: so.hide_render = True; w.light_settings.distance = 6; bpy.ops.object.bake(type="AO")
    a = np.zeros(TL * TL * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(TL, TL, 4)[::-1, :, 0]; [m.node_tree.nodes.remove(n) for m, n in NOD]; print(" ", o.name, tipo, round(time.time() - t, 1), "s", round(float(a.mean()), 3)); return a
from scipy.ndimage import gaussian_filter, median_filter; from PIL import Image; q = 1 if not RAPIDO else .4
for o in (suelo, edif):
    s_, a_, r_ = hornear(o, "SOL", int(8 * q) + 2), hornear(o, "AO", int(40 * q)), hornear(o, "REBOTE", int(24 * q)); val = a_ > 0
    bl = lambda x, k: np.where(val, gaussian_filter(np.where(val, x, 0), k) / np.maximum(gaussian_filter(val.astype(np.float32), k), 1e-3), 0)
    a_, r_ = bl(median_filter(a_, 3), .8), bl(median_filter(r_, 5), 1.6); Image.fromarray((np.clip(np.stack([s_, a_, r_ * 1.6], -1), 0, 1) * 255).astype(np.uint8)).save(f"{SAL}/luz_{o.name}.webp", quality=88, method=4)
# mapa de sol a la altura del héroe: le dice al personaje cuándo entra en la sombra
dep = bpy.context.evaluated_depsgraph_get(); arb = [BVHTree.FromObject(o, dep) for o in (suelo, edif)]; hb = BVHTree.FromObject(hojas, dep); n = 160; esc = 42.; mapa = np.zeros((n * 2 // 1, n)); ny = 208; mapa = np.zeros((ny, n)); esy = 54.6
for j in range(ny):
    for i in range(n):
        x, y = (i + .5) / n * esc - esc / 2, esy / 2 - (j + .5) / ny * esy; v = 0
        for z in (.7, 1.5): p = Vector((x, y, z)); libre = all(b.ray_cast(p, Vector(SOL), 80)[0] is None for b in arb); v += (.5 if hb.ray_cast(p, Vector(SOL), 80)[0] is None else .12) if libre else 0
        mapa[j, i] = v
Image.fromarray((gaussian_filter(mapa, .8) * 255).astype(np.uint8)).save(f"{SAL}/mapa_sol.png")
# =============================================================== OBJETOS ROMPIBLES
def nuevo(nombre, L): o = objeto(nombre, L); return o
def fragmentos(nombre, tam, n, col, mat, seed):
    """Fractura de Voronoi real: cada pedazo es un poliedro cerrado con la cara interior marcada."""
    r = np.random.default_rng(seed); P = r.uniform(-.5, .5, (n, 3)) * tam; out = []
    for i in range(n):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); [setattr(v, "co", Vector(np.array(v.co) * tam)) for v in bm.verts]; [setattr(f, "material_index", 0) for f in bm.faces]
        for j in range(n):
            if i == j: continue
            no = P[j] - P[i]; g = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector((P[i] + P[j]) / 2), plane_no=Vector(no), clear_outer=True); ed = [e for e in g["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if ed: [setattr(f, "material_index", 1) for f in bmesh.ops.contextual_create(bm, geom=ed)["faces"]]
        if len(bm.faces) < 4: bm.free(); continue
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); c = np.mean([v.co[:] for v in bm.verts], 0); L = Lote()
        for f in bm.faces: V = np.array([v.co[:] for v in f.verts]) - c; cc = col if f.material_index == 0 else np.array(col) * .74; L.cara(mat, V, var(cc, .04))
        bm.free(); o = nuevo(f"{nombre}_{len(out)}", L); o.location = Vector(c); out.append(o)
    return out
HORM = hx("#b9b7b4"); L = Lote(); M0 = Marco((0, 0, 0)); caja(L, "revoque", M0, (0, 0, -.5), (1., 1., 1.), HORM, .05); [caja(L, "liso", M0, (0, s * .497, -.08), (.62, .01, .16), CORAL) for s in (-1, 1)]; [caja(L, "liso", M0, (s * .497, 0, -.08), (.01, .62, .16), CORAL) for s in (-1, 1)]; ob = [nuevo("bloque", L)]; ob += fragmentos("bloque_roto", np.array([1., 1., 1.]), 15, HORM, "revoque", 2)
L = Lote(); m = hx("#b57a47"); caja(L, "madera", M0, (0, 0, -.42), (.80, .80, .84), m * .82)
for s in (-1, 1):
    for z in (-.43, .30): caja(L, "madera", M0, (0, s * .41, z), (.90, .05, .13), var(m, .06), .012); caja(L, "madera", M0, (s * .41, 0, z), (.05, .80, .13), var(m, .06), .012)
    for u in (-1, 1): caja(L, "madera", M0, (u * .39, s * .41, -.30), (.12, .05, .60), var(m, .06), .012); caja(L, "madera", M0, (s * .41, u * .34, -.30), (.05, .12, .60), var(m, .06), .012)
ob.append(nuevo("caja", L)); ob += fragmentos("caja_rota", np.array([.84, .84, .84]), 12, m, "madera", 5)
L = Lote(); torno(L, "liso", M0, (0, 0, -.45), [(.27, 0), (.29, .02), (.29, .28), (.305, .30), (.29, .32), (.29, .58), (.305, .60), (.29, .62), (.29, .88), (.27, .90), (.25, .87)], 16, PETROL); torno(L, "liso", M0, (0, 0, -.08), [(.293, 0), (.293, .16)], 16, CREMA, False); ob.append(nuevo("barril", L))
L = Lote(); caja(L, "liso", M0, (0, 0, -.35), (.46, .46, .05), hx("#d9583d"), .015); torno(L, "liso", M0, (0, 0, -.30), [(.17, 0), (.135, .18)], 12, CORAL, False); torno(L, "liso", M0, (0, 0, -.12), [(.135, 0), (.095, .20)], 12, CREMA, False); torno(L, "liso", M0, (0, 0, .08), [(.095, 0), (.045, .26), (.03, .27)], 12, CORAL); ob.append(nuevo("cono", L))
L = Lote(); v, f = [], []; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); r = np.random.default_rng(8)
for v in bm.verts: v.co *= r.uniform(.72, 1.15); v.co.z *= .78
for f in bm.faces: L.cara("revoque", [v.co[:] for v in f.verts], hx("#b0aba8") * r.uniform(.92, 1.06))
bm.free(); ob.append(nuevo("escombro", L))
# =============================================================== EXPORTACIÓN
def exportar(ruta, objs):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in objs]; bpy.ops.export_scene.gltf(filepath=ruta, use_selection=True, export_format="GLB", export_image_format="NONE", export_materials="EXPORT", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_normals=True, export_yup=True, export_animations=False, export_apply=False, export_draco_mesh_compression_enable=False)
    print(os.path.basename(ruta), os.path.getsize(ruta) // 1024, "KB")
for o in (suelo, edif): o.data.uv_layers.active = o.data.uv_layers["UVMap"]
exportar(f"{SAL}/plaza.glb", [suelo, edif, lejos, hojas]); exportar(f"{SAL}/objetos.glb", ob)
for n, t, ql in (("adoquin", 1024, 92), ("acera", 512, 92), ("asfalto", 512, 90), ("ladrillo", 512, 92), ("revoque", 512, 92), ("mosaico", 1024, 90), ("letreros", 1024, 86), ("cielo", 0, 88)): im = Image.open(f"{AQUI}/datos/tex_{n}.png").convert("RGB"); im = im.resize((t, t), Image.LANCZOS) if t else im; im.save(f"{SAL}/{n}.webp", quality=ql, method=6)
Image.open(f"{AQUI}/datos/tex_hojas.png").save(f"{SAL}/hojas.webp", quality=84, method=6, exact=True)
json.dump(dict(sol=[round(float(SOL[0]), 4), round(float(SOL[2]), 4), round(float(-SOL[1]), 4)], suelo=H, limites=[-19.4, -23.6, 19.4, 23.6], mapa_sol=[esc, esy], cajas=[[round(float(v), 2) for v in (a, -d, c, -b)] for a, b, c, d in COL["cajas"]], circulos=[[round(float(x), 2), round(float(-y), 2), r] for x, y, r in COL["circulos"]],
    pruebas=[["bloque", 0, 6.6, 0], ["bloque", 1.02, 6.7, 0], ["bloque", .5, 6.62, 1], ["bloque", -3.4, 8.2, 0], ["caja", 4.0, 5.2, 0], ["caja", 4.9, 5.6, 0], ["caja", 4.4, 5.35, 1], ["barril", -4.4, 4.4, 0], ["barril", -5.0, 5.0, 0], ["cono", 2.6, 8.8, 0], ["cono", -1.8, 9.2, 0], ["caja", -5.4, -4.0, 0], ["bloque", 4.8, -4.8, 0], ["barril", 5.2, -2.6, 0]]), open(f"{SAL}/plaza.json", "w"))
sc.view_settings.view_transform = "Standard"; bpy.ops.wm.save_as_mainfile(filepath=f"{AQUI}/plaza.blend", compress=True); print("listo")
