---
name: harness-cambio-minimo
description: "Corrige un defecto localizado o hace un cambio pequeño con alcance aprobado, tocando solo lo imprescindible. Excluye rediseños y migraciones."
---

# Cambio mínimo

Para un defecto localizado o un cambio pequeño dentro de una spec aprobada.
Menos archivos tocados significa menos que revisar, menos reintentos y menos
tokens. No sirve para rediseños, migraciones ni cambios de contrato: esos pasan
por la spec.

1. Identifica el comportamiento esperado, el requisito (R-id) y la prueba que
   lo demuestra. Si no hay prueba, escríbela primero (TDD).
2. Busca el símbolo afectado, sus usos y una implementación parecida que ya
   exista. Reutilízala solo si conserva su contrato.
3. Modifica lo imprescindible. Nada de dependencias, opciones ni capas para
   necesidades hipotéticas.
4. Conserva nombres claros, validaciones, seguridad, accesibilidad y manejo de
   errores. Un parche más corto que quita una validación es peor, no mejor.
5. Ejecuta la regresión pertinente y los controles de cierre del proyecto
   (`HARNESS_COMPACT=1 ./init.sh` al entregar).
6. Si el cambio afecta a otro contrato o a otro módulo, para, informa del
   impacto y deja que el leader reevalúe el alcance.
7. Revisa tu diff: retira solo cambios accidentales tuyos y respeta el trabajo
   ajeno.
8. En el informe, da el resultado, las pruebas que se ejecutaron de verdad y lo
   pendiente. Da la ruta del archivo que cambiaste en vez de copiarlo.

No lances agentes adicionales ni `/simplify` para pulir un cambio menor: esa
revisión arranca varios agentes en paralelo y gasta mucho más de lo que ahorra.

**Ejemplo.** Una etiqueta ignora la moneda que eligió el usuario. Si el
componente ya recibe la moneda y hay un formateador que la respeta, pásale el
valor y cubre el caso con una prueba. Si el importe llega sin moneda desde la
API, el problema es del contrato: forzar una moneda en la vista ocultaría el
defecto. El número de líneas es una señal para revisar, no la medida de la
calidad.
