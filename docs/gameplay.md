# Biblioteca de mecánicas

Ejecuta `python harness.py production plan --design examples/production/ruta.md` y consulta `mechanics`. La selección local lee el género, la descripción y las acciones del diseño. Usa hasta tres recomendaciones del catálogo y hasta 800 tokens estimados para las guías locales. El informe muestra qué motivó cada elección. Las dependencias externas se evalúan aparte con [oss](open-source.md).

- Omite `mechanics` o usa `"mechanics": "auto"` para aplicar la detección de intenciones.
- Usa una lista explícita como `"mechanics": ["inventory", "story"]` para elegir el conjunto y el orden.
- Usa `"mechanics": []` para mantener únicamente el recorrido básico. Las acciones de los objetivos ya escritos no se eliminan.

Las claves reconocidas son `plot`, `inventory`, `actors`, `combat`, `story`, `drive` y `dungeon`. Consulta `available` para los módulos implementados en tu versión y `deferred` para los pendientes. La selección se conserva en world/mechanics.json. Una coincidencia de texto se puede corregir con una lista explícita.
