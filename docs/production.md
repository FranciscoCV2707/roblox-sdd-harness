# Taller 3D para cualquier experiencia de Roblox

Empieza por una pieza que defina el estilo del juego. Decide qué debe reconocer el jugador en un segundo, desde qué distancia y qué rasgo vale la pena conservar en una pantalla pequeña. El objetivo puede ser identificar una llave, leer el gesto de una criatura, ver la entrada de un edificio o distinguir un vehículo por su perfil.

## Primera prueba local

Necesitas Python y Blender. Ejecuta estas órdenes desde la raíz del juego. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`, y en Linux por `python3 harness.py`.

```powershell
python harness.py art doctor
python harness.py art init viajera --kind creature --purpose "Guiar al jugador en la primera bifurcación" --style "Pelaje cobre y bufanda verde" --signature "Cola curva y una pata en alto" --width 3
python harness.py art production viajera tools/art/recipes/moss.json --surface --rig tools/art/rigs/moss.json --size 192 --execute
```

Abre la ruta de `board` en la respuesta. Revisa la vista lejana, la arcilla y las tres poses. Si el gesto se confunde con la cara, ajusta los ángulos o el esqueleto y repite. El rig de muestra corresponde a esta criatura. Cada personaje o mecanismo necesita posiciones y pesos adaptados.

Las propuestas quedan en `build/art/ID/production/run-*/`. Cada ejecución tiene su propio informe. Los GLB, renders y comprobaciones conviven con rutas a las recetas refinadas, fuentes editables y pruebas de movimiento. Conserva las fuentes que elijas antes de limpiar build. Por defecto no se sobrescribe el modelo registrado, no se invoca a un proveedor y no se publica nada.

## Elegir el punto de partida

| Entrada tras el identificador | Resultado |
| --- | --- |
| Ninguna | Evalúa el GLB registrado en brief.json. |
| Una o dos recetas JSON | Genera variantes, las revisa y prueba correcciones acotadas. |
| `--herdr` | Prepara dos encargos distintos para Codex y Claude Code. Con ejecución explícita usa un turno de cada cliente y espera sus recetas. |

Las recetas y Herdr son alternativas. Sin `--execute` se imprime el plan. Para una malla esculpida a mano, conserva la fuente y empieza por el GLB. [art blend](art.md) permite evaluar modificadores estáticos de archivos Blender de confianza. Los ajustes automáticos de recetas no se aplican a GLB arbitrarios.

## Dos propuestas de agentes

Define un encargo con `art init`. Primero inspecciona lo que se compartiría. Este ejemplo supone un encargo llamado farol.

```powershell
python harness.py art init farol --kind prop --purpose "Marcar puntos seguros en el mapa" --style "Latón mate con esmalte azul" --signature "Globo cálido suspendido de un arco" --budget 3300 --width 3
python harness.py art production farol --herdr
```

Para probar el flujo sin cuentas usa `python harness.py art production farol tools/art/recipes/beacon.json --size 128 --execute`. Para pedir las dos propuestas sigue la [preparación de las suscripciones y la sesión de Herdr](art-team.md). Comprueba que el plan del juego está aprobado, que existe cuota incluida y que los extras y recargas están desactivados. Inicia `herdr --session roblox` y, en otra terminal, ejecuta la siguiente orden solo si autorizas el envío de los encargos.

```powershell
python harness.py art production farol --herdr --session roblox --budget 12000 --rounds 2 --execute
```

El presupuesto de art init limita los triángulos. El de production limita el contexto de cada panel. Las rondas posteriores son correcciones locales de recetas, no nuevos envíos a esos clientes. Las referencias visuales quedan en el equipo. No se necesitan Kilo Code, OmniRoute ni claves de API. Una suscripción puede tener límites o consumo extra configurado por su titular. El harness no conoce tu factura. Sin cuota usa las rutas locales.

## Reparto del trabajo

| Responsabilidad | Qué revisa el harness |
| --- | --- |
| Dirección de arte | Función, estilo, firma, escala, paleta y cámara, con [guías por oficio](art.md). |
| Modelado | Dos propuestas en Herdr o recetas locales. En Blender se revisan [geometría, apoyos y proporciones](geometry.md). |
| Materiales y movimiento | [UV, materiales y atlas](surface.md) y [pesos, poses y animaciones](puppet.md) con Blender. |
| Crítica independiente | [Compara sin el autor ni las notas de rondas anteriores](refine.md). La visión requiere un modelo ya disponible en Ollama local. |
| Optimización | Conserva la mejor variante por receta, mide presupuesto y contorno, reimporta el resultado y expone problemas. |

Estos son oficios. Solo los dos diseñadores utilizan paneles de suscripción. Blender y Python realizan los procesos técnicos. Sin modelo de visión la puntuación artística queda vacía. Los controles automáticos no deciden si un diseño expresa la personalidad del juego.

## Opciones combinables

- `--surface` genera UV cuando hacen falta e intenta unir triángulos compatibles en la copia editable. `--finish acabados.json` aplica materiales por nombre y `--bake-color 512` agrega un atlas independiente. Ambos activan el paso de superficie.
- `--rig ruta.json` añade un esqueleto y un clip según tu ficha sobre una malla estática. Si ya tiene rig o animaciones, omite los tratamientos de superficie y rig.
- `--vision modelo:etiqueta` usa un modelo local con imágenes. Sustituye el nombre por el real. `--rounds 1` limita a una corrección por receta, hasta tres si lo solicitas. Si la malla queda intacta, se reutilizan las vistas y la crítica verificadas. Si la transformas, se vuelven a evaluar los bytes finales.
- `--size 256` define la resolución de revisión de 96 a 512 px. Al usar una máscara de referencia, la resolución debe coincidir con la guía. Edita [target en el encargo](art.md) solo para siluetas comparables.
- Usa [el visor MCP de Blender](bridge.md) para revisar una sesión interactiva. No es necesario para el procesamiento por lotes.

## Del tablero a la prueba de juego

1. Examina ambos modelos y sus observaciones. Si la lista shortlist está vacía, el comando termina con error y conserva las propuestas. Cuando hay puntuaciones, las organiza de mayor a menor. Sin puntuaciones mantiene el orden. `passed` significa que al menos una variante superó los filtros automáticos.
2. Guarda la variante elegida y sus archivos editables. Para una receta sin transformaciones puedes utilizar `art make ID ruta-de-best.json --render`. Si añadiste materiales o rig, usa el GLB final indicado en candidates y conserva el archivo .blend correspondiente. Registra la ruta del GLB en el encargo y ejecuta `art render ID`, `art review ID` y `art sheet ID`. Usa `--ratio 0` para omitir LOD.
3. Integra el modelo en el lugar de prueba. Verifica su escala, materiales y animación. Ejecuta `python harness.py verify` y sigue [las pruebas de cámara y dispositivo en Studio](artcapture.md). Los renders de Blender no sustituyen estas capturas.
4. Comprueba `art check ID --studio`, [permisos, autoría y atribuciones](rights.md) y `factory check --commercial` antes de monetizar. Conserva evidencia también para texturas y otros materiales de terceros. El proyecto mantiene pendientes las aprobaciones humanas y la publicación.
