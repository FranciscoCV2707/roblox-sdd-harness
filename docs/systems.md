# Campañas enlazadas

Prueba `production build --design examples/production/defensa.json` o `examples/production/fabrica.json`. El servidor valida el acceso a cada portal según `links`. La clave indica el destino y el valor una sala anterior obligatoria en la lista `mechanics`. Eso impide ciclos. Los accesos son individuales, incluso si varias personas cooperan. Se evalúan al entrar. Retirar un recurso después de entrar no expulsa al jugador.

En `drive`, usa `laps` de 1 a 12 para exigir vueltas completas. Cada una aumenta la velocidad máxima hasta la tercera mejora. El vehículo es un aerodeslizador.

El módulo `systems` admite una lista `circuits` ordenada sin repeticiones. En `defense`, construye o mejora la torre junto a la vía y activa la oleada. Cada mejora cuesta un crédito. Cada invasor que llega al final resta una vida. Al agotar las tres vuelve a empezar la defensa. Usa `waves` de 1 a 12. El equipo comparte las decisiones en cooperativo.

## Encadenar los circuitos

Conserva los desafíos en el orden en que quieras jugarlos. El siguiente ejemplo permite elegir una especialidad y una alianza, cosechar, pescar, defender la ruta y construir en un tablero.

```json
{
  "id": "litoral",
  "title": "El último embarcadero",
  "genre": "Estrategia cooperativa",
  "theme": "harbor",
  "players": 4,
  "cooperative": true,
  "mechanics": ["systems"],
  "circuits": ["talent", "faction", "pet", "farm", "fish", "defense", "sandbox"],
  "waves": 5
}
```

| Circuito | Regla del servidor |
| --- | --- |
| `talent` | En la segunda estación, Cultivo da dos unidades adicionales a la cosecha o Puntería añade un punto de daño a cada disparo de torre. |
| `faction` | Mercado aumenta en dos créditos la venta de pescado, mineral o lotes. Guardia restaura un punto de vida por oleada superada, hasta tres. |
| `pet` | Entrena a tu compañero para ampliar tres segundos los plazos de las acciones siguientes. |
| `farm` | Siembra, riega y espera cuatro segundos. Recoger en los tres primeros segundos de madurez añade una unidad. |
| `fish` | Lanza el anzuelo y espera la picada. La calidad es máxima si recoges en un segundo y medio, intermedia hasta tres segundos y básica después. Si vence el plazo debes volver a preparar el cebo. |
| `mine`, `factory` | Forja antes de vender en la fábrica para añadir tres créditos al lote. |
| `survive`, `duel` | Busca refugio o practica el arco completando acciones guiadas antes de vencer los plazos. |
| `defense` | Cada mejora aumenta el daño y la altura de la torre. Observa el disparo y los invasores que faltan en la oleada. |
| `sandbox` | Termina el tejado para habilitar la obra libre en uno de los laterales. Busca tu nombre o el rótulo Equipo. Puedes apilar tres niveles por casilla o volver a pulsar para vaciarla. |

Cada grupo tiene su propio tablero de 3 × 3 y una sola torre. En cooperativo las elecciones son compartidas, incluso si personas distintas activan cada estación. En modo individual se separan por jugador. Las figuras decorativas de los puestos permiten distinguir qué acción ofrece cada uno. Las decisiones y los créditos de los circuitos duran la sesión y carecen de valor monetario. El hito de la sala se controla por separado mediante el perfil. Estas actividades son ejemplos acotados. La edición libre fuera del tablero, el combate con puntería manual y la diplomacia entre jugadores requieren reglas propias.

Para probar con Lune ejecuta `lune run tools/gameplay/check-Systems.luau`. El caso `python -m unittest discover -s tests -p test_challenges.py` usa dos jugadores simulados con la copia exportada de los circuitos. En una prueba real de Studio verifica el alcance de los controles, el aviso de picada, el panel del tablero y que otro jugador solo pueda modificar la obra compartida.

## Inventar una especialidad

Copia [el vivero de arrecifes](../examples/production/coral.json). Usa `systems` con `circuits` que incluya `custom`, y una receta `custom` de tres pasos. Personaliza su nombre y las acciones. Cada paso usa un saldo de materiales independiente del dinero real. Define el consumo en `cost`, la producción en `gain` y la espera posterior en `wait` de 0 a 10 segundos. Desde el segundo paso, `limit` permite fijar una ventana de 3 a 60 segundos tras la espera, o 0 para omitirla. La prueba por controles usa los mismos tiempos que el servidor. El formato rechaza acciones con saldo insuficiente e instrucciones ejecutables. Para añadir reglas nuevas fuera de estos límites, implementa y prueba otro módulo Luau.
