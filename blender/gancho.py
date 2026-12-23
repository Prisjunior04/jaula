"""Gancho animado en Blender, con las medidas del peleador del juego.

  crear   -> python gancho.py crear   gancho.blend      (arma el esqueleto y las claves)
  exportar-> python gancho.py exportar gancho.blend ../index.html   (curvas de Blender -> tabla HKT del juego)

También sirve `blender -b -P gancho.py -- crear gancho.blend`.
Para retocar el golpe: abre gancho.blend y mueve PUNO_* (el puño), CODO_* (hacia dónde apunta el codo) o las curvas de
CTRL_* (giro, inclinación y altura del cuerpo). Guarda y exporta.
Cada control es un golpe: izquierdo o derecho, y si conecta (golpe) o falla (aire).
Cuadro 0 = guardia, 100 = impacto, 300 = otra vez en guardia.
"""
import bpy, sys, math, json, re
from mathutils import Matrix, Vector
R = math.radians
CUERPO = ['hy', 'hx', 'hz', 'tw', 'ln', 'sd', 'hp', 'hw', 'sh']      # se suman a la guardia
BASE = dict(hy=.86, hx=.03, hz=-.05, tw=-.45, ln=.23, sd=.08)         # guardia medida en el juego
PUNO = {1: (.13, 1.47, .38), -1: (-.14, 1.45, .25)}
SW, BR, AN = .21, .29, .26                                            # hombro, brazo, antebrazo

def fk(d):
    """Pecho con la misma cadena que pose() en el juego."""
    v = {k: BASE.get(k, 0) + d.get(k, 0) for k in BASE}
    M = Matrix.Translation((v['hx'], v['hy'], v['hz'] - .02))
    for y, (a, b, c) in ((0, (.45, .16, .32)), (.12, (.2, .4, .5)), (.15, (.35, .44, .58))):
        M = M @ Matrix.Translation((0, y, 0)) @ Matrix.Rotation(v['tw'] * a, 4, 'Y') @ Matrix.Rotation(-v['sd'] * b, 4, 'Z') @ Matrix.Rotation(v['ln'] * c, 4, 'X')
    return M

def hombro(g, d): return fk(d) @ Vector((g * SW, .19 + d.get('sh', 0), 0))

def puno(g, d):
    """Clave del brazo: (codo en grados, rumbo, altura). Rumbo 0 = hacia el lado de la mano, 90 = al frente, más = cruzando."""
    if 'b' not in d: return Vector(PUNO[g])
    c, az, el = d['b']; l = math.sqrt(BR * BR + AN * AN - 2 * BR * AN * math.cos(R(c)))
    return hombro(g, d) + l * Vector((g * math.cos(R(az)) * math.cos(R(el)), math.sin(R(el)), math.sin(R(az)) * math.cos(R(el))))

# cuadro: claves. Pies y cadera cargan, la cadera tira, el pecho la sigue y el brazo viaja doblado, llevado por el giro
GU = (.47, -.82, -.28)
IZQ = {
 0: {},
 34: dict(tw=.36, sd=.12, hx=.055, hy=-.055, ln=.07, hz=-.01, hp=-.02, hw=0, sh=.015, b=(66, 78, 14), c=(.85, -.4, -.4)),
 62: dict(tw=.14, sd=.10, hx=.03, hy=-.05, ln=.11, hz=.07, hp=-.04, hw=.03, sh=.04, b=(74, 50, 17), c=(.9, 0, -.5)),
 82: dict(tw=-.24, sd=.02, hx=0, hy=-.03, ln=.15, hz=.125, hp=-.05, hw=.07, sh=.06, b=(88, 54, 21), c=(.9, .3, -.3)),
 100: dict(tw=-.50, sd=-.06, hx=-.01, hy=-.01, ln=.21, hz=.175, hp=-.06, hw=.1, sh=.06, b=(97, 72, 24), c=(.9, .4, 0))}
IZQ_G = {
 120: dict(tw=-.56, sd=-.08, hx=-.02, hy=-.015, ln=.21, hz=.17, hp=-.05, hw=.1, sh=.055, b=(95, 92, 22), c=(.9, .25, .2)),
 165: dict(tw=-.42, sd=-.03, hx=-.015, hy=-.025, ln=.10, hz=.07, hp=-.02, hw=.05, sh=.02, b=(72, 84, 27), c=(.8, -.5, 0)),
 225: dict(tw=.05, sd=.01, hx=.005, hy=-.01, ln=.01, hz=.005, hp=0, hw=-.01, sh=0), 300: {}}
IZQ_A = {
 122: dict(tw=-.84, sd=-.15, hx=-.05, hy=-.04, ln=.23, hz=.15, hp=-.05, hw=.18, sh=.05, b=(98, 104, 18), c=(.9, .2, .3)),
 145: dict(tw=-.88, sd=-.17, hx=-.055, hy=-.055, ln=.22, hz=.12, hp=-.04, hw=.2, sh=.035, b=(88, 116, 14), c=(.9, -.1, .4)),
 195: dict(tw=-.42, sd=-.05, hx=-.02, hy=-.03, ln=.09, hz=.05, hp=-.01, hw=.07, sh=.01, b=(68, 90, 27), c=(.75, -.6, .1)),
 250: dict(tw=.07, sd=.02, hx=.012, hy=-.012, ln=.01, hz=0, hp=0, hw=-.02, sh=0), 300: {}}
DER = {
 0: {},
 34: dict(tw=-.24, sd=-.10, hx=-.05, hy=-.045, ln=.07, hz=-.015, hp=-.02, hw=0, sh=.015, b=(66, 82, 16), c=(.85, -.4, -.5)),
 62: dict(tw=.10, sd=-.06, hx=-.02, hy=-.045, ln=.12, hz=.06, hp=-.04, hw=-.03, sh=.04, b=(74, 64, 18), c=(.9, 0, -.5)),
 82: dict(tw=.52, sd=.04, hx=.02, hy=-.03, ln=.17, hz=.12, hp=-.05, hw=-.07, sh=.06, b=(92, 62, 21), c=(.9, .3, -.3)),
 100: dict(tw=.86, sd=.12, hx=.05, hy=-.015, ln=.21, hz=.16, hp=-.06, hw=-.1, sh=.06, b=(102, 76, 24), c=(.9, .4, 0))}
DER_G = {
 120: dict(tw=.94, sd=.13, hx=.055, hy=-.02, ln=.21, hz=.155, hp=-.05, hw=-.1, sh=.055, b=(98, 94, 22), c=(.9, .25, .2)),
 170: dict(tw=.52, sd=.06, hx=.03, hy=-.03, ln=.12, hz=.07, hp=-.02, hw=-.05, sh=.02, b=(74, 84, 27), c=(.8, -.5, 0)),
 235: dict(tw=-.06, sd=-.01, hx=-.005, hy=-.01, ln=.01, hz=.005, hp=0, hw=.01, sh=0), 300: {}}
DER_A = {
 122: dict(tw=1.12, sd=.2, hx=.075, hy=-.045, ln=.26, hz=.15, hp=-.05, hw=-.18, sh=.05, b=(100, 106, 18), c=(.9, .2, .3)),
 145: dict(tw=1.16, sd=.22, hx=.08, hy=-.06, ln=.25, hz=.12, hp=-.04, hw=-.2, sh=.035, b=(90, 118, 14), c=(.9, -.1, .4)),
 200: dict(tw=.55, sd=.08, hx=.03, hy=-.035, ln=.11, hz=.05, hp=-.01, hw=-.07, sh=.01, b=(70, 90, 27), c=(.75, -.6, .1)),
 255: dict(tw=-.08, sd=-.02, hx=-.012, hy=-.012, ln=.01, hz=0, hp=0, hw=.02, sh=0), 300: {}}
GOLPES = [('izq_golpe', 1, IZQ, IZQ_G), ('izq_aire', 1, IZQ, IZQ_A), ('der_golpe', -1, DER, DER_G), ('der_aire', -1, DER, DER_A)]

def brazo(nom):
    dg = bpy.context.evaluated_depsgraph_get(); O = lambda n: bpy.data.objects[n + '_' + nom].evaluated_get(dg)
    I = bpy.data.objects['PELEADOR_' + nom].matrix_world.inverted(); a = O('brazo'); M = I @ a.matrix_world; q = a.pose.bones['antebrazo']
    return I @ O('hombro').matrix_world.translation, M @ q.head, M @ q.tail, I @ O('CODO').matrix_world.translation

def crear(ruta):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, 300; sc.render.fps = 240
    def obj(n, padre=None, loc=(0, 0, 0), malla=None):
        o = bpy.data.objects.new(n, malla); sc.collection.objects.link(o); o.parent = padre; o.location = loc
        if not malla: o.empty_display_size = .04
        return o
    def caja(n, a, b):
        v = [(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]
        m = bpy.data.meshes.new(n); m.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); return m
    def drv(o, prop, i, ctrl, expr, ks):
        d = o.driver_add(prop, i).driver; d.type = 'SCRIPTED'
        for k in ks:
            q = d.variables.new(); q.name = k; q.targets[0].id = ctrl; q.targets[0].data_path = f'["{k}"]'
        d.expression = expr
    for n, (nom, g, pre, rec) in enumerate(GOLPES):
        raiz = obj('PELEADOR_' + nom, None, (n * 1.5, 0, 0)); raiz.rotation_euler = (R(90), 0, 0)   # el juego usa Y hacia arriba
        c = obj('CTRL_' + nom, raiz, (0, 2, 0)); c.empty_display_type = 'CUBE'; c.empty_display_size = .1
        P = obj('PUNO_' + nom, raiz); Q = obj('CODO_' + nom, raiz); P.empty_display_type = 'SPHERE'; P.empty_display_size = .07
        claves = {**pre, **rec}
        for f, d in claves.items():
            for k in CUERPO: c[k] = float(d.get(k, 0)); c.keyframe_insert(f'["{k}"]', frame=f)
            if 'b' in d or not d: P.location = puno(g, d); P.keyframe_insert('location', frame=f)
            x, y, z = d.get('c', GU); Q.location = hombro(g, d) + Vector((g * x, y, z)).normalized() * .6
            Q.keyframe_insert('location', frame=f)
        p = raiz
        for nm, y, (a, b, e), ks in (('cadera', 0, (.45, .16, .32), 1), ('lumbar', .12, (.2, .4, .5), 0), ('pecho', .15, (.35, .44, .58), 0)):
            q = obj(f'{nm}_{nom}', p, (0, y, 0)); q.rotation_mode = 'XZY'
            for i, (k, w) in enumerate((('ln', e), ('tw', a), ('sd', -b))): drv(q, 'rotation_euler', i, c, f'({BASE[k]}+{k})*{w}', [k])
            if ks:
                for i, (k, of) in enumerate((('hx', 0), ('hy', 0), ('hz', -.02))): drv(q, 'location', i, c, f'{BASE[k] + of}+{k}', [k])
            obj(f'v_{nm}_{nom}', q, malla=caja(nm, (-.13 - .03 * (nm == 'pecho'), -.05, -.09), (.13 + .03 * (nm == 'pecho'), .12 + .13 * (nm == 'pecho'), .09))); p = q
        obj('v_cabeza_' + nom, p, malla=caja('cabeza', (-.075, .3, -.08), (.075, .5, .11)))
        h = obj('hombro_' + nom, p, (g * SW, .19, 0)); drv(h, 'location', 1, c, '.19+sh', ['sh'])
        ar_ = bpy.data.armatures.new('brazo'); a = bpy.data.objects.new('brazo_' + nom, ar_); sc.collection.objects.link(a); a.parent = h
        bpy.context.view_layer.objects.active = a; bpy.ops.object.mode_set(mode='EDIT')
        b1, b2 = ar_.edit_bones.new('brazo'), ar_.edit_bones.new('antebrazo'); b2.parent = b1; b2.use_connect = True
        b1.head = (0, 0, 0); b1.tail = (0, -BR, 0); q = Vector((0, .6, .8)).normalized()
        b2.tail = b1.tail + q * AN; bpy.ops.object.mode_set(mode='OBJECT'); ik = a.pose.bones['antebrazo'].constraints.new('IK')
        ik.target = P; ik.pole_target = Q; ik.chain_count = 2; ik.iterations = 200; sc.frame_set(82)
        def fallo(gr):      # Blender cuenta el ángulo del codo según el hueso: se busca el que apunta a CODO_*
            ik.pole_angle = R(gr); bpy.context.view_layer.update(); S, E, W, C = brazo(nom)
            u = (W - S).normalized(); m = lambda v: (v - u * v.dot(u)).normalized(); return (m(E - S) - m(C - S)).length
        ik.pole_angle = R(min(range(-180, 180, 5), key=fallo)); print(nom, 'error del codo', round(fallo(math.degrees(ik.pole_angle)), 3))
    bpy.ops.wm.save_as_mainfile(filepath=ruta, compress=True)

def exportar(ruta, html):
    bpy.ops.wm.open_mainfile(filepath=ruta); sc = bpy.context.scene; T = {}
    def muestra(nom, g, f):
        sc.frame_set(int(f), subframe=f % 1); c = bpy.data.objects['CTRL_' + nom]; S, E, W, _ = brazo(nom)
        d = W - S; p = E - S; p = (p - d * (p.dot(d) / d.length_squared)).normalized(); an = math.degrees((S - E).angle(W - E))
        return [round(1000 * v) for v in [c[k] for k in CUERPO] + [d.x * g, d.y, d.z, p.x * g, p.y, p.z]], an
    for nom, g, *_ in GOLPES:
        mano, tipo = nom.split('_')
        pre = [muestra(nom, g, i * 100 / 16) for i in range(17)]; rec = [muestra(nom, g, 100 + i * 200 / 24) for i in range(25)]
        T.setdefault(mano, [None] * 3)[0] = [v for v, _ in pre]; T[mano][1 if tipo == 'golpe' else 2] = [v for v, _ in rec]
        for f in (34, 62, 82, 100, 120, 145, 170, 200, 250): q = muestra(nom, g, f)[0]; print('   ', f, 'puño-hombro', q[9:12], 'dir codo', q[12:])
        print(nom, 'codo:', *[round(a) for _, a in pre[::2]], '|', *[round(a) for _, a in rec[::2]])
    s = open(html, encoding='utf8').read(); lin = 'const HKT=' + json.dumps([T['izq'], T['der']], separators=(',', ':')) + ';// gancho animado en Blender (blender/gancho.py)'
    s, n = re.subn(r'^const HKT=.*$', lambda m: lin, s, flags=re.M)
    if n != 1: sys.exit('No encuentro la línea const HKT= en ' + html)
    open(html, 'w', encoding='utf8', newline='').write(s)

ar = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
import os
ar[1:] = [os.path.abspath(x) for x in ar[1:]]
{'crear': crear, 'exportar': exportar}[ar[0]](*ar[1:])
