# Referencia automática

Desde la raíz del proyecto, genera un inventario Markdown local. No requiere servicios externos, Roblox Studio ni herramientas adicionales de Luau.

```sh
python harness.py reference
python harness.py reference --check
```

Abre `build/reference.md`. La tabla inicial enumera las órdenes que el CLI tiene registradas, incluidos subcomandos y argumentos obligatorios u opcionales. Para ver las combinaciones admitidas consulta la ayuda de la orden concreta, por ejemplo `python harness.py plan --help`.

La referencia reúne cuatro apartados.

- Comandos disponibles en la versión local del harness.
- Archivos Luau bajo `src/` y `tests/luau/`, con funciones, dependencias y eventos reconocidos por el índice léxico.
- Identificador, estado, dependencias y número de criterios de cada tarea.
- Casos previstos de Luau, identificadores de pruebas en Studio y funciones de prueba declaradas en los módulos `tests/test_*.py`.

Tras aplicar un [plan de juego](gameplan.md), vuelve a generar el inventario para ver sus tareas. Usa `python harness.py plan check` para comprobar el plan y `python harness.py verify` para ejecutar las pruebas locales. El análisis léxico puede omitir usos dinámicos y detectar coincidencias en literales. El conteo de Python analiza definiciones sin importar ni ejecutar esos módulos. No incluye las conversaciones, las cuotas, los registros de agentes, los valores predeterminados de argumentos ni las instrucciones libres de las tareas.

El comando `--check` devuelve un error cuando falta la referencia o cuando su contenido difiere de la versión que se generaría ahora. Conserva el archivo previo. Ambas órdenes refrescan el índice de símbolos en la caché local. La huella de contenido permite detectar cambios del juego aunque se mantengan los mismos nombres de función. No se incluyen fechas de ejecución ni rutas absolutas. La carpeta `build/` queda fuera del control de versiones. Para comparar con otra compilación, conserva el archivo generado antes de modificar el proyecto.
