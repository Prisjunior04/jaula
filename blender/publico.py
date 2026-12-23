"""Público de las gradas: personas reales hechas en Blender (malla base libre CC0 de MakeHuman), vestidas, peinadas y posadas.
Se renderiza una lámina de 8 personas x 8 gestos en cuatro planos de grises: sombra, tela, piel y silueta. El juego tiñe tela, piel y
pelo por persona, así que 8 cuerpos dan cientos de espectadores distintos y cada uno cuesta lo mismo que antes: un rectángulo.

  uso: python publico.py <makehuman/data> <carpeta de salida> [persona ...]
Gestos (columnas): 0 quieto · 1 brazos cruzados · 2 y 3 aplauso abierto y cerrado · 4 brazos arriba · 5 puño al cielo · 6 manos a la cabeza · 7 reclama
"""
import bpy, sys, os, json, math, numpy as np
from mathutils import Matrix, Vector, noise
MH, OUT = sys.argv[1:3]; ONLY = [int(a) for a in sys.argv[3:]]
CW, CH = 160, 218                    # celda; cubre 0.62*[-.70,.70] m de ancho y 0.62*[-.6,1.3] m de alto
R = math.radians; rng = np.random.default_rng(7)
V, F, G, g = [], [], {}, None
for l in open(MH + '/3dobjs/base.obj'):
    q = l.split()
    if not q: continue
    if q[0] == 'v': V.append([float(x) for x in q[1:4]])
    elif q[0] == 'g': g = q[1]
    elif q[0] == 'f':
        f = [int(x.split('/')[0]) - 1 for x in q[1:]]; G.setdefault(g, []).append(f)
V = np.array(V); n0 = len(V)
SK = json.load(open(MH + '/rigs/default.mhskel')); WE = json.load(open(MH + '/rigs/default_weights.mhw'))['weights']
BN = []
def add(b):
    if b in BN: return
    p = SK['bones'][b]['parent']
    if p: add(p)
    BN.append(b)
for b in SK['bones']: add(b)
BI = {b: i for i, b in enumerate(BN)}; PA = [BI[SK['bones'][b]['parent']] if SK['bones'][b]['parent'] else -1 for b in BN]
W = np.zeros((n0, len(BN)), np.float32)
for b, l in WE.items():
    for i, w in l: W[i, BI[b]] = w
W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
def tg(n):
    a = np.zeros((n0, 3))
    for l in open(f'{MH}/targets/{n}.target'):
        if l[0] != '#' and l.strip(): q = l.split(); a[int(q[0])] = [float(x) for x in q[1:4]]
    return a
M_ = 'macrodetails/'
def cuerpo(sex, age, mus, wei, eth):
    P = V + tg(f'{M_}{eth}-{sex}-{age}')
    for (m, km) in mus.items():
        for (w, kw) in wei.items(): P = P + km * kw * tg(f'{M_}universal-{sex}-{age}-{m}muscle-{w}weight')
    return P
A_, X_, N_ = 'average', 'max', 'min'
# sexo, edad, músculo, peso, origen, pelo, ropa, extra
CAST = [
 ('male', 'young', {A_: 1}, {A_: 1}, 'caucasian', 'corto', 'camiseta', ''),
 ('male', 'young', {X_: .4, A_: .6}, {A_: .8, X_: .2}, 'african', 'rapado', 'saco', 'barba'),
 ('female', 'young', {A_: 1}, {A_: 1}, 'caucasian', 'largo', 'camiseta', ''),
 ('male', 'old', {A_: 1}, {A_: .5, X_: .5}, 'caucasian', 'calvo', 'polo', 'lentes'),
 ('female', 'young', {A_: 1}, {A_: .8, N_: .2}, 'african', 'rizado', 'chaqueta', ''),
 ('male', 'young', {A_: .7, N_: .3}, {X_: .7, A_: .3}, 'asian', 'gorra', 'sudadera', 'barba'),
 ('female', 'old', {A_: 1}, {A_: .6, X_: .4}, 'asian', 'corto', 'saco', ''),
 ('male', 'young', {A_: 1}, {A_: .6, N_: .4}, 'asian', 'medio', 'rayas', '')]
nor = lambda v: v / max(1e-9, np.linalg.norm(v))
def rot(ax, a):
    ax = nor(np.asarray(ax, float)); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K
fr = lambda d, h: (lambda d, h: np.stack([d, h, np.cross(d, h)], 1))(nor(d), nor(h - nor(d) * (h @ nor(d))))
# brazos: muñeca (x hacia afuera desde el centro, y desde el hombro, z adelante; en largos de brazo), hacia dónde apunta el codo, giro de la palma, puño
P_ = lambda w, c, t=0, k=.35, el=0: dict(w=w, c=c, t=t, k=k, el=el)
def poses(i):
    s = (i * .37) % 1; j = lambda a: (((i * 7919 + int(abs(a) * 1000) * 31) % 100) / 100 - .5) * abs(a) * .25
    m = lambda d: {**d, 'w': tuple(x + j(x + .2) for x in d['w'])}
    return [
     dict(L=m(P_((.16, -.80, .42), (1, -.6, -.4), 40)), R=m(P_((.02, -.84, .44), (1, -.6, -.4), 40)), hd=(R(4), R(-6 + 14 * s), 0), jw=0, ln=R(5)),
     dict(L=m(P_((-.20, -.52, .40), (1, -.9, .2), 70, .6)), R=m(P_((-.22, -.44, .46), (1, -.9, .2), 70, .6)), hd=(R(2), R(10 - 16 * s), R(4)), jw=0, ln=0),
     dict(L=m(P_((.20, -.10, .50), (.9, -1, .1), 30, .1)), R=m(P_((.20, -.10, .50), (.9, -1, .1), 30, .1)), hd=(R(-2), R(6 * s), 0), jw=R(6), ln=0),
     dict(L=m(P_((.05, -.10, .52), (.9, -1, .1), 30, .1)), R=m(P_((.05, -.13, .52), (.9, -1, .1), 30, .1)), hd=(R(-2), R(6 * s), 0), jw=R(6), ln=0),
     dict(L=m(P_((.60, .72, .14), (1, -.2, .2), -20, 1.3, 24)), R=m(P_((.56, .78, .12), (1, -.2, .2), -20, 1.3, 24)), hd=(R(-12), R(-6 + 10 * s), 0), jw=R(20), ln=R(-4)),
     dict(L=m(P_((.46, .82, .20), (1, -.1, .3), -20, 1.3, 26)), R=m(P_((.26, -.50, .52), (1, -.8, -.4), 30, 1)), hd=(R(-10), R(8), R(-3)), jw=R(18), ln=R(-3)),
     dict(L=m(P_((.12, .33, .16), (1, .05, .35), 100, .5, 12)), R=m(P_((.12, .33, .16), (1, .05, .35), 100, .5, 12)), hd=(R(8), 0, 0), jw=R(16), ln=R(4)),
     dict(L=m(P_((.42, .30, .52), (.8, -1, .1), -60, .2, 8)), R=m(P_((.40, -.12, .60), (1, -.8, .1), -80, .2)), hd=(R(-4), R(-10 + 14 * s), R(5)), jw=R(15), ln=R(8))]
def posa(P, po):
    J = {}
    jp = lambda n: P[SK['joints'][n]].mean(0)
    hd = np.array([jp(SK['bones'][b]['head']) for b in BN]); tl = np.array([jp(SK['bones'][b]['tail']) for b in BN])
    GR = [None] * len(BN); GT = [None] * len(BN); LR = {}; AB = {}
    LR['spine03'] = rot([1, 0, 0], po['ln']); a, b, c = po['hd']; H = rot([0, 1, 0], b) @ rot([1, 0, 0], a) @ rot([0, 0, 1], c)
    LR['neck01'] = rot([1, 0, 0], a * .4) @ rot([0, 1, 0], b * .4); LR['head'] = H; LR['jaw'] = rot([1, 0, 0], po['jw'])
    def fk():
        for i, b in enumerate(BN):
            p = PA[i]; Rp, Tp = (GR[p], GT[p]) if p >= 0 else (np.eye(3), np.zeros(3)); h = Rp @ hd[i] + Tp
            GR[i] = AB[b] if b in AB else Rp @ LR.get(b, np.eye(3)); GT[i] = h - GR[i] @ hd[i]
    at = lambda b, x: GR[BI[b]] @ x + GT[BI[b]]
    for s, sg in (('L', 1), ('R', -1)): LR['clavicle.' + s] = rot([0, 0, 1], sg * R(po[s]['el']))
    fk()
    for s, sg in (('L', 1), ('R', -1)):
        q = po[s]; S0, E0, W0 = hd[BI['upperarm01.' + s]], hd[BI['lowerarm01.' + s]], hd[BI['wrist.' + s]]; l1, l2 = np.linalg.norm(E0 - S0), np.linalg.norm(W0 - E0); L = l1 + l2
        S1 = at('clavicle.' + s, S0); w = q['w']; T = np.array([sg * w[0] * L, S1[1] + w[1] * L, S1[2] + w[2] * L]); d = T - S1; D = min(np.linalg.norm(d), L * .995); d = nor(d); T = S1 + d * D
        c = np.array(q['c'], float) * [sg, 1, 1]; c = nor(c - d * (c @ d)); x = (l1 * l1 - l2 * l2 + D * D) / (2 * D); E1 = S1 + d * x + c * math.sqrt(max(0, l1 * l1 - x * x))
        u0, f0, u1, f1 = nor(E0 - S0), nor(W0 - E0), nor(E1 - S1), nor(T - E1); h0 = np.cross(u0, [0, 0, 1.]); h1 = np.cross(u1, f1)
        if np.linalg.norm(h1) < .05: h1 = np.cross(u1, -c)
        Ru = fr(u1, h1) @ fr(u0, h0).T; Rf = fr(f1, h1) @ fr(f0, h0).T; AB['upperarm01.' + s] = Ru; AB['lowerarm01.' + s] = Rf
        t = sg * R(q['t']); AB['lowerarm02.' + s] = rot(f1, t * .5) @ Rf; AB['wrist.' + s] = rot(f1, t) @ Rf
        k = hd[BI['finger2-1.' + s]] - hd[BI['finger5-1.' + s]]
        for f in range(1, 6):
            for o in range(1, 4): LR[f'finger{f}-{o}.{s}'] = rot(k * sg, (-1 if f > 1 else -.35) * q['k'] * (1.2 if o < 3 else .9))
    fk(); Rm, Tm = np.array(GR), np.array(GT)
    return np.einsum('vb,bij,vj->vi', W, Rm, P) + W @ Tm
def lap(P, faces, ids, n, k=.5):
    m = np.zeros(len(P), bool); m[ids] = True; E = np.array([(f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f))]); E = np.concatenate([E, E[:, ::-1]]); E = E[m[E[:, 0]] & m[E[:, 1]]]
    dg = np.bincount(E[:, 0], minlength=len(P)).clip(1)
    for _ in range(n):
        A = np.stack([np.bincount(E[:, 0], P[E[:, 1], c], len(P)) for c in range(3)], 1) / dg[:, None]; P = np.where(m[:, None], P + (A - P) * k, P)
    return P
def norms(P, faces):
    N = np.zeros_like(P)
    for f in faces: n = np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[0]]); N[f] += n
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
sc = bpy.context.scene
def limpia():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
def mat(n):
    m = bpy.data.materials.new(n); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); o = t.nodes.new('ShaderNodeOutputMaterial'); return m, t, o
def mats():
    M = {}
    for n, mask in (('piel', (0, 1, 0)), ('tela', (1, 0, 0)), ('pelo', (0, 0, 0)), ('blanco', (1, 1, 0))):
        m, t, o = mat(n); d = t.nodes.new('ShaderNodeBsdfPrincipled'); a = t.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'alb'; t.links.new(a.outputs['Color'], d.inputs['Base Color']); d.inputs['Roughness'].default_value = {'piel': .5, 'pelo': .45}.get(n, .85); d.inputs['Specular IOR Level'].default_value = .25
        t.links.new(d.outputs[0], o.inputs[0]); k, t2, o2 = mat(n + '_m'); e = t2.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (*mask, 1); t2.links.new(e.outputs[0], o2.inputs[0]); M[n] = (m, k)
        if n == 'tela':      # donde sd > 0 se ve la camisa blanca; en |tie| la corbata
            def corte(t, a, b, out):
                at = t.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'sd'; se = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(at.outputs['Color'], se.inputs[0]); g1 = t.nodes.new('ShaderNodeMath'); g1.operation = 'GREATER_THAN'; g1.inputs[1].default_value = 0; t.links.new(se.outputs[0], g1.inputs[0]); mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; t.links.new(g1.outputs[0], mx.inputs[0])
                if a is None: t.links.new(t.nodes['Attribute'].outputs['Color'], mx.inputs[6])
                else: mx.inputs[6].default_value = a
                mx.inputs[7].default_value = b; g2 = t.nodes.new('ShaderNodeMath'); g2.operation = 'GREATER_THAN'; g2.inputs[1].default_value = 0; t.links.new(se.outputs[1], g2.inputs[0]); m2 = t.nodes.new('ShaderNodeMix'); m2.data_type = 'RGBA'; t.links.new(g2.outputs[0], m2.inputs[0]); t.links.new(mx.outputs[2], m2.inputs[6]); m2.inputs[7].default_value = (.12, .12, .12, 1) if a is None else (1, 0, 0, 1); t.links.new(m2.outputs[2], out)
            a.name = 'Attribute'; corte(t, None, (.72, .72, .72, 1), d.inputs['Base Color']); corte(t2, (1, 0, 0, 1), (1, 1, 0, 1), e.inputs[0])
    return M
MT = mats()
def malla(n, P, faces, alb, m, sub=1, sol=0, sd=None):
    use = np.unique([i for f in faces for i in f]); mp = -np.ones(len(P), int); mp[use] = np.arange(len(use)); me = bpy.data.meshes.new(n)
    Q = P[use] * .1; me.from_pydata([(x, -z, y) for x, y, z in Q], [], [[int(mp[i]) for i in f] for f in faces]); a = me.color_attributes.new('alb', 'FLOAT_COLOR', 'POINT')
    for i, v in enumerate(np.broadcast_to(alb, len(P))[use]): a.data[i].color = (v, v, v, 1)
    if sd is not None:
        a = me.color_attributes.new('sd', 'FLOAT_COLOR', 'POINT')
        for i, k in enumerate(use): a.data[i].color = (sd[0][k], sd[1][k], 0, 1)
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(n, me); sc.collection.objects.link(o); me.materials.append(MT[m][0]); o['mt'] = m
    if sol: s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = sol; s.offset = 1
    if sub: s = o.modifiers.new('u', 'SUBSURF'); s.levels = s.render_levels = sub
    return o
def ruido(P, f, k, sd=0.): return np.array([noise.noise(Vector((p[0] * f + sd, p[1] * f * .7, p[2] * f + 3))) for p in P]) * k
BODY = G['body']; FB = np.array([len(f) for f in BODY])
wsum = lambda keys: W[:, [i for i, b in enumerate(BN) if any(b.startswith(k) for k in keys)]].sum(1)
wH = wsum(['head', 'jaw', 'oculi', 'oris', 'orbic', 'levator', 'risor', 'tempor', 'special', 'tongue', 'eye']); wHa = wsum(['wrist', 'metac', 'finger']); wL2 = wsum(['lowerarm02']); wL1 = wsum(['lowerarm01']); wU2 = wsum(['upperarm02']); wLg = wsum(['upperleg02', 'lowerleg', 'foot', 'toe'])
sel = lambda m, fs=BODY: [f for f in fs if all(m[i] for i in f)]
def persona(i, c):
    sex, age, mus, wei, eth, pelo, ropa, ex = c; P = cuerpo(sex, age, mus, wei, eth); jp = lambda n: P[SK['joints'][n]].mean(0)
    eL, eR = P[np.unique(G['helper-l-eye'])].mean(0), P[np.unique(G['helper-r-eye'])].mean(0); ey = (eL + eR) / 2; top = P[np.unique(BODY)][:, 1].max(); neck = jp('neck01____head') if 'neck01____head' in SK['joints'] else ey - [0, 2.4, 0]; mo = (jp(SK['bones']['oris05']['tail']) + jp(SK['bones']['oris06']['tail'])) / 2
    hh = top - ey[1]
    # color de la piel: cejas, labios, ojeras y barba
    al = np.full(n0, .60); d = P - ey; ax = abs(d[:, 0]); ex_ = abs(eL[0] - ey[0]); fz = P[:, 2] > ey[2] - .35
    br = np.exp(-((d[:, 1] - .24 + .10 * (ax - ex_) ** 2) / .055) ** 2) * (abs(ax - ex_) < .26) * fz; al *= 1 - .72 * br
    al *= 1 - .30 * np.exp(-((ax - ex_) / .22) ** 2 - ((d[:, 1]) / .14) ** 2) * fz
    lp = np.exp(-((P[:, 0] - mo[0]) / .24) ** 2 - ((P[:, 1] - mo[1]) / .085) ** 2) * (P[:, 2] > mo[2] - .5); al *= 1 - .40 * lp
    ba = np.zeros(n0)
    if 'barba' in ex: ba = np.clip((mo[1] + .16 - P[:, 1] - .5 * np.clip(mo[2] - .45 - P[:, 2], 0, 1)) / .10, 0, 1) * (wH > .6) * (P[:, 2] > ey[2] - 1.0) * (P[:, 1] > mo[1] - .85) * (1 - np.clip(lp * 2 - .5, 0, 1)); al *= 1 - .75 * ba
    N = norms(P, BODY); parts = []; hip = jp(SK['bones']['upperleg01.L']['head'])[1] + .55
    # ojos
    for e in ('helper-l-eye', 'helper-r-eye'):
        ids = np.unique(G[e]); c0 = P[ids].mean(0); r = np.linalg.norm(P[ids] - c0, axis=1).max(); ae = np.zeros(n0); q = np.hypot(P[:, 0] - c0[0], P[:, 1] - c0[1]) / r; ae[:] = np.where(q < .5, .02, .62); parts.append((e, G[e], None, ae, 'blanco', 1, 0))
    dt = [('dientes', G['helper-upper-teeth'], None, np.full(n0, .7), 'blanco', 0, 0)]; parts += dt
    # ropa: cáscara sobre el cuerpo, alisada para que caiga y no marque el músculo
    larga = ropa in ('saco', 'chaqueta', 'sudadera'); sl = wHa + (0 if larga else wL2 + wL1 * .9) + wH; co = P[:, 1] > neck[1] + (.25 if ropa in ('polo', 'saco', 'chaqueta', 'sudadera') else .02) + .25 * np.clip(-P[:, 2] * .8, 0, 1)
    if larga: wx = wHa > .35
    else: wx = (wL1 + wL2 + wHa) > .12
    m = ~wx & ~co & (wH < .3) & (P[:, 1] > hip - .5); fs = sel(m); ids = np.unique([k for f in fs for k in f]); mano = wHa + wL1 + wL2; ins = m.copy()
    for _ in range(2):      # la piel bajo la ropa no se dibuja (deja dos vueltas de margen en cuello y mangas)
        o_ = np.zeros(n0, bool)
        for f in BODY:
            if not all(ins[k] for k in f): o_[f] = True
        ins &= ~o_
    piel = [f for f in BODY if not all(ins[k] for k in f)]; parts.append(('cuerpo', [f for f in piel if P[f, 1].mean() > hip or mano[f].max() >= .05], None, al, 'piel', 1, 0)); parts.append(('pantalon', [f for f in BODY if P[f, 1].mean() <= hip + .3 and mano[f].max() < .05], P + N * .05, np.full(n0, .30), 'pelo', 1, 0)); gr = dict(camiseta=.08, polo=.09, rayas=.08, saco=.17, chaqueta=.20, sudadera=.22)[ropa]
    C = P + N * gr; tor = ids[(wsum(['upperarm', 'lowerarm', 'shoulder01'])[ids] < .35)]; C = lap(C, fs, ids, 5 if ropa in ('camiseta', 'rayas', 'polo') else 8); C = lap(C, fs, tor, 34); C += norms(C, fs) * (gr * .5 + .10 * (wsum(['spine', 'breast', 'root', 'pelvis', 'upperleg']) > .8))[:, None]
    ac = np.full(n0, .60)
    if ropa == 'rayas': ac = np.where(np.sin(C[:, 1] * 9) > 0, .62, .20)
    z0 = C[:, 2] > .2; x = abs(C[:, 0]); yn = neck[1] - C[:, 1]
    if ropa == 'polo': ac = np.where(z0 & (x < .10) & (yn < 1.6), .36, ac)
    if ropa == 'sudadera': ac = np.where(z0 & (yn > 3.2) & (yn < 5.2) & (x < 1.0), .48, ac)
    sd = None; z1 = np.where(C[:, 2] < jp(SK['bones']['neck01']['head'])[2] - .1, -2., 0.)
    if ropa in ('saco', 'chaqueta'):
        lim = np.clip(.62 - yn * .17, -1, 9) if ropa == 'saco' else .42 + .05 * np.sin(yn * 2); sd = (lim - x + z1, np.where((ropa == 'saco'), .085 + .012 * yn - x + z1, -9)); ac = np.where((x < lim + .26) & (z1 > -.2) & (yn < 3.6), .44, ac)
    parts.append(('ropa', fs, C, ac, 'tela', 2 if larga else 1, .010 if larga else .005, sd))
    # pelo: cuero cabelludo levantado con volumen propio
    hl = ey[1] + .62 * hh - .10 * hh * np.clip((ax - .45) / .3, 0, 1) - np.clip(ey[2] - .2 - P[:, 2], 0, 1.35) * (.62 if sex == 'male' else .75)
    ear = (ax > .66) & (P[:, 1] < ey[1] + .30) & (P[:, 2] > -.05 + ey[2] - 1.0) & (P[:, 2] < ey[2] - .55); sc_ = (P[:, 1] > hl) & (wH > .5) & ~ear & ((pelo != 'gorra') | (P[:, 1] < ey[1] + .62))
    vol = dict(corto=.13, rapado=.03, calvo=0, largo=.20, rizado=.62, gorra=.12, medio=.24)[pelo]
    if pelo != 'calvo':
        fs = sel(sc_); ids = np.unique([k for f in fs for k in f]); u = np.clip((P[:, 1] - ey[1]) / hh, 0, 1); H = P + N * (vol * (.45 + .55 * u))[:, None]; H += N * ruido(P, 3.2 if pelo == 'rizado' else 5, vol * .55, i)[:, None]
        parts.append(('pelo', fs, H, np.full(n0, .20) + ruido(P, 9, .10, 2), 'pelo', 2, .012))
    if pelo in ('largo',):      # melena: tiras que caen detrás y a los lados
        for a in np.linspace(R(62), R(298), 34):
            rr = .86 + .07 * rng.random(); L = 3.0 + .5 * rng.random(); pts = []
            for t in np.linspace(0, 1, 9): pts.append(((rr + .10 * math.sin(t * 3.1)) * math.sin(a) * .98, ey[1] + .45 - t * L, ey[2] - .78 + (rr * .98) * math.cos(a) - .10 * t * (math.cos(a) < 0)))
            parts.append(('mecha', None, np.array(pts), .16 + .12 * rng.random(), 'pelo', 0, .20))
    if pelo == 'gorra':
        parts.append(('gorra', None, (ey + [0, .34, -.62], 1.12), .5, 'tela', 0, 0))
    if 'lentes' in ex: parts.append(('lentes', None, (eL, eR), .03, 'pelo', 0, 0))
    return P, parts
def tubo(n, pts, r, alb, m):
    cu = bpy.data.curves.new(n, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r * .1; cu.bevel_resolution = 2; s = cu.splines.new('POLY'); s.points.add(len(pts) - 1)
    for i, p in enumerate(pts): s.points[i].co = (p[0] * .1, -p[2] * .1, p[1] * .1, 1); s.points[i].radius = 1 if i < len(pts) - 2 else .6
    o = bpy.data.objects.new(n, cu); sc.collection.objects.link(o); o.data.materials.append(MT[m][0]); o['mt'] = m; o['alb'] = alb; return o
def escena():
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 40; sc.cycles.use_denoising = False; sc.cycles.device = 'CPU'; sc.render.resolution_x = CW; sc.render.resolution_y = CH; sc.render.film_transparent = True; sc.view_settings.view_transform = 'Raw'
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; sc.render.image_settings.color_depth = '16'; sc.cycles.max_bounces = 3
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .22
    c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); o.rotation_euler = (R(90), 0, 0); sc.camera = o; c.ortho_scale = 1.9 * .62
    for n, loc, e, s in (('k', (.5, -2.2, 2.6), 95, 1.0), ('f', (-1.6, -2.4, .9), 22, 1.6), ('r', (.2, 1.6, 2.4), 60, 1.)):
        l = bpy.data.lights.new(n, 'AREA'); l.energy = e; l.size = s; q = bpy.data.objects.new(n, l); sc.collection.objects.link(q); q.location = Vector(loc) + Vector((0, 0, 1.0)); q.rotation_euler = (Vector((0, 0, 1.25)) - q.location).to_track_quat('-Z', 'Y').to_euler()
    return o
def pinta(img, mask):
    for o in sc.objects:
        if 'mt' in o: o.data.materials[0] = MT[o['mt']][1 if mask else 0]
    sc.cycles.samples = 12 if mask else 72; sc.render.filepath = img; bpy.ops.render.render(write_still=True)
# mechas y curvas no llevan atributo de color por vértice: material propio con ese gris
def gris(o):
    a = o['alb']; k = f"{o['mt']}_{round(a, 2)}"
    if k not in MT: m, t, ou = mat(k); d = t.nodes.new('ShaderNodeBsdfPrincipled'); d.inputs['Base Color'].default_value = (a, a, a, 1); d.inputs['Roughness'].default_value = .5; t.links.new(d.outputs[0], ou.inputs[0]); MT[k] = (m, MT[o['mt']][1])
    o['mt'] = k; o.data.materials[0] = MT[k][0]
for i, c in enumerate(CAST):
    if ONLY and i not in ONLY: continue          # -1: solo arma la lámina con lo ya renderizado
    P, parts = persona(i, c); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; MT = mats(); cam = escena(); sh = P[SK['joints'][SK['bones']['upperarm01.L']['head']]].mean(0)[1]
    # hombros a v=.24 (0.62 m por unidad): la cabeza queda donde la tenía el público de siempre
    base = sh * .1 - .20 * .62; esc = 1.0
    for j, po in enumerate(poses(i)):
        for o in list(sc.objects):
            if 'mt' in o: bpy.data.objects.remove(o)
        Q = posa(P, po); Rh = None; hi = np.where(wH > .98)[0]; A, B = P[hi] - P[hi].mean(0), Q[hi] - Q[hi].mean(0); U, _, Vt = np.linalg.svd(A.T @ B); Rh = (U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt).T; hT = lambda p: (np.asarray(p) - P[hi].mean(0)) @ Rh.T + Q[hi].mean(0)
        for n, fs, S, alb, m, sub, sol, *sd in parts:
            if n == 'mecha': o = tubo(n, hT(S), sol, alb, m); gris(o); continue
            if n == 'lentes':
                for e in S: gris(tubo(n, hT([e + [math.cos(a) * .27, math.sin(a) * .20, .42] for a in np.linspace(0, 2 * math.pi, 16)]), .035, alb, m))
                gris(tubo(n, hT([S[0] + [-.25, .03, .45], S[1] + [.25, .03, .45]]), .03, alb, m)); continue
            if n == 'gorra':
                p, r = S; q = hT(p); bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r * .1, location=(q[0] * .1, -q[2] * .1, q[1] * .1)); o = bpy.context.object; o.scale = (.80, 1.02, .82)
                import bmesh; b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.delete(b, geom=[v for v in b.verts if v.co.z < -.002], context='VERTS'); b.to_mesh(o.data); b.free()
                for q_ in o.data.polygons: q_.use_smooth = True
                o.rotation_euler = (po['hd'][0] * 1.4, 0, po['hd'][1] * 1.4); o.data.materials.append(MT[m][0]); o['mt'] = m; o['alb'] = alb; gris(o); pts = [hT(p + [math.sin(a) * .78, -.02, .92 + math.cos(a) * .62]) for a in np.linspace(-1.45, 1.45, 13)]; pi = [hT(p + [math.sin(a) * .78, .10, .70]) for a in np.linspace(-1.45, 1.45, 13)]
                me = bpy.data.meshes.new('v'); vs = [(x * .1, -z * .1, y * .1) for x, y, z in pts + pi]; me.from_pydata(vs, [], [(k, k + 1, k + 14, k + 13) for k in range(12)]); ov = bpy.data.objects.new('v', me); sc.collection.objects.link(ov); s = ov.modifiers.new('s', 'SOLIDIFY'); s.thickness = .004; me.materials.append(MT[m][0]); ov['mt'] = m; ov['alb'] = alb * .7; gris(ov); continue
            X = Q if S is None else posa(S, po)
            if n == 'ropa': 
                NX = norms(X, fs); f1 = np.array([noise.noise(Vector((p[0] * .55 + p[1] * .5, p[1] * 1.9 - abs(p[0]) * 1.1, p[2] * .8 + i * 5 + j))) for p in X]); f2 = np.array([noise.noise(Vector((p[0] * 2.6, p[1] * 1.3 + p[0], p[2] * 1.5 + i + j * 3))) for p in X])
                X = X + NX * (f1 * .20 + f2 * .09)[:, None]
            malla(n, X, fs, alb, m, sub, sol, sd[0] if sd else ((np.full(n0, -9.),) * 2 if m == 'tela' else None))
        cam.location = (Q[hi].mean(0)[0] * .1 * .3, -5, base + .35 * .62)
        pinta(f'{OUT}/s{i}{j}.png', False); pinta(f'{OUT}/m{i}{j}.png', True)
# lámina final: cuatro planos en gris, uno debajo de otro (sombra, tela, piel, silueta), con el borde extendido para que no sangre
if len(ONLY) == 0 or ONLY == [-1]:
    from PIL import Image; from scipy.ndimage import distance_transform_edt as edt
    A = np.zeros((CH * 8, CW * 8, 4), np.float32)
    for i in range(8):
        for j in range(8):
            s = np.asarray(Image.open(f'{OUT}/s{i}{j}.png').convert('RGBA'), np.float32) / 255; k = np.asarray(Image.open(f'{OUT}/m{i}{j}.png').convert('RGBA'), np.float32) / 255; al = k[..., 3]; al[:2] = al[:, :2] = al[:, -2:] = 0; al[-1] = 0
            q = np.dstack([np.clip(s[..., 0] * 1.45, 0, 1) ** (1 / 1.8), k[..., 0], k[..., 1]]); ix = edt(al < .9, return_indices=True, return_distances=False); A[i * CH:(i + 1) * CH, j * CW:(j + 1) * CW] = np.dstack([q[ix[0], ix[1]], al])
    im = np.concatenate([A[..., c] for c in range(4)]); Image.fromarray((im * 255 + .5).astype('uint8')).save(f'{OUT}/publico.webp', quality=72, method=6); print('lamina', im.shape, os.path.getsize(f'{OUT}/publico.webp'))
