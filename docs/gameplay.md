# Biblioteca de mecánicas

Ejecuta `python harness.py production plan --design examples/production/ruta.md` y consulta `mechanics`. La selección local lee el género, la descripción y las acciones del diseño. Usa hasta tres recomendaciones del catálogo y hasta 800 tokens estimados para las guías locales. El informe muestra qué motivó cada elección. Las dependencias externas se evalúan aparte con [oss](open-source.md).

- Omite `mechanics` o usa `"mechanics": "auto"` para aplicar la detección de intenciones.
- Usa una lista explícita como `"mechanics": ["inventory", "story"]` para elegir el conjunto y el orden.
- Usa `"mechanics": []` para mantener únicamente el recorrido básico. Las acciones de los objetivos ya escritos no se eliminan.

Las claves reconocidas son `plot`, `inventory`, `actors`, `combat`, `story`, `drive`, `dungeon` y [`systems`](systems.md). Consulta `available` para los módulos implementados en tu versión y `deferred` para los pendientes. La selección se conserva en world/mechanics.json. Una coincidencia de texto se puede corregir con una lista explícita.

## Dar valor al hito de una sala

Cada actividad se abre desde una plataforma junto al inicio. Elige una misión `quest` de una acción y añade `requires` para condicionar su entrega. Por ejemplo, este objetivo exige construir en una parcela.

```json
{"kind":"quest","label":"Registra tu primer generador","requires":"plot","reward":50}
```

El servidor concede el hito. Regresa y usa el punto de misión para cobrar los puntos. Ese logro puede servir en rondas posteriores. La bolsa, las parcelas y el recorrido tienen saldos independientes. En cooperativo debe entregar la misión un participante que tenga el hito. Los puntos de la ruta sí se rigen por la política del perfil de la experiencia. La interfaz señala el portal y después la estación de entrega.

Consulta el funcionamiento de [las parcelas](plot.md).

## Generar una campaña

En un proyecto nuevo con las herramientas instaladas, usa la consola de Windows. En Linux y macOS reemplaza el lanzador por `python3 harness.py`.

```powershell
.\Roblox.cmd production plan --query "Tycoon con parcelas, inventario y un técnico"
$prueba = .\Roblox.cmd production build --query "RPG con NPC, combate y mazmorras" | ConvertFrom-Json
Invoke-Item $prueba.place
Copy-Item $prueba.design mi-juego.json
```

`--query` convierte palabras clave en un borrador local y conserva una advertencia de revisión. Revisa `mi-juego.json` antes de volver a compilar con `--design mi-juego.json`. La consulta por texto no supone autorización para comprar, publicar ni activar ventas. Para un juego ya diseñado, puedes usar un archivo como este.

```json
{
  "id": "valle",
  "title": "Señales del valle",
  "genre": "Aventura cooperativa",
  "players": 4,
  "cooperative": true,
  "theme": "grove",
  "mechanics": ["story", "actors", "dungeon"]
}
```

Si omites `goals`, se crea una misión por sala, en el orden elegido. Las misiones generadas valen 50 puntos cada una. Si indicas `goals`, la campaña respeta tus reglas. Vincula cada hito obligatorio con `requires`. Los demás portales quedan como actividades opcionales. Las actividades usan componentes nativos del harness. Las sugerencias de proyectos externos son independientes.

| Clave | Actividad y prueba |
| --- | --- |
| `plot` | [Construye en una parcela y prueba la propiedad con dos jugadores](plot.md). |
| `inventory` | [Fabrica una herramienta, equípala e intercambia materiales](inventory.md). |
| `actors` | [Envía un técnico y comprueba la vigilancia y el dron acompañante](actors.md). |
| `combat` | [Combina ataque, protección, aturdimiento y curación contra un jefe](combat.md). |
| `story` | [Escribe conversaciones y destinos. Usa una baliza para resolver encargos](story.md). |
| `drive` | [Pilota el aerodeslizador por tres arcos](exploration.md). |
| `dungeon` | [Busca la llave y el núcleo en un laberinto de 49 salas](exploration.md). |

### Ejemplos completos

- [Las siete islas](../examples/production/islas.json) integra todas las actividades y una tienda de ensayo.
- [Forja de cometas](../examples/production/taller.json) usa parcelas, inventario y técnicos para terminar una torre.
- [La última llave](../examples/production/ruinas.json) enlaza decisiones, exploración y combate.

```powershell
$juego = .\Roblox.cmd production full --design examples/production/islas.json --autonomous --quality professional --commercial --no-extra-cost | ConvertFrom-Json
$juego.mechanics
$juego.tests
Invoke-Item $juego.place
.\Roblox.cmd production audit $juego.base
```

La compilación usa Lune para cada módulo exportado y Rojo para el lugar. Las pruebas separadas con dobles de servicios ejercitan los adaptadores de las siete salas. La [copia de Studio](worldqa.md) informa de los hitos que simula. Para comercializar, comprueba también las salas individualmente y consulta [la ficha de revisión](productionaudit.md). Las compras quedan desactivadas. Con persistence activo, los perfiles conservan parcela, herramientas, decisiones, hitos, experiencia, monedas y victorias. El avance de estación se reanuda en solitario. Studio mantiene los perfiles locales en memoria. Consulta [los límites del guardado](commercekit.md).
