# Interfaz de la partida y música por actividad

En una ejecución profesional, el HUD utiliza la paleta, tipografía, esquinas, margen y contorno de una propuesta generada. La distribución puede ser centrada (`hud`), panorámica (`hotbar`) o lateral (`rail`). La selección automática compara las puntuaciones técnicas de las propuestas elegibles. En caso de empate elige por letra. La puntuación solo mide aspectos técnicos.

Abre el diario con el botón junto al objetivo. Comprueba el inventario de la ronda, las herramientas, los saldos de las actividades disponibles y el progreso de las misiones. Puedes silenciar la música sin silenciar los efectos. Prueba también el foco del mando y los botones táctiles en una pantalla pequeña. Verifica los atributos `Variant`, `Layout` y `Design` de `PlayerGui.CourseHUD` al comparar el aspecto en Studio. El diario muestra los datos del servidor. La tienda conserva su propio controlador y sus comprobaciones de recibos.

El instalador verifica la huella del paquete, el tamaño y el formato del JSON. Elige solo los parámetros gráficos de la pantalla de juego. Mantiene los ejemplos completos de otras pantallas en el ZIP para revisión. Los scripts de esas demos y sus objetos de ejemplo quedan fuera del lugar.

## Prueba de sonido

Comprueba el atributo `State` de `PlayerScripts.AdaptiveAudio` al entrar y al salir de cada actividad. La actividad tiene prioridad sobre la música de la misión. Las carreras y combates activan acción. Los diálogos reducen el fondo. El laberinto y las patrullas usan tensión. Al cruzar arcos, encontrar la llave o terminar actividades se emiten señales cortas. El mezclador solo reproduce los sonidos cuyos IDs revisados estén instalados. Consulta la [guía de producción](game-production.md) para preparar ese ensayo.
