# Evaluar la pieza dentro de Roblox Studio

La captura asistida usa el [servidor MCP integrado en Studio](https://create.roblox.com/docs/studio/mcp) en Windows o macOS. Requiere una revisión de arte vigente, el lugar verificado generado por el harness y una copia local sin publicar. Funciona con cualquier género de juego. No instala programas, publica experiencias ni llama a servicios de generación.

## Preparar la prueba

1. Comprueba que el juego contiene la pieza correcta. Ejecuta `python harness.py verify` y genera su revisión con `art render` si cambió el GLB.
2. Ejecuta `python harness.py art capture-prepare pieza`. Sustituye `pieza` por el identificador del encargo. Abre el archivo indicado en `open_local`, sin guardarlo en la nube. Se trata de una copia con una carpeta marcadora que identifica la revisión y la compilación. El original permanece intacto.
3. Crea una captura PNG del juego en un dispositivo móvil de prueba o con el emulador de dispositivos de Studio. Guárdala dentro del proyecto, por ejemplo en `build/movil.png`. Registra después el dispositivo o la emulación utilizados. El emulador ayuda a revisar la composición y los controles. Para evaluar el rendimiento del teléfono se necesita el dispositivo real.
4. Desactiva el emulador y detén la simulación. Usa un solo controlador en esa ventana. Habilita MCP y ejecuta `python harness.py studio-mcp list`. Obtén el identificador de la copia local abierta. Puede cambiar al cerrar el lugar.

## Capturar dos vistas

El primer comando comprueba los archivos e imprime el plan sin abrir MCP. El segundo inicia y detiene el cliente de prueba. Ajusta las coordenadas de ejemplo en studs. El objetivo de la cámara está en `--target` y la posición del acercamiento en `--detail`.

```powershell
python harness.py art capture pieza --studio-id ID --detail 2 4 6 --target 0 3 0 --mobile build/movil.png
python harness.py art capture pieza --studio-id ID --detail 2 4 6 --target 0 3 0 --mobile build/movil.png --execute
```

Por defecto la primera imagen usa la cámara del jugador. Para probar una posición concreta añade `--play 8 6 18`. Ambas posiciones personalizadas miran al mismo objetivo. Usa `--delay 10` si el cliente necesita más tiempo de carga. El intervalo permitido va de 0 a 30 segundos. La crítica adicional con `--vision modelo:etiqueta` usa la ruta de visión local ya configurada.

El harness confirma el marcador y el modo de edición local antes de iniciar. Durante la prueba controla solo la cámara del cliente mediante instrucciones Luau fijas y pide imágenes a `screen_capture`. Intenta detener la simulación aunque falle una captura. Si Studio pierde la conexión, revisa la ventana y detén la simulación antes de repetir. Si el juego sustituye su cámara, faltan herramientas MCP o el servidor no entrega imágenes compatibles, usa el flujo manual `art studio` de [la guía de arte](art.md).

## Interpretar el resultado

`session.json` registra vistas, huellas del lugar, revisión, imágenes y ficha de prueba. Las capturas PNG son locales. Para convertir una respuesta JPEG se necesita Pillow ya instalado. El harness rechaza imágenes vacías o duplicadas y cambios en las evidencias. La comprobación del marcador ayuda a detectar una ventana equivocada. No demuestra que la escena no haya sufrido ediciones sin guardar ni autentica el dispositivo de una captura aportada.

Abre la ficha indicada en `file`, revisa el modelo a distancia, colisiones, materiales y rendimiento, y documenta las observaciones. Solo el responsable de la prueba puede aceptar el resultado. Revisa también la rúbrica humana con `art sheet` y ejecuta `python harness.py art check pieza --studio`. Una imagen de escritorio redimensionada o una vista de Blender no cuenta como captura móvil.
