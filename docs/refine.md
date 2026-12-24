# Refinar un modelo sin tocar el original

Usa `art refine` con una receta JSON de `art make`, un encargo de arte y Blender local. Funciona con cualquier género. No descarga modelos ni contrata servicios. El ejemplo propone aligerar una lámpara de 3692 triángulos para un límite de 3300.

```sh
python harness.py art init farol --kind prop --purpose "Señalar la ruta" --style "Esmalte y latón" --signature "Globo de luz con borla" --width 3 --budget 3300
python harness.py art refine farol tools/art/recipes/beacon.json --rounds 2
```

En Windows puedes usar `py -3` en lugar de `python`. Si ya existe el encargo, omite `art init`. El tamaño por defecto es de 256 píxeles. Admite `--size 64` a `--size 1024`. Cada ejecución renderiza la base y hasta tres alternativas, con dos como máximo por defecto. Se detiene antes si no encuentra otra corrección concreta.

## Qué corrige

- Si excede el límite del encargo, reduce los segmentos de perfiles de revolución y tubos. Conserva piezas, bandas y pivote. La receta debe poder compilar con su presupuesto interno.
- Si una miniatura clave tiene poca separación tonal, intenta separar luces y sombras sin cambiar la respuesta de los materiales. Respeta una paleta fijada en el encargo.
- Con crítica local también puede probar un suavizado en perfiles sin ángulo definido o aumentar la rugosidad de superficies brillantes no metálicas y sin emisión. El texto de la crítica solo orienta la elección entre cambios predefinidos.

Sin `--vision` se comparan exclusivamente medidas. Para añadir una segunda opinión, indica un modelo de visión ya instalado en Ollama local con su etiqueta real en lugar de `modelo:etiqueta`.

```sh
python harness.py art refine farol tools/art/recipes/beacon.json --vision modelo:etiqueta --rounds 2
```

El crítico recibe vistas, referencias, intención del encargo y medidas en una conversación nueva por candidato. Se omiten autoría, receta, rutas, ronda y opiniones anteriores. Quien produce las variantes es el generador determinista. Si falta el crítico en la primera revisión, se avisa y se continúa únicamente con medidas. Si falla después, se conserva la propuesta anterior. El campo `score` permanece vacío cuando no hay opinión visual.

## Cómo elegir

Abre la ruta `board` devuelta por el comando. En `build/art/ID/refinements/run-*/` quedan la comparativa, las variantes, las inspecciones y `report.json` con cada decisión. `best.json` y `best.glb` son copias de la propuesta seleccionada, que puede ser la original.

Para conservar un cambio se exige una mejora medible o en la rúbrica. Se descarta si la intersección sobre unión del contorno baja de 95 % frente a la base en frente, perfil, perspectiva o móvil, aparecen problemas técnicos nuevos, aumentan los avisos o empeora la separación tonal mínima por debajo del umbral de 22. Con crítico también se rechazan bloqueos o caídas en cualquier criterio. Revisa los problemas pendientes incluso en la propuesta seleccionada.

Si eliges una propuesta, usa la ruta devuelta en `recipe` con `art make ID RUTA --render` para generar el activo. El refinamiento por sí solo no actualiza el juego ni acredita calidad estética, permisos comerciales o pruebas en Roblox Studio. Verifica la escala, la identidad del diseño, el contacto entre piezas y la lectura desde la cámara del jugador antes de aprobarlo.
