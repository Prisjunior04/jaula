"""Paso 3: esqueleto, animaciones y exportación a ../assets/heroe.glb + heroe.blend.

Las poses se describen con controles legibles (pelvis, columna, manos y pies) y un
pequeño IK propio las convierte en rotaciones de hueso, fotograma a fotograma.
Facing: el héroe mira a -Y; su derecha es -X. Giro (yaw) positivo = hacia su izquierda.
"""
import os, sys, pickle, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bpy, numpy as np
from mathutils import Matrix, Vector
from scipy.interpolate import PchipInterpolator
from malla import unit, smoothstep
D = pickle.load(open(f"{AQUI}/datos/heroe_pintado.pkl", "rb")); FPS = 30
IDX = {h[0]: i for i, h in enumerate(D["huesos"])}
HU = {h[0]: (h[1], np.array(h[2], float), np.array(h[3], float)) for h in D["huesos"]}
NOM = []
while len(NOM) < len(HU): NOM += [n for n in HU if n not in NOM and (not HU[n][0] or HU[n][0] in NOM)]   # padres antes que hijos

# ---------------------------------------------------------------- matemáticas de pose
def rx(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def eje(u, a): return np.array(Matrix.Rotation(math.radians(a), 3, Vector(u)))
def eul(p): return rz(p[1]) @ rx(p[0]) @ ry(p[2])     # (inclinación, giro, ladeo): + = adelante, izquierda, derecha
def marco(d, polo): d = unit(d); s = unit(np.cross(d, polo)); return np.stack([d, s, np.cross(s, d)], 1)
def ik(a, b, L1, L2, polo):
    v = b - a; L = np.linalg.norm(v); L = min(max(L, abs(L1 - L2) + .01), (L1 + L2) * .9985); u = unit(v); p = unit(polo - u * (polo @ u)); x = (L1 ** 2 - L2 ** 2 + L ** 2) / (2 * L); h = math.sqrt(max(L1 ** 2 - x ** 2, 0)); return a + u * x + p * h, a + u * L
cab = lambda n: HU[n][1]; col = lambda n: HU[n][2]
def esqueleto(c):
    """c: diccionario de controles -> {hueso: (rotación mundial delta, posición de cabeza)}"""
    R, P = {}, {}
    R["pelvis"] = eul(c["pelvis_r"]); P["pelvis"] = cab("pelvis") + c["pelvis"]
    def hijo(n, rot): p = HU[n][0]; P[n] = P[p] + R[p] @ (cab(n) - cab(p)); R[n] = rot
    ch = R["pelvis"] @ eul(c["torso"]); 
    for i, n in enumerate(("spine_01", "spine_02", "spine_03")): hijo(n, R["pelvis"] @ eul(np.array(c["torso"]) * (i + 1) / 3))
    cz = eul(c["cabeza"])                       # la cabeza se orienta respecto al mundo
    q = Matrix(ch.tolist()).to_quaternion().slerp(Matrix(cz.tolist()).to_quaternion(), .45); hijo("neck_01", np.array(q.to_matrix())); hijo("head", cz)
    for l, s in (("l", 1), ("r", -1)):
        k = c[f"clav_{l}"]; hijo(f"clavicle_{l}", ch @ ry(-s * k[0]) @ rz(-s * k[1]))      # (subir, adelantar)
        a, b, m = cab(f"upperarm_{l}"), cab(f"lowerarm_{l}"), cab(f"hand_{l}"); L1, L2 = np.linalg.norm(b - a), np.linalg.norm(m - b); U = ch
        P[f"upperarm_{l}"] = P[f"clavicle_{l}"] + R[f"clavicle_{l}"] @ (a - cab(f"clavicle_{l}")); A = P[f"upperarm_{l}"]
        t = np.array(c[f"mano_{l}"], float) * (s, 1, 1); po = np.array(c[f"codo_{l}"], float) * (s, 1, 1); B = A + U @ t * (L1 + L2); cod, mu = ik(A, B, L1, L2, U @ po)
        # polo de reposo: dirección del codo respecto a la línea hombro-muñeca
        pr = unit((b - a) - unit(m - a) * ((b - a) @ unit(m - a))); pp = unit((cod - A) - unit(mu - A) * ((cod - A) @ unit(mu - A))) if np.linalg.norm(mu - A) < (L1 + L2) * .99 else unit(U @ po)
        R[f"upperarm_{l}"] = marco(cod - A, pp) @ marco(b - a, pr).T; g = c[f"giro_{l}"] * s
        P[f"lowerarm_{l}"] = cod; ant = marco(mu - cod, pp) @ marco(m - b, pr).T; ejm = unit(mu - cod); R[f"lowerarm_{l}"] = eje(ejm, g * .55) @ ant
        P[f"hand_{l}"] = mu; mb = R[f"lowerarm_{l}"]; hm = unit(cab(f"middle_01_{l}") - m); al = eje(ejm, g * .45) @ mb
        # muñeca: flexión hacia la palma / desvío
        pal = unit(np.cross(cab(f"index_01_{l}") - m, cab(f"pinky_01_{l}") - m)) * s; lat = np.cross(hm, pal); recta = marco(m - b, pal) @ marco(hm, pal).T
        mq = Matrix(np.eye(3).tolist()).to_quaternion().slerp(Matrix(recta.tolist()).to_quaternion(), c[f"recta_{l}"]); R[f"hand_{l}"] = al @ np.array(mq.to_matrix()) @ eje(lat, c[f"muneca_{l}"])
        cu = c[f"puno_{l}"]
        for fi, f in enumerate(("index", "middle", "ring", "pinky")):
            d = unit(col(f"{f}_03_{l}") - cab(f"{f}_01_{l}")); e = unit(np.cross(d, pal)); acc = R[f"hand_{l}"]
            for k_, (nu, am) in enumerate((("01", 82), ("02", 98), ("03", 62))): acc = acc @ eje(e, am * cu * (1 + .03 * fi) + (5 + fi * 3) * (1 - cu)); n = f"{f}_{nu}_{l}"; hijo(n, acc)
        d = unit(col(f"thumb_03_{l}") - cab(f"thumb_01_{l}")); acc = R[f"hand_{l}"]; e = unit(np.cross(d, unit(pal * .55 + unit(cab(f"middle_02_{l}") - cab(f"thumb_02_{l}")))))
        for nu, am in (("01", 22), ("02", 38), ("03", 52)): acc = acc @ eje(e, am * cu); hijo(f"thumb_{nu}_{l}", acc)
        # pierna
        a, b, m, bl = cab(f"thigh_{l}"), cab(f"calf_{l}"), cab(f"foot_{l}"), cab(f"ball_{l}"); L1, L2 = np.linalg.norm(b - a), np.linalg.norm(m - b); P[f"thigh_{l}"] = P["pelvis"] + R["pelvis"] @ (a - cab("pelvis")); A = P[f"thigh_{l}"]
        pi = np.array(c[f"pie_{l}"], float); pr_ = c[f"pie_r_{l}"]; F_ = rz(pr_[1] * s) @ rx(-pr_[0]); suelo = np.array([pi[0] * s, pi[1], pi[2]])     # punto bajo la bola del pie
        bola = suelo + np.array([0, 0, bl[2]]); tob = bola + F_ @ (m - bl); po = rz(pr_[1] * s * .8) @ np.array([s * .10, -1, .0]); rod, tb = ik(A, tob, L1, L2, po); por = np.array([s * .10, -1, 0.])
        R[f"thigh_{l}"] = marco(rod - A, po) @ marco(b - a, por).T; P[f"calf_{l}"] = rod; R[f"calf_{l}"] = marco(tb - rod, po) @ marco(m - b, por).T; P[f"foot_{l}"] = tb; R[f"foot_{l}"] = F_
        P[f"ball_{l}"] = tb + F_ @ (bl - m); R[f"ball_{l}"] = rz(pr_[1] * s) @ rx(-min(pr_[0], 0) - max(0, pr_[0]) * .25)
    for n in NOM:
        if n not in R: hijo(n, R[HU[n][0]])
    return R, P

# ---------------------------------------------------------------- controles base
BASE = dict(pelvis=(0, 0, -.055), pelvis_r=(4, -14, 0), torso=(5, 6, 0), cabeza=(2, 0, 0), clav_l=(0, 0), clav_r=(0, 0),
    mano_l=(.34, -.30, -.80), codo_l=(.75, .75, .1), giro_l=20, muneca_l=8, recta_l=.5, puno_l=.80, mano_r=(.40, -.16, -.84), codo_r=(.8, .7, .1), giro_r=20, muneca_r=8, recta_r=.5, puno_r=.92,
    pie_l=(.185, -.265, 0), pie_r_l=(0, 10), pie_r=(.215, .085, 0), pie_r_r=(0, 38))
def pose(b=BASE, **k): q = dict(b); q.update(k); return q
def vec(p): return np.concatenate([np.atleast_1d(np.array(p[k], float)) for k in BASE])
def desv(v):
    o, r = 0, {}
    for k in BASE: n = np.size(BASE[k]); r[k] = v[o:o + n] if np.ndim(BASE[k]) else v[o]; o += n
    return r
def claves(lista):
    """[(tiempo, pose)] -> función suave que respeta los extremos (sin rebotes raros)."""
    t = [a for a, _ in lista]; f = PchipInterpolator(t, np.array([vec(p) for _, p in lista]), axis=0); return lambda s: desv(f(np.clip(s, t[0], t[-1])))

# reposo: respiración con peso, hombros anchos
def reposo(t):
    f = 2 * math.pi * t / 2.6; s, c = math.sin(f), math.sin(f - .9)
    return pose(pelvis=(.004 * math.sin(f), 0, -.055 - .007 * s), torso=(5 - 1.9 * c, 6, .5 * s), cabeza=(2 + 1.1 * math.sin(f - 1.4), 0, 0), clav_l=(3.2 * c, 0), clav_r=(3.2 * c, 0),
        mano_l=(.36 + .012 * c, -.30, -.80 + .014 * c), mano_r=(.42 + .012 * c, -.16, -.84 + .014 * c))
# ciclo de marcha genérico
def paso(v):
    """v=0 caminar, v=1 correr. Devuelve función periódica en fase 0..1"""
    m = lambda a, b: a + (b - a) * v
    def pie(ph, l):
        ph %= 1; ap = m(.60, .34); za = m(.34, .46)        # fracción de apoyo, media zancada
        if ph < ap:
            k = ph / ap; y = -za + 2 * za * k; z = 0; an = np.interp(k, [0, .16, .55, 1], [m(18, 6), 0, 0, -m(34, 50)]) ; z = .0 + .05 * smoothstep(.72, 1, k) * v
        else:
            k = (ph - ap) / (1 - ap); e = k * k * (3 - 2 * k); y = za - 2 * za * e * 1.0 + (m(.02, .20) * math.sin(math.pi * k) * (1 - k)); z = m(.10, .46) * math.sin(math.pi * min(1, k ** .75)) ** 1.0 * (1 - .35 * k * v); an = np.interp(k, [0, .35, .75, 1], [-m(34, 50), -m(42, 78), m(4, -14), m(18, 6)])
        return (m(.105, .075), y - .03, max(z, 0)), (an, m(8, 4))
    def f(ph):
        a = 2 * math.pi * ph; ap = m(.60, .34); s = math.sin(a + m(.0, .35)); pl, rl = pie(ph, "l"); pr, rr = pie(ph + .5, "r")
        alt = m(-.045, -.085) + m(.018, .052) * -math.cos(2 * (a - math.pi * ap)); g = math.cos(a)     # g=1: pie izq. delante
        bl, br = -g, g            # brazos opuestos a las piernas: +1 = delante
        def mano(b): return (m(.20, .26 - .12 * max(b, 0)), m(-.10 - .30 * b, -.16 - .52 * b), m(-.93 + .06 * abs(b), -.52 + .24 * max(b, 0) + .04 * min(b, 0)))
        return pose(pelvis=(m(.012, .008) * math.sin(a), 0, alt), pelvis_r=(m(3, 13), -m(6, 13) * g, m(3, 5) * math.sin(a)), torso=(m(3, 9), m(12, 30) * g, -m(3, 5) * math.sin(a)), cabeza=(m(1, 6), 0, 0),
            clav_l=(0, m(3, 9) * bl), clav_r=(0, m(3, 9) * br), mano_l=mano(bl), mano_r=mano(br), codo_l=(.45, .9, -.15), codo_r=(.45, .9, -.15), giro_l=m(10, 0), giro_r=m(10, 0), puno_l=m(.5, .95), puno_r=m(.55, 1),
            pie_l=pl, pie_r_l=rl, pie_r=pr, pie_r_r=rr)
    return f
# puñetazo: reposo -> anticipación -> golpe -> congelado -> seguimiento -> recuperación
P0 = reposo(0)
ANT1 = pose(pelvis=(-.055, .085, -.150), pelvis_r=(8, -38, 3), torso=(9, -26, 5), cabeza=(5, 2, 0), clav_r=(8, -16), clav_l=(4, 12), mano_r=(.40, .34, -.30), codo_r=(.75, .95, .45), giro_r=30, puno_r=1, recta_r=1, muneca_r=0,
    mano_l=(-.12, -.80, -.02), codo_l=(.8, -.1, -.55), giro_l=0, puno_l=.35, muneca_l=-12, recta_l=.8, pie_l=(.17, -.29, .05), pie_r_l=(12, 4), pie_r=(.235, .16, 0), pie_r_r=(0, 52))
ANT2 = pose(ANT1, pelvis=(-.075, .125, -.205), pelvis_r=(10, -46, 4), torso=(12, -36, 7), clav_r=(12, -22), mano_r=(.50, .46, -.24), pie_l=(.17, -.31, .10), pie_r_l=(16, 2))
PASO = pose(ANT2, pelvis=(-.01, -.06, -.200), pelvis_r=(12, -8, 0), torso=(12, -26, 3), pie_l=(.15, -.56, .03), pie_r_l=(10, 0), mano_r=(.42, .22, -.22), mano_l=(.05, -.70, -.20), pie_r=(.225, .22, 0), pie_r_r=(-20, 34))
GOLPE = pose(pelvis=(.035, -.215, -.215), pelvis_r=(12, 30, -3), torso=(13, 36, -4), cabeza=(6, 2, 0), clav_r=(3, 30), clav_l=(0, -16), mano_r=(.43, -.93, .07), codo_r=(.75, .2, -.55), giro_r=62, puno_r=1, recta_r=1, muneca_r=0,
    mano_l=(.36, .34, -.42), codo_l=(.45, 1, .1), giro_l=20, puno_l=1, muneca_l=0, recta_l=1, pie_l=(.15, -.60, 0), pie_r_l=(0, 2), pie_r=(.215, .30, 0), pie_r_r=(-52, 22))
GOLPE2 = pose(GOLPE, pelvis=(.045, -.245, -.225), torso=(15, 43, -5), clav_r=(3, 36), mano_r=(.50, -.90, .05))
SEGUIR = pose(GOLPE, pelvis=(.055, -.245, -.215), pelvis_r=(13, 38, -4), torso=(19, 50, -7), cabeza=(9, 10, 0), clav_r=(0, 32), mano_r=(-.02, -.78, -.42), codo_r=(.95, .1, .1), giro_r=44, puno_r=1, mano_l=(.42, .22, -.52))
VUELVE = pose(pelvis=(.01, -.10, -.110), pelvis_r=(7, 6, 0), torso=(9, 18, 0), cabeza=(4, 3, 0), mano_r=(.22, -.42, -.62), giro_r=30, mano_l=(.38, -.02, -.70), puno_l=.9, puno_r=1, pie_l=(.17, -.44, .0), pie_r_l=(0, 6), pie_r=(.22, .17, .05), pie_r_r=(-26, 32))
golpe = claves([(0, P0), (.13, ANT1), (.30, ANT2), (.36, ANT2), (.415, PASO), (.465, GOLPE), (.56, GOLPE2), (.72, SEGUIR), (.84, SEGUIR), (1.02, VUELVE), (1.25, P0)])
CLIPS = {"reposo": (2.6, reposo), "caminar": (1.0, lambda t: paso(0)(t)), "correr": (.60, lambda t: paso(1)(t / .60)), "golpe": (1.25, golpe)}

def matrices(c):
    """Pose -> matrix_basis por hueso (espacio local de Blender)."""
    R, P = esqueleto(c); out = {}; W = {}
    for n in NOM:
        M = np.eye(4); M[:3, :3] = R[n] @ REP[n][:3, :3]; M[:3, 3] = P[n]; W[n] = M; p = HU[n][0]
        L = np.linalg.inv(REP[p]) @ REP[n] if p else REP[n]; out[n] = np.linalg.inv(L) @ (np.linalg.inv(W[p]) @ M if p else M)
    return out
if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = FPS
    ar = bpy.data.armatures.new("Esqueleto"); ao = bpy.data.objects.new("Heroe", ar); sc.collection.objects.link(ao); bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="EDIT")
    for n in NOM:
        b = ar.edit_bones.new(n); b.head, b.tail = HU[n][1], HU[n][2]
        if HU[n][0]: b.parent = ar.edit_bones[HU[n][0]]
    bpy.ops.object.mode_set(mode="OBJECT"); REP = {b.name: np.array(b.matrix_local) for b in ar.bones}
    def material(n, ruta, alfa=False):
        m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(ruta); b = nt.nodes["Principled BSDF"]; nt.links.new(t.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .9
        if alfa: nt.links.new(t.outputs[1], b.inputs["Alpha"]); m.surface_render_method = "BLENDED"
        return m
    def malla(n, V, F, uvl, W, mat, N=None, color=None):
        me = bpy.data.meshes.new(n); me.from_pydata(V.tolist(), [], F); me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uvl).ravel()); me.shade_smooth()
        if color is not None: a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[color, np.ones(len(V))].ravel()); me.color_attributes.active_color = a
        if N is not None: me.normals_split_custom_set_from_vertices(N.tolist())
        me.materials.append(mat); o = bpy.data.objects.new(n, me); sc.collection.objects.link(o); o.parent = ao; md = o.modifiers.new("Esqueleto", "ARMATURE"); md.object = ao
        for i, h in enumerate(NOM):
            q = np.nonzero(W[:, IDX[h]] > .004)[0]
            if len(q):
                g = o.vertex_groups.new(name=h)
                for v in q: g.add([int(v)], float(W[v, IDX[h]]), "REPLACE")
        return o
    mc = material("heroe", f"{AQUI}/datos/heroe_color.png"); mr = material("rostro", f"{AQUI}/datos/rostro.png", True); malla("cuerpo", D["V"], D["F"], D["uv"], D["W"], mc, D["N"], D["color"])
    for nom, clave in (("ojos", "ojo"), ("cejas", "ceja"), ("boca", "boca")):
        V, F, UV, W, of = [], [], [], [], 0
        for p in D["rostro"]:
            if p["nombre"] != clave: continue
            V.append(p["V"]); W.append(p["W"]); F += [tuple(i + of for i in f) for f in p["F"]]; of += len(p["V"]); UV += [(p["P"][i][0] * .25, 1 - p["P"][i][1] * .25) for f in p["F"] for i in f]
        malla(nom, np.concatenate(V), F, UV, np.concatenate(W), mr)
    ao.animation_data_create()
    for pb in ao.pose.bones: pb.rotation_mode = "QUATERNION"
    for nom, (dur, f) in CLIPS.items():
        ac = bpy.data.actions.new(nom); ac.use_fake_user = True; ao.animation_data.action = ac; n = round(dur * FPS); prev = {}
        for i in range(n + 1):
            for h, M in matrices(f(i / n * dur)).items():
                pb = ao.pose.bones[h]; l, q, _ = Matrix(M.tolist()).decompose()
                if h in prev and prev[h].dot(q) < 0: q.negate()
                prev[h] = q; pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=i)
                if h == "pelvis": pb.location = l; pb.keyframe_insert("location", frame=i)
        t = ao.animation_data.nla_tracks.new(); t.name = nom; st = t.strips.new(nom, 0, ac); t.mute = nom != "reposo"
    ao.animation_data.action = None
    bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=f"{AQUI}/heroe.blend", compress=True)
    bpy.ops.export_scene.gltf(filepath=f"{AQUI}/../assets/heroe.glb", export_format="GLB", export_animation_mode="NLA_TRACKS", export_image_format="WEBP", export_image_quality=86, export_vertex_color="ACTIVE", export_normals=True, export_tangents=False, export_skins=True, export_influence_nb=4, export_optimize_animation_size=True, export_def_bones=False, export_yup=True)
    print("GLB", os.path.getsize(f"{AQUI}/../assets/heroe.glb") // 1024, "KB")
