"""Herramientas de malla en numpy compartidas por los scripts de modelado."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def unit(a, ax=-1): return a / np.maximum(np.linalg.norm(a, axis=ax, keepdims=True), 1e-9)
def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def gauss(x, s): return np.exp(-(x / s) ** 2)
def curva(x, xs, ys):
    """Interpolación suave (Catmull-Rom monótona) para perfiles dibujados a mano."""
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(xs, ys, extrapolate=True)(np.clip(x, xs[0], xs[-1]))

class Pieza:
    """Malla con atributos por vértice: P = parámetros (u,v) para pintar, W = pesos."""
    def __init__(s, nombre, V, F, P=None, W=None, mat="piel", grosor=1.0):
        s.nombre, s.V, s.F = nombre, np.asarray(V, float), [tuple(int(i) for i in f) for f in F]
        s.P = np.zeros((len(s.V), 2)) if P is None else np.asarray(P, float)
        s.W, s.mat, s.grosor, s.N = W, mat, grosor, None
    def normales(s):
        n = np.zeros_like(s.V)
        for k in (3, 4):
            f = np.array([q for q in s.F if len(q) == k], int)
            if not len(f): continue
            a = s.V[f]; c = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]) if k == 3 else np.cross(a[:, 2] - a[:, 0], a[:, 3] - a[:, 1])
            for j in range(k): np.add.at(n, f[:, j], c)
        return unit(n)
    def copia(s, nombre, **k):
        q = Pieza(nombre, s.V.copy(), s.F, s.P.copy(), None if s.W is None else s.W.copy(), k.get("mat", s.mat), s.grosor); return q

def compacta(p):
    usados = np.unique([i for f in p.F for i in f]); m = -np.ones(len(p.V), int); m[usados] = np.arange(len(usados))
    p.V, p.P = p.V[usados], p.P[usados]
    if p.W is not None: p.W = p.W[usados]
    p.F = [tuple(m[i] for i in f) for f in p.F]; return p

def cortar(p, s):
    """Recorta con un campo escalar por vértice; conserva s<0. Bordes limpios."""
    s = np.asarray(s, float).copy(); s[np.abs(s) < 1e-5] = -1e-5
    V, P, W = list(p.V), list(p.P), (list(p.W) if p.W is not None else None); cache = {}; F = []
    def cruce(a, b):
        k = (min(a, b), max(a, b))
        if k not in cache:
            t = s[a] / (s[a] - s[b]); cache[k] = len(V)
            V.append(p.V[a] * (1 - t) + p.V[b] * t); P.append(p.P[a] * (1 - t) + p.P[b] * t)
            if W is not None: W.append(p.W[a] * (1 - t) + p.W[b] * t)
        return cache[k]
    for f in p.F:
        d = [s[i] < 0 for i in f]
        if all(d): F.append(f); continue
        if not any(d): continue
        q = []
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            if s[a] < 0: q.append(a)
            if (s[a] < 0) != (s[b] < 0): q.append(cruce(a, b))
        if len(q) <= 4: F.append(tuple(q)) if len(q) > 2 else None
        else: F += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
    p.V, p.P, p.F = np.array(V), np.array(P), F
    if W is not None: p.W = np.array(W)
    return compacta(p)

def vecinos(F, n):
    E = {(min(f[i], f[(i + 1) % len(f)]), max(f[i], f[(i + 1) % len(f)])) for f in F for i in range(len(f))}
    return np.array(sorted(E))
def bordes(F):
    """Bucles ordenados de aristas de borde (respetan el sentido de las caras)."""
    c = {}
    for f in F:
        for i in range(len(f)): a, b = f[i], f[(i + 1) % len(f)]; c[(a, b)] = 1
    sig = {}
    for a, b in c:
        if (b, a) not in c: sig[a] = b
    R = []
    while sig:
        a = next(iter(sig)); l = [a]; b = sig.pop(a)
        while b in sig and b != a: l.append(b); b = sig.pop(b)
        cerrado = b == a
        if not cerrado: l.append(b)
        if len(l) > 2: R.append((l, cerrado))
    return R
def suavizar(p, it=5, k=.5, fijo=None, borde_fijo=True):
    E = vecinos(p.F, len(p.V)); n = len(p.V); g = np.bincount(E.ravel(), minlength=n)[:, None]
    m = np.ones(n) if fijo is None else 1 - np.asarray(fijo, float)
    if borde_fijo:
        for l, _ in bordes(p.F): m[l] = 0
    for _ in range(it):
        a = np.zeros_like(p.V); np.add.at(a, E[:, 0], p.V[E[:, 1]]); np.add.at(a, E[:, 1], p.V[E[:, 0]])
        p.V = p.V + (a / np.maximum(g, 1) - p.V) * k * m[:, None]
    return p
def suavizar_borde(p, it=6, k=.5):
    for l, c in bordes(p.F):
        l = np.array(l)
        for _ in range(it):
            q = p.V[l]; m = (np.roll(q, 1, 0) + np.roll(q, -1, 0)) / 2 - q
            if not c: m[0] = m[-1] = 0
            p.V[l] = q + m * k
    return p
def subdividir(p):
    """Subdivisión Catmull-Clark simple con atributos."""
    n = len(p.V); at = [p.V, p.P] + ([p.W] if p.W is not None else []); A = np.concatenate(at, 1)
    cara = np.array([A[list(f)].mean(0) for f in p.F]); E = {}; adj = {}
    for fi, f in enumerate(p.F):
        for i in range(len(f)):
            k = tuple(sorted((f[i], f[(i + 1) % len(f)]))); E.setdefault(k, len(E)); adj.setdefault(k, []).append(fi)
    ed = np.zeros((len(E), A.shape[1])); borde = {}
    for k, i in E.items():
        m = (A[k[0]] + A[k[1]]) / 2
        if len(adj[k]) == 2: ed[i] = m / 2 + (cara[adj[k][0]] + cara[adj[k][1]]) / 4
        else: ed[i] = m; borde.setdefault(k[0], []).append(k[1]); borde.setdefault(k[1], []).append(k[0])
    Fs = np.zeros_like(A); nf = np.zeros(n); Rs = np.zeros_like(A); nr = np.zeros(n)
    for fi, f in enumerate(p.F):
        for i in f: Fs[i] += cara[fi]; nf[i] += 1
    for k in E:
        m = (A[k[0]] + A[k[1]]) / 2; Rs[k[0]] += m; Rs[k[1]] += m; nr[k[0]] += 1; nr[k[1]] += 1
    nn = nr[:, None]; X = (Fs / nf[:, None] + 2 * Rs / nn + (nn - 3) * A) / nn
    for i, l in borde.items(): X[i] = A[i] * .75 + sum(A[j] for j in l[:2]) * .125 if len(l) == 2 else A[i]
    B = np.concatenate([X, ed, cara]); ne = n + len(E); F = []
    for fi, f in enumerate(p.F):
        k = len(f)
        for i in range(k):
            a = n + E[tuple(sorted((f[i], f[(i + 1) % k])))]; b = n + E[tuple(sorted((f[i - 1], f[i])))]
            F.append((f[i], a, ne + fi, b))
    q = Pieza(p.nombre, B[:, :3], F, B[:, 3:5], B[:, 5:] if p.W is not None else None, p.mat, p.grosor); return q

def rejilla(X, cerrado=False, tapa0=False, tapa1=False, giro=False):
    """X[i,j,3] -> vértices y caras. j cerrado opcional."""
    a, b = X.shape[:2]; V = X.reshape(-1, 3); F = []
    for i in range(a - 1):
        for j in range(b if cerrado else b - 1):
            j2 = (j + 1) % b; q = (i * b + j, i * b + j2, (i + 1) * b + j2, (i + 1) * b + j); F.append(q[::-1] if giro else q)
    u, v = np.meshgrid(np.linspace(0, 1, b), np.linspace(0, 1, a)); P = np.stack([u.ravel(), v.ravel()], 1)
    for t, i in ((tapa0, 0), (tapa1, a - 1)):
        if t:
            V = np.concatenate([V, X[i].mean(0)[None]]); P = np.concatenate([P, [[.5, float(i > 0)]]]); c = len(V) - 1
            for j in range(b if cerrado else b - 1):
                q = (i * b + (j + 1) % b, i * b + j, c)
                if i > 0: q = q[::-1]
                F.append(q[::-1] if giro else q)
    return V, F, P
def marcos(C, ref):
    """Marcos (tangente, lado, normal) a lo largo de una curva; ref = normal preferida."""
    T = unit(np.gradient(C, axis=0)); ref = np.broadcast_to(ref, C.shape); S = unit(np.cross(T, ref)); return T, S, np.cross(S, T)
def tubo(C, r, m=6, cerrado=False, ref=(0, 0, 1), aplasta=1.0):
    C = np.asarray(C, float); T = unit(np.roll(C, -1, 0) - np.roll(C, 1, 0)) if cerrado else unit(np.gradient(C, axis=0))
    r = np.broadcast_to(r, len(C)); ref = np.broadcast_to(np.asarray(ref, float), C.shape)
    S = unit(np.cross(T, ref)); N = np.cross(S, T); a = np.linspace(0, 2 * np.pi, m, endpoint=False)
    X = C[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * S[:, None] + aplasta * np.sin(a)[None, :, None] * N[:, None])
    if cerrado: X = np.concatenate([X, X[:1]])
    return rejilla(X, True, not cerrado, not cerrado, giro=False)
def remuestrear(C, paso, cerrado):
    C = np.asarray(C); D = np.concatenate([C, C[:1]]) if cerrado else C
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(D, axis=0), axis=1))]); n = max(4, int(L[-1] / paso))
    t = np.linspace(0, L[-1], n, endpoint=not cerrado); return np.stack([np.interp(t, L, D[:, k]) for k in range(3)], 1)
def grueso(p, d, clave=1.0):
    """Dobla el borde hacia dentro para que la tela tenga espesor visible."""
    N = p.normales(); V, P, W = [p.V], [p.P], [p.W] if p.W is not None else None; F = list(p.F); n = len(p.V)
    for l, c in bordes(p.F):
        m = len(l); V.append(p.V[l] - N[l] * d); P.append(p.P[l])
        if W: W.append(p.W[l])
        for i in range(m if c else m - 1):
            j = (i + 1) % m; F.append((l[j], l[i], n + i, n + j))
        n += m
    q = Pieza(p.nombre, np.concatenate(V), F, np.concatenate(P), np.concatenate(W) if W else None, p.mat, p.grosor); return q
def bvh(p): return BVHTree.FromPolygons([Vector(v) for v in p.V], p.F)
def rayo(b, o, d, maxd=9.):
    h = b.ray_cast(Vector(o), Vector(d), maxd); return None if h[0] is None else np.array(h[0])
def orientar(p, centro=None):
    """Asegura caras hacia fuera respecto a un centro o curva de centros."""
    N = p.normales(); c = p.V.mean(0) if centro is None else centro
    if (N * (p.V - c)).sum() < 0: p.F = [f[::-1] for f in p.F]
    return p
