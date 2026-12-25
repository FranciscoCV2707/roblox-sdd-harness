# Patrulla, técnico y mascota

Entra en la zona de drones. En el puesto de la izquierda pulsa **Enviar al técnico**. El técnico recorre el laberinto hasta el faro, se queda tres segundos para repararlo y vuelve a su base. La luz cambia de rojo al color secundario. Se acredita una reparación en el atributo de sesión `BeaconRepairs` y se emite el evento de servidor `Completed` para quien encargó el trabajo. El puesto vuelve a admitir solicitudes veinte segundos después. La orden se cancela si el jugador muere o abandona el área.

En el puesto derecho activa un dron acompañante. Si está a menos de diez studs, reduce de diez a cinco puntos el daño del vigía. La mascota se retira en el mismo puesto o al abandonar el área. El vigía recorre cuatro puntos de patrulla, ve hasta treinta studs en su cono frontal y detecta movimiento a trece incluso detrás de una pared. La percepción de ruido se estima a partir de la velocidad. Busca el último punto observado durante tres segundos. Solo golpea con visión despejada y a seis studs o menos. Entre ataques transcurren dos segundos.

Los agentes usan rutas en una cuadrícula de 13 por 13 celdas y recalculan su recorrido al cambiar de destino. La cuadrícula y las barreras pertenecen a esta sala. Para cambiar el diseño, edita `Actors.cell` y revisa los puntos de patrulla. No hay navegación en mapas arbitrarios ni persistencia de mascotas.

## Comprobación

- Ejecuta `lune run tools/gameplay/check-Actors.luau` desde el harness para revisar caminos, obstáculos, percepción, enfriamiento y propiedad de la orden.
- En Studio entra con dos jugadores. Activa el puesto a la vez y comprueba que solo uno recibe crédito. Abandona el área con una orden activa y verifica que otro jugador pueda solicitarla.
- Pasa detrás de una barrera, vuelve a moverte y observa la búsqueda. Compara el daño de contacto con y sin un dron próximo. Comprueba que no quede ninguna mascota al salir.

Las pruebas locales cubren las reglas. La visibilidad, el movimiento y los controles requieren una partida en Studio.
