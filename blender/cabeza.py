"""Cabeza realista del peleador, hecha en Blender (pip install bpy).

  python cabeza.py <carpeta MakeHuman> <malla.json del juego> <carpeta de salida>

Parte de la malla base y las formas CC0 de MakeHuman, le da rasgos de boxeador, la esculpe,
le pone ojos y pestañas propios, la une al cuello del peleador y calcula la oclusión.
Salida: cabeza.blend (para retocar) y cabeza.json (lo que empaqueta el juego).
"""
import bpy, sys, json, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
MH, MALLA, OUT = sys.argv[1:4]
rng = np.random.default_rng(4)
FORMAS = {  # forma de MakeHuman: cantidad
 'caucasian': .5, 'african': .3, 'asian': .2, 'musc': .8,
 'head-square': .38, 'head-fat-decr': .25, 'chin-bones-incr': .55, 'chin-width-incr': .35, 'chin-prominent-incr': .30, 'chin-cleft-incr': .25,
 'l-cheek-bones-incr': .55, 'r-cheek-bones-incr': .50, 'l-cheek-volume-decr': .55, 'r-cheek-volume-decr': .60, 'l-cheek-inner-decr': .2, 'r-cheek-inner-decr': .2,
 'nose-hump-incr': .35, 'nose-width1-incr': .35, 'nose-width2-incr': .45, 'nose-volume-incr': .20, 'nose-flaring-incr': .25,
 'mouth-lowerlip-volume-incr': .15, 'mouth-laugh-lines-in': .35, 'mouth-angles-down': .20,
 'l-eye-bag-incr': .35, 'r-eye-bag-incr': .40, 'l-eye-eyefold-down': .45, 'r-eye-eyefold-down': .50, 'l-eye-height2-decr': .25, 'r-eye-height2-decr': .32,
 'eyebrows-trans-down': .25, 'eyebrows-trans-forward': .18, 'forehead-nubian-decr': .10, 'forehead-scale-vert-decr': .08,
 'l-ear-scale-decr': .25, 'r-ear-scale-decr': .20, 'l-ear-wing-decr': .55, 'r-ear-wing-decr': .50}
# formas que cada peleador mezcla en el juego (el orden es el de cabOf): así ninguno repite cara
VAR = [
 ('africano', {'african': .7, 'caucasian': -.5, 'asian': -.2, 'nose-width3-incr': .25}),
 ('asiatico', {'asian': .8, 'caucasian': -.5, 'african': -.3}),
 ('europeo', {'caucasian': .5, 'african': -.3, 'asian': -.2, 'nose-greek-incr': .2}),
 ('edad', {'caucasian-male-old': .7, 'caucasian': -.7, 'mouth-laugh-lines-in': .4, 'l-eye-bag-incr': .4, 'r-eye-bag-incr': .4}),
 ('grasa', {'head-fat-incr': .65, 'l-cheek-volume-incr': .7, 'r-cheek-volume-incr': .7, 'neck-double-incr': .5}),
 ('ceja', {'eyebrows-trans-forward': .5, 'eyebrows-trans-down': .35}),
 ('pomulo', {'l-cheek-bones-incr': .7, 'r-cheek-bones-incr': .7}),
 ('mejilla', {'l-cheek-volume-decr': .6, 'r-cheek-volume-decr': .6, 'l-cheek-inner-decr': .4, 'r-cheek-inner-decr': .4}),
 ('mandibula', {'head-square': .55, 'chin-bones-incr': .5, 'chin-width-incr': .45}),
 ('menton', {'chin-prominent-incr': .5, 'chin-height-incr': .5, 'chin-cleft-incr': .3}),
 ('narizancha', {'nose-width1-incr': .4, 'nose-width2-incr': .55, 'nose-width3-incr': .6, 'nose-flaring-incr': .4}),
 ('puente', {'nose-hump-incr': .7, 'nose-greek-incr': .3, 'nose-point-down': .35}),
 ('labios', {'mouth-lowerlip-volume-incr': .6, 'mouth-upperlip-volume-incr': .6, 'mouth-lowerlip-height-incr': .35, 'mouth-upperlip-height-incr': .35}),
 ('parpadeo', {'eye-left-closure': 1.0, 'eye-right-closure': 1.0}),
 ('esfuerzo', {'mouth-retraction': .45, 'mouth-compression': .35, 'eyebrows-left-down': .7, 'eyebrows-right-down': .7, 'nose-left-elevation': .5, 'nose-right-elevation': .5, 'nose-compression': .4})]
S = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a), 0, 1))
G = lambda x, w: np.exp(-(x/w)**2)

# ---- 1. base + formas
V = []; caras = []; ojos = {'l': set(), 'r': set()}; g = ''
for l in open(f'{MH}/base.obj'):
    if l[:2] == 'v ': V.append([float(x) for x in l.split()[1:4]])
    elif l[:2] == 'g ': g = l.split()[1]
    elif l[:2] == 'f ':
        f = [int(x.split('/')[0])-1 for x in l.split()[1:]]
        if g == 'body': caras.append(f)
        elif g in ('helper-l-eye', 'helper-r-eye'): ojos[g[7]].update(f)
V0 = np.array(V); V = V0.copy()
for n, w in FORMAS.items():
    for l in open(f'{MH}/{n}.target'):
        if l[0] != '#' and l.strip():
            a = l.split(); V[int(a[0])] += w*np.array([float(x) for x in a[1:4]])
c0 = {k: V[sorted(v)].mean(0) for k, v in ojos.items()}; ey = (c0['l'][1]+c0['r'][1])/2
K = .0975; OJY = 1.6885
T = lambda p: np.stack([p[:, 0]*K, OJY+(p[:, 1]-ey)*K, p[:, 2]*K-.0605], 1)
ref = V0 + 0
for n in ('caucasian', 'african', 'asian', 'musc'):
    for l in open(f'{MH}/{n}.target'):
        if l[0] != '#' and l.strip(): a = l.split(); ref[int(a[0])] += FORMAS[n]*np.array([float(x) for x in a[1:4]])
P = T(V)
caras = [f for f in caras if ref[f][:, 1].min() > 5.9 and abs(ref[f][:, 0]).max() < 1.25]
us = np.unique(np.concatenate(caras)); ix = {a: i for i, a in enumerate(us)}
# puntos de referencia en la línea media (altura en la base -> altura en el espacio de color del juego)
med = [i for i in us if abs(ref[i, 0]) < .01]
def lm(y, z0): return P[min(med, key=lambda i: abs(ref[i, 1]-y)+3*max(0, z0-ref[i, 2])), 1]
marcas = [(lm(6.97, 1.1), 1.567), (lm(7.33, 1.55), 1.6195), (lm(7.455, 1.5), 1.632), (lm(7.56, 1.58), 1.6425), (lm(7.66, 1.55), 1.6565), (OJY, 1.694), (lm(8.42, 1.5), 1.7165), (lm(9.256, 0), 1.787)]

# ---- 2. Blender: subdivisión
bpy.ops.wm.read_factory_settings(use_empty=True)
def malla(n, v, f):
    m = bpy.data.meshes.new(n); m.from_pydata([(x, -z, y) for x, y, z in v], [], f); m.update()
    o = bpy.data.objects.new(n, m); bpy.context.scene.collection.objects.link(o); return o
o = malla('cabeza', P[us], [[ix[i] for i in f] for f in caras])
sub = o.modifiers.new('sub', 'SUBSURF'); sub.levels = sub.render_levels = 1; sub.boundary_smooth = 'PRESERVE_CORNERS'
dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
o.modifiers.clear(); o.data = me
def leer(me):
    a = np.empty(len(me.vertices)*3); me.vertices.foreach_get('co', a); a = a.reshape(-1, 3); return np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
def normales(me):
    a = np.empty(len(me.vertices)*3); me.vertices.foreach_get('normal', a); a = a.reshape(-1, 3); return np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
def poner(me, v): me.vertices.foreach_set('co', np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).ravel()); me.update()
p = leer(me); n = normales(me); p0 = p.copy()
def objetivo(n):
    a = np.zeros_like(V)
    for l in open(f'{MH}/{n}.target'):
        if l[0] != '#' and l.strip(): q = l.split(); a[int(q[0])] = [float(x) for x in q[1:4]]
    return a
dV = []; dO = []
for nom, w in VAR:
    v = sum(k*objetivo(t) for t, k in w.items())
    if len(dO) < 4: v = v-(v[sorted(ojos['l'])].mean(0)+v[sorted(ojos['r'])].mean(0))/2   # origen y edad cambian la estatura: se quita
    dO.append({k: (v[sorted(ojos[k])]*K).mean(0) for k in 'lr'})
    t = malla('t', P[us]+v[us]*K, [[ix[i] for i in f] for f in caras]); q = t.modifiers.new('sub', 'SUBSURF'); q.levels = q.render_levels = 1; q.boundary_smooth = 'PRESERVE_CORNERS'
    m2 = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); dV.append(leer(m2)-p0); bpy.data.objects.remove(t)

# ---- 3. escultura: coordenadas de rasgos (r) para situar cada pliegue
yr = np.array([a for a, _ in marcas]); yg = np.array([b for _, b in marcas])
def aRasgo(p):
    y = np.interp(p[:, 1], yr, yg); lo = p[:, 1] < yr[0]; hi = p[:, 1] > yr[-1]
    y[lo] = p[lo, 1]+(yg[0]-yr[0]); y[hi] = p[hi, 1]+(yg[-1]-yr[-1]); return np.stack([p[:, 0], y, p[:, 2]], 1)
r = aRasgo(p); X = r[:, 0]; ax = abs(X); y = r[:, 1]; z = r[:, 2]; F = S(.02, .055, z); lado = np.where(X > 0, 1., .8)
seg = lambda a, b: np.hypot(ax-a[0]-(t := np.clip(((ax-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))/((b[0]-a[0])**2+(b[1]-a[1])**2), 0, 1))*(b[0]-a[0]), y-a[1]-t*(b[1]-a[1]))
d = np.zeros(len(p))
d += .0010*G(ax-.030, .020)*G(y-1.7185, .0085)*F                                   # arco de la ceja
d -= .0016*G(ax-.0075, .0022)*G(y-1.717, .009)*F*lado                              # entrecejo
d -= .0013*G(seg((.0175, 1.664), (.0325, 1.634)), .0032)*F*lado                    # surco nasolabial
d += .0012*G(seg((.0235, 1.664), (.039, 1.636)), .0055)*F
d -= .0010*G(seg((.029, 1.626), (.031, 1.606)), .0035)*F                           # comisura a mentón
for k, a in ((1.742, .8), (1.7525, 1.), (1.762, .7)): d -= .00055*a*G(y-k-.0035*np.cos(X*55+k*900)-.0012*np.sin(X*170+k*300), .0016)*S(.052, .030, ax)*F   # frente
d -= .0026*G(ax-.066, .012)*G(y-1.726, .016)*S(.0, .03, z)                         # sien hundida
d += .0030*G(ax-.060, .013)*G(y-1.613, .018)*S(.035, .005, z)*S(-.035, -.01, z)    # masetero
d += .0014*G(X-.008, .011)*G(y-1.600, .010)*F+.0014*G(X+.008, .011)*G(y-1.600, .010)*F
for a, b in (((.049, 1.695), (.060, 1.699)), ((.049, 1.690), (.060, 1.687))): d -= .0006*G(seg(a, b), .0016)*F     # patas de gallo
q = p + n*d[:, None]
q[:, 0] += .0017*G(X, .016)*G(y-1.677, .013)*S(.075, .095, z) - .0010*G(X, .016)*G(y-1.660, .008)*S(.085, .1, z)   # nariz algo torcida
q[:, 1] += .0008*np.sign(X)*G(ax-.031, .02)*G(y-1.717, .014)*F                     # asimetría leve de cejas y boca
q[:, 1] -= .0006*np.sign(X)*G(ax-.022, .010)*G(y-1.632, .012)*F
p = q

# ---- 4. unión con el cuello del juego
J = json.load(open(MALLA)); bP = np.array(J['P']).reshape(-1, 3); bR = np.array(J['RP']).reshape(-1, 3); bN = np.array(J['N']).reshape(-1, 3); bA = np.array(J['AO']); bI = np.array(J['IDX']).reshape(-1, 3)
corte = lambda y, z: y-(1.553-.45*z)
cu = bI[((bP[bI][:, :, 1] > 1.44) & (bP[bI][:, :, 1] < 1.66) & (abs(bP[bI][:, :, 0]) < .13) & (bA[bI] < 1.5)).all(1)]
arb = BVHTree.FromPolygons(bP.tolist(), cu.tolist())
f = corte(p[:, 1], p[:, 2]); bl = 1-S(.008, .046, f); idx = np.zeros(len(p), int); r = aRasgo(p); cn = np.zeros((len(p), 3)); ca = np.ones(len(p))
for i in np.nonzero(bl > 0)[0]:
    h, nn, t, _ = arb.find_nearest(Vector(p[i])); a, b, c = cu[t]; M = np.stack([bP[a], bP[b], bP[c]], 1); h = np.array(h)
    w = np.linalg.lstsq(np.vstack([M, [1, 1, 1]]), np.append(h, 1), rcond=None)[0]; w = np.clip(w, 0, 1); w /= w.sum(); tri = np.array([a, b, c]); k = bl[i]
    idx[i] = tri[w.argmax()]; p[i] = p[i]*(1-k)+h*k; r[i] = r[i]*(1-k)+(w@bR[tri])*k; cn[i] = w@bN[tri]; ca[i] = w@bA[tri]
poner(me, p); n = normales(me); f = corte(p[:, 1], p[:, 2])

# ---- 5. ojos: globo con córnea, mirada al frente. En R van las coordenadas del iris (z = 9 marca "ojo")
piezas = []
def esfera(c, R, nu=28, nv=14):
    v = []; rr = []; fs = []
    for j in range(nv+1):
        a = (j/nv)**1.35*np.pi*.62; s, k = np.sin(a), np.cos(a); b = .0009*np.exp(-(R*a/.0050)**2)
        for i in range(nu): t = 2*np.pi*i/nu; v.append([c[0]+(R+b)*s*np.cos(t), c[1]+(R+b)*s*np.sin(t), c[2]+(R+b)*k]); rr.append([R*a*np.cos(t), R*a*np.sin(t), 9.])
    for j in range(nv):
        for i in range(nu): A, B = j*nu+i, j*nu+(i+1) % nu; fs += [[A, A+nu, B+nu], [A, B+nu, B]]
    v = np.array(v); m = v-c; return v, np.array(rr), m/np.linalg.norm(m, axis=1)[:, None], fs
cen = {}
for k in 'lr':
    e = T(V[sorted(ojos[k])]); c = e.mean(0); R = np.ptp(e[:, 0])/2; cen[k] = (c, R); piezas.append(esfera(c, R))
me.calc_loop_triangles(); tr = np.empty(len(me.loop_triangles)*3, int); me.loop_triangles.foreach_get('vertices', tr); tr = tr.reshape(-1, 3)
tr = tr[f[tr].max(1) > -.012]

# ---- 6. pestañas: hebras finas sobre el borde del párpado
borde = np.zeros(len(p))
aris = {}
for a, b, c in tr:
    for e in ((a, b), (b, c), (c, a)): aris.setdefault(tuple(sorted(e)), 0)
E_ = np.array(list(aris)); Lv, Lr, Ln, Lf, Li = [], [], [], [], []
for k in 'lr':
    c, R = cen[k]; ds = np.linalg.norm(p-c, axis=1); piel = (ds < R*1.35) & (p[:, 2] > c[2]+R*.2)
    ang = np.arctan2(p[:, 1]-c[1], p[:, 0]-c[0])
    # borde: primer punto de piel visto desde el centro hacia fuera en cada dirección; las hebras nacen de la curva, no de los vértices
    pts = {}
    for t in np.linspace(0, 2*np.pi, 190, endpoint=False):
        s = np.nonzero(piel & (abs((ang-t+np.pi) % (2*np.pi)-np.pi) < .16) & (ds < R*1.16))[0]
        if len(s): i = s[np.hypot(p[s, 0]-c[0], p[s, 1]-c[1]).argmin()]; borde[i] = 1; pts[i] = ang[i]
    ii = np.array(sorted(pts, key=pts.get)); aa = ang[ii]
    for t in np.linspace(.12, np.pi-.12, 110):
        t += rng.normal(0, .012); b0 = np.array([np.interp(t, aa, p[ii, j], period=2*np.pi) for j in range(3)]); sup = True
        L = .0056*(.75+.35*np.sin(t))*rng.uniform(.75, 1.12); b = b0+np.array([np.cos(t), np.sin(t), 0])*.0002+[0, 0, .0004]
        side = np.cos(t)*.8+rng.normal(0, .07); up = (1 if sup else -1); m = b+np.array([side*L*.35, up*L*.12, L*.62]); q_ = b+np.array([side*L*.62, up*L*.42, L*.88]); w = .00013
        j = len(Lv); Lv += [b-[w, 0, 0], b+[w, 0, 0], m-[w*.7, 0, 0], m+[w*.7, 0, 0], q_]; Lr += [[0, 0, 12.]]*5; Li += [int(np.argmin(np.linalg.norm(p-b0, axis=1)))]*5; Ln += [[0, .5*up, .86]]*5; Lf += [[j, j+1, j+3], [j, j+3, j+2], [j+2, j+3, j+4]]
# suaviza la marca del borde del párpado
for _ in range(1):
    b2 = borde.copy(); np.maximum.at(b2, E_[:, 0], borde[E_[:, 1]]*.45); np.maximum.at(b2, E_[:, 1], borde[E_[:, 0]]*.45); borde = b2

# ---- 7. oclusión con rayos
vt = p.tolist(); ft = tr.tolist()
for v, rr, nn, fs in piezas: j = len(vt); vt += v.tolist(); ft += [[a+j for a in t] for t in fs]
arb = BVHTree.FromPolygons(vt, ft); u = rng.normal(size=(56, 3)); u /= np.linalg.norm(u, axis=1)[:, None]
def oclu(p, n, D=.055):
    o_ = np.ones(len(p))
    for i in range(len(p)):
        w = u+n[i]*1.02; w /= np.linalg.norm(w, axis=1)[:, None]; b = Vector(p[i]+n[i]*.0005); s = 0
        for k in w:
            h = arb.ray_cast(b, Vector(k), D)[3]
            if h is not None: s += 1-(h/D)**.5*.6
        o_[i] = 1-s/len(u)
    return o_
usa = np.unique(tr); ao = np.ones(len(p)); ao[usa] = oclu(p[usa], n[usa])
A2 = ao.copy(); c_ = np.ones(len(p)); np.add.at(A2, E_[:, 0], ao[E_[:, 1]]); np.add.at(A2, E_[:, 1], ao[E_[:, 0]]); np.add.at(c_, E_[:, 0], 1); np.add.at(c_, E_[:, 1], 1); ao = .4*ao+.6*A2/c_
kn = 1-S(.004, .044, f); kn[idx == 0] = 0; n = n*(1-kn[:, None])+cn*kn[:, None]; n /= np.linalg.norm(n, axis=1)[:, None]+1e-9; ao = ao*(1-kn)+np.minimum(ca, 1)*kn
# ---- 8. une las piezas y guarda
re = np.full(len(p), -1); re[usa] = np.arange(len(usa))
Pp = [p[usa]]; Rr = [r[usa]]; Nn = [n[usa]]; Aa = [ao[usa]]; Ff = [re[tr]]; Kk = [kn[usa]]; Ii = [idx[usa]]; Bb = [borde[usa]]; tot = len(usa)
for v, rr, nn, fs in piezas: Pp.append(v); Rr.append(rr); Nn.append(nn); Aa.append(oclu(v, nn, .02)); Ff.append(np.array(fs)+tot); tot += len(v); Kk.append(np.zeros(len(v))); Ii.append(np.zeros(len(v), int)); Bb.append(np.zeros(len(v)))
Pp.append(np.array(Lv)); Rr.append(np.array(Lr)); L_ = np.array(Ln); Nn.append(L_/np.linalg.norm(L_, axis=1)[:, None]); Aa.append(np.ones(len(Lv))); Ff.append(np.array(Lf)+tot); Kk.append(np.zeros(len(Lv))); Ii.append(re[Li]); Bb.append(np.zeros(len(Lv)))
C = lambda a: np.concatenate(a)
for i in range(len(VAR)):
    d_ = dV[i]*(1-bl)[:, None]; dV[i] = np.concatenate([d_[usa]]+[np.tile(dO[i][k], (len(v[0]), 1)) for k, v in zip('lr', piezas)]+[d_[Li]])
json.dump(dict(base=P.tolist(), P=C(Pp).tolist(), R=C(Rr).tolist(), N=C(Nn).tolist(), A=C(Aa).tolist(), F=C(Ff).tolist(), K=C(Kk).tolist(), I=C(Ii).tolist(), B=C(Bb).tolist(), marcas=marcas, V=[d.tolist() for d in dV], formas=[a for a, _ in VAR]), open(f'{OUT}/cabeza.json', 'w'))
for i, (v, rr, nn, fs) in enumerate(piezas): malla('ojo_'+'lr'[i], v, fs)
malla('pestañas', Lv, Lf); bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/cabeza.blend', compress=True)
print('vértices', len(C(Pp)), 'triángulos', len(C(Ff)), 'pestañas', len(Lf)//3, 'marcas', [(round(a, 4), b) for a, b in marcas], 'ojos', cen)
