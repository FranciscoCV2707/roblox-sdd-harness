# Panel y flujo de creación de la versión 2.3.0

## Primera sesión

En Windows puedes sustituir `python` por `py -3`. En Linux usa `python3`. Ejecuta las órdenes desde la raíz del juego con Python 3.10 o posterior.

```sh
python harness.py panel --html
```

Abre `build/panel.html`. El panel muestra el género, la cobertura del [plan](gameplan.md), las decisiones pendientes y el estado de aprobación. El 100 % de cobertura indica que el plan está definido. La ejecución de tareas y las pruebas tienen indicadores independientes.

## Probar el escenario

Con el plan revisado, crea una plataforma neutra o añade `--zones zonas.json` a la orden de creación para usar [tus propias zonas](scene.md).

```sh
python harness.py setup
python harness.py verify
python harness.py scene create "Mapa principal"
python harness.py scene audit build/scene
python harness.py performance --target low --strict
python harness.py bots --players 16 --rounds 2 --seed 42
python harness.py panel --html
```

El panel HTML funciona sin servidor ni Rust. La vista es una instantánea local. Genera el panel otra vez para reflejar los últimos datos. Si ya existe `build/scene`, omite la creación o usa otra carpeta con `--out`. Pasa la nueva ruta a `performance` como archivo scene.json y a `panel --html --scene` como carpeta. El panel verifica los tres archivos de la escena y muestra cómo crear una si aún no existe.

- La vista de tareas refleja propuestas y encargos. La cuota y los tokens proceden de registros locales. Una raya indica falta de datos. El botón copia texto para ejecutarlo en una terminal por separado.
- Los [bots de la base](bots.md) prueban la geometría de aparición. Adapta sus reglas al juego antes de interpretar los recorridos.
- Los informes de compilación, bots y rendimiento se contrastan con las huellas de sus entradas principales. La estimación corresponde al escenario y parámetros de la ejecución guardada. Si cambias una malla adicional, el perfil o el dispositivo, repite la medición. Consulta [rendimiento](performance.md) y [pruebas en Studio](studio-test.md).
- Puedes buscar modelos y recursos desde el panel, filtrar por tipo y abrir cada fuente. Las fichas indican la licencia declarada. Mantén el panel fuera de Git ya que contiene nombres de tareas y estado de tu equipo.
- El panel de terminal en Rust sigue disponible con `python harness.py panel`. Para una salida procesable utiliza `panel --json`.

## Reutilizar antes de crear

```sh
python harness.py assets resolve "puertas"
python harness.py media search "pasos" --kind sound
```

Para probar la descarga y optimización de un modelo con conexión a Internet, usa este ejemplo opcional.

```sh
python harness.py assets resolve "classic laptop" --online
python harness.py assets fetch ph-classic_laptop
python harness.py assets licenses --audit
python harness.py assets optimize build/imports/ph-classic_laptop/model.glb --target mobile --triangles 4500 --lod --preview --max-change 6 --out build/laptop
```

El ejemplo de la laptop requiere que la ficha y la variante glTF 1K sigan disponibles en [Poly Haven](https://polyhaven.com/a/classic_laptop). Revisa el archivo antes de procesarlo con Blender. El optimizador necesita Blender en PATH. Si falla el límite del cambio visual, conserva el original y prueba un presupuesto de triángulos mayor. La comparación cubre una vista. Revisa el perfil, la parte posterior y los materiales en Studio.

El buscador propone hasta tres candidatos. Consulta primero la [biblioteca compartida](library.md) y luego las fichas y los índices disponibles. Si no hay coincidencias, sugiere un generador local cuando aplica. Puedes combinar búsqueda y preparación con `assets resolve "classic laptop" --online --prepare`. Solo prepara la primera coincidencia. Si su origen requiere descarga individual, el proceso se detiene y muestra el enlace. No descarga archivos en masa ni interpreta scripts de los modelos.

Las tareas de modelado y materiales y las consultas multimedia incluyen identificadores de candidatos en `brief` y `skills --context` si caben dentro del presupuesto. El índice público de modelos se renueva para las tareas de arte pertinentes cuando se necesita y se conserva un día. El texto del juego se compara localmente. Para limitar las sugerencias al índice local fija `RBX_ASSET_LOOKUP=0`. Para desactivar las llamadas del catálogo usa `RBX_ASSETS_OFFLINE=1`. El modo `--offline` del encargo también tiene prioridad.

## Comprobación de una distribución

`python harness.py release-check` ejecuta la verificación local del juego y de una copia generada. Dentro de la copia crea y valida una escena, contrasta el presupuesto, ejecuta bots para la plataforma base, comprueba los catálogos y genera el panel HTML. Después prepara encargos sin red para los cuatro clientes y crea una segunda generación sin estado de trabajo. El resultado queda en `build/release.json`. Usa el [procedimiento de distribución](distribucion.md) para las pruebas que requieren servicios reales.
