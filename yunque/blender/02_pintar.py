"""Paso 2: desplegado UV, atlas de color 2048 pintado por código, oclusión por vértice
y calcomanías del rostro. Entrada: heroe_partes.pkl. Salida: heroe_pintado.pkl + PNG."""
import os, sys, pickle, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw, ImageFilter
from malla import *
D = pickle.load(open(f"{AQUI}/datos/heroe_partes.pkl", "rb")); HU = {h[0]: (np.array(h[2]), np.array(h[3])) for h in D["huesos"]}
TAM = 4096      # se pinta al doble y se reduce: bordes de tinta limpios
def hx(h): h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.
def mz(a, b, t): t = np.asarray(t)[..., None]; return a * (1 - t) + b * t
def linea(d, g, suave=.0008): return 1 - smoothstep(g, g + suave, np.abs(d))
def ruido(p, f, semilla=0):
    """Ruido de valor 3D suave."""
    q = p * f + semilla * 17.3; i = np.floor(q).astype(int); t = q - i; t = t * t * (3 - 2 * t); r = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = np.sin((i[:, 0] + dx) * 127.1 + (i[:, 1] + dy) * 311.7 + (i[:, 2] + dz) * 74.7) * 43758.5453; h -= np.floor(h)
                r = r + h * (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
    return r
PIEL, PIELS, RUBOR = hx("#c98a62"), hx("#a9644a"), hx("#cf6f55")
PETROL, PETROL2 = hx("#1f5f6b"), hx("#143f4c"); CREMA, CREMA2 = hx("#efe0c2"), hx("#cdb48c"); CORAL, CORAL2 = hx("#e8573a"), hx("#b23528")
ARENA, ARENA2 = hx("#d8bf92"), hx("#b08f63"); TINTA = hx("#1d2733"); COBRE, COBRE2 = hx("#c9793f"), hx("#8a4a2a"); CUERO = hx("#4b3029"); BOTA, BOTA2 = hx("#38333d"), hx("#25222c")
EY = np.array([0, -.035, 1.595])
def p_mano(p, l):
    a, b = HU[f"hand_{l}"][0], HU[f"middle_01_{l}"][0]; L = np.linalg.norm(b - a); return (p - a) @ ((b - a) / L) / L, a, b
def pinta(parte, mat, p, n, P):
    x, y, z = p.T; u, v = P.T; ax = np.abs(x); r1 = ruido(p, 26); r2 = ruido(p, 90, 2)
    if parte in ("cabeza", "oreja"):
        q = EY + (p - EY) / 1.08; x, y, z = q.T; ax = np.abs(x); c = np.tile(PIEL, (len(p), 1)); fr = smoothstep(-.05, -.09, y)
        c = mz(c, RUBOR, .38 * gauss(ax - .046, .020) * gauss(z - 1.660, .012) * fr); c = mz(c, RUBOR, .34 * gauss(ax, .010) * gauss(z - 1.657, .008) * fr)
        c = mz(c, hx("#b9654c"), .55 * gauss(ax, .015) * gauss(z - 1.6245, .0042) * fr); c = mz(c, PIELS, .55 * smoothstep(1.735, 1.765, z) * smoothstep(-.02, -.08, y))
        c = mz(c, hx("#5a4a48"), .62 * smoothstep(1.672, 1.715, z) * smoothstep(-.050, -.020, y) * (parte == "cabeza")); c = mz(c, PIELS, .5 * smoothstep(1.610, 1.595, z) * smoothstep(-.105, -.06, y))
        if parte == "oreja": c = mz(c, PIELS, .85 * smoothstep(.55, .9, v))
        return c
    if mat == "piel":
        c = np.tile(PIEL, (len(p), 1)); c = mz(c, PIELS, .16 * r1)
        if parte == "cuello": return mz(c, PIELS, .55 * smoothstep(.55, .95, v))
        for l in "lr":
            s = 1 if l == "l" else -1; m = x * s > .30; t, a, b = p_mano(p, l)
            codo = HU[f"lowerarm_{l}"][0]; c = mz(c, RUBOR, .35 * m * gauss(np.linalg.norm(p - codo, axis=1), .045) * (y > codo[1]))
            m = x * s > .48
            for f in ("index", "middle", "ring", "pinky"):
                for k in ("01", "02", "03"): c = mz(c, RUBOR, .42 * m * gauss(np.linalg.norm(p - HU[f"{f}_{k}_{l}"][0], axis=1), .0125))
            # manos: venda hasta los nudillos (derecha), guante sin dedos (izquierda)
            pul = np.linalg.norm(np.cross(p - HU[f"thumb_01_{l}"][0], unit(HU[f"thumb_02_{l}"][1] - HU[f"thumb_01_{l}"][0])), axis=1); tp = (p - HU[f"thumb_02_{l}"][0]) @ unit(HU[f"thumb_02_{l}"][1] - HU[f"thumb_02_{l}"][0])
            es_pul = (pul < .021) & ((p - HU[f"thumb_01_{l}"][0]) @ unit(HU[f"thumb_02_{l}"][1] - HU[f"thumb_01_{l}"][0]) > .012)
            lim = 1.12 if l == "r" else 1.26; dentro = m & (t > -.25) & np.where(es_pul, tp < .006, t < lim); ink = m & np.where(es_pul, np.abs(tp - .006) < .0013, np.abs(t - lim) < .018)
            if l == "r":
                k = (t * 4.6 + .35 * np.sin(np.arctan2(p[:, 1] - a[1], p[:, 2] - a[2]))) % 1; cv = mz(np.tile(CREMA, (len(p), 1)), CREMA2, .75 * smoothstep(.25, .0, k) + .12 * r1); cv = mz(cv, hx("#8d7558"), smoothstep(.055, .03, k))
            else:
                cv = mz(np.tile(CUERO, (len(p), 1)), CUERO * .7, .5 * r1); cv = mz(cv, CORAL, linea(t - .62, .10, .02)); cv = mz(cv, TINTA, linea(np.abs(t - .62) - .115, .012, .01))
            c = np.where(dentro[:, None], cv, c); c = np.where(ink[:, None], TINTA, c)
        return c
    if mat == "camiseta":
        c = np.tile(hx("#262f3d"), (len(p), 1)); c = mz(c, hx("#334152"), .7 * smoothstep(.35, .5, np.abs((ax * 1.0 + z * .55) * 14 % 1 - .5) * 2 - .3) * (z < 1.24)); return mz(c, CORAL, linea(z - 1.518 - .10 * y, .0035))
    if mat == "chaqueta":
        c = mz(np.tile(PETROL, (len(p), 1)), PETROL2, .75 * smoothstep(1.38, 1.17, z) + .15 * r1)
        if parte == "solapa": return mz(c, PETROL2, .55 * smoothstep(.45, .0, v))
        if parte == "vivo": return c
        # canesú, costuras y pespuntes
        canesu = z - (1.445 - .06 * ax + .02 * (y > 0)); c = mz(c, hx("#2b7884"), .55 * (canesu > 0)); c = mz(c, TINTA, linea(canesu, .0016)); pes = lambda d, s: linea(d, .0011) * (((s * 95) % 1) < .62)
        c = mz(c, CREMA, .85 * pes(canesu + .008, ax)); lat = ax - (.150 - .10 * np.abs(y) * 0 + .015 * (z - 1.3)); c = mz(c, TINTA, linea(lat, .0014) * (canesu < 0)); c = mz(c, CREMA, .85 * pes(lat + .007, z) * (canesu < 0))
        # solapa cruzada: línea de cierre y broches de cobre
        f = (y < 0) & (z < 1.30); dc = x - (-.050 + .055 * smoothstep(1.22, 1.52, z)); 
        for zb in (1.275, 1.225): d = np.hypot(dc - .024, z - zb); c = mz(c, TINTA, f * (1 - smoothstep(.0105, .0115, d))); c = mz(c, COBRE, f * (1 - smoothstep(.0085, .0095, d))); c = mz(c, hx("#f1bd83"), f * (1 - smoothstep(.0025, .0035, np.hypot(dc - .0215, z - zb - .003))))
        # emblema trasero original: tres bloques en equilibrio, el mayor arriba: cargar lo imposible
        e = np.zeros(len(p), bool); X, Z = x / .088, (z - 1.325) / .088; atras = y > .02
        hexa = np.maximum(np.abs(X) * .866 + np.abs(Z) * .5, np.abs(Z)); aro = (hexa > 1.02) & (hexa < 1.20) & ~((np.abs(X) < .30) & (Z > 0)); aX = np.abs(X)
        for z0, w0 in ((-.74, .22), (-.20, .42), (.34, .62)): e |= (Z > z0) & (Z < z0 + .40) & (aX < w0)
        flecha = (np.abs(Z - (1.42 - .95 * aX)) < .115) & (aX < .34)
        c = np.where(((aro | flecha) & atras)[:, None], CREMA, c); c = np.where((e & atras)[:, None], CORAL, c); return c
    if mat == "forro": return mz(np.tile(CORAL, (len(p), 1)), CORAL2, .5 * smoothstep(.6, 0, v))
    if mat == "crema":
        c = mz(np.tile(CREMA, (len(p), 1)), CREMA2, .30 * r1)
        if parte == "vuelta": c = mz(c, CREMA2, .8 * smoothstep(.45, .1, v)); c = mz(c, COBRE2, .7 * linea(v - .62, .015, .02))
        if parte == "hombrera": c = mz(c, CREMA2, .6 * smoothstep(.35, .0, np.abs((v * 4) % 1 - .5) * -1 + .5))
        return c
    if mat == "coral":
        c = mz(np.tile(CORAL, (len(p), 1)), CORAL2, .22 * r1)
        if parte == "faja": k = (v * 4 + u) % 1; c = mz(c, CORAL2, .75 * smoothstep(.72, 1., k)); c = mz(c, hx("#f4a05c"), linea(((v * 4 + u) * 1 % 1) - .30, .035, .02))
        if parte == "cola":
            c = mz(c, CORAL2, .65 * smoothstep(.25, 0, v)); borde = np.minimum(u, 1 - u); c = mz(c, hx("#f4a05c"), linea(borde - .10, .022, .01))
            for a, g in ((.80, .012), (.84, .020), (.89, .012)): c = mz(c, CREMA, linea(v - a, g, .004))
            c = mz(c, CORAL2, (v > .945) * (((u * 9) % 1) < .28))
        if parte == "hombrera": c = mz(c, CORAL2, .5 * smoothstep(.30, .0, 1 - v))
        return c
    if mat == "hombrera":
        c = mz(np.tile(hx("#286f7b"), (len(p), 1)), PETROL2, .75 * smoothstep(.55, .0, v)); c = mz(c, TINTA, .85 * linea(((u - .5) * 5 + v * 3.2) % 1 - .5, .035, .03)); c = mz(c, TINTA, .85 * linea(((u - .5) * 5 - v * 3.2) % 1 - .5, .035, .03))
        X, Z = (u - .5) / .16, (v - .62) / .22; d = np.maximum(np.abs(X) * .866 + np.abs(Z) * .5, np.abs(Z)); c = np.where((d < 1.05)[:, None], TINTA, c); c = np.where((d < .92)[:, None], CREMA, c)
        for z0, w0 in ((.62, .62), (.10, .44), (-.42, .26)): c = np.where(((np.abs(Z - z0 + .16) < .19) & (np.abs(X) < w0) & (d < .95))[:, None], CORAL, c)
        return c
    if mat == "pantalon":
        c = mz(np.tile(ARENA, (len(p), 1)), ARENA2, .18 * r1 + .55 * smoothstep(.50, .34, z)); s = np.where(x > 0, 1, -1); cx = np.interp(z, [.075, .543, .974], [.209, .151, .113]); dx = ax - cx
        lado = (np.abs(y + .015 - .03 * (z - .5)) < .016) & (dx > 0); bl = np.abs(np.abs(y + .015 - .03 * (z - .5)) - .016) < .0016
        c = np.where((lado & (z < .95))[:, None], PETROL, c); c = np.where((bl & (dx > 0) & (z < .95))[:, None], TINTA, c)
        # refuerzo de rodilla
        rx = np.abs(dx) / .070; rz = np.abs(z - .555) / .105; d = np.maximum(np.maximum(rx, rz), (rx + rz) * .68); f = y < -.02
        c = mz(c, hx("#b7905c"), f * (d < 1)); c = mz(c, TINTA, .85 * f * linea(d - 1, .018, .012)); c = mz(c, CREMA, .8 * f * linea(d - .90, .010, .01) * (((rx * 9 + rz * 9) % 1) < .6))
        for k in (-.4, .4): c = mz(c, ARENA2 * .8, .8 * f * (d < .82) * linea((z - .555) / .105 - k, .02, .02))
        b = np.abs(z - (.90 - .55 * (np.abs(y + .02)))) ; c = mz(c, TINTA, .75 * linea(b, .0015) * (dx > .02) * (y < .0) * (z > .84)); c = mz(c, TINTA, .55 * linea(x, .0016) * (z > .8)); return c
    if mat == "bota":
        c = mz(np.tile(BOTA, (len(p), 1)), hx("#4d4552"), .6 * smoothstep(.45, .8, r1))
        if parte == "empeine": c = np.where((v > .70)[:, None], mz(np.tile(COBRE, (len(p), 1)), COBRE2, .5 * smoothstep(.78, .70, v)), c); c = mz(c, TINTA, linea(v - .70, .010, .006)); c = mz(c, CREMA, .7 * linea(v - .665, .006, .005) * (((u * 40) % 1) < .6)); c = mz(c, BOTA2, .8 * (v < .20) * (np.abs(u - .5) < .5)); c = mz(c, TINTA, linea(v - .20, .008, .006))
        else: c = mz(c, CORAL, .95 * linea(z - .245, .006, .001))
        return c
    if mat == "suela": c = mz(np.tile(hx("#cbb18a"), (len(p), 1)), hx("#77603f"), .85 * smoothstep(.016, .009, z)); return mz(c, TINTA, linea(z - .0205, .0014))
    if mat == "cuero": c = mz(np.tile(CUERO, (len(p), 1)), CUERO * 1.5, .5 * r1); return mz(c, CUERO * .6, linea((v * 1.0) - .9, .02, .01)) if parte == "guante" else c
    if mat == "venda": k = (v * 8.5 + u) % 1; c = mz(np.tile(CREMA, (len(p), 1)), CREMA2, .85 * smoothstep(.62, 1.0, k) + .20 * r1); return mz(c, hx("#8d7558"), smoothstep(.955, .985, k))
    if mat == "cobre": c = mz(np.tile(COBRE, (len(p), 1)), COBRE2, .55 * smoothstep(.4, .75, r1)); return mz(mz(c, COBRE2 * .7, linea(np.abs(v - .5) - .20, .02, .02)), hx("#f3c08a"), .8 * linea(v - .62, .05, .05)) if parte == "aro" else c
    if mat == "pelo":
        cob = u > 1; t = v; c = mz(np.tile(hx("#122733"), (len(p), 1)), hx("#24505c"), np.clip((u - .3) * 1.1, 0, .5) + .45 * smoothstep(.35, 1, t)); c = mz(c, hx("#3f8288"), .55 * smoothstep(.80, 1, t)); cb = mz(np.tile(hx("#a4512a"), (len(p), 1)), hx("#ee9a55"), smoothstep(.1, .8, t))
        return np.where(cob[:, None], cb, c)
    return np.tile(np.array([1, 0, 1.]), (len(p), 1))

# ---------- unir partes ----------
cu = [p for p in D["partes"] if p["mat"] != "rostro"]; ro = [p for p in D["partes"] if p["mat"] == "rostro"]
V, F, PA, NO, W, idp, of = [], [], [], [], [], [], 0
for i, p in enumerate(cu):
    q = Pieza("", p["V"], p["F"]); V.append(p["V"]); F += [tuple(a + of for a in f) for f in p["F"]]; idp += [i] * len(p["F"]); PA.append(p["P"]); W.append(p["W"]); n = p["N"] if p["N"] is not None else q.normales(); NO.append(n); of += len(p["V"])
V, PA, W, NO, idp = np.concatenate(V), np.concatenate(PA), np.concatenate(W), np.concatenate(NO), np.array(idp)
vp = np.concatenate([[i] * len(p["V"]) for i, p in enumerate(cu)])
# ---------- UV: proyección por islas y empaquetado en Blender ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
m = bpy.data.meshes.new("h"); m.from_pydata(V.tolist(), [], F); o = bpy.data.objects.new("h", m); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True); m.uv_layers.new(name="UVMap")
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=0, scale_to_bounds=False); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
uv = np.zeros(len(m.loops) * 2); m.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
esc = {"cabeza": 1.7, "oreja": 1.2, "pelo": .55, "vivo": .5, "suela": .6, "forro": .5, "camiseta": .6, "cordon": .6, "correa": .6, "cana": .8, "chaqueta": 1.35, "pantalon": .85, "cola": 1.1}
nl = np.array([len(f) for f in F]); lp = np.repeat(idp, nl); uv *= np.array([esc.get(cu[i]["nombre"], 1.) for i in lp])[:, None]; m.uv_layers[0].data.foreach_set("uv", uv.ravel())
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(margin=.0022, rotate=True, scale=True); bpy.ops.object.mode_set(mode="OBJECT")
m.uv_layers[0].data.foreach_get("uv", uv2 := np.zeros(len(uv) * 2)); uv = uv2.reshape(-1, 2); print("uv", uv.min(0), uv.max(0))
# ---------- rasterizar triángulos en el atlas ----------
ini = np.concatenate([[0], np.cumsum(nl)[:-1]]); T, TL, TP = [], [], []
for f, s, i in zip(F, ini, idp):
    for k in range(1, len(f) - 1): T.append((f[0], f[k], f[k + 1])); TL.append((s, s + k, s + k + 1)); TP.append(i)
T, TL, TP = np.array(T), np.array(TL), np.array(TP); px = np.stack([uv[:, 0] * TAM, (1 - uv[:, 1]) * TAM], 1); tid = -np.ones((TAM, TAM), int); bc = np.zeros((TAM, TAM, 3), np.float32)
for i, l in enumerate(TL):
    a, b, c = px[l]; x0, y0 = np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int); x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, TAM), min(y1, TAM)
    den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(den) < 1e-9 or x1 <= x0 or y1 <= y0: continue
    X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); l0 = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / den; l1 = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / den; l2 = 1 - l0 - l1
    ok = np.minimum(np.minimum(l0, l1), l2) > -1e-4; sub = tid[y0:y1, x0:x1]; sub[ok] = i; bc[y0:y1, x0:x1][ok] = np.stack([l0, l1, l2], -1)[ok]
print("ocupación", (tid >= 0).mean()); img = np.zeros((TAM, TAM, 3)); yy, xx = np.nonzero(tid >= 0); t = tid[yy, xx]; b = bc[yy, xx][..., None]
pos = (V[T[t]] * b).sum(1); nor = unit((NO[T[t]] * b).sum(1)); par = (PA[T[t]] * b).sum(1); col = np.zeros_like(pos)
for i, p in enumerate(cu):
    k = TP[t] == i
    if k.any(): col[k] = pinta(p["nombre"], p["mat"], pos[k], nor[k], par[k])
img[yy, xx] = np.clip(col, 0, 1); from scipy.ndimage import distance_transform_edt
ii = distance_transform_edt(tid < 0, return_distances=False, return_indices=True); img = img[ii[0], ii[1]]; Image.fromarray((img * 255).astype(np.uint8)).resize((2048, 2048), Image.LANCZOS).save(f"{AQUI}/datos/heroe_color.png")
# ---------- oclusión por vértice ----------
B = BVHTree.FromPolygons([Vector(v) for v in V], F); rng = np.random.default_rng(1); D_ = unit(rng.normal(size=(40, 3))); ao = np.zeros(len(V))
for i in range(len(V)):
    n = NO[i]; o_ = Vector(V[i] + n * .004); d = D_ * np.sign(D_ @ n)[:, None]; w_ = d @ n; w_ = w_ / w_.sum(); h = 0
    for k in range(40):
        q = B.ray_cast(o_, Vector(d[k]), .22)
        if q[3] is not None: h += w_[k] * (1 - (q[3] / .22) ** .6)
    ao[i] = 1 - h
br = {"pelo": .8, "cobre": 1., "cuero": .45, "bota": .45, "piel": .18, "hombrera": .35, "coral": .1}; gl = np.array([br.get(cu[i]["mat"], .0) for i in vp]); gr = np.array([cu[i]["grosor"] for i in vp])
color = np.stack([ao, gl, gr], 1); print("oclusión media", ao.mean())

# ---------- rostro dibujado: ojos, cejas y bocas (atlas 1024, 4x4 celdas) ----------
SS = 1024
def bez(p, n=40):
    p = np.array(p, float); t = np.linspace(0, 1, n)[:, None]
    if len(p) == 3: return (1 - t) ** 2 * p[0] + 2 * t * (1 - t) * p[1] + t * t * p[2]
    return (1 - t) ** 3 * p[0] + 3 * t * (1 - t) ** 2 * p[1] + 3 * t * t * (1 - t) * p[2] + t ** 3 * p[3]
rgb = lambda h, a=255: tuple(int(v * 255) for v in hx(h)) + (a,)
def lienzo(base="#1a1518"): return Image.new("RGBA", (SS, SS), rgb(base, 0))
def poli(im, pts, col): ImageDraw.Draw(im).polygon([tuple(q) for q in pts], fill=col)
def trazo(im, c, w0, w1, wm, col):
    """Línea de tinta con grosor variable, como pincel."""
    t = np.linspace(0, 1, len(c)); g = np.where(t < .5, w0 + (wm - w0) * np.sin(np.pi * t), w1 + (wm - w1) * np.sin(np.pi * t)) / 2; T_ = unit(np.gradient(c, axis=0)); N_ = np.stack([-T_[:, 1], T_[:, 0]], 1); poli(im, np.r_[c + N_ * g[:, None], (c - N_ * g[:, None])[::-1]], col)
def ojo(abre, enfado):
    # u: 0 lagrimal -> 1 rabillo; celda de 52 x 36 mm => se compensa la proporción en y
    im = lienzo(); K = 52 / 36; cy = 560; h = 250 * abre * 1.0; inc = 60 * enfado
    sup = np.r_[bez([(120, cy + 90 + inc * .3), (210, cy - h * .95 + inc * 1.3), (430, cy - h * 1.34 + inc * .8), (640, cy - h * 1.14)], 60), bez([(640, cy - h * 1.14), (790, cy - h), (850, cy - h * .45 - 10), (905, cy - 20 * abre)], 40)[1:]]
    inf = np.r_[bez([(905, cy - 20 * abre), (830, cy + 190 * abre), (560, cy + 262 * abre + 20 * (1 - abre)), (330, cy + 215 * abre + 40 * (1 - abre))], 60), bez([(330, cy + 215 * abre + 40 * (1 - abre)), (220, cy + 190 * abre + 40 * (1 - abre)), (120, cy + 90 + inc * .3)], 20)[1:]]
    if abre > .12:
        for off, a in ((0, 90),): trazo(im, sup[8:] + [0, -84 - 18 * abre], 2, 4, 15, rgb("#7a4231", 200))
        mas = Image.new("L", (SS, SS), 0); ImageDraw.Draw(mas).polygon([tuple(q) for q in np.r_[sup, inf]], fill=255); glob = Image.new("RGBA", (SS, SS), rgb("#f4efe9")); d = ImageDraw.Draw(glob)
        cx, cy2, rx, ry = 500, cy - 28 + 22 * enfado, 150, 150 * K * .93
        yy, xx = np.mgrid[0:SS, 0:SS]; e = np.hypot((xx - cx) / rx, (yy - cy2) / ry); A = np.array(glob).astype(float); ty = np.clip((yy - cy2 + ry) / (2 * ry), 0, 1)[..., None]
        iris = hx("#7a2f12") * 255 * (1 - ty) + hx("#f6a63a") * 255 * ty; iris = np.where((e > .60)[..., None] & (ty > .55), hx("#ffc861") * 255 * .55 + iris * .45, iris); A[..., :3] = np.where((e < 1)[..., None], iris, A[..., :3]); A[..., :3] = np.where(((e < 1.03) & (e > .87))[..., None], hx("#33130d") * 255, A[..., :3]); A[..., :3] = np.where((np.hypot((xx - cx) / 62, (yy - cy2) / (62 * K)) < 1)[..., None], hx("#1e0b0b") * 255, A[..., :3])
        glob = Image.fromarray(A.astype(np.uint8)); d = ImageDraw.Draw(glob, "RGBA")
        som = Image.new("RGBA", (SS, SS), (0, 0, 0, 0)); poli(som, np.r_[sup, (sup + [0, 96 * abre])[::-1]], rgb("#4a3550", 120)); glob = Image.alpha_composite(glob, som); d = ImageDraw.Draw(glob, "RGBA")
        d.ellipse([cx - 98, cy2 - 128, cx - 18, cy2 - 22], fill=(255, 255, 255, 255)); d.ellipse([cx + 42, cy2 + 66, cx + 84, cy2 + 122], fill=(255, 236, 200, 220)); im.paste(glob, (0, 0), mas)
        trazo(im, inf[6:62], 5, 3, 17, rgb("#4a211c", 255))
    trazo(im, sup, 20, 34, 74 if abre > .12 else 50, rgb("#1b1216")); 
    if abre > .12: poli(im, np.r_[bez([(800, cy - h * .86), (880, cy - h * .50), (955, cy - h * .30 - 20)], 20), bez([(955, cy - h * .30 - 20), (915, cy + 10), (868, cy + 34 * abre)], 20)], rgb("#1b1216"))
    return im
def ceja(tipo):
    im = lienzo("#14252e"); i = {0: 0, 1: 1}[tipo]; y0, y1, y2 = ((620, 430, 560), (830, 520, 350))[i]
    a = bez([(70, y0 - 115), (330, y1 - 190), (620, y1 - 210 + 40 * i), (965, y2)], 60); b = bez([(965, y2), (640, y1 + 10 + 40 * i), (330, y1 + 95), (95, y0 + 150)], 60); poli(im, np.r_[a, b], rgb("#14252e"))
    d = ImageDraw.Draw(im); X = lambda k: 640 + k
    d.polygon([(X(70), 0), (X(108), 0), (X(62), SS), (X(24), SS)], fill=rgb("#14252e", 0)); return im      # corte en la ceja
def boca(tipo):
    im = lienzo("#5a231f"); L = rgb("#4a1d1c")
    if tipo == 0: trazo(im, bez([(270, 440), (480, 500), (640, 478), (770, 400)], 50), 6, 14, 24, L); trazo(im, bez([(420, 640), (510, 668), (600, 636)], 20), 2, 2, 16, rgb("#9c5641", 170))
    elif tipo == 1:   # dientes apretados
        c = np.r_[bez([(200, 380), (420, 330), (620, 325), (830, 350)], 40), bez([(830, 350), (840, 560), (700, 640), (500, 640)], 30), bez([(500, 640), (300, 640), (190, 540), (200, 380)], 30)]; poli(im, c, rgb("#f3ede4")); trazo(im, bez([(215, 480), (420, 500), (620, 498), (825, 455)], 40), 5, 5, 12, L)
        for x in (330, 430, 530, 630, 730): ImageDraw.Draw(im).line([(x, 350), (x + 4, 625)], fill=rgb("#b79c92"), width=6)
        trazo(im, np.r_[c, c[:2]], 20, 20, 22, L)
    else:             # grito
        c = np.r_[bez([(250, 290), (420, 230), (600, 230), (780, 290)], 40), bez([(780, 290), (830, 620), (690, 860), (510, 860)], 40), bez([(510, 860), (340, 860), (200, 620), (250, 290)], 40)]; mas = Image.new("L", (SS, SS), 0); ImageDraw.Draw(mas).polygon([tuple(q) for q in c], fill=255)
        g = Image.new("RGBA", (SS, SS), rgb("#5c1518")); d = ImageDraw.Draw(g); d.ellipse([300, 640, 720, 1000], fill=rgb("#d0584e")); d.polygon([(200, 180), (840, 180), (800, 375), (500, 405), (230, 375)], fill=rgb("#f6f0e8")); d.polygon([(290, 900), (330, 790), (500, 820), (690, 790), (740, 900)], fill=rgb("#efe6dc")); im.paste(g, (0, 0), mas); trazo(im, np.r_[c, c[:2]], 20, 20, 24, L)
    return im
at = Image.new("RGBA", (1024, 1024), (26, 18, 22, 0))
for i, im in enumerate([ojo(1, 0), ojo(.86, 1), ojo(.45, .3), ojo(.04, 0)]): at.paste(im.resize((256, 256), Image.LANCZOS), (i * 256, 0))
for i, im in enumerate([ceja(0), ceja(1)]): at.paste(im.resize((256, 256), Image.LANCZOS), (i * 256, 256))
for i, im in enumerate([boca(0), boca(1), boca(2)]): at.paste(im.resize((256, 256), Image.LANCZOS), (i * 256, 512))
at.save(f"{AQUI}/datos/rostro.png")
pickle.dump(dict(V=V, F=F, uv=uv, N=NO, W=W, color=color, rostro=ro, huesos=D["huesos"]), open(f"{AQUI}/datos/heroe_pintado.pkl", "wb"))
