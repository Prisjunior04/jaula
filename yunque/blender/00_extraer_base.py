"""Paso 0 (solo hace falta si se quiere cambiar la complexión del héroe).

Lee la malla humana CC0 de MakeHuman/MPFB2, mezcla los "targets" de musculatura
y proporción y guarda un único archivo compacto: datos/cuerpo_base.npz.

    git clone --depth 1 https://github.com/makehumancommunity/mpfb2
    python 00_extraer_base.py RUTA/mpfb2/src/mpfb/data
"""
import sys, json, gzip, os
import numpy as np

D = sys.argv[1]
AQUI = os.path.dirname(os.path.abspath(__file__))

MEZCLA = {
    "macrodetails/universal-male-young-maxmuscle-averageweight": 0.80,
    "macrodetails/universal-male-young-averagemuscle-averageweight": 0.20,
    "macrodetails/caucasian-male-young": 0.5,
    "macrodetails/african-male-young": 0.5,
    "macrodetails/proportions/male-young-maxmuscle-averageweight-idealproportions": 0.85,
    "torso/torso-vshape-incr": 0.55,
    "torso/measure-shoulder-dist-incr": 0.35,
    "torso/measure-waist-circ-decr": 0.25,
    "neck/measure-neck-circ-incr": 0.25,
}
for lado in "lr":
    MEZCLA[f"hands/{lado}-hand-scale-incr"] = 0.75
    MEZCLA[f"hands/{lado}-hand-fingers-diameter-incr"] = 0.6
    MEZCLA[f"arms/{lado}-upperarm-muscle-incr"] = 0.35
    MEZCLA[f"arms/{lado}-lowerarm-muscle-incr"] = 0.55
    MEZCLA[f"arms/{lado}-upperarm-shoulder-muscle-incr"] = 0.45

verts, uvs, caras, caras_uv, grupos = [], [], [], [], []
nombres, g = [], -1
for ln in open(f"{D}/3dobjs/base.obj"):
    p = ln.split()
    if not p: continue
    if p[0] == "v": verts.append([float(x) for x in p[1:4]])
    elif p[0] == "vt": uvs.append([float(x) for x in p[1:3]])
    elif p[0] == "g":
        if p[1] not in nombres: nombres.append(p[1])
        g = nombres.index(p[1])
    elif p[0] == "f":
        a = [q.split("/") for q in p[1:]]
        i = [int(q[0]) - 1 for q in a]; t = [int(q[1]) - 1 for q in a]
        if len(i) == 3: i.append(i[2]); t.append(t[2])
        caras.append(i); caras_uv.append(t); grupos.append(g)
V = np.array(verts)
for nombre, peso in MEZCLA.items():
    ruta = f"{D}/targets/{nombre}.target.gz"
    if not os.path.exists(ruta):
        print("FALTA", nombre); continue
    for ln in gzip.open(ruta, "rt"):
        p = ln.split()
        if len(p) == 4 and p[0][0] != "#":
            V[int(p[0])] += peso * np.array([float(x) for x in p[1:]])

# MakeHuman: decímetros, Y arriba, mira a +Z  ->  Blender: metros, Z arriba, mira a -Y
V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1) * 0.1
caras = np.array(caras); grupos = np.array(grupos)
cuerpo = np.unique(caras[grupos == nombres.index("body")])
V[:, 2] -= V[cuerpo, 2].min()
V *= 1.80 / V[cuerpo, 2].max()

rig = json.load(open(f"{D}/rigs/standard/rig.game_engine.json")); rig = rig.get("bones", rig)
def cubo(n):
    if n is None: return None
    f = np.unique(caras[grupos == nombres.index(n)]); return V[f].mean(0)
hb, padres, cab, cola = [], [], [], []
for n, b in rig.items():
    if n == "Root": continue
    hb.append(n); padres.append(b["parent"] if b["parent"] != "Root" else "")
    cab.append(cubo(b["head"]["cube_name"])); cola.append(cubo(b["tail"]["cube_name"]))
W = np.zeros((len(V), len(hb)), np.float32)
for n, l in json.load(open(f"{D}/rigs/standard/weights.game_engine.json"))["weights"].items():
    if n in hb:
        for i, w in l: W[i, hb.index(n)] = w
W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
np.savez_compressed(f"{AQUI}/datos/cuerpo_base.npz", V=V.astype(np.float32), F=caras.astype(np.int32),
    UV=np.array(uvs, np.float32), FUV=np.array(caras_uv, np.int32), G=grupos.astype(np.int16),
    grupos=np.array(nombres), huesos=np.array(hb), padres=np.array(padres),
    cabeza=np.array(cab, np.float32), cola=np.array(cola, np.float32), W=W)
for n, c, t in zip(hb, cab, cola):
    if not n.endswith("_r") and not n[-4:-2] in ("02", "03"): print(n, c.round(3), t.round(3))
