"""Golpes (jab, directo, gancho y uppercut), esquivas, bloqueo y pasos animados en Blender, con las medidas del peleador del juego.

  crear   -> python golpes.py crear   golpes.blend      (arma el esqueleto y las claves)
  exportar-> python golpes.py exportar golpes.blend ../index.html   (curvas de Blender -> tablas HKT y MVT del juego)
  vista   -> python golpes.py vista    golpes.blend golpes_vista.blend   (añade los brazos que se DIBUJAN, con las claves VISTA)
  expvista-> python golpes.py expvista golpes_vista.blend ../index.html  (tablas HVT y HMV del juego)

HKT manda en el combate (alcance, tiempos y daño). HVT es solo lo que se ve: hombro, codo y antebrazo en ejes del pecho.

También sirve `blender -b -P golpes.py -- crear golpes.blend`.
Para retocar el golpe: abre golpes.blend y mueve PUNO_* (el puño), CODO_* (hacia dónde apunta el codo) o las curvas de
CTRL_* (giro, inclinación y altura del cuerpo). Guarda y exporta.
Cada muñeco es un golpe (jab, cross = directo, hook = gancho, upper), con su mano (izq/der) y si conecta (golpe) o falla (aire).
La segunda fila de muñecos son slip_a, slip_b, back, weave, cubre, abre y paso (cuadros 0 a 100): se retocan con las curvas de CTRL_*.
Ojo: `crear` arma el archivo desde las claves de aquí abajo y pisa lo que hayas retocado a mano en el .blend.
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
    if d.get('b', 'G') == 'G': return Vector(PUNO[g])      # 'G' = la mano ya está en la guardia
    c, az, el = d['b']; l = math.sqrt(BR * BR + AN * AN - 2 * BR * AN * math.cos(R(c)))
    return hombro(g, d) + l * Vector((g * math.cos(R(az)) * math.cos(R(el)), math.sin(R(el)), math.sin(R(az)) * math.cos(R(el))))

# cuadro: claves. Pies y cadera cargan, la cadera tira, el pecho la sigue y el brazo viaja doblado, llevado por el giro
GU = (.47, -.82, -.28)
IZQ = {   # gancho adelantado: corto y compacto. El codo sube antes que el puño y el antebrazo se queda atrás; se abre al pegar
 0: {},
 16: dict(tw=.16, sd=.05, hx=.03, hy=-.032, ln=.035, hz=-.008, hp=-.01),
 36: dict(tw=.37, sd=.125, hx=.055, hy=-.058, ln=.08, hz=-.005, hp=-.02, hw=0, sh=.01, b=(62, 74, 8), c=(.9, -.25, -.45)),
 62: dict(tw=.10, sd=.09, hx=.028, hy=-.05, ln=.12, hz=.07, hp=-.04, hw=.03, sh=.045, b=(74, 48, 14), c=(.92, .12, -.4)),
 82: dict(tw=-.26, sd=.01, hx=0, hy=-.028, ln=.155, hz=.13, hp=-.05, hw=.07, sh=.065, b=(94, 56, 21), c=(.9, .38, -.2)),
 100: dict(tw=-.53, sd=-.065, hx=-.012, hy=-.008, ln=.20, hz=.17, hp=-.06, hw=.1, sh=.06, b=(104, 77, 24), c=(.9, .42, .05))}
IZQ_G = {
 118: dict(tw=-.59, sd=-.085, hx=-.022, hy=-.012, ln=.205, hz=.165, hp=-.05, hw=.1, sh=.05, b=(96, 92, 21), c=(.9, .22, .2)),
 158: dict(tw=-.42, sd=-.03, hx=-.017, hy=-.026, ln=.11, hz=.08, hp=-.02, hw=.05, sh=.02, b=(70, 86, 22), c=(.8, -.45, 0)),
 205: dict(tw=-.09, sd=.008, hx=-.002, hy=-.016, ln=.03, hz=.022, hp=.005, hw=.005, sh=.004, b=(65, 87, 25), c=(.6, -.75, -.2)),
 250: dict(tw=.045, sd=.012, hx=.006, hy=-.008, ln=.005, hz=0, hp=0, hw=-.012, sh=0), 300: {}}
IZQ_A = {
 118: dict(tw=-.76, sd=-.125, hx=-.038, hy=-.022, ln=.225, hz=.165, hp=-.055, hw=.15, sh=.055, b=(102, 99, 20), c=(.9, .25, .25)),
 143: dict(tw=-.87, sd=-.165, hx=-.054, hy=-.05, ln=.215, hz=.125, hp=-.04, hw=.19, sh=.038, b=(86, 114, 13), c=(.9, -.05, .38)),
 188: dict(tw=-.52, sd=-.075, hx=-.028, hy=-.042, ln=.115, hz=.065, hp=-.012, hw=.1, sh=.012, b=(64, 101, 15), c=(.8, -.5, .2)),
 232: dict(tw=-.06, sd=.012, hx=.004, hy=-.022, ln=.03, hz=.016, hp=.008, hw=0, sh=.002, b=(63, 90, 22), c=(.6, -.75, -.1)),
 266: dict(tw=.05, sd=.016, hx=.009, hy=-.007, ln=.004, hz=0, hp=0, hw=-.015, sh=0), 300: {}}
DER = {   # gancho atrasado: nace en el pie de atrás, viene más abierto y cae un poco de arriba hacia abajo
 0: {},
 16: dict(tw=-.10, sd=-.045, hx=-.028, hy=-.026, ln=.03, hz=-.01, hp=-.01),
 36: dict(tw=-.27, sd=-.11, hx=-.052, hy=-.048, ln=.08, hz=-.01, hp=-.02, hw=0, sh=.012, b=(66, 76, 12), c=(.9, -.25, -.5)),
 62: dict(tw=.10, sd=-.06, hx=-.02, hy=-.047, ln=.13, hz=.065, hp=-.04, hw=-.03, sh=.045, b=(82, 58, 22), c=(.92, .15, -.4)),
 82: dict(tw=.54, sd=.045, hx=.02, hy=-.03, ln=.175, hz=.125, hp=-.05, hw=-.07, sh=.065, b=(102, 60, 26), c=(.9, .42, -.2)),
 100: dict(tw=.90, sd=.125, hx=.052, hy=-.014, ln=.215, hz=.16, hp=-.06, hw=-.1, sh=.06, b=(110, 80, 24), c=(.9, .42, .05))}
DER_G = {
 118: dict(tw=.97, sd=.135, hx=.056, hy=-.018, ln=.215, hz=.155, hp=-.05, hw=-.1, sh=.05, b=(100, 95, 19), c=(.9, .22, .2)),
 162: dict(tw=.60, sd=.07, hx=.034, hy=-.032, ln=.13, hz=.08, hp=-.02, hw=-.055, sh=.02, b=(73, 87, 21), c=(.8, -.45, 0)),
 210: dict(tw=.14, sd=.008, hx=.006, hy=-.02, ln=.035, hz=.022, hp=.004, hw=-.005, sh=.004, b=(67, 86, 25), c=(.6, -.75, -.2)),
 256: dict(tw=-.055, sd=-.013, hx=-.006, hy=-.008, ln=.006, hz=0, hp=0, hw=.012, sh=0), 300: {}}
DER_A = {
 118: dict(tw=1.08, sd=.175, hx=.068, hy=-.03, ln=.245, hz=.16, hp=-.055, hw=-.15, sh=.055, b=(108, 101, 17), c=(.9, .25, .25)),
 145: dict(tw=1.17, sd=.215, hx=.08, hy=-.06, ln=.245, hz=.125, hp=-.04, hw=-.2, sh=.036, b=(90, 117, 8), c=(.9, -.1, .4)),
 192: dict(tw=.74, sd=.11, hx=.045, hy=-.047, ln=.14, hz=.066, hp=-.012, hw=-.11, sh=.012, b=(67, 102, 12), c=(.8, -.5, .2)),
 236: dict(tw=.13, sd=-.004, hx=.002, hy=-.024, ln=.035, hz=.016, hp=.008, hw=-.005, sh=.002, b=(65, 89, 22), c=(.6, -.75, -.1)),
 270: dict(tw=-.065, sd=-.018, hx=-.01, hy=-.008, ln=.005, hz=0, hp=0, hw=.016, sh=0), 300: {}}
JAB = {   # jab: sale directo de la guardia, sin cargar la mano. El hombro sube a tapar el mentón y el brazo se estira al final
 0: {},
 24: dict(tw=.03, sd=.018, hx=.008, hy=-.014, ln=.02, hz=.012, sh=.008),
 58: dict(tw=-.13, sd=-.005, hx=.012, hy=-.022, ln=.05, hz=.055, hp=.01, hw=.025, sh=.03, b=(99, 87, 15), c=(.45, -.86, -.25)),
 82: dict(tw=-.30, sd=-.032, hx=.014, hy=-.025, ln=.07, hz=.085, hp=.018, hw=.042, sh=.052, b=(134, 91, 14), c=(.62, -.75, -.22)),
 100: dict(tw=-.41, sd=-.05, hx=.015, hy=-.026, ln=.085, hz=.105, hp=.02, hw=.05, sh=.062, b=(157, 93, 13), c=(.78, -.58, -.2))}
JAB_G = {
 114: dict(tw=-.41, sd=-.05, hx=.015, hy=-.025, ln=.08, hz=.10, hp=.02, hw=.05, sh=.055, b=(150, 93, 13), c=(.75, -.62, -.2)),
 148: dict(tw=-.25, sd=-.022, hx=.01, hy=-.017, ln=.052, hz=.06, hp=.012, hw=.025, sh=.028, b=(106, 90, 17), c=(.5, -.84, -.25)),
 190: dict(tw=-.06, sd=0, hx=.003, hy=-.011, ln=.018, hz=.02, hp=.004, hw=.004, sh=.008, b=(80, 87, 19), c=(.46, -.84, -.28)),
 235: dict(tw=.022, sd=.006, hx=0, hy=-.005, ln=.002, b='G'), 300: {}}
JAB_A = {
 113: dict(tw=-.47, sd=-.068, hx=.016, hy=-.031, ln=.108, hz=.125, hp=.02, hw=.06, sh=.068, b=(163, 94, 12.5), c=(.8, -.55, -.2)),
 132: dict(tw=-.42, sd=-.058, hx=.015, hy=-.03, ln=.095, hz=.11, hp=.018, hw=.052, sh=.055, b=(144, 94, 14), c=(.7, -.67, -.22)),
 165: dict(tw=-.20, sd=-.018, hx=.008, hy=-.02, ln=.05, hz=.058, hp=.01, hw=.022, sh=.024, b=(100, 90, 17), c=(.5, -.84, -.25)),
 205: dict(tw=-.03, sd=.004, hx=.002, hy=-.012, ln=.015, hz=.018, hp=.003, hw=0, sh=.006, b=(78, 87, 20), c=(.46, -.84, -.28)),
 245: dict(tw=.028, sd=.01, hy=-.006, b='G'), 300: {}}
DIR = {   # directo: empuja el pie de atrás, la cadera se adelanta, el hombro cruza y el codo sigue recto detrás del puño
 0: {},
 14: dict(tw=-.06, sd=-.03, hx=-.016, hy=-.018, ln=.015, hz=-.008, sh=.002),
 32: dict(tw=-.13, sd=-.052, hx=-.024, hy=-.036, ln=.04, hz=.004, sh=.006, b=(80, 82, 15), c=(.45, -.86, -.35)),
 60: dict(tw=.28, sd=-.005, hx=.008, hy=-.043, ln=.105, hz=.068, hw=-.025, sh=.03, b=(89, 84, 16), c=(.5, -.84, -.35)),
 82: dict(tw=.72, sd=.045, hx=.04, hy=-.036, ln=.165, hz=.118, hw=-.04, sh=.055, b=(129, 88, 15), c=(.65, -.7, -.22)),
 100: dict(tw=1.0, sd=.082, hx=.06, hy=-.03, ln=.195, hz=.14, hw=-.05, sh=.07, b=(158, 92, 14), c=(.76, -.6, -.1))}
DIR_G = {
 114: dict(tw=1.03, sd=.086, hx=.062, hy=-.029, ln=.195, hz=.136, hw=-.05, sh=.064, b=(152, 93, 14), c=(.75, -.62, -.1)),
 152: dict(tw=.68, sd=.05, hx=.04, hy=-.027, ln=.13, hz=.085, hw=-.03, sh=.034, b=(104, 91, 17), c=(.55, -.8, -.2)),
 200: dict(tw=.20, sd=.004, hx=.01, hy=-.018, ln=.045, hz=.03, hw=-.002, sh=.01, b=(79, 87, 20), c=(.46, -.84, -.28)),
 246: dict(tw=-.045, sd=-.011, hx=-.005, hy=-.008, ln=.008, hz=.002, hw=.006, b='G'), 300: {}}
DIR_A = {
 114: dict(tw=1.13, sd=.12, hx=.068, hy=-.041, ln=.235, hz=.16, hw=-.07, sh=.072, b=(162, 96, 12.5), c=(.8, -.56, -.05)),
 136: dict(tw=1.10, sd=.125, hx=.066, hy=-.048, ln=.23, hz=.145, hw=-.072, sh=.06, b=(142, 98, 14), c=(.74, -.64, -.05)),
 176: dict(tw=.68, sd=.07, hx=.04, hy=-.038, ln=.15, hz=.088, hw=-.045, sh=.028, b=(97, 94, 17), c=(.55, -.8, -.18)),
 220: dict(tw=.16, sd=.002, hx=.006, hy=-.022, ln=.05, hz=.026, hw=-.002, sh=.008, b=(77, 88, 21), c=(.46, -.84, -.27)),
 260: dict(tw=-.055, sd=-.015, hx=-.008, hy=-.009, ln=.008, b='G'), 300: {}}
UP_D = {   # uppercut: las rodillas bajan, el puño cae junto a la costilla con el codo cerrado y las piernas lo lanzan hacia arriba
 0: {},
 16: dict(tw=-.12, sd=-.07, hx=-.028, hy=-.058, ln=.07, hz=-.008, hp=-.02, sh=-.004),
 38: dict(tw=-.28, sd=-.165, hx=-.06, hy=-.12, ln=.15, hz=0, hp=-.045, sh=-.012, b=(68, 74, -20), c=(.5, -.75, -.7)),
 62: dict(tw=.13, sd=-.095, hx=-.034, hy=-.085, ln=.15, hz=.055, hp=-.05, sh=0, b=(80, 84, -12), c=(.5, -.78, -.42)),
 82: dict(tw=.58, sd=.02, hx=.01, hy=-.012, ln=.085, hz=.10, hp=-.04, hw=-.03, sh=.03, b=(92, 90, 6), c=(.5, -.85, -.2)),
 100: dict(tw=.92, sd=.10, hx=.04, hy=.036, ln=.03, hz=.13, hp=-.04, hw=-.06, sh=.05, b=(95, 92, 22), c=(.52, -.85, 0))}
UP_D_G = {
 118: dict(tw=1.0, sd=.12, hx=.045, hy=.046, ln=.01, hz=.12, hp=-.03, hw=-.06, sh=.05, b=(86, 97, 34), c=(.62, -.78, .1)),
 160: dict(tw=.60, sd=.06, hx=.024, hy=.016, ln=.025, hz=.075, hp=-.01, hw=-.035, sh=.022, b=(68, 92, 36), c=(.55, -.8, -.08)),
 208: dict(tw=.14, sd=.006, hx=.004, hy=-.014, ln=.022, hz=.022, hp=.004, hw=-.004, sh=.004, b=(67, 87, 30), c=(.48, -.83, -.25)),
 256: dict(tw=-.045, sd=-.012, hx=-.005, hy=-.013, ln=.01, hz=.002, b='G'), 300: {}}
UP_D_A = {
 118: dict(tw=1.08, sd=.152, hx=.05, hy=.057, ln=-.018, hz=.14, hp=-.025, hw=-.085, sh=.058, b=(88, 98, 40), c=(.65, -.75, .15)),
 142: dict(tw=1.07, sd=.17, hx=.051, hy=.05, ln=-.032, hz=.122, hp=-.012, hw=-.10, sh=.05, b=(74, 103, 52), c=(.66, -.74, .12)),
 186: dict(tw=.60, sd=.082, hx=.03, hy=.012, ln=.008, hz=.068, hp=0, hw=-.05, sh=.018, b=(62, 97, 46), c=(.55, -.8, -.1)),
 230: dict(tw=.10, sd=-.004, hx=0, hy=-.018, ln=.025, hz=.016, hp=.005, hw=0, sh=.002, b=(65, 88, 32), c=(.48, -.83, -.25)),
 266: dict(tw=-.055, sd=-.017, hx=-.009, hy=-.014, ln=.01, b='G'), 300: {}}

def espejo(claves, giros):
    """La misma mecánica con la otra mano: cambia de lado y usa el giro propio de la mano adelantada."""
    return {f: {k: giros.get(f, 0) if k == 'tw' else -v if k in ('sd', 'hx', 'hw') else v for k, v in d.items()} for f, d in claves.items()}
UP_I = espejo(UP_D, {16: .11, 38: .25, 62: .04, 82: -.27, 100: -.47})
UP_I_G = espejo(UP_D_G, {118: -.52, 160: -.34, 208: -.07, 256: .035})
UP_I_A = espejo(UP_D_A, {118: -.61, 142: -.64, 186: -.38, 230: -.05, 266: .045})
GOLPES = [('hook_izq_golpe', 1, IZQ, IZQ_G), ('hook_izq_aire', 1, IZQ, IZQ_A), ('hook_der_golpe', -1, DER, DER_G), ('hook_der_aire', -1, DER, DER_A),
          ('jab_izq_golpe', 1, JAB, JAB_G), ('jab_izq_aire', 1, JAB, JAB_A), ('cross_der_golpe', -1, DIR, DIR_G), ('cross_der_aire', -1, DIR, DIR_A),
          ('upper_izq_golpe', 1, UP_I, UP_I_G), ('upper_izq_aire', 1, UP_I, UP_I_A), ('upper_der_golpe', -1, UP_D, UP_D_G), ('upper_der_aire', -1, UP_D, UP_D_A)]

# Esquivas, bloqueo y pasos: cada canal lleva sus propias claves, así la cadera sale primero, el tronco la sigue y la cabeza llega al final.
# k0, k1 = giro y caída propios de la pelvis; L* y R* = mano adelantada y mano atrás respecto a la guardia. Cuadros 0 a 100.
CANAL = ['hy', 'hx', 'hz', 'tw', 'ln', 'sd', 'hp', 'hw', 'k0', 'k1', 'Lx', 'Ly', 'Lz', 'Rx', 'Ry', 'Rz']
MOV = {
 # paso de cabeza hacia la mano adelantada: el hombro de atrás entra, el peso va a la pierna delantera y deja cargado el gancho
 'slip_a': dict(hy=((14, -.085), (32, -.145), (54, -.128), (80, -.03), (91, .008)), hx=((7, -.006), (27, .122), (52, .128), (83, -.006)), hz=((30, -.015), (55, -.012)),
   tw=((8, .03), (31, .50), (54, .48), (86, -.035)), ln=((10, .05), (32, .235), (56, .21), (86, -.012)), sd=((6, -.018), (31, .585), (54, .57), (85, -.05)),
   hp=((14, .03), (36, -.10), (60, -.08), (90, .02)), hw=((14, .02), (37, -.185), (60, -.15), (90, .02)), k0=((22, .22), (48, .19), (76, -.02)), k1=((20, .11), (48, .10), (78, -.01)),
   Ly=((30, .02), (60, .01)), Lz=((32, -.02), (62, .015)), Ry=((26, .035), (55, .03), (86, -.008)), Rz=((30, -.015), (60, -.01))),
 # hacia la mano de atrás: baja más, el peso va a la pierna trasera y deja cargado el directo
 'slip_b': dict(hy=((13, -.095), (31, -.155), (54, -.138), (79, -.034), (91, .01)), hx=((7, .006), (27, -.122), (52, -.128), (83, .006)), hz=((30, -.005), (55, 0)),
   tw=((8, -.03), (30, -.47), (54, -.50), (87, .035)), ln=((10, .06), (32, .255), (56, .225), (86, -.012)), sd=((6, .018), (31, -.58), (54, -.575), (85, .05)),
   hp=((14, .03), (36, -.11), (60, -.09), (90, .02)), hw=((14, -.02), (37, .185), (60, .155), (90, -.02)), k0=((22, -.22), (48, -.20), (76, .02)), k1=((20, -.11), (48, -.10), (78, .01)),
   Ly=((26, .035), (55, .03), (86, -.008)), Lz=((30, -.03), (60, -.01)), Ry=((30, .02), (60, .015)), Rz=((32, .01), (62, 0))),
 # tronco atrás: el peso va al pie trasero, la cadera se queda y el mentón se guarda
 'back': dict(hy=((14, -.045), (32, -.078), (55, -.07), (84, -.012)), hx=((26, -.03), (54, -.03), (84, .003)), hz=((26, -.168), (53, -.172), (85, .014)),
   tw=((30, -.20), (56, -.19), (87, .018)), ln=((7, .015), (31, -.565), (54, -.55), (85, .05)), sd=((32, -.10), (56, -.095), (88, .01)),
   hp=((12, .06), (35, .36), (58, .34), (88, -.03)), hw=((34, .03), (60, .02)), k0=((22, -.19), (48, -.17), (78, .015)), k1=((24, -.05), (52, -.05)),
   Ly=((28, -.05), (58, -.035)), Lz=((20, .035), (36, .055), (60, .045), (86, -.006)), Ry=((30, .035), (60, .025))),
 # agachada en U: baja por un lado con las rodillas, pasa por debajo y sube cargado por el otro
 'weave': dict(hy=((9, -.03), (20, -.10), (30, -.19), (46, -.283), (60, -.232), (72, -.12), (84, -.03), (93, .008)), hx=((9, -.06), (18, -.138), (30, -.112), (44, 0), (60, .118), (69, .143), (82, .09), (94, .008)),
   hz=((30, -.02), (48, -.03), (70, -.015)), tw=((10, -.14), (21, -.42), (32, -.33), (47, 0), (62, .35), (72, .425), (84, .23), (95, .01)),
   ln=((20, .10), (32, .245), (48, .362), (62, .30), (75, .15), (88, .01)), sd=((9, -.17), (19, -.47), (30, -.375), (45, 0), (60, .375), (70, .48), (81, .36), (92, .07)),
   hp=((20, -.08), (34, -.24), (50, -.34), (64, -.27), (78, -.10), (91, .01)), hw=((23, .19), (35, .13), (49, 0), (63, -.15), (74, -.18), (87, -.06)),
   k0=((16, -.20), (28, -.15), (42, 0), (57, .16), (67, .20), (80, .08), (93, -.01)), k1=((16, -.12), (28, -.09), (42, 0), (57, .10), (67, .12), (80, .05)),
   Ly=((28, .025), (50, .032), (75, .012)), Lz=((25, -.02), (50, -.03), (76, -.01)), Ry=((32, .025), (52, .032), (78, .012)), Rz=((30, -.012), (55, -.018), (78, -.005))),
 # subir la guardia: rodillas y mentón primero, una mano llega antes que la otra, y el cuerpo se asienta
 'cubre': dict(hy=((22, -.026), (50, -.008), (72, .003)), ln=((26, .055), (56, .012), (80, -.006)), sd=((24, .02), (58, -.006)), tw=((26, .05), (60, -.012)), hp=((18, .07), (50, .015)), hz=((28, -.014), (62, 0)),
   k0=((18, .05), (52, 0)), Ly=((18, -.022), (46, .012), (72, 0)), Lz=((24, .022), (52, -.008)), Ry=((30, -.03), (58, .014), (82, 0)), Rz=((34, .02), (64, -.006))),
 # abrir la guardia: suelta los hombros, crece un poco y vuelve al ritmo
 'abre': dict(hy=((26, .012), (60, -.007), (84, 0)), ln=((28, -.028), (62, .01)), sd=((30, -.022), (66, .006)), tw=((28, -.05), (64, .012)), hp=((24, -.04), (60, .01)), k0=((20, -.04), (56, .006)),
   Lz=((26, .03), (60, -.006)), Ly=((30, -.012), (64, .004)), Rz=((38, .02), (72, -.004)), Ry=((42, -.012), (74, .003))),
 # un paso: empuja (baja), viaja (el tronco va delante de la cadera) y recibe el peso (cede la rodilla)
 'paso': dict(hy=((18, -.012), (48, .008), (82, -.008)), ln=((30, .03), (66, -.004), (86, .01)), hz=((22, -.008), (60, .010), (88, .002)), tw=((26, .032), (62, -.018)), sd=((36, .016), (74, -.006)),
   hp=((34, -.022), (70, .006), (90, -.004)), k0=((22, .05), (60, -.025)), k1=((30, .02), (70, -.008)), Ly=((40, .007), (84, -.009)), Lz=((30, -.008), (66, .006)), Ry=((46, .006), (90, -.008)))}

# Brazos dibujados: (codo en grados, rumbo, altura) y hacia dónde apunta el codo, igual que b y c. El cuerpo es el de las claves de arriba.
# El puño no se va por fuera ni sube más que la sien, el codo sube tarde y al fallar el brazo pasa de largo, se pliega y baja el codo antes de volver.
VIS = {
 'jab': ({26: ((76, 88, 14), (.42, -.88, -.25)), 56: ((98, 89, 9), (.42, -.88, -.22)), 80: ((134, 91, 9), (.56, -.8, -.2)), 100: ((159, 93, 8), (.72, -.66, -.2))},
  {116: ((148, 93, 8), (.68, -.7, -.2)), 150: ((104, 91, 9), (.46, -.87, -.22)), 195: ((78, 88, 15), (.42, -.88, -.26)), 240: ((71, 87, 17), (.42, -.88, -.27))},
  {114: ((164, 94, 7.5), (.74, -.64, -.2)), 136: ((146, 95, 7), (.64, -.74, -.2)), 170: ((101, 92, 8), (.46, -.87, -.2)), 210: ((76, 89, 15), (.42, -.88, -.26)), 250: ((71, 87, 17), (.42, -.88, -.27))}),
 'cross': ({26: ((70, 82, 15), (.4, -.88, -.3)), 58: ((80, 85, 13), (.44, -.86, -.28)), 82: ((127, 89, 10), (.6, -.76, -.18)), 100: ((159, 92, 9), (.74, -.64, -.1))},
  {116: ((149, 93, 9), (.7, -.68, -.1)), 154: ((102, 92, 9), (.5, -.84, -.16)), 204: ((76, 88, 16), (.42, -.87, -.27)), 250: ((68, 86, 21), (.4, -.88, -.3))},
  {116: ((161, 96, 7), (.76, -.62, -.05)), 140: ((138, 98, 6), (.66, -.73, .02)), 180: ((95, 95, 7), (.48, -.86, -.04)), 224: ((74, 89, 16), (.42, -.87, -.24)), 262: ((68, 86, 21), (.4, -.88, -.3))}),
 'hook': ({22: ((66, 80, 17), (.62, -.76, -.24)), 50: ((72, 64, 11), (.88, -.38, -.3)), 78: ((87, 67, 14), (.95, .02, -.24)), 100: ((99, 85, 15), (.95, .16, .02))},
  {118: ((88, 90, 14), (.93, .02, .14)), 156: ((68, 86, 16), (.72, -.66, .02)), 204: ((66, 86, 20), (.46, -.86, -.2)), 250: ((67, 86, 20), (.42, -.88, -.27))},
  {120: ((96, 101, 9), (.92, .1, .3)), 150: ((80, 109, 1), (.8, -.3, .42)), 192: ((66, 99, 6), (.58, -.76, .14)), 236: ((64, 89, 17), (.44, -.86, -.2)), 268: ((67, 86, 20), (.42, -.88, -.27))}),
 'upper': ({18: ((66, 82, 6), (.4, -.9, -.2)), 40: ((68, 78, -14), (.42, -.84, -.45)), 64: ((78, 85, -8), (.42, -.86, -.36)), 84: ((90, 90, 7), (.42, -.9, -.14)), 100: ((94, 92, 21), (.42, -.9, 0))},
  {118: ((82, 95, 29), (.46, -.88, .04)), 160: ((67, 91, 30), (.44, -.88, -.08)), 208: ((67, 87, 25), (.42, -.88, -.24)), 256: ((68, 86, 21), (.42, -.88, -.27))},
  {118: ((84, 96, 35), (.46, -.88, .1)), 146: ((70, 98, 41), (.48, -.87, .06)), 190: ((62, 94, 36), (.44, -.89, -.06)), 232: ((64, 88, 26), (.42, -.88, -.22)), 266: ((68, 86, 21), (.42, -.88, -.27))})}

# Cuerpo dibujado en esquivas, bloqueo y pasos (se suma a MOV y solo se ve; la cabeza no se mueve de donde la pone el combate):
# px, py, pz = la cadera hace contrapeso (metros) · cs, ct, cl = el pecho se ladea, gira e inclina colgado del cuello (radianes)
# L* y R* = mano adelantada y mano atrás (x hacia afuera). Las manos salen tarde, llegan tarde y se pasan un poco: no van pegadas al pecho.
CANV = ['px', 'py', 'pz', 'cs', 'ct', 'cl', 'Lx', 'Ly', 'Lz', 'Rx', 'Ry', 'Rz']
MOVV = {
 'slip_a': dict(px=((10, .012), (30, -.045), (52, -.058), (82, .010)), py=((16, .004), (42, -.012), (74, .003)), pz=((34, -.018), (58, -.012), (86, .004)),
   cs=((12, -.02), (36, .055), (56, .085), (84, -.02)), ct=((12, -.04), (38, .06), (56, .10), (84, -.03)), cl=((14, .02), (40, .085), (58, .06), (88, -.01)),
   Lx=((22, .034), (50, .046), (80, .014)), Ly=((16, -.012), (40, .010), (60, .008), (86, -.010)), Lz=((18, .014), (46, -.006), (62, -.004), (88, .006)),
   Rx=((20, .016), (46, -.020), (64, -.014), (88, .006)), Ry=((20, -.046), (44, -.018), (60, .004), (86, -.014)), Rz=((18, -.018), (42, .034), (58, .040), (84, -.008))),
 'slip_b': dict(px=((10, -.012), (30, .045), (52, .058), (82, -.010)), py=((16, .004), (42, -.012), (74, .003)), pz=((34, -.012), (58, -.016), (86, .004)),
   cs=((12, .02), (36, -.055), (56, -.085), (84, .02)), ct=((12, .04), (38, -.06), (56, -.10), (84, .03)), cl=((14, .02), (40, .085), (58, .06), (88, -.01)),
   Lx=((20, .018), (46, -.018), (64, -.012), (88, .006)), Ly=((20, -.050), (44, -.024), (60, -.004), (86, -.014)), Lz=((18, -.020), (42, .026), (58, .030), (84, -.008)),
   Rx=((22, .022), (50, .034), (80, .012)), Ry=((16, -.012), (40, .012), (60, .010), (86, -.010)), Rz=((18, .008), (46, -.020), (62, -.016), (88, .006))),
 'back': dict(pz=((10, -.008), (32, .050), (54, .056), (84, -.010)), py=((34, -.014), (60, -.010), (86, .004)), cl=((12, .03), (36, -.05), (58, -.075), (86, .025)), ct=((34, -.05), (58, -.07), (88, .02)),
   Lx=((30, -.010), (58, -.012)), Ly=((16, .010), (40, -.040), (60, -.050), (88, .008)), Lz=((14, .030), (38, .070), (58, .050), (86, -.014)),
   Rx=((36, -.016), (60, -.014)), Ry=((18, -.022), (44, .018), (62, .020), (88, -.006)), Rz=((16, .020), (42, -.012), (62, -.014), (88, .004))),
 'weave': dict(px=((8, -.010), (20, .046), (34, .030), (48, 0), (62, -.034), (74, -.050), (90, .010)), py=((26, .006), (48, -.014), (72, .002)), pz=((26, -.020), (48, -.034), (72, -.014), (90, .004)),
   cs=((10, .02), (24, -.07), (40, -.03), (52, .02), (72, .08), (90, -.02)), ct=((10, .03), (26, -.08), (48, 0), (70, .09), (90, -.03)), cl=((12, -.02), (34, .07), (50, .10), (72, .04), (92, -.01)),
   Lx=((24, .012), (50, .010), (68, .040), (84, .012)), Ly=((12, -.030), (34, .006), (52, .026), (72, .004), (90, -.014)), Lz=((14, .016), (36, .022), (54, -.022), (80, -.004)),
   Rx=((10, .014), (24, .036), (50, .008), (76, .014)), Ry=((14, .002), (36, .014), (56, .016), (74, -.026), (92, -.010)), Rz=((16, -.012), (40, -.018), (60, .022), (80, .012))),
 'cubre': dict(py=((24, -.016), (60, .004)), pz=((26, -.012), (62, .003)), cl=((24, .075), (52, .02), (76, -.012)), ct=((28, .05), (62, -.016)), cs=((22, .02), (56, -.01)),
   Lx=((20, .022), (50, -.008)), Lz=((26, .026), (56, -.010)), Ly=((16, -.020), (44, .016), (70, -.004)), Rx=((30, .026), (60, -.008)), Rz=((34, .022), (66, -.008)), Ry=((26, -.030), (54, .018), (80, -.004))),
 'abre': dict(py=((26, .008), (62, -.006)), cl=((26, -.05), (60, .016)), ct=((30, -.045), (66, .012)), Lx=((26, .024), (60, -.006)), Ly=((30, -.030), (64, .008)), Lz=((24, .030), (58, -.008)),
   Rx=((36, .022), (70, -.006)), Ry=((40, -.030), (74, .008)), Rz=((34, .022), (68, -.006))),
 'paso': dict(px=((24, .012), (62, -.008)), py=((20, -.010), (52, .008), (84, -.008)), ct=((28, -.055), (66, .030)), cs=((30, .030), (70, -.014)), cl=((34, .024), (74, -.012)),
   Ly=((26, -.012), (56, .012), (86, -.008)), Lz=((30, .012), (70, -.008)), Ry=((34, -.014), (64, .012), (92, -.006)), Rz=((38, -.010), (76, .006)))}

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
    for n, (nom, canales) in enumerate(MOV.items()):      # segunda fila: esquivas, bloqueo y paso
        raiz = obj('PELEADOR_' + nom, None, (n * 1.5, 2, 0)); raiz.rotation_euler = (R(90), 0, 0)
        c = obj('CTRL_' + nom, raiz, (0, 2, 0)); c.empty_display_type = 'CUBE'; c.empty_display_size = .1
        for k in CANAL:
            c[k] = 0.0
            for f, v in ((0, 0), *canales.get(k, ()), (100, 0)): c[k] = float(v); c.keyframe_insert(f'["{k}"]', frame=f)
        p = raiz
        for nm, y, (a, b, e), (q0, q1), ks in (('cadera', 0, (.45, .16, .32), (1, -1), 1), ('lumbar', .12, (.2, .4, .5), (-.55, .6), 0), ('pecho', .15, (.35, .44, .58), (-.45, .4), 0)):
            q = obj(f'{nm}_{nom}', p, (0, y, 0)); q.rotation_mode = 'XZY'
            drv(q, 'rotation_euler', 0, c, f'({BASE["ln"]}+ln)*{e}', ['ln']); drv(q, 'rotation_euler', 1, c, f'({BASE["tw"]}+tw)*{a}+k0*{q0}', ['tw', 'k0']); drv(q, 'rotation_euler', 2, c, f'-({BASE["sd"]}+sd)*{b}+k1*{q1}', ['sd', 'k1'])
            if ks:
                for i, (k, of) in enumerate((('hx', 0), ('hy', 0), ('hz', -.02))): drv(q, 'location', i, c, f'{BASE[k] + of}+{k}', [k])
            obj(f'v_{nm}_{nom}', q, malla=caja(nm, (-.13 - .03 * (nm == 'pecho'), -.05, -.09), (.13 + .03 * (nm == 'pecho'), .12 + .13 * (nm == 'pecho'), .09))); p = q
        h = obj('cabeza_' + nom, p, (0, .27, 0)); h.rotation_mode = 'XZY'
        drv(h, 'rotation_euler', 0, c, f'.1+hp-({BASE["ln"]}+ln)*.8', ['hp', 'ln']); drv(h, 'rotation_euler', 1, c, f'hw-({BASE["tw"]}+tw)*.93', ['hw', 'tw']); drv(h, 'rotation_euler', 2, c, f'({BASE["sd"]}+sd)*.55', ['sd'])
        obj('v_cabeza_' + nom, h, malla=caja('cabeza', (-.075, .03, -.08), (.075, .23, .11)))
        for m, g in (('L', 1), ('R', -1)):
            o = obj(f'MANO_{m}_{nom}', p); o.empty_display_type = 'SPHERE'; o.empty_display_size = .07; b0 = fk({}).inverted() @ Vector(PUNO[g])
            for i, x in enumerate('xyz'): drv(o, 'location', i, c, f'{b0[i]}+{m + x}', [m + x])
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
        golpe, mano, tipo = nom.split('_')
        pre = [muestra(nom, g, i * 100 / 16) for i in range(17)]; rec = [muestra(nom, g, 100 + i * 200 / 24) for i in range(25)]
        H = T.setdefault(golpe, [None, None]); m = 0 if mano == 'izq' else 1; H[m] = H[m] or [None] * 3; H[m][0] = [v for v, _ in pre]; H[m][1 if tipo == 'golpe' else 2] = [v for v, _ in rec]
        print(nom, 'codo:', *[round(a) for _, a in pre[::2]], '|', *[round(a) for _, a in rec[::2]])
    MV = {}
    for nom in MOV:
        c = bpy.data.objects['CTRL_' + nom]; MV[nom] = []
        for i in range(25): sc.frame_set(int(i * 100 / 24), subframe=i * 100 / 24 % 1); MV[nom].append([round(1000 * c[k]) for k in CANAL])
    s = open(html, encoding='utf8').read(); lin = 'const HKT=' + json.dumps(T, separators=(',', ':')) + ';// golpes animados en Blender (blender/golpes.py)'
    s, n = re.subn(r'^const HKT=.*$', lambda m: lin, s, flags=re.M)
    if n != 1: sys.exit('No encuentro la línea const HKT= en ' + html)
    lin = 'const MVT=' + json.dumps(MV, separators=(',', ':')) + ';// esquivas, bloqueo y pasos animados en Blender (blender/golpes.py)'
    s, n = re.subn(r'^const MVT=.*$', lambda m: lin, s, flags=re.M)
    if n != 1: sys.exit('No encuentro la línea const MVT= en ' + html)
    open(html, 'w', encoding='utf8', newline='').write(s)

def vista(ruta, sal):
    """Copia cada muñeco de golpes.blend (cuerpo y esqueleto incluidos) y le pone al puño y al codo las claves VISTA."""
    bpy.ops.wm.open_mainfile(filepath=ruta); sc = bpy.context.scene
    for nom, g, *_ in GOLPES:
        golpe, mano, tipo = nom.split('_'); pre, con, aire = VIS[golpe]; GV = ((60, 84, 22), (.42, -.88, -.27)); cl = {0: GV, **pre, **(con if tipo == 'golpe' else aire), 300: GV}
        P, Q, H = (bpy.data.objects[n + '_' + nom] for n in ('PUNO', 'CODO', 'hombro')); raiz = bpy.data.objects['PELEADOR_' + nom]
        P.animation_data_clear(); Q.animation_data_clear()
        for f in cl:
            sc.frame_set(f); S = raiz.matrix_world.inverted() @ H.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation
            (c, az, el), (x, y, z) = cl[f]; l = math.sqrt(BR * BR + AN * AN - 2 * BR * AN * math.cos(R(c)))
            P.location = S + l * Vector((g * math.cos(R(az)) * math.cos(R(el)), math.sin(R(el)), math.sin(R(az)) * math.cos(R(el))))
            Q.location = S + Vector((g * x, y, z)).normalized() * .6; P.keyframe_insert('location', frame=f); Q.keyframe_insert('location', frame=f)
        ik = bpy.data.objects['brazo_' + nom].pose.bones['antebrazo'].constraints[0]; sc.frame_set(82)
        def fallo(gr):
            ik.pole_angle = R(gr); bpy.context.view_layer.update(); S, E, W, C = brazo(nom)
            u = (W - S).normalized(); m = lambda v: (v - u * v.dot(u)).normalized(); return (m(E - S) - m(C - S)).length
        ik.pole_angle = R(min(range(-180, 180, 5), key=fallo)); print(nom, 'error del codo', round(fallo(math.degrees(ik.pole_angle)), 3))
    for nom, canales in MOVV.items():      # la segunda fila gana los canales v_* (se ven en el muñeco y salen en HMV)
        c = bpy.data.objects['CTRL_' + nom]
        for k in CANV:
            c['v_' + k] = 0.0
            for f, v in ((0, 0), *canales.get(k, ()), (100, 0)): c['v_' + k] = float(v); c.keyframe_insert(f'["v_{k}"]', frame=f)
        def suma(o, prop, i, k, e):
            d = next(a for a in o.animation_data.drivers if a.data_path == prop and a.array_index == i).driver
            q = d.variables.new(); q.name = 'v_' + k; q.targets[0].id = c; q.targets[0].data_path = f'["v_{k}"]'; d.expression += e
        cad, lum, pec = (bpy.data.objects[f'{n}_{nom}'] for n in ('cadera', 'lumbar', 'pecho'))
        for i, k in enumerate(('px', 'py', 'pz')): suma(cad, 'location', i, k, f'+v_{k}')
        for o, w in ((lum, .5), (pec, .5)):
            for i, k in enumerate(('cl', 'ct', 'cs')): suma(o, 'rotation_euler', i, k, f'{"-" if k == "cs" else "+"}v_{k}*{w}')
        for m, g in (('L', 1), ('R', -1)):
            for i, x in enumerate('xyz'): suma(bpy.data.objects[f'MANO_{m}_{nom}'], 'location', i, m + x, f'+v_{m + x}*{g if x == "x" else 1}')
    bpy.ops.wm.save_as_mainfile(filepath=sal, compress=True)

def expvista(ruta, html):
    bpy.ops.wm.open_mainfile(filepath=ruta); sc = bpy.context.scene; T = {}
    def muestra(nom, g, f):
        sc.frame_set(int(f), subframe=f % 1); S, E, W, _ = brazo(nom); dg = bpy.context.evaluated_depsgraph_get()
        M = (bpy.data.objects['PELEADOR_' + nom].matrix_world.inverted() @ bpy.data.objects['pecho_' + nom].evaluated_get(dg).matrix_world).to_3x3().inverted()
        u, v = (M @ (E - S)).normalized(), (M @ (W - E)).normalized(); return [round(1000 * x) for x in (u.x * g, u.y, u.z, v.x * g, v.y, v.z)]
    for nom, g, *_ in GOLPES:
        golpe, mano, tipo = nom.split('_'); H = T.setdefault(golpe, [None, None]); m = 0 if mano == 'izq' else 1; H[m] = H[m] or [None] * 3
        H[m][0] = [muestra(nom, g, i * 100 / 16) for i in range(17)]; H[m][1 if tipo == 'golpe' else 2] = [muestra(nom, g, 100 + i * 200 / 24) for i in range(25)]
    s = open(html, encoding='utf8').read(); lin = 'const HVT=' + json.dumps(T, separators=(',', ':')) + ';// brazos dibujados, en ejes del pecho (blender/golpes.py expvista)'
    s, n = re.subn(r'^const HVT=.*$', lambda m: lin, s, flags=re.M)
    if n != 1: sys.exit('No encuentro la línea const HVT= en ' + html)
    MV = {}
    for nom in MOVV:
        c = bpy.data.objects['CTRL_' + nom]; MV[nom] = []
        for i in range(25): sc.frame_set(int(i * 100 / 24), subframe=i * 100 / 24 % 1); MV[nom].append([round(1000 * c['v_' + k]) for k in CANV])
    lin = 'const HMV=' + json.dumps(MV, separators=(',', ':')) + ';// cuerpo dibujado en esquivas, bloqueo y pasos (blender/golpes.py expvista)'
    s, n = re.subn(r'^const HMV=.*$', lambda m: lin, s, flags=re.M)
    if n != 1: sys.exit('No encuentro la línea const HMV= en ' + html)
    open(html, 'w', encoding='utf8', newline='').write(s)

ar = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
import os
ar[1:] = [os.path.abspath(x) for x in ar[1:]]
{'crear': crear, 'exportar': exportar, 'vista': vista, 'expvista': expvista}[ar[0]](*ar[1:])
