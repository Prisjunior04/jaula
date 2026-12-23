# Jaula: solo puños

Juego de boxeo en el navegador. Ábrelo desde GitHub Pages para usar el modo cámara (la imagen se procesa solo en tu dispositivo, no se envía ni se guarda).

Incluye MediaPipe Tasks Vision (Apache 2.0), ver cam/MEDIAPIPE_README.md.

La forma de los brazos, el torso y la cabeza se ajustó sobre la malla base de [MakeHuman](https://github.com/makehumancommunity/makehuman) (recursos CC0).

Los golpes (jab, directo, gancho y uppercut), las esquivas, la entrada y salida del bloqueo y los pasos están animados en Blender: `blender/golpes.blend`. Para retocarlos y pasarlos al juego, ver las instrucciones al inicio de `blender/golpes.py`.

El público y las pantalonetas también salen de Blender: `blender/publico.py` (tipos de espectador, ropa y poses) y `blender/pantaloneta.py` (tela con pliegues simulados). Las fotos de fichas, noticias, cartas y carteles las toma el propio juego del peleador 3D.
