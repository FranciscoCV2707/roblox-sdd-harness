# Pruebas rápidas de juegos y kits

Trabaja desde la raíz del proyecto que contiene `src/`, `rbx.json`, `default.project.json` y `tests/luau/run.luau`. Usa una sola copia de integración para el lugar principal. La carpeta de un kit sin instalar y el candidato de `game create` en `build/games` son flujos distintos. En ese último caso usa `game status`, `game resume` y la comprobación del propio candidato.

## Elegir el nivel

| Comando con `python harness.py` | Cuándo | Qué comprueba |
|---|---|---|
| `quick --level edit` | Tras editar | Reglas locales, plan de pruebas, estructura Rojo y Selene sobre fuentes y pruebas Luau afectadas |
| `quick --level module` | Al probar una regla | Reglas locales y entrada Luau del juego con todos sus IDs registrados. Reutiliza un resultado seguro si es posible |
| `quick --level integration` | Al juntar cambios | Ejecución Luau nueva, validación del TAP y compilación de `build/game.rbxlx` |
| `quick --level stage` | Al cerrar etapa | Lo anterior más formato, análisis estático, tipos y auditoría de herramientas |
| `verify` o `quick --level full` | Para entregar o ante cambios transversales | Suite completa de Python, TAP, simulaciones, formato, análisis, tipos, auditoría y compilación. Escribe la evidencia de verificación |

En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`. En Linux y macOS puedes usar `python3 harness.py`. El desarrollo local no inicia sesiones de IA ni publica recursos.

```powershell
.\Roblox.cmd --measure quick --level edit
.\Roblox.cmd --measure quick --level module --fresh
.\Roblox.cmd --measure quick --level module --json
.\Roblox.cmd perf report
.\Roblox.cmd --measure quick --level integration
.\Roblox.cmd --measure quick --level stage
.\Roblox.cmd verify
```

Usa `module --fresh` para observar realmente el fallo de una regla antes de corregirla y vuelve a ejecutarlo al cambiar la lógica. Cada ID obligatorio de Luau necesita una aserción en la ruta del ejecutor. Un TAP completo solo acredita los casos registrados y ejecutados. La jugabilidad, el acceso a recursos, las interacciones, los dispositivos y el multijugador siguen requiriendo sus pruebas de Studio y la evidencia de la compilación correspondiente.

`quick` sin nivel conserva sus simulaciones de plantilla. Si modificas el harness, puedes añadir módulos explícitos como `--python test_impact --python test_testing33` en los niveles parciales. Estos módulos se ejecutan en un solo proceso, sin reutilizar resultados anteriores. En el nivel completo se descubren todas las pruebas. Los comandos `check`, `test` y `verify` conservan el descubrimiento completo de Python. Ejecutarlos en cada guardado de un juego puede repetir las comprobaciones de las herramientas cientos de veces.

## Incorporación a un kit anterior

El plan, sus aprobaciones y los criterios continúan vigentes. Si el kit exige una verificación completa o un control adicional, consérvalo. Solo adapta el procedimiento de iteración tras revisar el contrato y el código local.

1. Consulta el estado, el plan y la tarea activa. Cuando el kit ya incluye un control de etapa compatible, usa ese control.
2. En una copia de trabajo, si la rutina de desarrollo llamaba a `harness.py test` y luego a `harness.py build`, sustituye **ambas** llamadas por una sola a `harness.py quick --level integration`. Para cerrar una etapa usa `--level stage`. No modifiques el archivo fuente original del kit ni pases por alto huellas o bloqueos de aprobación.
3. Conserva el control previo del plan y los controles posteriores. En particular comprueba los IDs acumulados de esa etapa tanto en `rbx.json` como en `build/tests.tap` y realiza las pruebas documentales y manuales. El ejecutor no puede adivinar un criterio que el juego todavía no ha registrado.
4. Antes de la entrega conserva `verify`, las pruebas del kit, las puertas de entrega y Studio. Nunca marques una tarea completada basándote exclusivamente en `quick`.

Los niveles `integration` y `stage` retiran el TAP anterior al empezar y guardan `build/tests.tap` solo tras superar las comprobaciones. Un error de compilación o un identificador obligatorio ausente interrumpe el proceso. No entregues un lugar residual de una compilación anterior. El modo JSON incluye los IDs ejecutados, las huellas del TAP y del lugar, el tiempo y el estado de Studio.

## Caché e invalidación

El primer análisis de edición comprueba todas las fuentes Luau. En los siguientes compara huellas del contenido, incluye dependencias y consumidores y amplía el análisis si aparecen importaciones dinámicas, eliminaciones o cambios de configuración. `module` reconoce las dependencias del ejecutor, conserva el orden del TAP y evita partir pruebas que comparten estado. Se desactiva la reutilización si el grafo es ambiguo o la entrada requiere APIs fuera del subconjunto reconocido. Consulta `outside_suite` en el JSON para detectar archivos modificados fuera de la entrada de pruebas detectada. Si el grafo es ambiguo el conjunto de dependencias se amplía, así que una lista vacía tampoco garantiza cobertura. Una actualización del motor, del mapa de Rojo o de los IDs del juego invalida la caché. Añade `--fresh` para ignorarla. Los marcadores de desarrollo viven en `build/performance/cache/`. Ninguno sustituye a `build/verification.json`.

La suite completa de Python tiene un límite independiente de 1,800 segundos. Para una máquina lenta puedes definir `$env:RBX_TEST_TIMEOUT='2400'` en PowerShell o `export RBX_TEST_TIMEOUT=2400` en Bash. El intervalo admitido va de 600 a 7,200 segundos. Los límites individuales de Luau, de los clientes y de otras herramientas o ejecutores externos no cambian. Un tiempo agotado sigue siendo un fallo.
