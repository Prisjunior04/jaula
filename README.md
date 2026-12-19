# Jaula: solo puños

Juego de boxeo en el navegador. Ábrelo desde GitHub Pages para usar el modo cámara (la imagen se procesa solo en tu dispositivo, no se envía ni se guarda).

## Modo cámara: captura fiel

Con la captura fiel (opción por defecto en «Jugar con cámara»), tu peleador reproduce tu cuerpo en tiempo real: copia la dirección de cada hueso (brazo, antebrazo, mano, muslo y pierna), el giro de la cadera y de los hombros por separado, la inclinación del tronco, la cabeza (giro, cabeceo y ladeo), los hombros y la altura de la cadera. No hay golpes ni posturas prefabricadas. Un golpe sale cuando tu puño se mueve rápido; la dirección decide cuál es: hacia delante es un recto, cruzando es un gancho y subiendo es un uppercut. Empujar despacio, mantener el brazo estirado, bajar los brazos o inclinarte no lanzan golpes. El golpe conecta y hace daño si el guante que mueves tú llega al rival. Como una cámara calcula mal la distancia hacia la pantalla, el brazo puede verse un poco corto: si el golpe va dirigido al rival y está a la distancia normal de ese golpe, cuenta igualmente. La guardia se pone en cuanto subes las dos manos a la cara (de la barbilla a delante de la cara) con los brazos recogidos, y se mantiene mientras las tengas ahí. Para eso se mira la posición en la imagen, que la cámara calcula bien, y no la distancia hacia la pantalla. Las piernas se copian cuando la cámara te ve el cuerpo entero.

Para que la cámara te siga bien:
- Ponte a 2–3 m, de frente y con buena luz, sin contraluz.
- Que se te vea al menos de la cabeza a la cintura, y el cuerpo entero si quieres que copie las piernas.
- Calibra en guardia, quieto, con las dos manos a la altura de la cara.

La velocidad de los puños que se muestra es una estimación a partir de la imagen: una sola cámara no puede medir la fuerza real de un golpe.

El modo «Asistido» conserva el control anterior (reconoce el golpe y lo hace con las animaciones del juego).

## Pruebas de la captura

`node pruebas/mocap.js` carga el juego en un navegador sin pantalla, le da poses corporales conocidas y compara tu movimiento, los puntos detectados y el esqueleto 3D del peleador. Detalles en `pruebas/README.md`.

Incluye MediaPipe Tasks Vision y sus modelos Pose Landmarker lite y full (Apache 2.0), ver cam/MEDIAPIPE_README.md.
