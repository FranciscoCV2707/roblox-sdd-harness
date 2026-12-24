# Probar una ronda del laboratorio en Roblox Studio

Usa `lab playtest` para comprobar la partida del prototipo antes de probarla a mano. Revisa las reglas en el servidor, la réplica en el cliente, el HUD, la victoria y el reinicio. Funciona con recorridos, recolección y retos de equipo. Cada prueba usa un solo jugador local. La conexión a Studio funciona mediante su servidor MCP y prescinde de claves de IA, servicios de pago y plugins de terceros.

## Preparar una copia

Desde la raíz del proyecto, crea un ejemplo o usa el informe de uno existente.

```sh
python harness.py lab build faro --prompt "Recorrido circular con 5 balizas"
python harness.py lab playtest build/lab/faro/run-XXXX/report.json
```

Sustituye `build/lab/faro/run-XXXX/report.json` por el valor de `report` que devolvió la compilación. El segundo comando verifica la copia local y enumera los objetivos sin conectarse a Studio. `preview: true` indica que aún falta jugar.

## Ejecutar la prueba

1. Abre el archivo `game.rbxlx` de esa ejecución en Roblox Studio para Windows o macOS. Déjalo sin publicar, en edición y sin cambios.
2. Activa [Studio MCP](studio-mcp.md) en esa máquina. Usa una sola instancia del controlador y mantén la ventana del juego visible durante la prueba.
3. Consulta las ventanas y sustituye `VENTANA` por el identificador de esa copia.

```sh
python harness.py studio-mcp list
python harness.py lab playtest build/lab/faro/run-XXXX/report.json --studio-id VENTANA --execute
```

Si tarda en cargar, agrega `--delay 8` para esperar ocho segundos después de iniciar. El valor inicial es cuatro. Para exigir una frecuencia mínima en cada muestra agrega, por ejemplo, `--min-fps 30`. El umbral está desactivado de forma predeterminada.

La apertura exige una ventana local detenida, la marca del prototipo y los cuatro scripts originales en sus ubicaciones. Se comparan sus huellas SHA-256 con el XML verificado y se rechaza código adicional fuera de CoreGui. La prueba también necesita que el servidor MCP ofrezca capturas y permita seleccionar Edit, Client y Server. Revisa `python harness.py studio-mcp tools` si el servidor carece de alguna capacidad.

## Interpretar la evidencia

El servidor coloca al personaje sobre cada placa. El contacto físico debe activar las reglas normales del juego. La prueba lee los atributos de progreso, objetivos activados, ronda y victoria sin escribirlos. El cliente debe reflejar esos mismos datos, mostrar el indicador de estado y mantener el texto dentro de su espacio. Tras ganar, la prueba espera el reinicio automático y verifica que la ronda dos empiece en cero.

Cada intento guarda su evidencia junto al informe de compilación, en una carpeta `playtest-…`.

| Archivo o campo | Qué revisar |
|---|---|
| `inicio.png` y `victoria.png` | Encuadre, contraste, estado de la partida y composición. Las capturas idénticas o insuficientes cuentan como incidencias. |
| `result.json` → `steps` y `reset` | Datos del servidor y del cliente al comenzar, en cada placa y al reiniciar. Los FPS se estiman en ventanas de 12 fotogramas. |
| `console` | Conteo por cliente y servidor del historial disponible en LogService. Los errores bloquean la prueba y las advertencias quedan para revisión. Se omite el contenido de los mensajes. |
| `stage`, `stopped` e `issues` | Último paso, confirmación de parada e incidencias. Si falla la conexión o una comprobación, puede quedar evidencia parcial. |
| `passed` y `studio` | Un recorrido real completo y sin incidencias marca `demo-tested`. Un doble MCP mantiene `studio` en `pending`. |

Si el inicio o la parada quedan sin confirmar, revisa la ventana de Studio y detén la simulación antes de repetir. El comando carece de acciones de guardado y publicación. Revisa las capturas por si muestran información personal antes de compartirlas.

## Alcance

El desplazamiento por placas comprueba contactos y reglas. Todavía hay que recorrer el mapa con los controles reales, revisar accesibilidad y probar varios jugadores simultáneos, especialmente en modo `team`. Las muestras de FPS corresponden a esa ventana y equipo. El resultado mantiene pendientes la aprobación del juego y las pruebas multijugador.

Las pruebas automatizadas de este adaptador usan un servidor MCP simulado por entrada y salida estándar. Ejecuta `python -m unittest discover -s tests -p test_labstudio.py` para repetirlas sin Studio. Para acreditar una partida real se requiere la ejecución anterior en la aplicación.

Consulta también [las herramientas oficiales de Studio MCP](https://create.roblox.com/docs/studio/mcp) y [LogService](https://create.roblox.com/docs/reference/engine/classes/LogService).

## Escenarios con economía

Cuando la receta lleva reglas personalizadas, la vista previa muestra la ruta de Lune en `order` y el saldo, los puntos y el conjunto de acciones en `economy`. La visita puede empezar por otra placa si la primera requiere recursos. El recorrido compara la secuencia admitida por las reglas con los atributos del servidor, los replicados al cliente y el HUD. Una discrepancia detiene la prueba. También comprueba que saldo y puntos vuelvan a cero en la siguiente ronda.

El personaje se coloca sobre cada placa para comprobar contactos y progreso. El recorrido no demuestra que un jugador sepa orientarse o que todas las rutas a pie funcionen con su avatar.
