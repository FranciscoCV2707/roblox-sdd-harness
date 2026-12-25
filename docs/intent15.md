# Comparar el diseño con el juego generado

El analizador local contrasta la petición original con `design.json` y los casos de aceptación de la entrega. Admite una idea breve, una receta JSON, un plan SDD o un Markdown con texto libre o con un único bloque `roblox`. Esta revisión se aplica después de generar el proyecto. La receta debe cumplir primero las reglas del generador utilizado.

## Escribir requisitos que se puedan comprobar

Usa una acción por viñeta, numera los criterios o agrúpalos bajo un encabezado como `## Requisitos`. El texto narrativo general queda como contexto. Para una regla imprescindible, conviene escribir la condición y el resultado observable.

```markdown
# Tarde de mercado

Restaurante cooperativo de cuatro jugadores.

## Requisitos
- Sentar al grupo completo en la misma mesa.
- Rechazar el segundo cobro de una cuenta ya cerrada.
- Modo versus con desempate por pedidos correctos.
```

Una receta de restaurante puede representar la asignación de mesas y el cobro. Si falta una regla específica, el analizador conserva una tarea de implementación o revisión junto a los criterios sugeridos. Que existan cuatro plazas nunca acredita que haya combate entre jugadores. El modo versus sigue pendiente hasta que cuente con soporte propio.

## Leer la cobertura

| Campo | Significado |
| --- | --- |
| `modes` | Modalidades declaradas o solicitadas, incluidas las pendientes |
| `cases` | Requisitos identificados, estado de correspondencia y pruebas por realizar |
| `coverage` | Cantidades total, asociada y pendiente, más el porcentaje de correspondencia |
| `gaps` | Casos sin representación suficiente o con contradicciones |
| `tasks` | Acciones concretas para corregir o verificar los casos pendientes |
| `contradictions` | Incompatibilidades, por ejemplo un diseño que prohíbe guardar y una compilación que habilita persistencia |

El porcentaje divide los casos asociados entre los identificados. Cada caso pesa lo mismo. El análisis identifica expresiones habituales de juego individual, multijugador, cooperación, versus, eliminación, rondas infinitas, contrarreloj y clasificación. También señala capacidades discordantes y peticiones explícitas de sprint, control del tiempo o emparejamiento. Es una interpretación por reglas y puede omitir formulaciones nuevas. Especifica los objetivos, cantidades y premios en una receta estructurada para aumentar la precisión.

Los casos de un plan SDD conservan sus criterios y pruebas como trabajo por validar. Una correspondencia del 100 % solo indica trazabilidad respecto a los casos identificados. La aprobación permanece desactivada y cada prueba de Studio requiere evidencia independiente. El análisis carece de permisos para activar ventas, publicar, cambiar el diseño original o enviar información a proveedores externos.
