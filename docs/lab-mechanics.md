# Objetivos y recursos de una ronda

Parte de [la misión del faro](../examples/mechanics/relay.json). Para verificar los desbloqueos y ensayar una ruta concreta ejecuta

```sh
python harness.py lab mechanics examples/mechanics/relay.json --order 2 3 1 4 5
```

Cada fila de `steps` define una acción disponible una vez. Su número es la posición en la lista, empezando en 1. Los nombres son únicos y tienen hasta 40 caracteres. Hay entre 3 y 16 acciones. Para diseñar ramas, escribe primero las acciones que otras necesitan. Los jugadores pueden resolverlas en cualquier orden permitido.

| Campo | Regla |
| --- | --- |
| `label` | Acción visible para el jugador |
| `requires` | Lista de números anteriores que se deben haber completado |
| `cost` | Saldo necesario antes de activar el objetivo. Se descuenta al activarlo |
| `grant` | Recursos que se añaden después de pagar |
| `points` | Puntos que se suman al marcador sin cambiar el saldo |

Los últimos tres valores son enteros de 0 a 999. La ronda empieza con saldo cero. Usa `shared: true` para que el equipo comparta progreso y recursos. La victoria requiere completar todos los objetivos. El reinicio tarda ocho segundos. Ningún valor representa Robux o una compra.

El verificador explora cada conjunto alcanzable de objetivos y todas sus transiciones. Como el efecto de cada objetivo es fijo, el conjunto determina el saldo. Si una compra permitida permite llegar a un punto muerto se rechaza el diseño, aunque otro orden permita ganar. Para resolverlo, ajusta la recompensa o añade una dependencia. Este análisis no modela obstáculos, física, tiempo de red o diversión.

## Compilar y jugar

```sh
python harness.py lab build senal --title "La señal del faro" --mechanics examples/mechanics/relay.json --family classic
```

Abre el archivo indicado en `board` para ensayar distintas decisiones. El lugar `game.rbxlx` contiene las reglas del servidor y un panel con los requisitos, el saldo y los puntos. [Detalles de la partida](lab-custom-runtime.md). La selección de modo y el número de placas se deducen de las reglas. El archivo `recipe.json` conserva la definición completa. Para cambiarla utiliza `--recipe` junto con `--mechanics` y una nueva definición.
