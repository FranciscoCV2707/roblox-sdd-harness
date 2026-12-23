# Contexto local para el agente

El selector interpreta cobros duplicados, pérdida de progreso, propiedad de parcelas, problemas de fluidez y exclusiones sencillas como «sin interfaz ni animaciones». Si faltan coincidencias fuertes, compara trigramas de términos normalizados con ejemplos locales mediante similitud coseno. Es una heurística, puede equivocarse ante ironía o ambigüedad. Comprueba los motivos con `python harness.py skills --query "evitar que cobre dos veces" --offline --json` y prioriza con `--include`.

## Encontrar código

```sh
python harness.py index "pedidos"
python harness.py index --fresh
python harness.py brief RBX-001 --agent codex --delta --offline
python harness.py digest build/errores.log
```

El índice local identifica funciones, dependencias literales y eventos Luau en src y tests/luau. Usa tamaño y marcas de tiempo para evitar abrir archivos sin cambios. Usa --fresh si restauraste archivos. El índice es léxico y puede omitir llamadas dinámicas o incluir coincidencias en cadenas. Las rutas, los símbolos y las líneas mejor puntuados entran en el presupuesto del encargo. El modo delta limita esas pistas a los cambios desde la última selección de esa tarea y cliente en la misma copia. Los requisitos y las guías se conservan. El resumen de errores admite stdin, elimina repeticiones y limita la salida a ocho líneas. Revisa cualquier registro antes de compartirlo.

## Decisiones y referencias

```sh
python harness.py knowledge reloj --topic luau --note "Inyectar el reloj en el módulo de pedidos."
python harness.py knowledge estudio --topic studio --note "Revisar las herramientas de prueba disponibles." --source https://create.roblox.com/docs/studio/mcp --days 14
python harness.py knowledge
```

Las decisiones se mantienen en la caché del repositorio principal. El último comando incluye referencias vencidas para que puedas revisar la fuente antes de actualizar con --replace. El selector solo reutiliza las vigentes y relevantes. Nunca pongas secretos en las notas. Las consultas y resúmenes no transmiten código. Los resultados se pierden si eliminas la caché. Los acuerdos que deban viajar con el repositorio corresponden a las especificaciones en Git.
