"""Paso 6: texturas de efectos reutilizables: humo anime (4 variantes), grietas y destello."""
import os, sys, math, numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, zoom
AQUI = os.path.dirname(os.path.abspath(__file__)); SAL = f"{AQUI}/../assets"; ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def ruido(n, k, r): return zoom(r.random((k + 3, k + 3)), n / k, order=3)[:n, :n]
def humo(seed, n=512):
    """R = luz (3 tonos en el sombreador), G = umbral de disolución, A = forma."""
    r = np.random.default_rng(seed); y, x = np.mgrid[0:n, 0:n] / n * 2 - 1; Z = np.full((n, n), -9.); N = np.zeros((n, n, 3)); B = [(0, .05, 0, .50)]
    for i in range(15): a = i / 15 * 6.28 + r.uniform(-.2, .2); q = r.uniform(.36, .52); B.append((math.cos(a) * q, math.sin(a) * q * .92, r.uniform(-.2, .2), r.uniform(.20, .33)))
    for i in range(12): a = r.uniform(0, 6.28); q = r.uniform(0, .35); B.append((math.cos(a) * q, math.sin(a) * q, r.uniform(.15, .35), r.uniform(.14, .24)))
    for bx, by, bz, rr in B: dx, dy = x - bx, y - by; d = rr * rr - dx * dx - dy * dy; z = np.where(d > 0, bz + np.sqrt(np.maximum(d, 0)), -9); k = z > Z; Z[k] = z[k]; N[k] = (np.stack([dx, -dy, np.sqrt(np.maximum(d, 0))], -1) / rr)[k]
    A = gaussian_filter((Z > -8).astype(float), 1.2); mac = np.stack([x, -y, np.sqrt(np.clip(1 - x * x - y * y, 0, 1))], -1); L = np.array([-.5, .72, .48]); s = (gaussian_filter(N @ L, 1.5) * .55 + mac @ L * .55) * .5 + .5; g = ruido(n, 7, r) * .55 + ruido(n, 18, r) * .30 + .30 * np.hypot(x, y); g = (g - g.min()) / (g.max() - g.min()); return np.stack([np.clip(s, 0, 1), g, s * 0, A], -1)
im = np.zeros((1024, 1024, 4)); [im.__setitem__((slice(j * 512, j * 512 + 512), slice(i * 512, i * 512 + 512)), humo(j * 2 + i + 1)) for i in (0, 1) for j in (0, 1)]; Image.fromarray((im * 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS).save(f"{SAL}/humo.webp", quality=86, exact=True)
# grietas radiales: tinta oscura con canto claro
r = np.random.default_rng(6); n = 1024; t = Image.new("L", (n, n), 0); d = ImageDraw.Draw(t)
def grieta(x, y, a, L, w):
    while L > 0 and w > 1:
        q = r.uniform(22, 52); a += r.uniform(-.5, .5); x2, y2 = x + math.cos(a) * q, y + math.sin(a) * q; d.line([x, y, x2, y2], fill=255, width=int(w)); d.ellipse([x2 - w / 2, y2 - w / 2, x2 + w / 2, y2 + w / 2], fill=255); x, y = x2, y2; L -= q; w *= .87
        if r.random() < .30 and w > 4: grieta(x, y, a + r.choice([-1, 1]) * r.uniform(.5, 1.1), L * .55, w * .6)
for i in range(11): grieta(512, 512, i / 11 * 6.28 + r.uniform(-.2, .2), r.uniform(290, 470), r.uniform(15, 25))
for q in (70, 150, 250):
    k = 0
    while k < 6.28: l = r.uniform(.25, .7); p = [(512 + math.cos(k + u * l) * q * r.uniform(.94, 1.06), 512 + math.sin(k + u * l) * q * r.uniform(.94, 1.06)) for u in np.linspace(0, 1, 5)]; d.line(p, fill=255, width=int(12 - q / 35)); k += l + r.uniform(.05, .5)
a = np.array(t) / 255.; luz = np.roll(a, (5, 5), (0, 1)) * (1 - a); y, x = np.mgrid[0:n, 0:n] / n * 2 - 1; f = ss(1, .7, np.hypot(x, y)); hun = .42 * ss(.42, .0, np.hypot(x, y)); A = np.maximum(np.maximum(a * .92, luz * .55), hun) * f; c = np.where(luz > a, 1., .12); Image.fromarray((np.stack([c, c, c, A], -1) * 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS).save(f"{SAL}/grieta.webp", quality=88, exact=True)
