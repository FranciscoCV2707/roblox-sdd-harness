Define objetivo, límites de giro y zona de seguimiento. Asigna un único controlador local de CurrentCamera. Calcula el punto deseado, comprueba obstáculos desde el objetivo y aproxima la cámara sin cruzar paredes. Suaviza la vuelta con 1 - exp(-k * dt).

Mantén separado el desplazamiento de impacto. Guarda y restituye CameraType, CameraSubject y campo de visión al salir o reaparecer. Compara esquinas, techo bajo y cambios de vista a 30 y 60 FPS. Comprueba que se distinguen jugador y amenaza.
