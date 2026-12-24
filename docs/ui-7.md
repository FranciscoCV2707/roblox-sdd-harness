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
