# Objetivos personalizados en una partida

Cada placa representa una acción que se puede completar una vez por ronda. El primer número identifica la placa 01. Tu avatar puede pisarlas en cualquier orden que cumpla los requisitos y tenga saldo suficiente. El servidor lleva las cuentas. El saldo de la ronda es ficticio y se pierde al reiniciarse la partida.

## Ejemplo de una misión

Guarda estos datos en `mision.json` en la raíz del proyecto. La misión comienza con el depósito vacío. Puedes empezar por recolectar agua o por recuperar la manivela.

```json
{
  "shared": true,
  "resetSeconds": 8,
  "steps": [
    {"label": "Abrir la compuerta", "requires": [], "cost": 3, "grant": 0, "points": 20},
    {"label": "Recolectar agua", "requires": [], "cost": 0, "grant": 3, "points": 5},
    {"label": "Recuperar la manivela", "requires": [], "cost": 0, "grant": 0, "points": 5},
    {"label": "Activar el molino", "requires": [1, 3], "cost": 0, "grant": 1, "points": 30}
  ]
}
```

Ejecuta `python harness.py lab mechanics mision.json --order 2 1 3 4` para comprobar la secuencia. Prueba también `--order 1 2 3 4`. El primer paso debe rechazarse por falta de saldo. Las etiquetas nombran acciones representadas por placas. Las animaciones, el agua y el modelo del molino requieren trabajo de diseño aparte.

| Acción | Saldo | Puntos | Qué comprobar en Studio |
| --- | ---: | ---: | --- |
| Inicio | 0 | 0 | La compuerta necesita saldo y el molino tiene requisitos pendientes. |
| 02 | 3 | 5 | Pisar 02 dos veces no duplica la recompensa. |
| 01 | 0 | 25 | El saldo alcanza exactamente para esta acción. El molino sigue bloqueado. |
| 03 | 0 | 30 | El molino queda disponible. |
| 04 | 1 | 60 | El panel anuncia la victoria y comienza la cuenta regresiva. |
| Ocho segundos después | 0 | 0 | El avatar regresa a la salida y empieza la ronda 2. |

## Diseñar otras reglas

- Define de 3 a 16 metas. Asigna a cada una un nombre único de hasta 40 caracteres.
- En `requires` enumera los índices de las metas previas obligatorias. Usa números menores que el índice de la meta actual, sin repetirlos. Usa `[]` para no exigir dependencias.
- `cost` es lo que debes tener antes de actuar. `grant` es lo recibido después. `points` suma puntuación y nunca se gasta. Usa enteros de 0 a 999 en los tres campos.
- Con `shared` en `true`, cualquier miembro del equipo puede completar una meta disponible. Todos ven la misma puntuación, saldo y progreso. Un jugador que entra durante la ronda hereda el avance. Cuando se va el último, la sesión se vacía.
- Con `shared` en `false`, cada jugador mantiene su propia ronda. Si sale pierde su progreso. Reaparecer conserva los avances de la sesión.
- La partida termina al completar todas las metas. Mantén `resetSeconds` en 8.

## Jugar y depurar

En Studio, pulsa **Play** y pisa una placa iluminada. La flecha junto al número de la placa indica la meta seleccionada en el panel. Usa **Otra ›** para consultar el nombre, coste, saldo ganado y puntos de cada meta pendiente. Si está bloqueada verás el primer requisito que falta o el saldo pendiente. Puedes visitar cualquier placa disponible aunque el panel señale otra.

En la prueba con dos clientes, haz que ambos pisen la misma placa. En equipo debe concederse una sola recompensa. En modo individual verifica que cada jugador conserve la suya y que ganar con uno no reinicie al otro.

La simulación de Lune usa `Mechanics.luau` junto a `check.luau`. La partida toma las mismas reglas de `ReplicatedStorage.LabConfig.mechanics`. Los atributos `LabScore`, `LabBalance`, `LabMask`, `LabProgress`, `LabRound` y `LabWon` permiten contrastar al jugador y el panel `PlayerGui.LabHUD`. El bit 0 de `LabMask` representa la primera meta. Para la secuencia del ejemplo, los valores de la máscara son 0, 2, 3, 7 y 15.

El servidor verifica el contacto con un avatar vivo y una distancia máxima de ocho studs antes de revisar los requisitos. Esa comprobación tiene límites ante teletransportes o manipulación del movimiento. Prueba desde dispositivos reales antes de usar la mecánica en producción. La plantilla carece de guardado permanente y compras.
