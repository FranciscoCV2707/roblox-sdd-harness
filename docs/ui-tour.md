# Probar un recorrido en Studio

`ui tour` comprueba si una persona puede llegar a un control y si el cliente generado registra una sola activación con el destino y la acción previstos. En lugar de saltar a una pantalla con `Navigate`, envía entradas por el [servidor MCP de Roblox Studio](https://create.roblox.com/docs/studio/mcp). Todo se ejecuta sobre la copia de prueba de la interfaz.

## Preparación

En Windows, desde el proyecto, prueba el ejemplo con un identificador nuevo. En macOS sustituye `.\Roblox.cmd` por `python3 harness.py`. La planificación también funciona en Linux. Para compilar la copia necesitas Rojo.

```powershell
.\Roblox.cmd ui compose mochila --prompt "Exploración, HUD, inventario y ajustes"
.\Roblox.cmd ui build mochila --studio
.\Roblox.cmd ui tour mochila --steps go-inventory inspect-key return
```

La tercera orden muestra el recorrido sin abrir Studio. Si omites `--steps`, el harness busca una ida, una interacción local y un regreso al inicio. Puedes elegir de uno a doce botones consecutivos por sus identificadores. Para revisar una propuesta desde su carpeta de salida añade `--design build/ui/mochila/run-EJEMPLO/design.json` a cada orden de recorrido. Usa la ruta que realmente generó el taller y el mismo identificador.

1. Abre el archivo indicado en `place` en Roblox Studio, en modo edición y con la simulación detenida. Una demo de versiones anteriores debe compilarse de nuevo.
2. Prepara la resolución a revisar en Studio, activa su servidor MCP y ejecuta `.\Roblox.cmd studio-mcp list`. Copia el identificador de la ventana correcta en lugar de `VENTANA`.
3. Deja el juego sin otras entradas durante la prueba. Ejecuta una orden por vez.

```powershell
.\Roblox.cmd ui tour mochila --studio-id VENTANA --execute
.\Roblox.cmd ui tour mochila --studio-id VENTANA --execute --input mouse --light night
```

El recorrido comprueba la ventana local sin publicar, el marcador del diseño y la huella del único LocalScript admitido. Se detiene ante una firma MCP incompatible. El teclado recorre las opciones con F6 y usa Enter una vez confirmado el foco. El ratón apunta al botón por su ruta solo si está completamente visible en la zona desplazable. Ante un botón fuera de vista, revisa el diseño o usa el teclado. La iluminación opcional `day` o `night` cambia la hora solo en el cliente de prueba. Ajusta `--delay` de 0 a 30 segundos si tarda en cargar.

Solo se ejecutan enlaces internos y eventos locales de demostración como inspeccionar, equipar o cambiar un ajuste. Ninguna orden acepta código Luau, rutas de instancias, teclas ni coordenadas libres. Si pierdes la conexión comprueba en Studio que la simulación se haya detenido.

## Leer el resultado

La ruta `report` apunta a `tour.json`. Hay un PNG de inicio y otro después de cada paso. Se guardan el contador de activaciones, el último control y acción, el destino, el foco, la geometría, los textos recortados y las medidas del área de prueba. Una captura uniforme, con un lado menor de 128 px o idéntica al cambiar de pantalla impide superar la revisión. Ante un corte del transporte, la carpeta de salida conserva los datos parciales disponibles con `passed=false`.

- `elapsed_ms` incluye la navegación con teclado, la comunicación MCP y la espera de presentación.
- `frame_ms` es el intervalo medio de cinco fotogramas de Studio. Revisa el rendimiento móvil también en hardware real.
- `studio=demo-tested` solo acredita los pasos ejecutados en esa demo. Un servidor simulado conserva `studio=pending`.
- La revisión no acredita el inventario del servidor, las compras, el mando, el tacto ni la experiencia final con escenas en movimiento. Revisa esos puntos en el juego de prueba y conserva las aprobaciones por separado.

## Comparar revisiones

Pasa la ruta de un informe previo con la misma entrada, luz, resolución, identificador y pasos. Conserva a su lado los PNG originales.

```powershell
.\Roblox.cmd ui tour mochila --studio-id VENTANA --execute --baseline build/ui/mochila/run-EJEMPLO/tour-EJEMPLO/tour.json
```

Se compara cada imagen con su par y se marcan las diferencias en `diff-NN.png`. Si más del 2 % de píxeles cambia por encima de 12 unidades en algún canal, revisa la diferencia antes de aceptar la propuesta. Ajusta los umbrales de tu proyecto con `--max-percent` y `--tolerance`. El movimiento del escenario y las modificaciones intencionales también pueden alterar la captura. Revisa la comparación antes de sustituir cualquier referencia.
