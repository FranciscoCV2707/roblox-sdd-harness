# Parcelas y generadores

Reclama un control libre. Una parcela tiene una cuadrícula de 3 × 3 y empieza con 24 fichas de ensayo. El control cambia la orientación del generador entre horizontal y vertical. Acércate a una casilla activa para colocar la máquina sobre dos celdas contiguas. La franja señala la dirección de la segunda celda.

Cada generador cuesta 12 fichas. El extremo luminoso permite cobrar 6 fichas cada diez segundos. El extremo de devolución permite retirar el generador, recuperar las 12 fichas y liberar ambas celdas. La primera colocación cumple el hito de construcción. La mecánica usa fondos propios de sesión, independientes del progreso del juego y de Robux.

El servidor asigna una parcela por jugador y mantiene `PlotNumber`, `PlotCredits` y `PlotInside`. Recalcula la proximidad, el dueño, la orientación, la ocupación y el saldo. Cada operación válida sustituye los controles con una nueva revisión. Un control anterior deja de funcionar. Salir de los límites cambia la marca de zona. Al desconectarse se vacían las celdas y se devuelve la parcela al grupo disponible.

## Comprobación

- Ejecuta `lune run tools/gameplay/check-Plot.luau` desde el harness para probar reclamaciones simultáneas, límites, doble gasto, giro, cobro y reinicio.
- En Studio con dos jugadores, intenta ocupar la misma parcela y activa un generador ajeno. Solo el propietario debe poder operar. Gira el control después de construir, retira el generador y verifica que se liberen las dos celdas originales.
- Desconecta al propietario mientras está pendiente una producción y reclama el espacio desde otra cuenta de prueba. La sesión nueva debe comenzar vacía con 24 fichas.
