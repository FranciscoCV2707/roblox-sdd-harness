# Una idea, de tres a seis versiones y una entrega reproducible

Elige el origen según lo que quieras comparar. En ambos casos A es la base inmutable del experimento. Una comparación genera archivos locales y no publica nada en Roblox.

| Si quieres… | Empieza con… | Qué cambia |
| --- | --- | --- |
| Probar varias implementaciones del mismo diseño sin llamadas a una IA | `variants auto` con `--count` | Nueve componentes separables sobre el mismo núcleo de servidor y el mismo objetivo. |
| Evaluar soluciones de autores distintos desde cero | [`authors plan`](authors23.md) | Cada autor recibe un encargo aislado. Es posible que las arquitecturas sean incompatibles. |
| Comparar tres a seis lugares que ya tienes | `variants generate` con `--place` y `--b-place` hasta `--f-place` | Se conservan los XML y se descubren diferencias. Revisa el contrato antes de importar código. |
| Probar iluminación y bienvenida sobre tu árbol Rojo actual | `variants generate` sin diseño | Se aplican tratamientos visuales a copias. Es un ensayo de presentación. |

## Primera ronda sin proveedores

Prepara las herramientas con `.\Roblox.cmd setup`. En Windows, desde PowerShell, usa este ejemplo con el restaurante incluido. En Linux o WSL sustituye `.\Roblox.cmd` por `python3 harness.py`. El MCP de Studio requiere un equipo que ejecute Studio.

```powershell
.\Roblox.cmd variants auto cocina --design examples/venues/restaurant.json --count 6 --clients 4 --private --no-extra-cost --git
.\Roblox.cmd variants status cocina
.\Roblox.cmd variants compare cocina
.\Roblox.cmd studio-batch prepare cocina
```

La salida de `auto` indica `board` (comparación HTML), `report` (JSON), `export` (lugar final), `archive` (lugar y recibo) y `bundle` (Versiones.zip con proyectos Rojo). Conserva la carpeta `.agent-team/variants/cocina` fuera de Git. `--git` crea un historial local independiente, sin remotos. El ensayo ocupa una carpeta por ID y el proceso genera un proyecto a la vez.

Con `--count auto` el perfil automático de recursos elige 3 para ultraeco, 4 para eco, 5 para balanceado o 6 para rendimiento. Una entrada explícita hasta F exige seis plazas. Para fijar el número independientemente de la carga usa un entero de 3 a 6. Sin `--count` se mantiene la interfaz anterior de tres propuestas, o cuatro con `--four`, y los tres componentes originales. `gamekit build --four` sigue siendo el taller de arenas.

La opción `--query` crea un borrador provisional. Consulta `versions.scope`, `versions.pending` y `versions.provisional` antes de dar por cubiertos los requisitos. Los generadores locales admiten las familias de partidas continuas y de campañas que ya ofrece la plantilla. Seis alternativas locales no equivalen a seis estudios que hayan programado el juego por separado.

## Comparar sin favorecer a la base

El informe muestra las 3, 6, 10 o 15 parejas posibles. Se comprueba la igualdad exacta del XML, la coincidencia de componentes por ruta y una aproximación de la similitud del código. La última compara conjuntos de líneas legibles con espacios normalizados, omite líneas breves y comentarios de línea y limita la muestra a 512 Ki caracteres y 8192 líneas únicas por lugar. Las fuentes ambiguas o externas quedan fuera. `truncated` identifica muestras recortadas. Las cifras pueden subir al compartir librerías. Se marca una pareja para revisión si sus lugares son idénticos, coincide al menos el 80 % de las piezas comparables o al menos el 95 % de las líneas de la muestra. El aviso invita a inspeccionar la pieza, sin determinar autoría o plagio.

Elige el mismo dispositivo, objetivo, semilla, cámara y duración para todas las pruebas. Alterna el orden y oculta al jugador el nombre del autor. Recoge [partidas anónimas, capturas y mediciones](variantes19.md) y, cuando tengas los datos, llena la rúbrica. Usa un nombre de dispositivo genérico y evita datos personales.

```powershell
.\Roblox.cmd variants rubric cocina a | Set-Content -Encoding utf8 RubricaA.json
.\Roblox.cmd variants playtest cocina a
.\Roblox.cmd variants probe cocina a
```

Conserva `slot`, `place_sha256` y `contract_sha256`. Completa `device` y `scenario` con texto breve, `seed` con un entero de 0 a 4294967295 y todos los campos de `scores` con enteros de 0 a 100. En `issues` marca `true` si detectaste un problema crítico de seguridad, pérdida de datos, derechos o bloqueo de la partida. Una revisión pendiente no justifica declarar `false`. Registra un archivo propio para cada versión que quieras puntuar, incluida `final` después de la mezcla.

| Criterio | Peso | Qué observar |
| --- | ---: | --- |
| `diversion` | 25 % | El jugador entiende la meta, decide y desea volver a jugar. |
| `mecanicas` | 15 % | Acciones válidas, cooperación, ritmo y respuesta a errores. |
| `mapa` | 12 % | Rutas, referencias espaciales, atascos y distancias. |
| `arte` | 10 % | Siluetas, proporciones, consistencia de modelos y luz. |
| `estabilidad` | 10 % | Fluidez, memoria, carga, desconexiones y errores. |
| `interfaz` | 8 % | Lectura en móvil, jerarquía de controles y claridad de estados. |
| `progresion` | 8 % | Dificultad, recompensas y variedad entre partidas. |
| `audio` | 5 % | Avisos audibles, mezcla y fatiga por repetición. |
| `respuesta` | 4 % | Animación, respuesta a la entrada y cámara. |
| `accesibilidad` | 3 % | Contraste, movimiento reducido y navegación sin ratón. |

```powershell
.\Roblox.cmd variants rubric cocina a --file RubricaA.json
.\Roblox.cmd variants compare cocina
```

Se calcula un total ponderado por juego. El orden general excluye las versiones con incidencias críticas y las que no se midieron en las mismas condiciones que A. Para cada pieza solo entran los criterios pertinentes, normalizados según sus pesos. Por ejemplo, el mapa usa `mapa` y `arte`. Los puntos locales combinan rúbrica (40), valoración de la pieza (50), capturas (30), rendimiento (20), pruebas técnicas (25) y partidas (45), normalizados sobre la evidencia activada en A. Las métricas globales por sí solas no deciden una pieza. Una pieza sin la evidencia comparable requerida no gana automáticamente. Un empate favorece A. Las capas de presentación reciben puntos técnicos por aislamiento y tamaño, nunca por una preferencia estética inventada.

## Comparar juegos con arquitecturas distintas

Usa [autores independientes](authors23.md) si aún faltan las entregas. Elige la base después de revisar la estructura, los permisos y el guardado. Con XML existentes, por ejemplo, puedes ejecutar lo siguiente.

```powershell
.\Roblox.cmd variants generate puerto --count 3 --place A.rbxlx --b-place B.rbxlx --c-place C.rbxlx --private --no-extra-cost --git
.\Roblox.cmd variants contract puerto --paths
.\Roblox.cmd variants privacy puerto
.\Roblox.cmd variants adapt puerto b --template
```

Define en el [contrato](variantes.md) las rutas que representan las mismas responsabilidades. Usa `group` para módulos inseparables, `requires` para dependencias, `expects` para clases de instancia y `keep` para conservar datos y autoridad de A. También puedes aportar el JSON al crear el ensayo con `--contract Contrato.json`. Los identificadores de las [nueve piezas](layers23.md) y los clásicos `luz` y `entrada` tienen criterios asociados. Para rutas descubiertas con IDs genéricos o sistemas propios como comercio y combate, usa `variants evidence` por pieza y las valoraciones de `playtest`.

Si los nombres de instancia no coinciden, [prueba la adaptación](adapter23.md) antes de aplicarla. Se reconstruye una candidata desde A con los subárboles indicados, comprobando clases, referencias y sintaxis. Un cambio de ruta no traduce llamadas dinámicas de Luau. Ante protocolos, monedas o inventarios incompatibles, conserva el sistema de A y adapta el comportamiento en una copia revisada. No mezcles dos controladores de guardado, tiendas o recompensas sobre el mismo estado. Prueba desconexión, reconexión y doble solicitud antes de aceptar cambios. La revisión de una fuente se liga a sus huellas.

## Segunda ronda y fusión

`next_round` prioriza piezas por debajo del objetivo, alternativas ausentes o duplicadas y pruebas de juego pendientes. El control local permite comparar una sola decisión sobre la misma combinación. Si ya existe un Final verificado se usa como referencia. Si todavía no existe, se toma la selección de la comparación. Sin `--component` se elige la primera pieza pendiente que se pueda probar.

```powershell
.\Roblox.cmd variants refine cocina --as cocina-rutas --component mapa
.\Roblox.cmd variants compare cocina-rutas
.\Roblox.cmd studio-batch prepare cocina-rutas
```

La nueva A conserva la referencia y las otras propuestas solo cambian el mapa. Revisa `complete.controlled.origins` para conocer las letras originales. No se transfieren notas, autorizaciones ni sesiones. Repite el recorrido con jugadores y registra observaciones nuevas antes de resolver. El control admite una primera ronda local intacta sin iconos externos. Para pedir una propuesta nueva a un autor concreto usa `authors retry` y conserva el resto de entregas.

```powershell
.\Roblox.cmd variants merge cocina-rutas --auto-fix
.\Roblox.cmd variants multiplayer cocina-rutas --clients 4
.\Roblox.cmd variants licenses cocina-rutas final --init
.\Roblox.cmd variants audit cocina-rutas --strict
```

Usa `--pick mapa=f` solo si revisaste esa alternativa. Si una composición falla, `--auto-fix` intenta grupos compatibles sin deshacer elecciones explícitas. La simulación comprueba las reglas locales exactas y la contención entre clientes. Las notas humanas, ventanas y capturas tienen que verificarse aparte. Consulta [pruebas en Studio](studio23.md).

La auditoría estricta devuelve error mientras falten revisiones, licencias o mediciones. Tras completar la declaración de derechos, usa `variants merge ID --require-licenses` para incluirla en el recibo. Una incidencia crítica en A bloquea nuevas fusiones. En otra plaza impide usarla, incluso con `--pick`. Una regresión de más de diez puntos en cualquier criterio de Final frente a A hace fallar la auditoría comparable. `variants audit ID --auto-fix` puede volver a A cuando la base carece de incidencias críticas. Para recuperar A explícitamente usa `variants rollback ID`. Las entregas anteriores permanecen en disco. Ningún comando de este flujo publica ni aprueba el juego.
