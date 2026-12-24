# Presupuestos por dispositivo

Usa una escena de `scene create`. El simulador recorre su pasillo y compara la carga geométrica con un perfil. Puedes superponer la carga de una malla estática GLB antes de modificar el escenario. Los cálculos son locales, no requieren servicios de pago ni instalan nada.

```sh
python harness.py scene create "Ciber retro" --layout cafe --stations 6 --out build/ciber
python harness.py performance build/ciber/scene.json --target low --plots 3
python harness.py performance build/ciber/scene.json --target low --plots 3 --mesh assets/pc-beige/pc.glb --copies 6 --strict
```

La segunda simulación cuenta tres parcelas de seis puestos con seis PC **adicionales** por parcela. Con el diseño original suma 318 bloques nativos y 18 instancias de malla, unas 30 024 caras triangulares en total. Para estimar el ahorro del segundo nivel de detalle repite la prueba con el GLB reducido de [optimización](optimize.md). El comando imprime JSON y reemplaza `build/performance.json`. Guarda una copia externa para comparar dos versiones.

## Qué simula

- Coloca entre 1 y 32 copias de la sala en el eje X con 8 studs de separación. Calcula el máximo de bloques nativos cercanos en 17 puntos del pasillo central de una parcela a 5 studs de altura. El radio se mide hasta la caja de cada bloque, con 24 studs por defecto y hasta 1024 con `--radius`. El valor `peak_z` ubica la primera muestra más densa.
- Estima 12 triángulos por bloque nativo y añade la suma de las instancias internas del GLB multiplicada por parcelas y copias. Usa `--copies` entre 1 y 500 con una malla GLB. Se desconoce la posición de esas copias, por lo que quedan fuera del recorrido y los conteos de colisión.
- Estima el volumen en MiB de las imágenes del GLB como RGBA de 8 bits por canal, incluyendo todos los niveles de mipmaps. Cuenta una sola copia de esas imágenes si se reutiliza la malla. La memoria total del motor también depende del dispositivo, compresión, scripts, física y otros contenidos.
- El análisis de proximidad incluye bloques detrás de la cámara y de paredes. No calcula los objetos realmente dibujados, las llamadas de renderizado o la velocidad de fotogramas.

## Umbrales orientativos

Son objetivos ajustables del proyecto. Calíbralos en un teléfono o equipo representativo con el mismo mapa, versión y recorrido.

| Clave | low | mobile | desktop |
|---|---:|---:|---:|
| parts | 500 | 1500 | 4000 |
| collidable | 200 | 600 | 1600 |
| neon | 100 | 300 | 800 |
| peak_nearby_parts | 300 | 700 | 1800 |
| triangles | 75000 | 185000 | 450000 |
| mesh_instances | 150 | 500 | 1200 |
| texture_mib | 32 | 96 | 256 |
| min_fps | 30 | 30 | 60 |
| max_memory_mb | 850 | 1300 | 2500 |
| max_frame_ms | 65 | 50 | 35 |

Usa `--profile limites.json` para reemplazar únicamente las claves que quieras ajustar. Por ejemplo, guarda `{"parts":400,"triangles":60000,"min_fps":35}` como JSON UTF-8. Cada umbral debe ser positivo. Todos son máximos salvo `min_fps`. El campo `alerts` identifica los valores que se salen del presupuesto y sugiere ajustes. Con `--strict` cualquier exceso produce un código de salida de error después de guardar el informe.

## Mediciones

La opción `--studio-report` admite un informe válido de la [copia de QA actual](studio-test.md). Se verifican el identificador, la compilación y los resultados de ambos clientes. El bloque `studio` conserva el origen y resume el FPS mínimo, la memoria máxima y el peor fotograma de los dos clientes. Sin este informe, `studio` queda en `null` y se omiten las tres últimas comprobaciones de la tabla. `passed` solo describe los umbrales efectivamente evaluados.

La escena generada es un modelo independiente del lugar compilado. Comprueba que la partida mida el escenario que quieres analizar antes de interpretar juntas ambas secciones. La prueba de Studio tampoco acredita el rendimiento de un dispositivo físico.
