# Duelo contra el Centinela

Acércate al pedestal central y pulsa **Golpear**. Solo quienes participan reciben las ondas del jefe. La barra sobre el personaje indica energía, protección y espera de habilidades. El indicador del Centinela muestra la fase, la vida y el tiempo para salir del círculo antes de la siguiente onda.

| Puesto | Efecto | Coste y espera |
| --- | --- | --- |
| Centro | Golpe de 12 puntos | Genera una carga de energía, hasta 5 |
| Izquierda | Escudo durante 2,5 segundos | Una carga y 5 segundos de recarga |
| Derecha | Pulso de 35 puntos y dos segundos de aturdimiento si el jefe es vulnerable | Tres cargas. La inmunidad a otro aturdimiento dura 8 segundos |
| Cerca de la entrada | Recupera hasta 32 puntos de vida | Una carga y 9 segundos de recarga |

El servidor valida vida, pertenencia al área, distancia de nueve studs al puesto, energía y espera mínima de 0,6 segundos entre acciones. El jefe empieza con 260 puntos de vida. A mitad de vida el periodo de las ondas pasa de cuatro a tres segundos y el daño de 15 a 25. La luz roja anuncia la descarga. El daño queda limitado al círculo de 21 studs de radio.

Cada participante vivo que hizo daño y permanece en el área suma una victoria en el atributo temporal `SentinelWins`. El servidor emite `Completed` una vez por vencedor. Las bajas y salidas retiran al jugador del encuentro. Si nadie sigue jugando, el jefe recupera su salud. Después de una victoria la arena vuelve a estar disponible a los doce segundos.

## Pruebas

Ejecuta `lune run tools/gameplay/check-Combat.luau` desde el harness. Comprueba rechazo de acciones inválidas, enfriamientos, dos jugadores, inmunidad, fases, recuperación, concesión única y abandono. Las ondas, los indicadores y las colisiones requieren pruebas en Roblox Studio.

En una copia local, inicia dos clientes. Con el primero golpea y sal del círculo antes de la onda. Deja al segundo como observador dentro y verifica que ambos conserven su salud. Haz participar después a los dos, prueba el escudo entre avisos, usa el pulso, gana y comprueba que reciban una victoria cada uno. Repite la prueba abandonando la partida con un jugador.
