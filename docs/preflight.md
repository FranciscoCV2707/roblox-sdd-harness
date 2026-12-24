# Comprobaciones antes de delegar

El comando `preflight` ejecuta los controles locales más útiles para decidir qué hacer antes de gastar cuota. Desde la raíz de una copia de confianza, después de ejecutar `python harness.py setup`, puedes revisar todo el juego o indicar una tarea por nombre o ID.

```sh
python harness.py preflight
python harness.py preflight RBX-001 --json
python harness.py preflight RBX-001 --format
```

Sin `--format` el harness no edita las fuentes. Los scripts de prueba se ejecutan en Lune y deben ser de confianza. Este comando no abre clientes de IA, instala utilidades, inicia Studio ni publica el juego. Los pasos que requieren herramientas ausentes se detienen con un diagnóstico.

## Qué se comprueba

1. Se valida la configuración del juego, sus especificaciones activas y el mapa del proyecto. Se comprueban las versiones de StyLua, Rojo, Selene y Lune.
2. El análisis de dependencias selecciona archivos relacionados. Si el alcance está vacío, una importación es ambigua o el conjunto es demasiado largo para una línea de comandos, se amplían las lecturas a las carpetas del proyecto.
3. Se revisa el formato. Si el responsable especificó `--format`, se prepara una copia temporal de cada archivo permitido, se ejecuta StyLua con `--verify` y se comprueba que la fuente no haya cambiado antes de reemplazarla. El formato solo puede editar archivos Luau existentes declarados por una tarea con especificación aprobada, en estado `spec_ready` o `in_progress`. Las dependencias encontradas durante el análisis quedan fuera de la escritura. Revisa el diff en Git.
4. Rojo genera un mapa temporal. Selene revisa el código seleccionado. Lune ejecuta los casos independientes afectados y luego `tests/luau/run.luau`. Se exige que el informe TAP principal contenga todos los ID de `rbx.json`. Si una comprobación falla, se interrumpe la secuencia.
5. Para registrar una prueba independiente, agrega en una de las dos primeras líneas de su archivo de `tests/luau` el comentario exacto `-- harness: standalone-tap`. Ese script debe producir su propio TAP válido con identificadores de requisito. Los módulos auxiliares sin la marca no se ejecutan por separado.

## Interpretar el resultado

| Categoría | Decisión |
| --- | --- |
| `tool` | Revisar el ejecutable, los permisos y `python harness.py doctor` antes de enviar una tarea de código. |
| `config` | Corregir la configuración, el mapa o los permisos de la tarea. |
| `timeout` | Revisar el proceso y los recursos locales antes de repetirlo. |
| `code` | Consultar la etapa fallida, reproducirla y corregir el mínimo necesario. |
| `ok` | Continuar con el trabajo autorizado. La entrega sigue pendiente. |

La salida JSON incluye `ok`, `category`, `stage`, `passed`, `errors` y `full_verification`. Usa el código de salida 0 para éxito y 1 para una comprobación fallida. El resumen limita y filtra los errores. Revisa cualquier texto antes de compartirlo con terceros.

Este control no acredita el cierre de una tarea. No sustituye la batería de Python, el análisis de tipos, la compilación final, las comprobaciones de seguridad, la revisión independiente ni la evidencia del motor. Para integrar cambios usa `python harness.py verify`, el flujo de [verificación](verification.md) y las [pruebas de Studio](studio-test.md).
