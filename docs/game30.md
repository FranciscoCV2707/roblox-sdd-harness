# Planificar y verificar un juego con 864 puntos

Desde la versión 31, [la selección por tarea y rol](game31.md) está activa de forma predeterminada y el registro manual es opcional.

El [inicio rápido](../README.md) explica cómo configurar Herdr y tus clientes. Esta guía amplía [el contrato del juego](game27.md), [la recuperación](game28.md) y [los talleres creativos](game29.md). Los proyectos guardados anteriores conservan el contrato aprobado. Las nuevas opciones de alcance se fijan al crear un proyecto.

## Primer ensayo sin agentes

En PowerShell, desde la raíz del harness, consulta la lista, prueba la detección y prepara un borrador local. En Linux y macOS sustituye `.\Roblox.cmd` por `python3 harness.py`.

```powershell
.\Roblox.cmd game points --suggest "Restaurante con comandas y mesas para celular"
.\Roblox.cmd game points --area 33 --type "Género" --detail
.\Roblox.cmd game points --points 19.20,33.01-33.08 --json
.\Roblox.cmd game create turno-local --query "Atiende mesas en parejas y sirve el pedido correcto" `
  --points 19.20,33.01-33.08 --auto-skills --auto-coverage --auto-repair --no-extra-cost
Start-Process .agent-team\games\turno-local\Resumen.html
```

El estado `quota_required` conserva la selección y el diseño sin abrir turnos. Al crear el proyecto fija `--opencode-model` con un identificador incluido de `opencode-go/` si también quieres usar Go más adelante. Antes de iniciar los agentes, comprueba el contenido del documento, el modelo, los cupos y los límites. Para continuar el mismo borrador ya configurado, una vez comprobada la cuota, usa `game resume turno-local --included --no-overage --no-extra-cost`. Al llegar a `approval_required` revisa la huella del contrato completo y los criterios. Para aprobar y probar usa las instrucciones del [README](../README.md#2-aprobar-una-vez-y-construir).

## Qué incluye tu proyecto

La [lista maestra](../tools/rbx/points30.json) contiene 280 puntos Base, 488 condicionales y 96 por género, con 108 grupos en 36 áreas. Las familias son combinables. Cada ID tiene descripción, guía local y una propuesta de prueba que debes adaptar al diseño. No se instalan juegos de ejemplo ni se incorpora código de repositorios sin licencia.

| Entrada | Comportamiento |
| --- | --- |
| `--auto-coverage` | Usa señales locales del texto. Las coincidencias específicas se incorporan al borrador. Las más débiles quedan como sugerencias. Si la idea no activa ninguna, se detiene antes de gastar turnos y pide elegir con `game points --groups`. |
| `--points 33.01-33.08,19.20` | Selección explícita y repetible. Los intervalos son inclusivos. |
| `--points-file puntos.json` | Acepta `{"ids":["33.04","19.20"]}` o una lista JSON de IDs en UTF-8 dentro del proyecto. Ignora textos externos, código y supuestas pruebas adjuntas. |
| `- [33.04] Comandas. …` | Reconoce líneas de diseño por ID al principio, como en la exportación del selector. Reutiliza la línea si ya contiene la descripción íntegra. |
| `--exclude-points 18.14,33.08` | Excluye puntos de la detección. No puede cancelar un ID explícito. El documento original se conserva siempre. |
| `--auto-skills` | Incluye fichas locales relacionadas con cada tarea y admite las fichas externas registradas que superen los filtros. Puede usarse sin añadir requisitos. |
| `--auto-repair` | Guarda los bloques completos si otros fallan al responder o cubrir fragmentos. Usa el diagnóstico para enfocar la reparación de código. |

Los IDs explícitos se unen entre sí y sustituyen la selección automática de obligatorios. Siempre se mantienen todos los fragmentos del diseño. Confirma intenciones ambiguas, negaciones y requisitos no detectados antes de aprobar. Si quieres cambiar el conjunto de IDs, exporta la selección filtrada del informe a la raíz del proyecto y crea otro ID de juego. Para corregir únicamente el plan del mismo alcance usa `game revise`. No envíes los 864 puntos por defecto. Aumentan la longitud y el número de bloques de planificación.

Ejemplos de módulos para combinar con el resto del diseño:

| Mecánica | IDs para revisar |
| --- | --- |
| Restaurante, cola y reserva de sillas | `33.01-33.08,19.20-19.21` |
| Tycoon con automatización | `33.09-33.16` |
| Aprendizaje, simulación y respuestas equivalentes | `33.17-33.24` |
| Escuadrones, costo, formación y resolución automática | `34.01-34.08` |
| Lectura y controles en móvil | `03.03,17.02-17.03,18.09-18.11,18.14,18.22` |

## Guías y licencias

El [catálogo fijado](../tools/rbx/catalog29.json) reúne 152 referencias de 51 repositorios. Incluye las 106 del mapa aportado, con 94 incorporaciones. `game catalog --query npc --json` indica origen, revisión, tema sugerido, elegibilidad y registro local. Para consultar el archivo y la sección de una referencia usa `game points --points 18.09 --json`. La huella del catálogo protege frente a cambios accidentales, sin certificar el contenido remoto ni los permisos del titular.

- En la versión 30, las 137 referencias marcadas MIT o Apache solo admitían selección automática si previamente registraste una ficha de texto revisada con `skill-add`. Sigue el [ejemplo de registro](game29.md#guías-por-especialidad) con el tema de `tema_sugerido`. Se vuelven a verificar origen, revisión, huella y presupuesto. La coincidencia de la tarea con el ID y con el patrón de la ficha limita la carga. Sin coincidencia se conservan las guías locales.
- Otras 13 requieren selección expresa con `--guide` y una ficha registrada. Verifica los permisos y las obligaciones aplicables antes de compartir material. Dos referencias sin autorización quedan bloqueadas incluso con `--guide`.
- Se prioriza seguridad. Se admiten hasta tres fichas y 300 tokens estimados por tarea y rol. `--guide-budget 900` amplía el espacio de autores con contexto relevante hasta un máximo de 4000. Los revisores reciben casos locales independientes. El código, el encargo y la respuesta también consumen contexto. El informe muestra qué fichas entraron realmente.
- Se conservan los conteos declarados de 723 puntos directos, 111 parciales y 30 sin referencia. El informe utiliza una clasificación más cauta de 718, 114 y 32. Las citas de `34.12`, `34.21` y `34.23` requieren complementos. Los puntos `22.12` y `23.07` emplean guías propias por la restricción de su fuente. Todos los parciales y puntos sin guía cuentan con indicaciones locales y pruebas propuestas. Solo se revisó una muestra de las secciones externas.

## Reparto y presupuesto

La cuota que declara el usuario tiene vencimiento. `team quota --agent claude --state included --left 60 --minutes 45` es un ejemplo para una cuenta que acabas de comprobar. Omite `--left` si solo conoces la disponibilidad. Los porcentajes se utilizan como orientación de reparto y no miden tokens. El peso relativo es 1 por debajo del 20 %, 2 hasta el 59 % o sin porcentaje y 3 desde el 60 %. En igualdad de carga, Claude Code tiene preferencia para diseñar, Codex para programar o revisar, Antigravity para composición visual y OpenCode Go para recursos o pruebas. Se excluye al autor de la revisión de su tarea. La cuota efectiva, el equipo y la disponibilidad pueden cambiar ese orden.

Usa `--max-turns 36 --agent-turns claude=10 --agent-turns codex=12 --agent-turns antigravity=8 --agent-turns opencode=6` al crear el juego para poner topes de ejemplo. Un cero excluye al cliente. Quedan habilitados al menos dos para la revisión independiente. Los topes por cliente se fijan para el proyecto. Los rechazos, relevos y aperturas sin confirmar conservan su reserva. Renovar una declaración no reinicia el contador. `game resume --max-turns` permite ampliar el tope global del ID si lo decides. Si un recibo es incierto, investiga primero el panel de Herdr y su archivo de respuesta. Crear otro ID para repetirlo puede consumir cuota de nuevo.

El límite global por defecto es 48. Un diseño de un bloque requiere un turno de plan y normalmente dos por tarea. Para varios bloques se reserva primero el mínimo de dos por bloque más uno de arquitectura. Los reintentos se suman. `--rounds 0` impide las rondas de corrección. Ante una unión de bloques inválida, el modo de reparación selectiva se detiene para revisar la propuesta en lugar de reenviar el diseño completo. Un error sin responsable claro en Studio requiere diagnóstico. Los topes y las declaraciones no verifican la factura de tu proveedor. Mantén los pagos por consumo y recargas desactivados.

## Memoria de soluciones

Añade `--reuse juego-anterior` a `game create` para autorizar que un juego local verificado sirva como fuente. Antes de aprobar se fija el proyecto, la aprobación, el commit y la huella del lugar. El código sigue siendo privado dentro del flujo autorizado. El nuevo revisor podrá recibir el código reutilizado. Elige únicamente proyectos propios que puedas compartir con esas cuentas.

Se comparan tarea, contratos, requisitos vinculados, recursos, parámetros generales y código de dependencias. Las referencias a una UI generada que lleva el ID anterior impiden la reutilización. Si coinciden los módulos se vuelven a validar, se ejecutan de nuevo sus pruebas de Lune y se solicita revisión independiente. El ahorro posible es un turno de implementación por tarea compatible. Cada juego necesita su propia compilación y sus propias evidencias de Studio. No hay búsqueda global ni lectura automática de otros juegos.

## Qué cuenta como prueba

La matriz se guarda en `audit.json` y se consulta en `Resumen.html`. Permite filtrar por área, estado y cobertura, buscar texto y exportar IDs visibles. Un criterio no puede acreditar a la vez dos IDs diferentes. Tampoco se acepta la misma comprobación de Luau, sonda o prueba manual para dos puntos distintos. Un fragmento original sin cubrir impide aprobar el plan.

Un punto verificado requiere revisión por un agente diferente al autor y resultados de todos sus criterios. Para Studio se comprueban las evidencias de la compilación actual. Legibilidad, diversión y otros criterios subjetivos requieren observación humana. Al corregir una compilación se descartan sus observaciones anteriores. El informe visual reúne señales de composición, modelos, terreno y HUD de las capturas disponibles. La [crítica opcional](game29.md#revisión-visual) consulta un modelo local ya instalado y admite una sola corrección visual dirigida.

Revísalo en un teléfono real antes de publicar. Una prueba aprobada demuestra el criterio que programaste. No garantiza por sí sola que el diseño sea divertido, que el criterio sea suficiente ni que los recursos tengan licencia.
