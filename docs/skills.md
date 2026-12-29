# Guías de trabajo por tarea

Elige una tarea en `python harness.py status`. Si estás empezando una idea, puedes explorarla sin darla de alta.

```sh
python harness.py skills --query "Modelar un rack 3D en Blender"
python harness.py skills --query "Programar rebirths en Luau con guardado en DataStore" --context
python harness.py skills --list
```

El primer comando muestra motivos, tamaño y candidatas externas. El segundo devuelve el texto para el agente. Con una tarea registrada, `python harness.py brief RBX-002 --agent codex` ya hace la selección y conserva criterios, dependencias, estado y verificaciones. Sustituye el identificador si trabajas en otro juego. Acepta `claude`, `codex`, `opencode` y `antigravity`. Preparar el encargo no inicia un cliente.

## Cómo funciona

El índice [catalog.json](../skills/catalog.json) asocia términos en español e inglés con 14 guías generales. El mismo selector incorpora [21 fichas especializadas de Roblox](guides20.md) con temas como IA de NPC, física, cámaras, diseño de niveles y mezcla de audio. La ampliación incluye [44 fichas de programación, arte, audio y pruebas](guides21.md) y [memoria artística por proyecto](style21.md). El selector da mayor peso al objetivo y al nombre que a los criterios y a las rutas. Reconoce expresiones completas y raíces terminadas en `*`. Ignora mayúsculas y acentos. Las interacciones remotas y otros indicios de riesgo activan la guía de seguridad de forma obligatoria. También considera intención, exclusiones y similitud con ejemplos locales. Una consulta sin coincidencias usa Luau como punto de partida. Consulta [el índice y la memoria de decisiones](contexto.md).

| Si el trabajo afecta a | Guías disponibles |
| --- | --- |
| Código de juego o herramientas | `luau`, `programacion` |
| Modelado en Bob o Blender, exportación, animaciones | `modelado`, `materiales`, `animacion` |
| Controles e interfaces | `ui` |
| Progresión y guardado | `economia`, `datos` |
| Cliente y servidor | `red`, `seguridad` |
| Verificación y optimización | `pruebas`, `studio`, `rendimiento` |

Por encargo se abren como máximo tres guías y se comprueba su SHA-256. El límite inicial es de **800 tokens estimados**, calculados como bytes UTF-8 divididos entre cuatro y redondeados hacia arriba.

- En `brief`, el límite incluye todo el texto emitido, desde la cabecera hasta el salto final. El rol, el objetivo, las rutas, las dependencias, los criterios y los procedimientos del plan tienen prioridad. El encargo remite al ciclo y reglas de `game.plan.json` en lugar de repetirlos en cada tarea.
- En `skills ID --context` se limita el bloque que recibe el coordinador, incluidos los criterios y los procedimientos. Las instrucciones propias que añade Bash, los mensajes de sistema, las lecturas posteriores y las respuestas del modelo se contabilizan aparte.
- Si la guía de seguridad, alguna guía exigida por `--include` o los datos obligatorios no caben, el comando falla antes de buscar candidatas o reservar una ronda. Aumenta el presupuesto o divide la tarea. Ninguna prueba se elimina para encajar el texto.
- En `skills ID --json`, `estimated_tokens` mide solo las guías. `context_tokens` mide el bloque final. `procedures` cuenta las comprobaciones del plan y `deferred` enumera las guías aplazadas. La envoltura JSON no se envía al agente. `--role review` y `--role fix` priorizan pruebas.

```sh
python harness.py skills RBX-002 --role review --include ui --budget 600 --json
python harness.py brief RBX-001 --agent claude --offline
python harness.py skills --audit
python harness.py skills --benchmark
```

Pide al agente que use el encargo una sola vez. Al trabajar directamente en el repositorio, las instrucciones de [AGENTS.md](../AGENTS.md) indican cómo solicitar las guías. [Herdr](team-operations.md#contexto-de-roblox-en-herdr) las incluye en el archivo de cada ronda antes de reservarla. El selector funciona aunque no sincronices las utilidades nativas de `.claude/skills`. El cliente puede cargar por cuenta propia sus instrucciones globales.

## Recursos de arte

El selector también integra [candidatos de modelos y multimedia](panel-visual.md). Los términos de la tarea permanecen locales. Si se necesitan fichas de arte y no hay opciones en la biblioteca, las solicitudes de índices a Poly Haven y ambientCG son independientes del buscador de guías. Solo entran identificadores breves de recursos en el contexto. Usa `--offline` para impedir estas consultas durante el encargo.

## Descubrimiento externo

Al crear un encargo se consultan los metadatos de [skills.sh](https://skills.sh/) de las familias necesarias. Las únicas consultas posibles son `roblox`, `blender` y `python`. El buscador nunca envía el texto de la tarea, archivos, identificadores de cuenta ni claves de IA. El servicio recibe una petición HTTPS normal que incluye la IP de salida. Se agrupan consultas y se comparten los resultados entre las copias de trabajo durante siete días. Ante un fallo, el selector mantiene las guías locales y espera diez minutos antes de reintentar. La espera de búsqueda es de hasta cinco segundos por lote normal o doce en una actualización explícita.

```sh
python harness.py skills --discover --refresh
python harness.py skills --query "HUD táctil" --offline --json
```

Para desactivar la red también en Herdr, define `RBX_SKILLS_OFFLINE=1` en la terminal del coordinador. En PowerShell puedes usar `$env:RBX_SKILLS_OFFLINE="1"`. En Bash usa `export RBX_SKILLS_OFFLINE=1`. El modo local tiene prioridad sobre `--refresh`. La verificación, el benchmark y la creación de un juego no necesitan el catálogo público.

La respuesta indica `fresh` al consultar el servicio, `cached` al reutilizar datos recientes o `stale` si solo hay una copia anterior. Sin datos puede indicar `offline`, `busy` o `error`. Cada especialidad muestra hasta tres coincidencias por nombre y número de instalaciones. El puntaje es orientativo. Las URL apuntan al repositorio de origen. Los resultados no se insertan en el encargo ni se descargan instrucciones externas.

### Añadir una candidata después de revisarla

Comprueba autor, licencia, mantenimiento, compatibilidad, ruta y commit de origen. Verifica que la guía sea autónoma y que su texto no pida credenciales, comandos peligrosos ni herramientas innecesarias. Una persona debe revisar el contenido antes de habilitarlo. Guarda el archivo original de esa revisión como `SKILL.md`. Calcula la huella con `sha256sum` o `Get-FileHash`. Sustituye los valores del siguiente ejemplo por los revisados.

```sh
python harness.py skill-add ./revision/SKILL.md --name pivote-modelo --topic modelado --match "pivote de malla" --source https://github.com/OWNER/REPO --revision SHA_DEL_COMMIT_DE_40_CARACTERES --sha256 SHA256_DEL_ARCHIVO
python harness.py skills --query "Ajusta el pivote de malla en Blender" --offline --context
python harness.py skills --audit
```

El registro comprueba el hash que indicaste y la forma de la referencia. Debes confirmar que el archivo procede del commit indicado. Solo copia el documento revisado de hasta 4096 bytes y su índice a `skills/approved/<nombre>/`. Repite `--match` para añadir otras frases. No se ejecutan instaladores y no se sobrescribe una guía existente. Revisa la diferencia en Git antes de compartirla. Retira los dos archivos de esa carpeta para deshabilitar la guía. Un juego nuevo recibe las 14 especialidades originales y las 21 fichas. Las candidatas privadas se quedan en el proyecto donde fueron revisadas.

## Continuar el trabajo entre agentes

```sh
python harness.py handoff RBX-002 --agent codex --note "Revisar el margen del botón en el emulador táctil."
python harness.py memory RBX-002
```

Cada selección para una tarea registrada guarda el último resumen por agente y rol. Incluye fecha Unix, guías, tamaño estimado, omisiones y estado de la búsqueda. No graba conversaciones ni demuestra que la tarea se haya completado. Puedes compartir un hallazgo de hasta 280 caracteres por cliente. Las dos notas más recientes se reutilizan durante siete días si caben y el alcance sigue igual. Son observaciones que el siguiente agente debe contrastar. Nunca escribas secretos, incluso si el filtro de texto los admite. Los resúmenes y las notas están en `.harness-cache/roblox-skills/` de la copia principal, fuera de Git. Puedes borrar ese caché local con los agentes detenidos.

## Medir sin reducir los controles

`skills --benchmark` compara nueve ejemplos reproducibles con incluir las 14 guías completas en cada encargo, usando bytes UTF-8 entre cuatro y redondeo hacia arriba. Es una referencia de tamaño para las instrucciones especializadas. No mide el ahorro total de una suscripción ni la calidad de las respuestas. La ruta normal abre solo las seleccionadas. La auditoría recorre la colección completa. El benchmark conserva los nueve casos generales para comparar versiones y comprueba aparte el enrutamiento de las 21 fichas especializadas.

Para la medición real de rondas consulta `bash scripts/harness team report` y [los recibos del proveedor](providers.md). El presupuesto local por tarea de Herdr es de 100 000 tokens con una reserva de 10 000 por ronda. Es configurable y no interrumpe una ronda en curso. Se conserva el modelo predeterminado de cada cliente hasta configurar modelos permitidos. El perfil completo mantiene pruebas, compilación, formato, tipos, análisis de código y auditoría. La validación visual, los controles y la replicación requieren Studio.
