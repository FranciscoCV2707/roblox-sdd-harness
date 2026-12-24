# Pruebas de aceptación del juego

El comando `python harness.py verify` compila el lugar y exige los identificadores Luau registrados en `rbx.json`. Al inicio solo comprueba la geometría del punto de aparición. Para cada criterio Luau implementado, registra el ID del plan y agrega su caso al ejecutor TAP en `tests/luau/run.luau`.

1. Ejecuta `python harness.py studio` después de verificar el lugar. La ficha queda ligada a esa compilación.
2. Abre `build/game.rbxlx` en Studio, juega y reinicia el personaje. La base debe permitir reaparecer en la plataforma verde. Actualiza los casos y el adaptador cuando cambie el punto de entrada del juego.
3. Recorre los casos de tu plan. Registra el dispositivo, quién hizo la prueba y qué ocurrió. Deja sin marcar lo que no hayas comprobado.
4. Valida la ficha con `python harness.py evidence RUTA`. Una ficha incompleta no sirve como evidencia de entrega.

Para sesiones locales con varios clientes consulta [pruebas en Studio](studio-test.md). La [guía del plan](gameplan.md) explica cómo se asignan los casos.
