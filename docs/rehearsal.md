# Ensayos en Studio

En una copia local generada por `playable`, ejecuta `python harness.py verify`. El ensayo lee la huella de la compilación y prepara un lugar independiente que lleva un identificador aleatorio. El lugar que se entrega al jugador es `build/game.rbxlx`. Las copias instrumentadas son solo para desarrollo.

## Captura de arranque

1. Ejecuta `python harness.py rehearsal prepare` y abre `build/rehearsal.rbxlx` en una sesión local de Studio sin publicar, con el servidor MCP habilitado.
2. Obtén el identificador con `python harness.py studio-mcp list`.
3. Ejecuta `python harness.py rehearsal run --studio-id ID`. Se comprueban la sesión y la copia, se inicia Play y se buscan la escena, el panel y el evento de red en el cliente. El proceso comprueba la consola, obtiene una captura y solicita detener Play incluso si falla la comprobación. Revisa la ventana si Studio pierde la conexión.

El archivo `build/rehearsal.json` conserva la huella de la captura y la consola, sin copiar mensajes de chat. Una segunda prueba requiere una copia nueva si la consola todavía contiene el testigo anterior. Utiliza la sesión exclusivamente para esta prueba. Si pruebas una instancia sin interfaz, debe ofrecer las mismas herramientas del puente MCP, incluida captura. Una capacidad ausente deja el ensayo pendiente.

## Ronda de Faro

Ejecuta `python harness.py studio-test prepare`, abre `build/studio-test.rbxlx` **en Studio de escritorio**, verifica el ID y ejecuta `python harness.py studio-test run --studio-id ID --min-fps 30`. El controlador usa StudioTestService. Los dos clientes envían por el evento de juego sus tres pistas y confirmaciones. Se comprueba la luz, el voto de una sola persona, la revancha al segundo voto y la existencia de un único panel por cliente. El resto de juegos conserva su adaptador de Studio. Para un proyecto de un solo jugador como Jardín usa la captura de arranque y prueba el recorrido individual.

La medición de 60 fotogramas por cliente es una muestra inicial. La comprobación del abandono, el reemplazo, el uso de teléfonos y las sesiones de rendimiento completas siguen en la ficha de prueba. Consulta la [guía de Studio](studio-test.md).
