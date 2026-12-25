# Decisiones y misiones en Story

Cada jugador ve sus propios carteles en tres consolas de color. Elige una respuesta cerca de la consola numerada. Cuando la opción indique una misión, camina hasta la baliza del mismo color al fondo y actívala. Vuelve a las consolas para seguir la historia. En un final, la primera consola permite jugar otra ruta. El servidor emite el hito de historia únicamente al llegar a un final.

El campo opcional `story` del diseño permite cambiar la historia. Un ejemplo de su valor es el siguiente.

```json
[
  {"line":"¿A quién avisamos?", "choices":[
    {"label":"Avisar a los vigías", "target":2, "mission":"Enciende el faro"},
    {"label":"Cruzar a solas", "target":3}
  ]},
  {"line":"El puerto prepara una escolta.", "choices":[]},
  {"line":"Llegas a la isla antes del amanecer.", "choices":[]}
]
```

El nodo inicial es el 1. `target` es la posición del destino contando a partir de 1. Se admiten de 2 a 64 nodos y hasta tres respuestas por nodo. Los finales tienen `choices` vacío. Toda rama tiene que ser accesible y permitir llegar a un final. La misión de cada opción es una interacción física con su baliza. El texto no ejecuta instrucciones.

El atributo `StoryEnding` registra el último destino final de la sesión. El avance de esta historia no se guarda al desconectarse. En Studio prueba dos jugadores tomando decisiones opuestas, una baliza incorrecta y el reinicio del diálogo de un jugador mientras el otro sigue en su misión.
