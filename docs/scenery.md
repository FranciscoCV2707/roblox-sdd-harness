# Escenarios reproducibles

Guarda el siguiente diseño en un archivo JSON y ejecuta `python harness.py production build --design sendero.json`.

```json
{
  "id": "sendero",
  "title": "Los faros del bosque",
  "genre": "Exploración",
  "layout": "trail",
  "seed": 820,
  "theme": "grove",
  "weather": "mist",
  "cycle_seconds": 480,
  "mechanics": ["story", "inventory", "actors"]
}
```

| Distribución | Resultado |
| --- | --- |
| `auto` | Elige por género, descripción y tema. Es el valor predeterminado. |
| `circuit` | Curvas enlazadas entre los puntos de una carrera. |
| `district` | Calles y manzanas para construcción y comercio. |
| `trail` | Sendero serpenteante de anchura variable. |
| `citadel` | Recorrido por las alas de una fortaleza. |
| `classic` | Conserva el recorrido original en filas de seis, su escenografía y su luz fija. |

Conserva la semilla y la versión del harness para repetir la distribución. Cambia `seed` para variar las coordenadas o el sentido del recorrido. Las estaciones se colocan según el plano compilado en el módulo Art. Los puntos siguen el orden de las misiones. `layout` afecta al recorrido central, mientras cada actividad conserva su propia sala.

El tema decide la paleta, los materiales y las luces. El clima admite `auto`, `clear`, `mist` y `overcast`. Con `cycle_seconds` en 0 se mantiene la hora inicial. Un valor entero de 60 a 86400 controla la duración del día completo en segundos. La ruta principal se apoya sobre un suelo plano y continuo. Los pabellones tienen entrada abierta y paredes sólidas. El relieve periférico, los árboles y las torres usan piezas de Roblox. El generador deja el terreno de vóxeles intacto.

## Comprobaciones

Abre `world/direction.html` para comparar el plano con la partida. En `direction.json`, `scenery.points` lista los centros X y Z en studs y `sites` las parcelas laterales. El control geométrico comprueba distancias entre puntos y parcelas, que los extremos permanezcan sobre el suelo, que las parcelas estén separadas del corredor y que quede espacio para los portales. Estas comprobaciones no miden la navegación física.

En Studio, revisa desde la cámara de juego el acceso a cada estación, la visibilidad con niebla y la lectura del HUD de noche. En móvil, recorre la ruta más larga y comprueba los tiempos de cuadro. Comprueba que se puede entrar y salir de los refugios sin saltar y que las salidas de los vehículos quedan libres.
