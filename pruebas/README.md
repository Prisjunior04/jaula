# Pruebas de la captura de movimiento

`mocap.js` comprueba lo fiel que es el peleador a tu cuerpo sin necesitar cámara: carga el juego en Chromium sin pantalla
(con Playwright) y le da, como si vinieran del detector, poses corporales sintéticas conocidas: guardia, jab explosivo y
lento, directo con giro de cadera, gancho, uppercut, brazo extendido quieto, bajar los brazos, inclinarse, agacharse,
cabeza y un paso. Usa un reloj virtual, así que las medidas son exactas y repetibles.

Para cada movimiento compara, fotograma a fotograma, el movimiento real (la pose sintética), los puntos que recibe el
juego (con temblor añadido, como el detector real, y con su retraso) y el esqueleto 3D del peleador:

- **Diferencia de trayectoria**: ángulo entre cada hueso real y el del peleador (brazos, antebrazos, muslos, piernas,
  línea de hombros, caderas, columna y mirada).
- **Retraso**: desplazamiento en el tiempo que mejor alinea la muñeca real con la del peleador.
- **Estabilidad**: temblor de la muñeca del peleador cuando la real está quieta (aceleración por fotograma y desviación en mm).
- **Velocidad**: velocidad máxima de la muñeca real y la del peleador (lento frente a explosivo).
- **Guardia**: en qué porcentaje del tiempo está puesta y cuánto tarda en ponerse al subir las manos (guardia normal,
  cerrada y baja). No debe ponerse con los brazos bajados ni con el brazo estirado.
- **Pelea** (`--pelea`): el rival ataca de verdad durante 25 s; daño recibido con la guardia puesta frente a con los brazos bajados.
- **Impacto**: con el rival quieto delante a 0,8, 1 y 1,3 m, si cada golpe (jab, directo, gancho, gancho rápido,
  uppercut) conecta o falla y cuánto daño hace, y que empujar despacio no genera golpes.

```
npm i -D playwright            # si no lo tienes
node pruebas/mocap.js                          # captura fiel
node pruebas/mocap.js --modo=asistido          # el control anterior, para comparar
node pruebas/mocap.js --fps=60 --lat=25        # con un detector más rápido
node pruebas/mocap.js --real=0.45              # como una cámara de verdad: profundidad aplastada (x0,45) y con más
                                               # temblor, y muñeca borrosa (poca confianza) en los golpes rápidos
node pruebas/mocap.js --real=0.45 --fps=15 --lat=90 --ruido=0.01   # móvil lento
node pruebas/mocap.js --foto=directo --salida=foto.png   # foto del juego con el panel de medidas
```

Dentro del juego, «Medidas de la captura (prueba)» en el panel de la cámara muestra durante la pelea tu esqueleto
(amarillo) junto al del peleador (rojo), de frente y de lado, con el retraso medido, el temblor y la diferencia en grados,
junto a la vista de la cámara con los puntos detectados.
