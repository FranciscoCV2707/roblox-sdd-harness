# Campañas enlazadas

Prueba `production build --design examples/production/defensa.json` o `examples/production/fabrica.json`. El servidor valida el acceso a cada portal según `links`. La clave indica el destino y el valor una sala anterior obligatoria en la lista `mechanics`. Eso impide ciclos. Los accesos son individuales, incluso si varias personas cooperan. Se evalúan al entrar. Retirar un recurso después de entrar no expulsa al jugador.

En `drive`, usa `laps` de 1 a 12 para exigir vueltas completas. Cada una aumenta la velocidad máxima hasta la tercera mejora. El vehículo es un aerodeslizador.

El módulo `systems` admite una lista `circuits` ordenada sin repeticiones. En `defense`, construye o mejora la torre junto a la vía y activa la oleada. Cada mejora cuesta un crédito. Cada invasor que llega al final resta una vida. Al agotar las tres vuelve a empezar la defensa. Usa `waves` de 1 a 12. El equipo comparte las decisiones en cooperativo.

Los circuitos guiados `farm`, `fish`, `mine`, `survive`, `talent`, `faction`, `pet`, `duel`, `factory` y `sandbox` son recetas de tres estaciones con recursos, esperas y plazos. Son bases para especializar. La construcción libre, combate apuntado, diplomacia y árboles de habilidades completos requieren desarrollo propio. Ajusta las reglas en tools/rbx/systems.py y añade pruebas. Los créditos del desafío pertenecen a la sesión y carecen de valor monetario.
