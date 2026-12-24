# Del diseño al tablero de Roblox

Elige el género que quieras. La plantilla parte de un lugar pequeño con suelo, aparición y cámara. El plan decide qué se construye, qué queda fuera y cómo se comprueba. Puedes diseñar un espacio social sin final, un juego individual sin guardado o una aventura con varias personas.

## Cuando ya tienes un diseño en Markdown

Conserva tu documento original. Dale esta instrucción al agente que ya usas en una carpeta de trabajo nueva. Sustituye el nombre del documento por el tuyo.

> Lee mi diseño en diseño.md y el formato de docs/gameplan.md. Transcribe únicamente las decisiones confirmadas a game.plan.json. Conserva mis nombres, reglas, límites, dispositivos, excepciones y cifras. Divide el alcance en tareas comprobables con dependencias y pruebas. Si algo falta, deja el campo vacío. Señala contradicciones y agrupa las preguntas que requieran mi decisión. Ejecuta python harness.py plan check después de cada revisión. Antes de aplicar, contrasta cada sección y criterio con el documento original. No apruebes nada ni empieces a programar.

La CLI admite JSON. El agente puede ayudar con la transcripción de texto libre y detectar ambigüedades. El validador local no envía el documento a ningún proveedor.

## Elegir cómo empezar

Con Python 3.10 o posterior, crea una carpeta para cada juego. Las rutas de destino deben ser nuevas.

```sh
python harness.py new ../MiJuego --name "Mi juego"
cd ../MiJuego
python harness.py plan check
```

El primer control mostrará 0 % y terminará con código 1. Es normal en la plantilla vacía. Edita `game.plan.json` y repite el control. También puedes preparar un segundo archivo sin sobrescribir el primero con `python harness.py plan init --name "Mi juego" --out propuesta.json`.

Si ya tienes un archivo completo, puedes validarlo y generar el tablero en un solo paso desde el repositorio.

```sh
python harness.py plan check examples/plans/cooperativo.json
python harness.py new ../Cooperativo --plan examples/plans/cooperativo.json
cd ../Cooperativo
python harness.py status
python harness.py brief RBX-001 --agent codex --role spec --offline
```

Consulta otros ejemplos de [plataformas](../examples/plans/obby.json) y [construcción libre](../examples/plans/creativo.json). Cada ejemplo contiene tres tareas con dependencias. La lista de géneros queda abierta.

## Qué debe decidir el plan

Usa `schema` igual a 1. El campo `name` admite hasta 64 letras, números, espacios, guiones o guiones bajos y empieza con una letra o número. En `genre` escribe una descripción breve. Para los demás campos de texto usa una línea de 12 a 3000 caracteres. Si una función no aplica, explica la decisión. Por ejemplo, «Las sesiones son independientes y se descarta el estado al salir».

| Campo | Pregunta de diseño |
| --- | --- |
| vision | ¿Qué experiencia busca el jugador? |
| audience | ¿Para quién es y en qué dispositivos? |
| loop | ¿Qué hace, qué cambia y qué puede volver a hacer? |
| rules | ¿Qué acciones se aceptan, se rechazan o terminan la partida? |
| controls | ¿Cómo se juega en cada dispositivo y qué alternativas de acceso tendrá? |
| multiplayer | ¿Cuántas personas participan y qué controla el servidor? |
| persistence | ¿Qué se conserva, durante cuánto tiempo y qué pasa al volver? |
| art | ¿Qué estilo, referencias propias y criterios de legibilidad se requieren? |
| performance | ¿Qué límite numérico se medirá, en qué dispositivo y bajo qué carga? |
| scope | ¿Qué entra en esta entrega y qué queda fuera? |
| completion | ¿Qué resultados permiten aceptar la entrega? |
| risks | ¿Qué puede fallar y cómo se mitigará? |

En `features` registra entre una y 500 tareas. Cada tarea tiene un `slug` único en minúsculas, `goal`, `files`, `depends_on` y `criteria`. Indica rutas relativas dentro de src, tests, docs, assets o maps. Usa una lista vacía para las dependencias cuando corresponda. El objetivo, los criterios y sus pruebas admiten de 12 a 500 caracteres por texto. Cada criterio especifica el resultado, el procedimiento reproducible y el entorno. Elige Luau para reglas puras y Studio para interacción, red o percepción visual.

```json
{
  "slug": "tiempo-de-vuelta",
  "goal": "Registrar una única marca de tiempo por vuelta válida.",
  "files": ["src/server/Laps.luau", "tests/luau/run.luau"],
  "depends_on": [],
  "criteria": [
    {
      "accept": "Dos llegadas seguidas solo registran el primer tiempo.",
      "test": "Simular dos contactos a los 15 y 16 segundos y comprobar una sola marca de 15.",
      "mode": "luau"
    }
  ]
}
```

## Qué significa el 100 %

La cobertura cuenta controles superados sobre los campos de diseño, tareas, criterios y pruebas. Un nombre de carpeta y la estructura vacía no suman progreso. Los marcadores pendientes, las rutas inválidas, las dependencias circulares o desconocidas y los criterios con pruebas ausentes impiden llegar al 100 %. El porcentaje mide la estructura. El responsable todavía debe detectar contradicciones, contrastar el alcance con la idea original y evaluar si es divertido y viable.

1. Ejecuta `python harness.py plan check`. Añade `--json` para integrarlo con otras herramientas. Pasar un archivo explícito comprueba únicamente ese documento. Sin archivo, el control también informa si el tablero está aplicado y aprobado.
2. En una plantilla sin tareas, usa `python harness.py plan apply`. Si el plan está en otro archivo, usa `python harness.py plan apply propuesta.json`. El comando genera producto, dirección visual, tablero, contador, casos manuales y cuatro documentos SDD por tarea. `new --plan` ya incluye este paso. Los borradores quedan pendientes.
3. Revisa cada propuesta y sus dependencias. El responsable humano puede ejecutar `python harness.py plan approve --digest HUELLA` usando la huella completa que muestra `plan check`. Esto registra una declaración local con fecha en `game.approval.json`. Quien tiene acceso de escritura puede modificarla. Git permite revisar quién guardó ese cambio.
4. Sigue el [proceso SDD](specs.md) para aprobar cada especificación y actualizar el estado del tablero. El plan por sí solo no autoriza ninguna tarea. Los encargos pendientes son de especificación. Los encargos de implementación y corrección verifican el plan, la especificación y las dependencias.
5. Implementa cada prueba Luau con su ID en el informe TAP y regístrala en `rbx.json`. Al marcar una tarea como terminada, el control exige sus identificadores. Los casos de Studio quedan en la [ficha manual](aceptacion.md). Verifica las reglas, la geometría y los controles reales por separado.

## Revisiones y recuperación

Conserva en Git el plan, su archivo `game.plan.lock.json`, el tablero, los documentos y las decisiones humanas. Cambiar el contenido del plan invalida la aprobación previa. Reordenar las propiedades de un objeto JSON o cambiar la sangría conserva la misma identidad. La lista de tareas sí tiene orden y determina los ID de prueba.

Antes de iniciar el trabajo puedes corregir el plan y repetir `plan apply`. Si el tablero, los archivos generados o las especificaciones cambiaron manualmente, el comando protege el trabajo existente. En ese caso genera otra carpeta con `new --plan` y revisa las diferencias con Git antes de integrar una nueva versión. Nunca elimines una aprobación para tratar de dar por buena una nueva revisión. El comando `task` se conserva para proyectos anteriores sin plan.

La herramienta no crea mecánicas a partir del porcentaje. Usa [escenas por zonas](scene.md), [bots adaptables](bots.md), [pruebas de Studio](studio-test.md) y [guías por tarea](skills.md) según el diseño. La economía, la tienda, los reinicios y la persistencia son opcionales.
