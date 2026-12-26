# YUNQUE (nombre provisional) · Etapa 1: demo visual

Demo jugable para navegador móvil hecha con HTML, JavaScript y Three.js (WebGL 2). No necesita compilación.

## Probarla

Los módulos de JavaScript y los GLB no se cargan con doble clic (`file://`); hace falta un servidor:

```bash
cd yunque
python3 -m http.server 8000     # abrir http://localhost:8000
```

Con GitHub Pages activado, queda en `/yunque/` del sitio.

| | Celular | Computadora |
|---|---|---|
| Moverse | Arrastrar en la mitad izquierda (poco = caminar, mucho = correr) | WASD o flechas, Shift = caminar |
| Cámara | Arrastrar en la mitad derecha | Arrastrar con el ratón |
| Golpe | Botón del puño | Espacio o J |

- Botón **Calidad**: Alta o Rendimiento. El juego nunca la baja solo; si va por debajo de 40 FPS durante unos segundos, lo sugiere.
- `?fps=1` muestra FPS, llamadas de dibujo y triángulos. `?calidad=rendimiento` fuerza el perfil.

## Archivos

```
index.html, css/            página e interfaz mínima
src/main.js                 arranque y bucle
src/materiales.js           sombreado anime: héroe, contorno, rostro, escenario, follaje, cielo
src/heroe.js                animaciones, expresiones, muelles de faja y coleta
src/golpe.js                tiempos del puñetazo (anticipación, salida, impacto, pausa)
src/efectos.js              humo, ondas, trazos, grietas, escombros (reservas fijas)
src/objetos.js              bloques, cajas, barriles y conos: empuje y rotura
src/escena.js, lod.js       plaza, sombra, colisiones, mallas ligeras
src/camara.js, controles.js, sonido.js, calidad.js, recursos.js
assets/                     GLB, texturas y luz precalculada que usa el juego
blender/                    fuentes editables (.blend) y scripts que generan todo
vendor/                     Three.js 0.188 incluido, sin depender de internet
```

## Rehacer los modelos en Blender

`blender/heroe.blend` y `blender/plaza.blend` se abren directamente. Para regenerar desde cero (Blender 5.x):

```bash
pip install bpy pillow scipy          # Blender como módulo de Python
cd yunque/herramientas && npm install # compresor de GLB
cd ../blender && ./construir.sh       # o:  ./construir.sh heroe  /  ./construir.sh plaza
```

Con Blender de escritorio: `blender -b -P 01_heroe.py`, luego 02 y 03 en orden (instalar antes `pillow` y `scipy` en su Python).
Si retocas `heroe.blend` a mano, exporta a GLB con las pistas NLA y pásalo por `herramientas/comprimir.mjs`.

| Script | Qué hace |
|---|---|
| `00_extraer_base.py` | Complexión del cuerpo. Solo si quieres cambiarla |
| `01_heroe.py` | Cabeza, pelo, ropa (pantalón con simulación de tela), botas, pesos |
| `02_pintar.py` | UV, atlas de color, ojos/cejas/bocas, oclusión |
| `03_animar_exportar.py` | Esqueleto, reposo, caminar, correr, golpe, GLB |
| `04_texturas.py` | Piedra, ladrillo, hojas, letreros, cielo |
| `05_plaza.py` | Plaza, horneado de luz, objetos rompibles. `--rapido` para iterar |
| `06_efectos.py` | Humo y grietas |
| `07_reexportar_plaza.py` | Exporta la plaza desde el .blend sin rehornear la luz (después, comprimir) |

## Créditos

- Anatomía base (torso, brazos y manos) y pesos iniciales: MakeHuman / MPFB2, recursos CC0. Cabeza, rostro, pelo, ropa, animaciones y escenario son propios.
- Three.js y meshoptimizer: licencia MIT.
