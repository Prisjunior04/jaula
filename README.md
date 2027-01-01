# MMA X Boxing

Juego de boxeo en el navegador. Ábrelo desde GitHub Pages para usar el modo cámara (la imagen se procesa solo en tu dispositivo, no se envía ni se guarda).

Incluye MediaPipe Tasks Vision (Apache 2.0), ver cam/MEDIAPIPE_README.md.

La forma de los brazos, el torso y la cabeza se ajustó sobre la malla base de [MakeHuman](https://github.com/makehumancommunity/makehuman) (recursos CC0).

Los golpes (jab, directo, gancho y uppercut), las esquivas, la entrada y salida del bloqueo y los pasos están animados en Blender: `blender/golpes.blend`. Para retocarlos y pasarlos al juego, ver las instrucciones al inicio de `blender/golpes.py`. Esas tablas mandan en el combate (alcance y daño). Lo que se dibuja encima —hombros, codos, contrapeso de la cadera y manos— sale de `blender/golpes_vista.blend` y se puede retocar sin cambiar el combate.

Las patadas (giro, alta, al cuerpo y lateral) vienen de capturas de movimiento del [Open Motion Project by ACCAD / The Ohio State University](https://accad.osu.edu/research/motion-lab/mocap-system-and-data) ([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)), y el rodillazo de [Universal Animation Library 2](https://quaternius.itch.io/universal-animation-library-2) de Quaternius (CC0). Todas están adaptadas con `blender/patada.py` (reflejadas si hace falta, giradas, recortadas y mezcladas con la guardia).

El público y las pantalonetas también salen de Blender: `blender/publico.py` (tipos de espectador, ropa y poses) y `blender/pantaloneta.py` (tela con pliegues simulados). Las fotos de fichas, noticias, cartas y carteles las toma el propio juego del peleador 3D.

## Carpetas

- `idioma/`: el juego está escrito en español; `en.js` tiene las frases en inglés, una por línea, y `idioma.js` las aplica.
- `reto/`: el reto del día (la lista de retos, los premios y la racha).
- `legal/` y `legal/en/`: textos legales en español e inglés.
