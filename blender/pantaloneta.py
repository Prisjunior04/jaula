"""Pantaloneta: simulación de tela en Blender sobre el cuerpo del juego.
La prenda se corta un 14 % más ancha que la cintura, queda sujeta a la pretina y cae sobre caderas y muslos: de ahí salen los pliegues.
Guarda, por vértice de la tela (partes 4 y 8 de la malla), el desplazamiento respecto a la forma de siempre y la sombra de los pliegues.

  uso: python pantaloneta.py mesh.json salida.bin [vista.png]
mesh.json = {P,R,I,T,H}: posiciones del cuerpo atlético, posiciones de referencia, triángulos, parte de cada vértice y vértices por mitad."""
import bpy, sys, json, numpy as np
from scipy.spatial import ConvexHull, cKDTree
m = json.load(open(sys.argv[1])); P = np.array(m['P']).reshape(-1, 3); Rf = np.array(m['R']).reshape(-1, 3); T = np.array(m['T']); I = np.array(m['I']).reshape(-1, 3)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
ids = np.where(T == 4)[0]; key = {}; w = np.zeros(len(P), int) - 1; U = []
for i in ids:
    k = tuple(np.round(Rf[i] * 5e3).astype(int))
    if k not in key: key[k] = len(U); U.append(i)
    w[i] = key[k]
U = np.array(U); X0 = P[U].copy(); F = [tuple(w[f]) for f in I[(T[I] == 4).all(1)]]; F = [f for f in F if len(set(f)) == 3]
# 1) punto de partida: sin hendiduras (contorno convexo por altura) y con vuelo hacia el ruedo
X = X0.copy(); y = X0[:, 1]
for h in np.arange(.78, 1.05, .01):
    q = np.abs(y - h) < .009
    if q.sum() < 12: continue
    c = X0[q][:, [0, 2]]; hu = c[ConvexHull(c).vertices]; o = hu.mean(0)
    for i in np.where(np.abs(y - h) <= .005)[0]:
        d = X0[i, [0, 2]] - o; r = np.linalg.norm(d); d = d / max(r, 1e-6); best = r
        for a, b in zip(hu, np.roll(hu, -1, 0)):
            e = b - a; den = d[0] * e[1] - d[1] * e[0]
            if abs(den) < 1e-9: continue
            t = ((a - o)[0] * e[1] - (a - o)[1] * e[0]) / den; u = ((a - o)[0] * d[1] - (a - o)[1] * d[0]) / den
            if t > 0 and -.01 <= u <= 1.01: best = max(best, t)
        k = ss(.79, .845, y[i]) * (1 - ss(1.0, 1.02, y[i])); X[i, [0, 2]] = o + d * (r + (best - r) * k)
sg = np.sign(X0[:, 0]); cx = sg * .125; low = 1 - ss(.70, .92, y); X[:, 0] += (X[:, 0] - cx) * .13 * low * (np.abs(X0[:, 0]) > .012); X[:, 2] += (X[:, 2] - .0) * .13 * low
E_ = np.array([(f[a], f[b]) for f in F for a, b in ((0, 1), (1, 2), (2, 0))]); E_ = np.concatenate([E_, E_[:, ::-1]]); dg = np.bincount(E_[:, 0], minlength=len(X)).clip(1); fijo = y > 1.012
for _ in range(14):
    A = np.stack([np.bincount(E_[:, 0], X[E_[:, 1], c], len(X)) for c in range(3)], 1) / dg[:, None]; X = np.where((fijo | (y < .645))[:, None], X, X + (A - X) * .5)
# 2) patrón: la tela en reposo es más ancha que la pretina (frunce) y un poco más larga
Z = X.copy(); g = 1 + .16 * (1 - ss(.99, 1.012, y)); Z[:, 0] *= g; Z[:, 2] *= g; Z[:, 1] = 1.012 + (Z[:, 1] - 1.012) * (1 + .02 * (y < 1.012))
rng = np.random.default_rng(4); X += rng.normal(0, .0007, X.shape) * (~fijo)[:, None]
bl = lambda A: [(a, -c, b) for a, b, c in A]; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def ob(n, V, F):
    me = bpy.data.meshes.new(n); me.from_pydata(bl(V), [], F); o = bpy.data.objects.new(n, me); sc.collection.objects.link(o); return o
B = P.copy(); fb = I[(T[I] == 0).all(1)]; fb = fb[(P[fb][:, :, 1] < 1.12).all(1) & (np.abs(P[fb][:, :, 0]) < .3).all(1)]; us = np.unique(fb); mp = np.zeros(len(P), int); mp[us] = np.arange(len(us))
cu = ob('cuerpo', B[us], [tuple(mp[f]) for f in fb]); co = cu.modifiers.new('c', 'COLLISION'); cu.collision.thickness_outer = .004; cu.collision.cloth_friction = 6
o = ob('tela', X, F); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='patron')
for i, v in enumerate(bl(Z)): k.data[i].co = v
vg = o.vertex_groups.new(name='pin'); pin = ss(.985, 1.012, y)
for i in range(len(X)):
    if pin[i] > 0: vg.add([i], float(pin[i]), 'REPLACE')
c = o.modifiers.new('t', 'CLOTH'); s = c.settings; s.quality = 7; s.mass = .22; s.tension_stiffness = s.compression_stiffness = 22; s.shear_stiffness = 9; s.bending_stiffness = .9; s.air_damping = 2.2; s.tension_damping = s.compression_damping = 8; s.vertex_group_mass = 'pin'; s.rest_shape_key = k; c.collision_settings.distance_min = .004; c.collision_settings.collision_quality = 3
c.point_cache.frame_start = 1; c.point_cache.frame_end = 70
for f in range(1, 71): sc.frame_set(f)
e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); Y = np.array([(v.co[0], v.co[2], -v.co[1]) for v in e.data.vertices])
A = np.stack([np.bincount(E_[:, 0], Y[E_[:, 1], c_], len(Y)) for c_ in range(3)], 1) / dg[:, None]; Y = Y + (A - Y) * .25; mal = (np.linalg.norm(Y - X0, axis=1) > .12) | (np.bincount(E_[:, 0], minlength=len(X)) < 2); Y[mal] = X0[mal]
# entrepierna y ruedo: sin arrugas sueltas ni escalones (se alisa el desplazamiento, no la forma)
wk = np.clip(np.maximum(ss(.085, .035, np.abs(X0[:, 0])) * ss(.86, .80, y), .8 * ss(.675, .645, y)), 0, 1); Dd = Y - X0
for _ in range(60):
    A = np.stack([np.bincount(E_[:, 0], Dd[E_[:, 1], c_], len(Y)) for c_ in range(3)], 1) / dg[:, None]; Dd = Dd + (A - Dd) * (.6 * wk)[:, None]
Y = X0 + Dd
print('tela', len(Y), 'despl', np.abs(Y - X0).max(), np.linalg.norm(Y - X0, axis=1).mean(), 'ruedo', Y[y < .65][:, 1].min(), Y[y < .65][:, 1].max())
# sombra de los pliegues: concavidad a dos escalas
N = np.zeros_like(Y); FA = np.array(F); n = np.cross(Y[FA[:, 1]] - Y[FA[:, 0]], Y[FA[:, 2]] - Y[FA[:, 0]])
for a in range(3): np.add.at(N, FA[:, a], n)
N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12; S = Y.copy(); cav = 0
for q in range(1, 13):
    S = np.stack([np.bincount(E_[:, 0], S[E_[:, 1], c_], len(S)) for c_ in range(3)], 1) / dg[:, None]
    if q in (4, 12): cav = cav + np.einsum('ij,ij->i', S - Y, N) / (.0022 if q == 4 else .006)
cav = np.clip(cav * .5, -1, 1)
D = np.zeros((len(P), 4)); D[ids, :3] = (Y - X0)[w[ids]]; D[ids, 3] = cav[w[ids]]
i8 = np.where(T == 8)[0]; bo = np.where(y < .76)[0]; tr = cKDTree(X0[bo]); ds, nn = tr.query(P[i8], 4); wt = 1 / (ds + .002); wt /= wt.sum(1, keepdims=True); D[i8, :3] = np.einsum('ij,ijk->ik', wt, (Y - X0)[bo][nn])
D[i8, :3] -= .0035 * np.einsum('ij,ijk->ik', wt, (N * [1, 0, 1])[bo][nn])      # el forro queda siempre por dentro
sel = np.where((T == 4) | (T == 8))[0]; q = np.concatenate([np.clip(np.round(D[sel, :3] / .08 * 127), -127, 127), np.round(D[sel, 3:] * 127)], 1).astype(np.int8); open(sys.argv[2], 'wb').write(q.T.tobytes()); print(len(sel), 'vertices', q.nbytes, 'bytes')
if len(sys.argv) > 3:
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.render.resolution_x = 1000; sc.render.resolution_y = 500; sc.render.filepath = sys.argv[3]; from mathutils import Vector
    o.modifiers.clear(); o.shape_key_clear(); 
    for i, v in enumerate(bl(Y)): o.data.vertices[i].co = v
    o2 = o.copy(); o2.location.x = .7; o2.rotation_euler.z = 3.14159; sc.collection.objects.link(o2); c2 = cu.copy(); c2.location.x = .7; c2.rotation_euler.z = 3.14159; sc.collection.objects.link(c2)
    for p in o.data.polygons: p.use_smooth = True
    for nme, col, x in (('a', (.8, .1, .1, 1), o), ('b', (.6, .4, .3, 1), cu)): mt = bpy.data.materials.new(nme); mt.use_nodes = True; mt.node_tree.nodes[0].inputs[0].default_value = col; x.data.materials.append(mt)
    w_ = bpy.data.worlds.new('w'); sc.world = w_; w_.use_nodes = True; w_.node_tree.nodes['Background'].inputs[1].default_value = .4
    l = bpy.data.lights.new('l', 'SUN'); l.energy = 3; lo = bpy.data.objects.new('l', l); lo.rotation_euler = (.7, .4, 0); sc.collection.objects.link(lo); ca = bpy.data.cameras.new('c'); ca.type = 'ORTHO'; ca.ortho_scale = 1.35; cb = bpy.data.objects.new('c', ca); cb.location = (.35, -3, .85); cb.rotation_euler = (1.5708, 0, 0); sc.collection.objects.link(cb); sc.camera = cb; bpy.ops.render.render(write_still=True)
