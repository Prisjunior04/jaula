# Jaula: solo puños

Juego de boxeo en el navegador. Ábrelo desde GitHub Pages para usar el modo cámara (la imagen se procesa solo en tu dispositivo, no se envía ni se guarda).

## Modo cámara: captura fiel

Con la captura fiel (opción por defecto en «Jugar con cámara»), tu peleador reproduce tu cuerpo en tiempo real: copia la dirección de cada hueso (brazo, antebrazo, mano, muslo y pierna), el giro de la cadera y de los hombros por separado, la inclinación del tronco, la cabeza (giro, cabeceo y ladeo), los hombros y la altura de la cadera. No hay golpes ni posturas prefabricadas: los golpes que reconoce la cámara solo deciden qué cuenta para el juego, y un golpe conecta si el guante que mueves tú llega al rival. Las piernas se copian cuando la cámara te ve el cuerpo entero.

La velocidad de los puños que se muestra es una estimación a partir de la imagen: una sola cámara no puede medir la fuerza real de un golpe.

El modo «Asistido» conserva el control anterior (reconoce el golpe y lo hace con las animaciones del juego).

## Pruebas de la captura

`node pruebas/mocap.js` carga el juego en un navegador sin pantalla, le da poses corporales conocidas y compara tu movimiento, los puntos detectados y el esqueleto 3D del peleador. Detalles en `pruebas/README.md`.

Incluye MediaPipe Tasks Vision y sus modelos Pose Landmarker lite y full (Apache 2.0), ver cam/MEDIAPIPE_README.md.
