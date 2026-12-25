# Recorrido de Studio para juegos generados

La fase `qa` prepara una copia independiente de `world/game.rbxlx`. El juego que se entrega no lleva los controles de prueba. La preparación y las pruebas de lógica sin Studio dejan el resultado en `pending`. Para comprobar la ronda, abre `qa/copy.rbxlx` en Roblox Studio local en modo Edición. Conserva el archivo sin cambios y nunca lo publiques.

Guarda en `$qa` la ruta relativa de esa carpeta, por ejemplo `build/production/mi-juego/main-<identificador>/qa`. En PowerShell puedes listar las instancias, elegir la copia recién abierta y ejecutar la prueba. Usa el identificador real que devuelve el primer comando.

```powershell
python harness.py studio-mcp list
python harness.py production studio $qa --execute --studio-id ID
python harness.py production studio $qa
```

Si Studio MCP no está disponible, ejecuta el contenido de `qa/driver.luau` en la barra de comandos de esa misma copia en Edición. Copia el JSON completo que sigue a `RBX_RESULT=` en un archivo local de hasta 64 KiB, por ejemplo `build/observacion.json`.

```powershell
python harness.py production studio $qa --import-result build/observacion.json
```

El controlador usa [StudioTestService](https://create.roblox.com/docs/reference/engine/classes/StudioTestService) con un jugador en solitario o dos clientes para juegos de varias plazas. Comprueba que se trate de una sesión local sin publicar y con el identificador de la copia. El servidor coloca avatares en las estaciones e invoca los mismos controladores que los botones de proximidad. El cliente simula mantener el acelerador al ocupar el vehículo. Los recorridos de carrera, supervivencia y conducción dependen del tiempo de simulación real del servidor.

En cooperativo se alternan los jugadores entre objetivos. En partidas individuales con varias plazas se comprueba que el segundo jugador siga en su propia ronda. Se revisan cada avance, el inventario y la puntuación, la victoria, el reinicio, la presencia del HUD y su texto. Se exigen al menos 60 cuadros por cliente y se registra memoria, peor duración de cuadro y tiempo de ida y vuelta de la consulta al cliente. El límite predeterminado es de 24 FPS. Puedes añadir `--min-fps 30 --max-memory-mb 1500 --max-frame-ms 120` al ejecutar o importar. Cero desactiva el umbral correspondiente. El comando sin opciones lee el resultado guardado con los límites originales.

El informe `studio-result.json` queda junto a la carpeta `qa`. Se comprueba su relación con el diseño, la compilación y el controlador actuales. `passed` indica si se observaron todos los resultados y se cumplieron los límites. `origin` distingue una respuesta de MCP de una importación manual. Estos son informes locales editables, sin certificación de procedencia. La prueba no mide la capacidad máxima de jugadores, la experiencia de desplazamiento manual, las compras reales ni la calidad visual o sonora. Revisa también los controles físicos, la legibilidad y la mezcla en dispositivos de destino.

## Salas y misiones

La compilación ejecuta en Lune las pruebas de cada conjunto de reglas seleccionado sobre los archivos exportados. El resultado queda en `world/mechanics.tap`. `size` muestra los bytes del lugar y del código exportado. Esas medidas permiten comparar versiones, sin predecir FPS.

La copia de Studio comprueba que cada sala haya arrancado, ambos portales y el número de piezas. Para una misión con `requires` comprueba el rechazo previo y simula la señal de finalización en servidor. La lista `simulated_milestones` distingue esas señales de una interacción física real. La auditoría comercial solicita `play_<sala>` por separado. Comprueba la actividad completa, su objetivo, el regreso y los controles en una partida real antes de marcar esa casilla.
