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

En `rbx.json`, el campo `adapters.studio` selecciona un modo. Cada modo espera dos clientes y mide 60 fotogramas, FPS medios, peor fotograma y memoria total de cada cliente. Son muestras cortas del equipo de prueba.

- `game` comprueba la conexión y las métricas sin forzar personajes, reapariciones ni economía. La lógica del juego queda pendiente de pruebas propias.
- `base` también comprueba que un avatar reaparezca sobre la plataforma inicial de la plantilla.
- `pico` usa la instrumentación y el módulo de la demo opcional. Comprueba reaparición, ventas, aislamiento, cobro único e interfaz. La interacción física con los avisos sigue siendo manual.
- `custom` permite probar las reglas del proyecto. La copia temporal incluye un módulo de servidor adicional. El juego ordinario queda intacto.

Los proyectos antiguos sin `adapters` conservan la selección de la versión 2.0 por identificador de prueba. Si existe `adapters` y se omite `studio`, se usa `game`.

## Prueba propia

Añade o actualiza este campo en `rbx.json`, conservando el resto de la configuración. Ajusta el adaptador de bots a tu juego.

```json
{
  "adapters": {
    "bots": "custom",
    "studio": "custom",
    "studio_checks": ["start", "isolated"]
  }
}
```

Crea `tests/luau/Studio.luau` con el contrato de tu proyecto. El siguiente ejemplo supone que una carrera inicializa el atributo de vuelta de cada jugador en cero.

```lua
--!strict
return function(a: Player, b: Player)
    local initial = a:GetAttribute("Lap") == 0 and b:GetAttribute("Lap") == 0
    a:SetAttribute("Lap", 1)
    return {
        start = initial,
        isolated = a:GetAttribute("Lap") == 1 and b:GetAttribute("Lap") == 0,
    }
end
```

El módulo se ejecuta en la copia de QA como hijo del controlador de servidor. Para probar un servicio del juego, llámalo desde esa copia en vez de modificar atributos directamente. La función recibe dos jugadores, puede esperar eventos de inicialización y devuelve una tabla con exactamente los nombres de `studio_checks` y valores booleanos. Declara de 1 a 64 nombres únicos que empiecen por letra latina sin acentos. Admite letras, dígitos, guion y guion bajo. Los fallos, resultados ausentes, tipos incorrectos y claves inesperadas invalidan la evidencia. Repite `verify` y `prepare` tras editar el módulo o la configuración.

Los límites de rendimiento son opcionales. Por ejemplo, para rechazar una muestra por debajo de 30 FPS o por encima de 2 000 MB por cliente se pueden añadir `--min-fps 30 --max-memory-mb 2000` a `run` o `import`. El informe en `build/studio-report-<identificador>.json` registra origen, umbrales, mediciones y errores. Si hay un incumplimiento el comando devuelve un código de error. La revisión visual permanece pendiente.

## Verificación manual

En la copia ordinaria `build/game.rbxlx`, sigue la [guía de aceptación](aceptacion.md). Genera una ficha con `python harness.py studio`. Conserva los pasos y `expected`. Anota los valores observados en `measurements`, incluidos números y booleanos JSON. Escribe observaciones concretas y distintas, de al menos ocho caracteres por caso. Marca `passed` únicamente si lo comprobaste. Una ficha anterior a este cambio requiere generarse de nuevo. La evidencia de prueba manual y el informe automatizado se validan por separado.

La suite local prueba la construcción de la copia, las huellas, la validación y los fallos de métricas con entradas simuladas. La validación de Luau incluye los guiones de QA. Falta confirmar el comportamiento de una partida y los permisos de Studio en un equipo compatible.

## Comparación de capturas

Obtén un PNG con `python harness.py studio-mcp capture --studio-id ID` y compáralo con un PNG de referencia de la misma resolución, cámara y estado. Sustituye las rutas de ejemplo por las reales.

```sh
python harness.py assets diff referencia.png build/captura.png --tolerance 8 --max-percent 1 --out build/diff.png
```

Una diferencia de píxeles requiere revisión visual. El renderizador, las fuentes y las animaciones pueden variar entre equipos.
