"""Patadas: pasa las animaciones .glb a las tablas KKT del juego.

  python patada.py ../index.html kick=giro.glb kalt=alta.glb kcue=cuerpo.glb klat=lateral.glb krod=rodilla.glb

No necesita Blender, solo numpy. Se pueden dar todas o solo las que cambien. Origen de cada una:
  kick, kalt, kcue, klat: Open Motion Project by ACCAD / The Ohio State University (CC BY 3.0,
    https://accad.osu.edu/research/motion-lab/mocap-system-and-data), adaptadas a otro personaje y a 30 cuadros por segundo.
  krod: Universal Animation Library 2 de Quaternius (CC0 1.0, https://quaternius.itch.io/universal-animation-library-2).
Cambios hechos aquí: puestas en la guardia del juego (reflejadas si hace falta), giradas para que lleguen de frente, recortadas
y sin su pose final: el juego las mezcla desde la guardia y de vuelta a la guardia.

Cada cuadro (F0..F1) guarda 51 números x1000, en ejes del peleador (x = lado de la pierna de adelante, y arriba, z al frente):
  cadera (3) | giros de cadera, cintura, pecho y cabeza (4 cuaterniones wxyz) | brazo y antebrazo de adelante, brazo y antebrazo
  de atrás (4 direcciones) | tobillos (2x3) | rodillas (2 direcciones) | giros de los pies (2 cuaterniones). Siempre adelante, atrás.
"""
import sys, struct, json, re, math
import numpy as np
# f0, f1, fc: primer y último cuadro que se usan y el del impacto | al: hacia dónde queda el rival en la captura (x, z)
# ad: lado de la captura que va adelante | pat: pierna que pega (0 adelante, 1 atrás) | giro: cuadros en que se gira y se endereza
# paso: avance de la captura que se quita (x, z) y entre qué cuadros, mientras el pie de adelante va en el aire
CLIPS = {
    'kick': dict(f0=2, f1=44, fc=24, al=(1, 0), ad='r', pat=1, giro=(2, 13, 30, 42)),
    'kalt': dict(f0=9, f1=50, fc=24, al=(1, 0), ad='l', pat=0, giro=(9, 20, 33, 44)),
    'kcue': dict(f0=3, f1=44, fc=20, al=(0, 1), ad='r', pat=1, giro=(3, 14, 26, 40)),
    'klat': dict(f0=17, f1=64, fc=34, al=(0, 1), ad='l', pat=0, giro=(17, 29, 42, 56)),
    'krod': dict(f0=0, f1=26, fc=10, al=(0, 1), ad='l', pat=1, giro=(0, 7, 15, 24), paso=(.24, 1.12, 0, 6)),
}
PIERNA = .441 + .4115                 # largo de la pierna del juego

def leer(ruta):
    b = open(ruta, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); B = b[20 + n + 8:]
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; c = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        assert a['componentType'] == 5126 and v.get('byteStride', 4 * c) == 4 * c
        return np.frombuffer(B, np.float32, a['count'] * c, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c).astype(float)
    N = j['nodes']; par = {c: i for i, x in enumerate(N) for c in x.get('children', [])}; an = j['animations'][0]; tr = {}
    for c in an['channels']:
        s = an['samplers'][c['sampler']]; tr[c['target']['node'], c['target']['path']] = acc(s['input'])[:, 0], acc(s['output'])
    def rot(q):
        x, y, z, w = q / np.linalg.norm(q)
        return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    def val(i, p, t, d):
        if (i, p) in tr:
            a, v = tr[i, p]; return v[min(np.searchsorted(a, t - 1e-5), len(a) - 1)]
        return np.array(N[i].get(p, d), float)
    def cuadro(t):
        W = {}
        def w(i):
            if i not in W:
                M = np.eye(4); M[:3, :3] = rot(val(i, 'rotation', t, [0, 0, 0, 1])) * val(i, 'scale', t, [1, 1, 1]); M[:3, 3] = val(i, 'translation', t, [0, 0, 0])
                W[i] = w(par[i]) @ M if i in par else M
            return W[i]
        return {N[i].get('name'): w(i) for i in range(len(N))}
    IB = {}
    for s in j['skins']:
        for i, m in zip(s['joints'], acc(s['inverseBindMatrices'])): IB[N[i]['name']] = m.reshape(4, 4).T
    return cuadro, IB

def orto(M):
    u, _, v = np.linalg.svd(M[:3, :3]); return u @ v

def cuat(R):
    w = math.sqrt(max(0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2
    if w > .1: return np.array([w, (R[2, 1]-R[1, 2])/(4*w), (R[0, 2]-R[2, 0])/(4*w), (R[1, 0]-R[0, 1])/(4*w)])
    i = int(np.argmax(np.diag(R))); j, k = (i+1) % 3, (i+2) % 3; s = math.sqrt(1 + R[i, i] - R[j, j] - R[k, k]) * 2
    q = np.zeros(4); q[0] = (R[k, j]-R[j, k])/s; q[1+i] = s/4; q[1+j] = (R[j, i]+R[i, j])/s; q[1+k] = (R[k, i]+R[i, k])/s; return q

def suave(a, b, x):
    x = min(1, max(0, (x-a)/(b-a))); return x*x*(3-2*x)

def hornear(ruta, f0, f1, fc, al, ad, pat, giro, paso=None):
    cuadro, IB = leer(ruta); bind = {k: np.linalg.inv(m) for k, m in IB.items()}; p = lambda M, n: M[n][:3, 3]; u = lambda v: v/np.linalg.norm(v)
    # ejes del personaje en reposo: izquierda, arriba, frente
    izq = p(bind, 'thigh_l') - p(bind, 'thigh_r'); arr = u((p(bind, 'thigh_l') + p(bind, 'thigh_r'))/2*-1 + p(bind, 'Head')); izq = u(izq - arr*(izq @ arr)); C = np.stack([izq, arr, np.cross(izq, arr)], 1)
    al = np.array([al[0], 0, al[1]], float); at = 'l' if ad == 'r' else 'r'; pies = ad, at
    A = np.stack([np.cross([0, 1, 0], al), [0, 1, 0], al]); E = np.diag([-1. if ad == 'r' else 1, 1, 1])      # reflejada si va al revés
    av = lambda f: np.array([paso[0], 0, paso[1]])*suave(paso[2], paso[3], f) if paso else np.zeros(3)
    S0 = cuadro(0); largo = np.linalg.norm(p(S0, 'thigh_r')-p(S0, 'calf_r')) + np.linalg.norm(p(S0, 'calf_r')-p(S0, 'foot_r')); k = PIERNA/largo
    M0 = E @ A; c = cuadro(fc/30); o = (p(S0, 'foot_l') + p(S0, 'foot_r'))/2 * [1, 0, 1]
    t = M0 @ (p(c, 'foot_' + pies[pat]) - av(fc) - o); ang = -math.atan2(t[0]-.02, t[2])                       # giro para que el pie llegue de frente
    filas = []; ant = {}
    for f in range(f0, f1+1):
        M = cuadro(f/30); a = ang*suave(giro[0], giro[1], f)*(1-suave(giro[2], giro[3], f)); Y = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
        P = lambda n: Y @ M0 @ (p(M, n) - av(f) - o)*k
        R = lambda n: Y @ E @ A @ orto(M[n] @ IB[n]) @ C @ E
        d = lambda a_, b_: u(P(b_)-P(a_))
        def q(n):
            v = cuat(R(n)); v = -v if n in ant and v @ ant[n] < 0 else v; ant[n] = v; return v
        fila = [(P('thigh_l')+P('thigh_r'))/2, q('pelvis'), q('spine_02'), q('spine_03'), q('Head')]
        for s in pies: fila += [d('upperarm_'+s, 'lowerarm_'+s), d('lowerarm_'+s, 'hand_'+s)]
        fila += [P('foot_'+ad), P('foot_'+at), R('calf_'+ad)[:, 2], R('calf_'+at)[:, 2], q('foot_'+ad), q('foot_'+at)]
        filas.append(np.concatenate(fila))
    return np.array(filas)

if __name__ == '__main__':
    h = open(sys.argv[1], encoding='utf8').read()
    for a in sys.argv[2:]:
        k, ruta = a.split('=', 1); T = hornear(ruta, **CLIPS[k]); assert T.shape[1] == 51 and np.isfinite(T).all()
        js = f'KKT.{k}=[' + ',\n '.join(','.join(str(int(round(v*1000))) for v in r) for r in T) + '];'
        pat = r'KKT\.' + k + r'=\[[^\]]*\];'; assert len(re.findall(pat, h)) == 1, 'no encuentro KKT.' + k
        h = re.sub(pat, lambda _: js, h); print(k, T.shape, len(js), 'bytes')
    open(sys.argv[1], 'w', encoding='utf8').write(h)
