"""Golpes grabados en video con KinemIQ -> brazos y giro del tronco que se DIBUJAN en el juego (tablas HVT y HKG de index.html).

  python kinemiq.py kinemiq/golpes.glb ../index.html      (solo necesita numpy)

Se corre después de `golpes.py expvista`, que vuelve a escribir HVT con las claves de Blender.
Se toma de la grabación: recorrido del puño, codo, ritmo y giro del pecho. La guardia y el punto de impacto son los del juego (VIS en golpes.py):
el video de una sola cámara no mide bien la altura (el jab y el directo salían apuntando arriba). HKT, que manda en alcance, tiempos y daño, no se toca.
"""
import json, re, struct, sys
import numpy as np

# golpe, mano (0 = adelantada, izquierda; 1 = atrás, derecha): cuadros de salida, impacto y vuelta a la guardia (30 por segundo)
CORTES = {('jab', 0): (45, 57, 72), ('cross', 1): (74, 84, 99), ('hook', 0): (97, 109, 121), ('hook', 1): (121, 131, 149), ('upper', 0): (150, 166, 177), ('upper', 1): (176, 193, 208)}
GIRO, TOPE = .5, .24      # parte del giro extra del pecho que se añade al del combate, y tope en radianes

def leer(ruta):
    """Matrices de mundo de cada hueso por cuadro y su pose de enlace."""
    b = open(ruta, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); datos = b[28 + n:]
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; c = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        return np.frombuffer(datos, '<f4', a['count'] * c, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c).astype(float)
    N = j['nodes']; padre = {c: i for i, x in enumerate(N) for c in x.get('children', [])}; an = j['animations'][0]; T = len(acc(an['samplers'][0]['input']))
    can = {(c['target']['node'], c['target']['path']): acc(an['samplers'][c['sampler']]['output']) for c in an['channels']}; W = {}
    def mundo(i):
        if i not in W:
            x = N[i]; M = np.tile(np.eye(4), (T, 1, 1))
            if 'matrix' in x: M[:] = np.array(x['matrix']).reshape(4, 4).T
            else:
                q = can.get((i, 'rotation'), np.tile(x.get('rotation', [0, 0, 0, 1]), (T, 1))); M[:, :3, :3] = np.array([mat(k) for k in q]) * np.array(x.get('scale', [1, 1, 1]))
                M[:, :3, 3] = can.get((i, 'translation'), np.tile(x.get('translation', [0, 0, 0]), (T, 1)))
            W[i] = mundo(padre[i]) @ M if i in padre else M
        return W[i]
    s = j['skins'][0]; ib = acc(s['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    return {N[i]['name']: mundo(i) for i in s['joints']}, {N[i]['name']: np.linalg.inv(m) for i, m in zip(s['joints'], ib)}

def mat(q):
    x, y, z, w = np.array(q) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
uni = lambda v: v / np.linalg.norm(v)
def eje(M):
    """Matriz -> vector de giro."""
    a = np.arccos(np.clip((np.trace(M) - 1) / 2, -1, 1)); v = np.array([M[2, 1] - M[1, 2], M[0, 2] - M[2, 0], M[1, 0] - M[0, 1]])
    return v * 0 if a < 1e-6 else uni(v) * a
def gira(v):
    a = np.linalg.norm(v); return np.eye(3) if a < 1e-9 else mat([*(v / a * np.sin(a / 2)), np.cos(a / 2)])
def marco(u, v):
    """Brazo -> (ejes: hacia el puño, hacia el codo, normal; flexión del codo)."""
    d = uni(.29 * u + .26 * v); p = u - d * (u @ d); p = uni(p) if np.linalg.norm(p) > 1e-3 else uni(np.array([0, -1, 0]) + d * d[1])
    return np.stack([d, p, np.cross(d, p)], 1), np.arccos(np.clip(u @ v, -1, 1))
def brazo(M, fl):
    """Inverso de marco: direcciones del brazo y del antebrazo."""
    l = np.sqrt(.29 ** 2 + .26 ** 2 + 2 * .29 * .26 * np.cos(fl)); s = .26 * np.sin(fl) / l; c = np.sqrt(1 - s * s) if .29 + .26 * np.cos(fl) > 0 else -np.sqrt(1 - s * s)
    u = M @ [c, s, 0]; return u, uni(M @ [l, 0, 0] - .29 * u)
sua = lambda x: x * x * (3 - 2 * x)

def main(glb, html):
    W, B = leer(glb); s = open(html, encoding='utf8').read()
    saca = lambda n: json.loads(re.search(rf'^const {n}=(\{{.*?\}});', s, re.M)[1]); V, K = saca('HVT'), saca('HKT'); G = {}
    pecho = W['spine_03'][:, :3, :3] @ np.linalg.inv(B['spine_03'][:3, :3]); pecho /= np.linalg.norm(pecho, axis=1, keepdims=True); giro = np.unwrap(np.arctan2(pecho[:, 0, 2], pecho[:, 2, 2]))
    for (golpe, m), (a, p, z) in CORTES.items():
        h, g = 'lr'[m], 1 - 2 * m; S, E, Q = (W[n + '_' + h][:, :3, 3] for n in ('upperarm', 'lowerarm', 'hand')); lado = np.array([g, 1, 1])
        def toma(f):
            i = min(int(f), len(S) - 2); t = f - i; r = []
            for A, C in ((S, E), (E, Q)): r.append(uni(sum(w * uni(pecho[k].T @ (C[k] - A[k])) for w, k in ((1 - t, i), (t, i + 1)))) * lado)
            return marco(*r)
        H = V[golpe][m]; fila = lambda r: marco(uni(np.array(r[:3], float)), uni(np.array(r[3:6], float)))
        ga, im = fila(H[0][0]), fila(H[0][16]); claves = [(a, ga), (p, im), (z, ga)]; arreglo = []
        for f, (M, fl) in claves: M0, f0 = toma(f); arreglo.append((eje(M @ M0.T), fl - f0))
        print(golpe, m, 'arreglo en grados (salida, impacto, vuelta):', [round(float(np.degrees(np.linalg.norm(r)))) for r, _ in arreglo])
        def pone(f):
            k = 0 if f <= p else 1; f0, f1 = (a, p) if k == 0 else (p, z); w = sua((f - f0) / (f1 - f0)); M, fl = toma(f)
            if golpe in ('jab', 'cross'):      # en los rectos el error de altura crece con el brazo estirado: se corrige según la extensión
                e = np.clip((toma(f0 if k == 0 else f1)[1] - fl) / (toma(f0 if k == 0 else f1)[1] - toma(p)[1]), 0, 1) ** .5; w = max(w, e) if k == 0 else min(w, 1 - e)
            r0, r1 = gira(arreglo[k][0]), gira(arreglo[k + 1][0]); C = r0 @ gira(eje(r0.T @ r1) * w); u, v = brazo(C @ M, np.clip(fl + arreglo[k][1] * (1 - w) + arreglo[k + 1][1] * w, .1, 2.45))
            return np.array([*u, *v])
        red = lambda r: [round(1000 * x) for x in (*uni(r[:3]), *uni(r[3:]))]
        ida = [red(pone(a + (p - a) * i / 16)) for i in range(17)]; aire = [pone(p + (z - p) * i / 24) for i in range(25)]
        # si conecta, el rival frena el puño: mitad grabación, mitad la vuelta corta que ya tenía el juego
        conecta = [red(.5 * q + .5 * np.array(H[1][i]) / 1000) for i, q in enumerate(aire)]; V[golpe][m] = [ida, conecta, [red(q) for q in aire]]
        # giro extra del pecho: lo que gira la grabación de más (o de menos) respecto al del combate
        def extra(f, ref):
            base = giro[a] + (giro[z] - giro[a]) * (f - a) / (z - a); return round(1000 * float(np.clip(GIRO * (np.interp(f, range(len(giro)), giro) - base - ref / 1000), -TOPE, TOPE)))
        T = K[golpe][m] or K[golpe][1 - m]; G.setdefault(golpe, [None, None])[m] = [[[extra(a + (p - a) * i / 16, T[0][i][3])] for i in range(17)], [[extra(p + (z - p) * i / 24, T[2][i][3])] for i in range(25)]]
    pon = lambda n, d, c: f'const {n}=' + json.dumps(d, separators=(',', ':')) + ';// ' + c
    s, n = re.subn(r'^const HVT=.*$', lambda _: pon('HVT', V, 'brazos dibujados, en ejes del pecho (blender/golpes.py expvista + blender/kinemiq.py)'), s, flags=re.M)
    if n != 1: sys.exit('No encuentro la línea const HVT= en ' + html)
    lin = pon('HKG', G, 'giro extra del pecho dibujado en los golpes (blender/kinemiq.py)')
    s, n = re.subn(r'^const HKG=.*$', lambda _: lin, s, flags=re.M)
    if not n: s = re.sub(r'^const HMV=', lambda _: lin + '\nconst HMV=', s, count=1, flags=re.M)
    open(html, 'w', encoding='utf8', newline='').write(s)

if __name__ == '__main__': main(*sys.argv[1:3])
