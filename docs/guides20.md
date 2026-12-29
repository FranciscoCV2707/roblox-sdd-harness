# Guías especializadas de Roblox

Las 21 fichas en español se usan desde el selector de tareas, los encargos de Herdr, los contratos de producción y las consultas manuales. El proyecto nuevo las recibe junto con las 14 guías generales. Se leen localmente y funcionan sin suscripción adicional. Para impedir también la búsqueda de metadatos públicos activa `--offline` o `RBX_SKILLS_OFFLINE=1`.

## Probar una tarea

```sh
python harness.py skills --query "IA de NPC y cámara táctica con disparos" --offline --json
python harness.py skills --query "HUD accesible" --include roblox-ui --offline --context
python harness.py skills --query "Generación procedural" --include level-design --offline --context
python harness.py skills --audit --json
python harness.py skills --benchmark
```

La primera orden selecciona `game-ai`, `camera-systems` y `fps-shooter`. Para profundizar en la decisión táctica, separa el encargo y exige `--include ai-behavior-trees-utility-ai`. El límite compartido de tres guías y 800 tokens estimados evita cargar toda la colección. Las pruebas del plan y la seguridad obligatoria tienen prioridad. Un `RemoteEvent` puede desplazar una ficha opcional a `deferred`. Si exiges más guías de las que caben, el selector avisa antes de preparar el encargo.

En una tarea registrada, abre `python harness.py brief RBX-001 --agent claude --offline` con el ID real. La misma selección se aplica a Codex, OpenCode y Antigravity. `--context` entrega las instrucciones al agente. `skills --query "..." --json` también incluye motivos, áreas, coste estimado y enlaces en `sources`. Estos enlaces quedan fuera del contexto enviado al agente.

## Qué revisar en cada tarea

| Trabajo | Fichas | Comprobación propuesta |
| --- | --- | --- |
| Módulos y Studio | `roblox-luau`, `roblox-studio-workflow` | Reiniciar y verificar una única respuesta por señal en el proceso correcto. |
| Perfiles y progresión | `roblox-datastores`, `roblox-simulator-economy` | Ensayar dos sesiones con perfiles de prueba y comparar tiempos de compra con [economía](economy.md). |
| Interfaz | `roblox-ui`, `game-ui-ux` | Cambiar entre móvil y mando y recuperar foco y estado tras reaparecer. |
| Avatar y física | `roblox-characters`, `roblox-physics` | Verificar rigs y colisiones rápidas desde dos clientes. |
| Combate en red | `roblox-networking`, `fps-shooter` | Confirmar que el servidor descarta un disparo duplicado o con un obstáculo intermedio. |
| NPC | `game-ai`, `ai-behavior-trees-utility-ai` | Probar dos aliados que compiten por la misma cobertura. |
| Impactos y cámara | `game-feel`, `camera-systems` | Probar transiciones, paredes, movimiento reducido y tasas de cuadro diferentes. |
| Escenarios | `level-design`, `procedural-gen` | Reproducir una semilla problemática y demostrar una ruta válida. |
| Arte y audio | `create-game-assets`, `game-visuals`, `audio-design` | Comparar siluetas y contraste, y escuchar una ráfaga de eventos en la mezcla. |
| Iteración | `performance-optimization`, `game-loop` | Repetir la misma ruta, cambiar una variable y comparar tiempos de cuadro. |

Las fichas orientan al agente. Las medidas de ejecución y opiniones de jugadores requieren evidencia independiente. Usa [playtest](playtest.md) para probar los controles de un juego compatible en una copia de Studio.

## Fuente y mantenimiento

Las fichas son textos propios para este harness que toman como referencia las guías de [awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills/tree/07bce98d05ba2a91b191a1e5fc543d9ea53dc6d1/skills) identificadas mediante [Open Design](https://open-design.ai/skills/). La referencia está fijada al commit `07bce98d05ba2a91b191a1e5fc543d9ea53dc6d1`. Consulta la [licencia Apache-2.0](../skills/guides20/LICENSE.md) y los [avisos de autoría](../skills/guides20/NOTICE.md). El [índice](../skills/guides20/index.json) registra la ruta y el identificador Git del documento original, términos de selección, longitud y SHA-256 de cada texto local. Las fichas adaptan los procedimientos al cliente, servidor y pruebas de Roblox. El selector no instala ni ejecuta contenidos de otros repositorios.

Al modificar una ficha, actualiza los bytes y el SHA-256 del archivo UTF-8 con finales LF. Calcula `block_bytes` incluyendo el encabezado `### nombre`, un salto de línea y el cuerpo sin espacios en los extremos. Revisa el cambio de índice y actualiza su huella en [guides20.py](../tools/rbx/guides20.py). La auditoría valida la colección, las referencias fijadas por el índice y los avisos locales. La consulta normal solo lee los cuerpos elegidos. El campo histórico `verified` cuenta las guías base y las aprobadas localmente. `specialized` cuenta las 21 fichas de esta colección. `extended` suma las 44 de la versión 21 y `total` reúne los tres grupos.
