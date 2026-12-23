# Resultados compartidos entre agentes

El comando `reuse` permite entregar un hallazgo breve de Claude Code, Codex, OpenCode o Antigravity a las siguientes rondas de la misma tarea. Funciona sin red. Los resultados se guardan fuera de Git, en la misma caché local que las notas. Las copias de trabajo vinculadas por Git usan el directorio común y comprueban el contenido de su propia copia antes de mostrar un dato.

## Probar con la tarea de interfaz de la demo

```sh
python harness.py reuse save RBX-002 --agent claude --summary "El objetivo aparece en el HUD del cliente. Revisar al reaparecer." --input docs/architecture.md --hours 24
python harness.py brief RBX-002 --agent codex --budget 500 --offline
python harness.py reuse stats RBX-002
python harness.py reuse show RBX-002
```

En un juego nuevo sustituye el identificador y la ruta por los de tu propia tarea. Cada cliente conserva su último resumen por tarea y alcance. El texto admite hasta 280 caracteres en una sola línea. No escribas credenciales, datos privados ni instrucciones de ejecución. Los filtros rechazan patrones frecuentes, enlaces y correos, pero no reconocen todos los datos sensibles. La caché conserva el resumen, las rutas adicionales relativas, huellas y fechas. No guarda los archivos de entrada ni conversaciones.

Los encargos de `brief`, `skills ID` y las rondas que usan ese selector añaden hasta dos resúmenes vigentes y distintos si caben después de las guías y sus avisos. El modo `skills --query` no lee la memoria de una tarea. Usa `skills ID --json` para inspeccionar `reused` y `context_tokens`. El contexto se estima en bytes UTF-8 divididos entre cuatro, redondeando hacia arriba. El cliente puede consumir más al leer el resto del encargo.

## Qué invalida un resultado

- Un cambio de alcance en la tarea, incluidos sus requisitos, dependencias o rutas, deja los resúmenes anteriores fuera de su nueva clave.
- Se comparan las huellas del contenido de `src`, `tests`, `tools`, `lib`, `scripts`, `tui`, la especificación de la tarea, `harness.py`, `rbx.json`, `default.project.json`, `init.config.sh` y `skills/catalog.json`. También cuentan las altas y bajas, aun sin commit. Se ignoran las carpetas de bytecode `__pycache__`.
- Se incluyen las rutas declaradas en `files_affected`. Usa `--input` hasta ocho veces para añadir archivos o carpetas locales existentes, por ejemplo recetas, recursos o documentación. Si el resultado depende de otros archivos, decláralos. Los cambios de servicios, entorno, cuentas y herramientas instaladas quedan fuera de esta comprobación.
- El plazo va de 1 a 168 horas y el valor inicial es 24. Un resultado vencido deja de circular. Los enlaces, rutas ocultas, datos alterados y árboles de más de 64 MiB o de 8,192 entradas se rechazan. Las sumas de comprobación detectan daños accidentales. Solo comparte una caché entre personas y copias de confianza.

## Cómo interpretar las cifras

`stats` indica qué resultados están vigentes, vencidos, cambiados o inválidos y qué clientes incluyeron el resumen en su último contexto preparado. `input_tokens` estima los textos declarados o adicionales, sin contar los binarios ni todo el código usado para invalidar resultados. `hint_tokens` estima la línea incluida con su etiqueta. `estimated_difference` resta ambas cifras y puede salir negativa si se declararon pocos textos. Evita sumar tareas con archivos repetidos.

La comparación describe el tamaño de dos formas de compartir el hallazgo. No mide facturación ni demuestra que el agente haya leído el resumen o evitado una consulta. El agente debe verificarlo antes de actuar. Ningún resumen acredita una prueba, una aprobación ni una publicación. Sigue ejecutando los controles completos para cada entrega.
