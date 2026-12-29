# Comparar las variantes y la Final en Studio

Cuando el torneo llegue a `done`, `tournament visual` permite comparar cada variante reconstruida localmente y la Final con la misma cámara en escritorio y teléfono simulado. Los originales de terceros siguen en cuarentena. Esta ronda es opcional y requiere Roblox Studio, el [MCP oficial](https://create.roblox.com/docs/studio/mcp) y el emulador de teléfono en Windows o macOS.

## Preparar la ronda

Desde la raíz del proyecto sustituye `museo` por tu torneo. En macOS usa `python3 harness.py` en lugar de `.\Roblox.cmd`. Para planificar sin abrir ventanas ni iniciar partidas, ejecuta la primera orden. La segunda selecciona dos variantes y la Final.

```powershell
.\Roblox.cmd tournament visual museo
.\Roblox.cmd tournament visual museo --slots a b final --open
```

Sin `--slots` se incluyen las tres a seis variantes y la Final. Consulta `needs_open` para identificar las copias sin ventana vinculada. Apaga la emulación de dispositivo antes de empezar. Usa ventanas del mismo tamaño y cierra otros controladores de las copias. Si tienes poca memoria, compara una plaza a la vez.

## Obtener las capturas

```powershell
.\Roblox.cmd tournament visual museo --slots a b final --open --seconds 5 --camera 30 40 30 0 0 0 --execute
```

- `--execute` autoriza las dos rondas de Play. `--open` abre solo las copias que falten. Sin esa opción se requieren ventanas ya vinculadas con [studio-batch](studio23.md).
- `--seconds` fija una espera de 1 a 30 segundos por partida. Por defecto son 4. Los seis números de `--camera` son posición y objetivo en studs. El ejemplo muestra el encuadre predeterminado.
- El harness comprueba las copias, captura primero el escritorio y luego activa un teléfono simulado. Ejecuta una partida a la vez. Al terminar, solicita detener la simulación y restaura el emulador que activó. Las ventanas permanecen abiertas.

Abre el HTML indicado en `sheet` para ver las imágenes lado a lado. Pulsa una captura para ampliarla. El informe JSON en `report` conserva las huellas, las rutas de ambas tandas, el dispositivo y los avisos de consola. Estos dos archivos viven en `.agent-team/tournaments/museo/visual/`. El HTML enlaza las imágenes locales de `build/`. Conserva esas rutas y revisa su contenido antes de compartirlas.

Si se corta la conexión, revisa la partida y el emulador en Studio. Los informes parciales quedan en `.agent-team/variants/museo/studio-runs/`. No se repite Play automáticamente. El resultado no modifica la selección de componentes, publica el juego ni sustituye las pruebas con jugadores.
