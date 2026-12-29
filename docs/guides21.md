# Seleccionar y preparar guías para Studio

El catálogo de fábrica incluye 79 textos breves en español. A las 14 guías base y [21 fichas de juego](guides20.md) se suman 23 de Roblox Brain, 17 de Roblox Suite, tres de Blender y una de audio. Se adaptaron los procedimientos a las pruebas y herramientas locales del harness. Los originales permanecen en sus repositorios. Se pueden consultar la [revisión y huella de cada ficha](../skills/guides21/index.json) y los [avisos de las cuatro fuentes MIT](../skills/guides21/NOTICE.md).

## Consultas

```sh
python harness.py skills --query "Huecos en paredes y sombras en móvil" --offline --context
python harness.py skills --query "Comparar el volumen percibido entre el menú y el combate" --offline --json
python harness.py skills --query "Revisar APIs obsoletas" --include suite-audit --offline --context
python harness.py skills --query "Revisar densidad de texel, deformación al doblar el codo y hornear normales" --offline --context
python harness.py skills --benchmark
python harness.py skills --audit --json
```

La búsqueda usa el índice. Solo abre los textos que caben en el encargo, hasta tres por tarea. Los procedimientos de la especificación y la guía de seguridad obligatoria tienen prioridad. El mismo selector alimenta los encargos de Herdr y la herramienta MCP local `harness_guides`. El presupuesto de 800 tokens es una estimación por bytes. La reducción que aparece en el informe corresponde a nueve casos frente a las 14 guías generales. Las 65 consultas de especialidad comprueban términos del catálogo, sin medir calidad artística.

| Trabajo | Guías sugeridas |
| --- | --- |
| Estructura y herramientas | `brain-architecture`, `brain-luau`, `brain-tooling`, `suite-core`, `suite-rojo`, `suite-roblox` |
| Red, persistencia y servidor | `brain-data`, `brain-networking`, `brain-security`, `suite-datastores`, `suite-networking`, `suite-teleport` |
| Cámara, avatar, VFX y mundo | `brain-animation-vfx`, `brain-building`, `brain-camera`, `brain-input`, `brain-npc-ai`, `brain-physics`, `suite-animation`, `suite-physics`, `suite-npcs`, `suite-vfx` |
| UI y accesibilidad | `brain-text`, `brain-ui`, `suite-user-interfaces` |
| 3D y sonido | `blender-character-rigging`, `blender-retopology-uv`, `blender-texture-baking`, `brain-audio`, `suite-audio`, `local-game-score` |
| Evaluación y lanzamiento | `brain-debugging`, `brain-performance`, `brain-publish-checklist`, `suite-audit`, `suite-testing`, `brain-analytics`, `brain-growth`, `brain-monetization`, `suite-gamepasses` |
| Integraciones | `brain-cloud`, `brain-studio-mcp`, `suite-mcp`, `suite-open-cloud` |

## Comparar directorios y licencias

```sh
python harness.py skill-find "roblox building"
python harness.py skill-find "blender" --refresh
python harness.py skill-find "audio" --catalog candidatos.json --offline
```

La búsqueda local cruza las referencias de las fichas especializadas por repositorio y nombre original. `--refresh` consulta únicamente metadatos de skills.sh mediante los términos públicos fijos de [descubrimiento](../tools/rbx/discovery.py), sin enviar tu consulta ni el proyecto. La política confidencial y `RBX_SKILLS_OFFLINE=1` impiden esa conexión. La salida incluye once direcciones de consulta. Para comparar otras páginas usa uno o más índices locales con el siguiente formato. Las claves de `directories` indican los orígenes admitidos.

```json
{
  "directory": "tessl",
  "skills": [
    {"source": "nonlooped/roblox-suite", "skillId": "roblox-audio", "license": "MIT"}
  ]
}
```

El ejemplo ilustra el formato de datos, sin acreditar la presencia de una ficha en un directorio. El campo opcional `revision` acepta el commit de 40 caracteres. Se descartan instrucciones, enlaces y campos libres. `license_status` indica licencia fijada en la adaptación local (`pinned`), declaración por revisar (`review`), licencia sin identificar (`unknown`) o discrepancia (`conflict`). `other_revision` advierte de revisiones distintas a la fijada. El catálogo no ejecuta ni instala resultados. Revisa por separado la licencia de herramientas, modelos, imágenes y grabaciones antes de utilizarlos. Las entradas externas y el contenido de `skills/approved` quedan fuera de la exportación.

## Usar Assistant en Studio

```sh
python harness.py skill-pack brain-building suite-vfx luau --project puerto
```

Se crea una carpeta nueva `build/assistant/sdd-puerto/` con el manifiesto, las licencias correspondientes y un `SKILL.md` por guía. El alias de proyecto se escribe en la ficha, por lo que conviene usar un nombre público. El paquete no contiene el plan, referencias, claves ni notas del proyecto. Si ya existe, elige otro alias. Inspecciona los textos y conserva los avisos con las copias.

En [Assistant → Skills](https://create.roblox.com/docs/assistant/skills) crea una skill con los campos del documento y pega su cuerpo. Actívala cuando vayas a probarla y verifica el indicador de carga. El prefijo `sdd-` evita el reservado `rbx-`. Las fichas salen con `enabled: false` porque la configuración de la cuenta se comparte entre lugares. El comando no escribe en Studio ni asocia cuentas. Los comandos de Python se ejecutan en la terminal del proyecto.

Para mantener la colección, conserva LF, actualiza longitud de archivo, longitud del bloque con encabezado y SHA-256 en el índice. Después de revisar fuente y licencia, actualiza la huella en [guides21.py](../tools/rbx/guides21.py). Ejecuta la auditoría y el banco de consultas antes de distribuir.
