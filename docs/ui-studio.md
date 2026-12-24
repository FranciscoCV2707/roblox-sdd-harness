# Medir una pantalla en Roblox Studio

Prueba la interfaz antes de integrarla en el juego. El flujo trabaja con una demo local de Rojo que contiene un único LocalScript y un marcador de diseño. Necesitas Studio y su servidor MCP en el mismo equipo Windows o macOS. No se requieren claves de API ni un servicio de generación de imágenes.

## Preparar la demo

En la raíz del proyecto crea un diseño de ejemplo o sustituye `ruta` por uno que ya exista y omite la primera orden.

```powershell
python harness.py ui init ruta --title "Islas del Alba" --screens menu hud settings
python harness.py ui build ruta --studio
```

1. Abre en Studio el archivo `demo.rbxlx` indicado en `place`. Conserva la demo local sin cambios, con la simulación detenida. Si el diseño cambia vuelve a compilar y abre la nueva copia.
2. Selecciona el dispositivo que quieras probar. La emulación permite comprobar el encuadre. Mide el rendimiento móvil en un dispositivo real.
3. Activa el [servidor MCP de Studio](integraciones.md). Usa un solo controlador de la ventana. Ejecuta `python harness.py studio-mcp list` e identifica el `studio_id` de la copia local.

## Capturar

Sustituye `VENTANA` por el identificador. La primera orden solo imprime el plan. Omite `--screen hud` para probar la pantalla inicial.

```powershell
python harness.py ui studio ruta --studio-id VENTANA --screen hud
python harness.py ui studio ruta --studio-id VENTANA --screen hud --execute
```

Con ejecución explícita, la herramienta genera otra copia de referencia. Verifica que la ventana está en edición local, que el marcador corresponde al diseño y que el único script del lugar es el cliente generado. Si Studio impide inspeccionar Source o calcular su huella, el proceso se detiene antes de iniciar la prueba.

En la simulación consulta el cliente, activa Navigate, espera dos fotogramas, invoca Snapshot y solicita una captura. Después intenta detener la prueba, incluso si falla la medición. Si el cliente tarda en iniciar, prueba `--delay 10` con una espera de 0 a 30 segundos. Si se pierde la conexión, comprueba la ventana y detén manualmente cualquier prueba activa antes de repetir.

La salida indica las rutas relativas a `layout.json` y `screen.png`. Junto a ellas queda `session.json` con las huellas y los resultados. Un error de geometría conserva la evidencia y devuelve un código de salida distinto de cero. Las filas fuera de la ventana visible son válidas si caben en el lienzo desplazable. El análisis revisa solapamientos, controles táctiles de al menos 44 píxeles, límites del lienzo y recortes informados por TextFits.

Prueba el foco con mando, la navegación táctil y los textos reales más largos. Comprueba también la legibilidad sobre la escena final. La demo no valida la lógica del juego ni concede aprobación visual o comercial. Desactiva MCP al terminar.

## Alternativa manual

Si MCP no ofrece las funciones necesarias, pulsa Jugar en la demo y selecciona la consola de comandos del cliente. Para el ejemplo anterior ejecuta esta línea.

```luau
game.Players.LocalPlayer.PlayerGui.HarnessUI_ruta.Navigate:Fire("hud")
```

Una vez dibujada la interfaz ejecuta lo siguiente.

```luau
print(game:GetService("HttpService"):JSONEncode(game.Players.LocalPlayer.PlayerGui.HarnessUI_ruta.Snapshot:Invoke()))
```

Copia únicamente el JSON de salida en `build/medidas.json`, guarda la captura en `build/movil.png` y detén la prueba. Ajusta las rutas si usas otros archivos locales.

```powershell
python harness.py ui review ruta --snapshot build/medidas.json --capture movil=build/movil.png
```
