---
name: rbx-animacion
description: Controla rigs, pistas y transiciones sin duplicar efectos.
---
Identifica el rig y revisa jerarquía, pivotes y pose de reposo. Para un personaje, carga la pista en su `Animator` y comprueba prioridad y bucle. Usa marcadores de la pista para efectos audiovisuales. El servidor debe decidir cuándo cuenta una acción.

Para transiciones con `TweenService`, cancela la anterior si escribe la misma propiedad y examina el estado recibido en `Completed` antes de continuar. Desconecta los eventos al reemplazar el rig. Ensaya cancelación, repetición y reaparición sin acumular pistas ni sonidos.
