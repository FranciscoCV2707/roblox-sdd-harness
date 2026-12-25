# Pruebas repetibles de las plantillas

Para garantizar 100 rondas nuevas usa `python harness.py stress --full`. Sin una cantidad explícita el [perfil de CPU](perfiles.md) elige 10, 50 o 100 rondas. Con Lune ya instalado, ejecuta `python harness.py stress --json`. Prueba las tres plantillas del harness en archivos temporales. Los ensayos son locales, no abren Studio ni consumen servicios de IA. Para aislar una prueba usa, por ejemplo, `python harness.py stress --game cooperativo --rounds 50 --seed 91`. Se permiten entre 1 y 500 rondas.

| Escenario | Trabajo con 100 rondas y semilla 42 |
| --- | --- |
| cooperativo | 100 partidas de tres aciertos y revancha, desconexión, reemplazo, rechazo de una pista antigua y otra partida. Verifica los límites de piezas y luces del escenario. |
| obby | 800 vueltas lógicas con tiempos aleatorios reproducibles, intentos fuera de orden, contactos repetidos y mejor marca individual. |
| creativo | 64 400 ediciones válidas con validación de propietario, cambios de material, límite de historial, deshacer y limpieza. |

Faro incorpora el controlador del servidor, las acciones de cliente y el escenario de QA de Studio. Lune simula jugadores, reloj, servicios y transporte local. Los otros dos casos ejercitan las reglas puras de sus módulos. Este comando comprueba los ejemplos distribuidos en `tools/playable`, incluso al ejecutarlo en un juego personalizado. Los resultados no acreditan el código modificado de tu juego, la física, la interfaz, el rendimiento o las pruebas reales multijugador. El estado de Studio queda pendiente.
