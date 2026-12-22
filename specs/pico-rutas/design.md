---
feature: pico-rutas
status: draft
---

# Diseño propuesto

Separar validación de secuencia y cálculo del tiempo en un módulo puro. Representar saltos y acciones permitidas con identificadores y posiciones locales. La simulación solo devuelve un resultado de vista previa. El servidor calcula tiempo y pago.

## Archivos previstos

- src/server/Routes.luau
- tests/luau/Routes.luau
- tests/luau/run.luau
