# Taller de interfaces por juego

## 6.2.0 · Dirección artística

Ejecuta `python harness.py ui direction --from-plan` en un proyecto con género, visión o arte definidos. Para explorar sin plan usa `python harness.py ui direction --prompt "RPG de exploración en primera persona para teléfono y mando"`. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`.

El análisis aplica reglas locales a la descripción, género, arte, audiencia, controles y ciclo del juego. El resultado propone ritmo, áreas reservadas, pantallas, familias tipográficas y pautas de composición. Si el juego combina géneros, fija una base con `--family journal`, `orbit`, `shadow`, `sport`, `arcade` o `classic`. Las referencias `--reference assets/guia.png` se identifican por huella y dimensiones. Usa solo material autorizado y registra permisos antes de monetizar. La dirección es una sugerencia y no firma el plan ni envía el texto a un proveedor.

## 6.3.0 · Composición y migración

```powershell
.\Roblox.cmd ui compose viaje --prompt "Exploración, menú, HUD, mapa, inventario, misiones y ajustes"
.\Roblox.cmd ui build viaje --studio
.\Roblox.cmd ui compose cabina --source viaje --family orbit --theme orbita --layout inventory=radial
```

El diseño queda en `ui/ID/ui.json`. Para migrar indica el identificador de destino primero y el anterior en `--source`. El original queda intacto. Se conservan los contratos de navegación, valores y eventos. La versión 2 del formato añade `style` y admite panel, hud, grid, split, radial, rail, track, map, dialogue, tree, carousel y hotbar. El diseño de cada pantalla puede cambiarse por separado. Los elementos se distribuyen visualmente y las relaciones entre objetos, las compras o el estado de una misión siguen a cargo del juego. Los datos iniciales son de ejemplo.

## 6.4.0 · Identidad y estilos

Abre el HTML de `ui build viaje` para explorar el diseño de formato 2. Cambia los atributos de `style` y `theme` en la fuente y vuelve a compilar. Las seis familias admiten variaciones propias. La familia arcade exporta iconos de píxel.

`python harness.py ui kit viaje --studio` genera un atlas verificado de los símbolos utilizados con cuatro estados, un manifiesto de huellas y un modelo `theme.rbxmx` con 13 atributos en un StyleSheet. Sin Rojo omite `--studio`. Puedes importar el modelo junto a tus hojas de diseño y vincular los atributos en el [editor de estilos](https://create.roblox.com/docs/ui/styling/editor). El LocalScript usa la misma fuente JSON y funciona por separado. Los cambios manuales a la hoja en Studio no se sincronizan de vuelta. Los recursos externos requieren revisión en `rights check`.

[Usar el editor sin conexión](ui-workbench.md) · [Consultar las distribuciones del cliente](ui-runtime.md)

## 6.5.0 · Adaptación y movimiento

`ui check ID` estima las columnas y el espacio ocupado en seis áreas, registra rutas desde el inicio, prueba textos un 35 % más largos y señala menús extensos o primeras acciones ocultas. Estas estimaciones son independientes de la medida del motor. El cliente recompone la pantalla según el texto, el foco y el tipo de entrada. Admite arrastre opcional, vistas 3D de objetos propios y montaje sobre piezas. Consulta [controles y preferencias](ui-runtime.md).

## 6.6.0 · Estados y confirmación

Los diseños de formato 2 incluyen los módulos UIStates y UIRequests. Valida estados de espera, fallos y duplicados con `ui simulate ID`. Lee [cómo conectarlos](ui-states.md). La copia de Studio continúa aislada y no invoca el servidor de tu juego.

## 6.7.0 · Composiciones con Herdr

Ejecuta `ui team viaje --screen inventory` para preparar dos encargos breves. Puedes pasarlos manualmente a OpenCode o Antigravity. `ui team viaje --execute` solicita dos composiciones a sesiones existentes de Codex y Claude Code en Herdr. Se requiere un proyecto Git con plan aprobado, cuota incluida vigente declarada en el coordinador y capacidad para dos paneles. Consulta [la configuración](integraciones.md). La previsualización no abre sesiones.

Cada panel puede elegir una distribución permitida por pantalla y recibe solo estructura, títulos y familia. Un ticket se usa una vez. El proceso verifica los datos de salida, descarta diseños equivalentes y completa con variantes locales si se repiten. El límite de `--budget` se verifica antes del envío con una estimación y al recibir la respuesta con el consumo comunicado. No es un límite de facturación del proveedor. Desactiva recargas y excedentes en cada cuenta. Si una operación falla revisa build/ui/team antes de repetir. El modo local no necesita cuotas.

## 6.8.0 · Recorridos en Studio

Usa `ui tour viaje --input keyboard --steps go-inventory inspect-key return` para preparar una prueba. Para ejecutarla se requiere el servidor MCP de Studio y la copia local identificada. Puedes comparar evidencias equivalentes y probar diferentes condiciones de luz. Consulta [recorridos, capturas y límites](ui-tour.md).

## 6.9.0 · Correcciones, memoria y crítica independiente

`ui refine viaje --rounds 2 --studio` compara una copia con el original y ensaya hasta dos reparaciones de contraste, densidad, espacio y distribución. Conserva únicamente avances sin nuevos bloqueos. En `ui remember viaje --decision prefer --note "Conservar el mapa lateral"` usa `--design build/ui/…/design.json` si quieres recordar una variante. Usa `avoid` para descartarla. El archivo local ui/ID/preferences.json guarda la razón y la firma estructural. Cambiar el plan o las acciones invalida la memoria.

El indicador técnico comienza en 100 y resta penalizaciones por obstáculos de lectura o navegación. Un bloqueo deja el resultado en cero. No mide belleza ni concede aprobación. Consulta [evaluación de capturas sin autor](ui-blind.md) para revisar alternativas después de probarlas en Studio.
