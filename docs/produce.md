# Desde un diseño hasta una prueba en Studio

En Windows puedes abrir un lugar ya compilado con doble clic en `game.rbxlx` y pulsar **Jugar**. Si recibiste el ZIP, extrae todo antes de usar `ABRIR-JUEGO.cmd` o consultar `Informe.html`. La escena de cada partida se construye al iniciar el servidor. En modo de edición solo verás la utilería instalada y los scripts. No sincronices Rojo sobre el lugar que quieras conservar.

## Generación en tu equipo

Desde PowerShell en la raíz del repositorio, con Python 3.10 o posterior y Studio instalado, prepara una vez las herramientas y comprueba su disponibilidad.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd budget13
.\Roblox.cmd produce --design examples/venues/restaurant.json --commercial --auto-fix --no-extra-cost --open
```

En Linux y macOS usa `python3 harness.py` como lanzador. El modo profesional con Rojo, Lune y Luau LSP es el predeterminado. `--open` usa la aplicación de Windows asociada al formato. El paquete queda bajo `build/produce/ID/packages`. Durante la producción local puedes consultar `build/produce/ID/Progreso.html`. La consola devuelve JSON con `place`, `package`, `report`, `launcher`, `commercial_blockers` y `evidence`. Conserva tu diseño en el repositorio. Para editar las fuentes exportadas trabaja en otra carpeta. Un cambio manual en la carpeta de caché invalida su sello.

## Tres diseños de partida continua

| Diseño | Qué jugar | Prueba decisiva |
| --- | --- | --- |
| [Brasas de la plaza](../examples/venues/restaurant.json) | Con V o Y en mando asigna el grupo a una mesa libre. Con C o R3 cambia de perspectiva. Usa E o R1 para tomar la orden, cocinar, servir y cobrar. | En dos clientes, intentar reservar el mismo grupo y cobrar una sola vez. Comprobar varias mesas a la vez. |
| [SUDO · Primer centro de datos](../examples/venues/tycoon.json) | Instala dos racks, disipa calor, contrata al técnico y compra la ampliación. | Comprobar que el saldo no se duplica al actuar juntos y que los racks se recuperan. |
| [Umbral de sal](../examples/venues/horror.json) | Recupera los tres fusibles, activa el panel y encuentra la salida antes de perder la resistencia. | Comprobar que la puerta no concede una victoria anticipada y que el equipo puede volver a jugar. |

El servidor comparte la partida entre los usuarios conectados. El campo `players` de 1 a 8 define el tamaño previsto y el plan de pruebas. Configura el máximo real por servidor en Roblox. Cada ronda termina en victoria o derrota y se reinicia tras 12 segundos. La progresión de carrera guarda victorias y recompensas de participantes, además del título seleccionado si corresponde. El mapa, el turno y la caja de la ronda se reinician. El modo Studio utiliza perfiles de ensayo sin escrituras en producción. Las pruebas de persistencia y de compras reales requieren una experiencia autorizada y separada.

## Diseñar otro juego

Prueba `production plan --query "Restaurante cooperativo para 4 jugadores con oleadas de clientes"` y comprueba sus supuestos. Las ideas libres son provisionales. Las partidas continuas reconocen tres familias de juego. Para los demás géneros se conserva la ruta de [campañas](create.md). Usa diseños estructurados para decidir entre ellas. Por ejemplo, un JSON heredado con `mechanics` usa campañas y un JSON con `venue` usa la nueva ruta. Los controles automáticos de ambas rutas son distintos.

Trabaja sobre una copia de una receta o incluye su JSON dentro de un bloque de código Markdown marcado `roblox`. Personaliza `id`, `title`, `specialty`, `seed`, `lang` (`es` o `en`), `difficulty` (`easy`, `normal`, `hard`), `palette`, `persistence` y `requirements`. El texto del autor y el catálogo conservan su idioma. El restaurante admite de uno a cuatro platos en `menu` y de uno a treinta grupos en `target`. El centro de datos admite de tres a seis racks y el terror cinco objetivos. La semilla influye en el decorado. La estructura de cada escenario es propia del modo.

Puedes añadir hasta 24 pasos en cuatro estaciones secundarias compartidas. El compilador crea en Luau las condiciones de avance. Rechaza ciclos, duplicados y referencias a acciones que todavía no se han definido. `count` fija las repeticiones, `hold` la pulsación en segundos y `wait` la pausa adicional en esa estación. Las tareas secundarias son opcionales y no otorgan ventajas económicas.

```json
{
  "id": "limonada",
  "venue": "restaurant",
  "title": "Turno del domingo",
  "requirements": ["seat", "bill", "mission.lemonade"],
  "missions": [
    {"id": "lime", "label": "Recoger limones", "station": 1, "count": 2},
    {"id": "water", "label": "Llenar la jarra", "station": 2},
    {"id": "lemonade", "label": "Servir limonada", "station": 3, "needs": ["lime", "water"]}
  ]
}
```

Los requisitos no representados quedan enumerados en `contract.tasks`. Para proponer otros encargos con Codex y revisión independiente de Claude consulta [autoría por Herdr](authors13.md). `--team herdr` solo prepara el reparto. `--execute-team` comparte los requisitos pendientes y las métricas de audio con sesiones autorizadas por el titular. Una petición que necesite una mecánica fuera de estas reglas requiere programar y verificar un módulo nuevo. Para esas tareas utiliza el [ciclo de programación](cycle.md) en el proyecto del juego.

## Prueba automática y recuperación

Con Studio abierto, sesión iniciada y [MCP local](studio-mcp.md) habilitado, prueba en PowerShell

```powershell
.\Roblox.cmd produce --design examples/venues/restaurant.json --professional --commercial --auto-fix --studio-test --mobile --no-extra-cost
```

El [piloto](pilot13.md) utiliza una copia separada para recorrer los controles, confirmar la victoria desde el servidor y recoger evidencia. En un diseño multijugador intenta también dos clientes. El teléfono emulado añade un recorrido individual. Una ruta automatizada cubre una manera de ganar. El mando físico, la capacidad máxima, los encargos secundarios, la calidad artística y la diversión siguen pendientes de observación. Si Studio no está disponible, el resultado queda `pending`. Si se solicitó la prueba explícitamente, el comando devuelve un código distinto de cero cuando no puede acreditarla. El paquete local sigue disponible. No distribuyas el lugar instrumentado de `build/pilot13`.

Con `--auto-fix` se corrige contraste detectado, se recuperan entregas dañadas en otra carpeta y, ante un fallo medido de FPS, se ensaya una versión con menos decoración. Se conserva la anterior si la corrección no supera la misma prueba. Las fallas que requieren código o decisiones nuevas permanecen visibles. Para iniciar otra variante sin pisar lo anterior usa `--run variante2`.

## Arte, audio y ventas

- Las piezas nativas se instalan en el lugar. Con Blender local en PATH, añade `--render` para incluir un modelo editable y tres vistas de una pieza representativa. Las comprobaciones de imágenes miden diferencias y legibilidad, no certifican calidad artística. El render local va por CPU y utiliza dos hilos.
- La mezcla original se escucha desde el informe. La partida en Studio permanece en silencio sin IDs aprobados. Sigue [la revisión de audio](game-production.md) con el id y la toma de `audio`. Repite la generación con `--use-reviewed-audio` cuando el titular tenga permisos e IDs de la misma experiencia.
- Con `monetization` en `cosmetics` o `support` la tienda de ensayo ofrece estrellas, títulos y estelas. Las compras se simulan en Studio. Configura [el catálogo del titular](commerceoffers.md) para pruebas en un universo propio. La venta está desactivada incluso con IDs reales. El equilibrio se estima con 1,024 sesiones sintéticas por diseño y se prueba aparte el procesamiento de recibos. Los datos de retención real se comparan con [liveops](liveops.md).
- Revisa las condiciones de publicación, propiedad intelectual, precios regionales, experiencia gratuita, privacidad y seguridad en el dispositivo de destino. `--audience all` señala los requisitos de alcance que podrían implicar costes. `--commercial` incluye los pendientes y respeta un juego explícitamente gratuito. `--require-commercial` exige resolver los bloqueos para devolver éxito. La ficha del titular en `evidence` debe corresponder a la compilación, estar fechada y documentar las comprobaciones. Se queda fuera del paquete, igual que las sesiones, las capturas de prueba y las cuotas. La candidatura comercial es una revisión local. No implica publicación, compras ni ingresos garantizados.
