# Corrección automática en una copia local de Studio

`lab repair` compara la salida y las placas de una ronda abierta en Studio con el mapa generado. Puede restaurar propiedades concretas y probar la partida de principio a fin. Funciona con el servidor MCP local de Roblox Studio y las herramientas del laboratorio. No necesita cuentas de IA, modelos externos ni claves de API.

## Preparar el ensayo

Genera una ronda o usa el informe de una ya compilada con esta versión.

```sh
python harness.py lab build bosque --mode team --count 5
python harness.py lab repair build/lab/bosque/run-XXXX/report.json
```

Sustituye `run-XXXX` por el nombre de la ejecución. En Windows también puedes usar `.\Roblox.cmd` en lugar de `python harness.py`. El segundo comando verifica la compilación local. Con `preview: true` aún no se ha abierto una conexión ni se ha inspeccionado Studio.

1. Haz una copia de `game.rbxlx` fuera de la carpeta de la ejecución y ábrela en Studio con Play detenido. Conserva intacto el original. Usa una copia desechable sin publicar, sin Rojo conectado y sin otros controladores que la estén modificando.
2. Activa [Studio MCP](studio-mcp.md). Ejecuta `python harness.py studio-mcp list` e identifica la ventana que contiene esa copia.
3. Para probar la reparación, puedes desactivar `CanTouch` de `Workspace.LabWorld.Targets.N01` en la copia. Deja los scripts y la estructura intactos.
4. Ejecuta el diagnóstico sustituyendo `VENTANA` por el identificador obtenido.

```sh
python harness.py lab repair build/lab/bosque/run-XXXX/report.json --studio-id VENTANA --execute --inspect-only
```

Con `--inspect-only` la herramienta registra las diferencias en `changes`. No modifica el lugar ni inicia Play. Si quieres conservar tus cambios de posición, intégralos antes al diseño del mapa y vuelve a generar el prototipo.

## Corregir y probar

```sh
python harness.py lab repair build/lab/bosque/run-XXXX/report.json --studio-id VENTANA --execute --min-fps 30
```

El diagnóstico se repite al ejecutar. El umbral de FPS es opcional. Para dar más tiempo a la carga añade `--delay 8`. El comando admite una sola ronda de ajustes y realiza [el recorrido de Studio](lab-studio.md) incluso cuando el mapa ya coincide. El servidor prueba las placas y el cliente comprueba el HUD, la victoria y el reinicio.

| Objeto | Propiedades que puede cambiar |
| --- | --- |
| Salida y placas | Posición, tamaño, `Anchored`, `CanCollide` y `CanTouch` |
| `Start` | `Enabled`, `Neutral`, `AllowTeamChangeOnTouch` y `Duration` |
| `N01` a `N16` | Atributo numérico `Index`, incluso si falta |

La herramienta verifica que la ventana esté en edición local, tenga la marca de la compilación y contenga los cuatro scripts esperados con sus huellas originales. Comprueba la identidad de los objetos, sus nombres y sus clases. Rechaza placas adicionales, piezas bloqueadas, rotadas, con uniones o con un transmisor de contacto activo. Si Studio no permite consultar los scripts o la identidad de las instancias, la operación se detiene. Los scripts, la decoración, los datos del jugador y los archivos originales se mantienen intactos. El comando nunca guarda el lugar, sube activos ni publica.

## Evidencia y recuperación

Cada ejecución conectada genera un directorio `repair-…` al lado de `report.json`. Antes de escribir en Studio guarda en `before.json` los valores originales y una huella de las instancias. En `result.json` encontrarás las diferencias, el último paso, las lecturas del recorrido, incidencias y rutas a las capturas cuando estén disponibles.

| Resultado | Interpretación |
| --- | --- |
| `diagnosed: true` | Se obtuvo una instantánea válida. Por sí sola no verifica la jugabilidad. |
| `attempts: 0` | No se solicitó un ajuste. Si la copia coincide y no se usa `--inspect-only`, se ejecuta Play. |
| `passed: true` | La prueba terminó sin incidencias y la copia seguía coincidiendo tras detener Play. Comprueba el campo `transport`. Un doble simulado siempre conserva `studio: pending`. |
| `rollback: verified` | Falló una comprobación y se confirmó la restitución de los valores originales. |
| `rollback: already-restored` | Al revisar el fallo, las instancias ya conservaban los valores originales. |
| `rollback: manual-review` | La herramienta no pudo confirmar una reversión segura. Detén Play y revisa la copia antes de guardarla. |

En caso de fallo, la reversión solo procede cuando se puede comprobar que la copia sigue en edición local, apunta a las mismas instancias y conserva los valores que se intentaron aplicar. Si la ventana cambió, desapareció la conexión o hay cambios concurrentes, revisa la copia y, si es desechable, vuelve a abrir la original. No hay reintentos ilimitados. Los errores de lógica, de scripts, de rendimiento y de legibilidad requieren una revisión del proyecto. La prueba utiliza un jugador local. El multijugador real y la publicación siguen pendientes.

Para ejecutar las pruebas del adaptador usa `python -m unittest discover -s tests -p test_labrepair.py`. Con Rojo y Lune disponibles también se compila una ronda y se prueban las instrucciones de edición en un entorno simulado. La validación final requiere Studio real.
