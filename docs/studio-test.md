# Pruebas con dos clientes

El adaptador construye una copia de QA desde la última compilación local verificada. La copia contiene instrumentación exclusiva de Studio y se abre por separado. **No publiques ni sincronices la copia de QA**. Revisa el código del juego y desactiva el acceso a servicios de producción antes de jugar. Los dos clientes y el servidor usan recursos de tu equipo.

## Ejecutar

```sh
python harness.py verify
python harness.py studio-test prepare
```

Abre `build/studio-test.rbxlx` como archivo local sin publicar. Mantén Studio en modo edición. No pulses Jugar. Habilita [Studio MCP](studio-mcp.md), identifica la ventana de QA y usa su identificador en lugar de ID.

```sh
python harness.py studio-mcp list
python harness.py studio-mcp state --studio-id ID
python harness.py studio-test run --studio-id ID
```

El adaptador comprueba la ventana local, el estado en edición y el identificador único de la copia. Ejecuta [StudioTestService](https://create.roblox.com/docs/reference/engine/classes/StudioTestService) con dos clientes. Al terminar, valida el resultado contra el código, el lugar y la instrumentación actuales. Cada `prepare` cambia el identificador. Cierra la copia anterior y vuelve a abrir el archivo preparado.

El servidor tiene un límite de 90 segundos una vez iniciado. El cliente MCP espera hasta 150 segundos para esta llamada. Si se corta la conexión, comprueba el estado en Studio antes de reintentar. La herramienta no puede asegurar que el editor detuviera una prueba interrumpida.

## Alternativa desde la barra de comandos

La ejecución de `ExecuteMultiplayerTestAsync` requiere permisos de plugin. Algunas versiones de Studio pueden rechazarla desde MCP. Si el entorno no permite iniciar la sesión desde el adaptador, revisa y ejecuta el contenido completo de `build/studio-driver.luau` en la barra de comandos de Studio, en Edit, con la misma copia de QA. Cuando termine, copia la línea `RBX_RESULT=...` de Output en `build/resultado.txt` y ejecuta

```sh
python harness.py studio-test import --file build/resultado.txt
```

Los datos importados son declaraciones locales. La validación comprueba valores e identidad de la copia. No autentica a quien los proporciona. La huella verifica los archivos en disco. Evita cambios dentro del editor después de abrir la copia.

## Qué se comprueba

- En cualquier juego se esperan dos clientes y la reaparición de uno. Cada cliente registra 60 fotogramas, FPS medios, el peor tiempo de fotograma y memoria total en MB. Son muestras cortas del equipo de prueba. No predicen el rendimiento de un celular.
- En un juego nuevo con `BASE-R1` también se comprueba que el avatar reaparezca sobre el punto de inicio.
- En la demo con `PICO-R6` la copia conecta el mismo controlador del aviso de proximidad a un `BindableFunction` de servidor. Mueve al jugador A a cada estación, ejecuta el controlador con sus comprobaciones de distancia y tiempo y fuerza la reaparición con un pedido en curso. Comprueba la etapa de PC y una sola interfaz, tres ventas, rechazo del cobro repetido y compra de Pico. Se comparan los atributos replicados a los dos clientes. A termina con saldo 0 y ventas 30. B continúa en Antena con saldo y ventas 0. La interacción física con el aviso y la legibilidad siguen siendo manuales. Si cambia el controlador de la demo, el preparador exige adaptar la instrumentación.

Los límites de rendimiento son opcionales. Por ejemplo, para rechazar una muestra por debajo de 30 FPS o por encima de 2 000 MB por cliente se pueden añadir `--min-fps 30 --max-memory-mb 2000` a `run` o `import`. El informe en `build/studio-report-<identificador>.json` registra origen, umbrales, mediciones y errores. Si hay un incumplimiento el comando devuelve un código de error. La revisión visual permanece pendiente.

## Verificación manual

En la copia ordinaria `build/game.rbxlx`, sigue la [guía de aceptación](aceptacion.md). Genera una ficha con `python harness.py studio`. Conserva los pasos y `expected`. Anota los valores observados en `measurements`, incluidos números y booleanos JSON. Escribe observaciones concretas y distintas, de al menos ocho caracteres por caso. Marca `passed` únicamente si lo comprobaste. Una ficha anterior a este cambio requiere generarse de nuevo. La evidencia de prueba manual y el informe automatizado se validan por separado.

La suite local prueba la construcción de la copia, las huellas, la validación y los fallos de métricas con entradas simuladas. La validación de Luau incluye los tres guiones de QA. Falta confirmar el comportamiento de una partida y los permisos de Studio en un equipo compatible.

## Comparación de capturas

Obtén un PNG con `python harness.py studio-mcp capture --studio-id ID` y compáralo con un PNG de referencia de la misma resolución, cámara y estado. Sustituye las rutas de ejemplo por las reales.

```sh
python harness.py assets diff referencia.png build/captura.png --tolerance 8 --max-percent 1 --out build/diff.png
```

Una diferencia de píxeles requiere revisión visual. El renderizador, las fuentes y las animaciones pueden variar entre equipos.
