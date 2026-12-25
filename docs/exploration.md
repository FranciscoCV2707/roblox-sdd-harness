# Conducción libre y laberintos

## Drive

Desde uno de los cuatro puestos, selecciona **Pilotar**. Usa el control de movimiento del asiento para acelerar, retroceder y girar. Alcanza los arcos 1, 2 y 3 en ese orden. En cada vuelta válida aumenta `DriveLaps` y se emite el hito de conducción. El atributo `DriveGate` marca el siguiente arco. Salta para bajar. Al bajarte se descarta el recorrido incompleto y al volver puedes comenzar desde el primero.

El aerodeslizador gira incluso detenido. Sigue un modelo cinemático horizontal con aceleración y frenado, sin simulación de ruedas, choques ni suspensión. El servidor comprueba ocupante y asiento, ignora órdenes fuera de rango o demasiado frecuentes, limita la posición y frena al dejar de recibir entradas durante 350 ms. El cliente transmite la dirección y la aceleración mediante `HarnessPilot`.

En Studio prueba dos conductores simultáneos, un giro pegado al límite, la marcha atrás, una vuelta que omita un arco y el abandono del puesto en movimiento. Revisa el mando, los controles táctiles y el teclado.

## Dungeon

Busca la llave y activa el núcleo. Las flechas luminosas del suelo orientan en algunos cruces. La llave es individual y de sesión. Al usarla el jugador regresa al acceso y se emite el hito de exploración.

Cada `seed` de diseño produce un laberinto reproducible de 7 × 7 salas. El generador conecta cada sala nueva a una ya visitada, comprueba vecinos sin saltos entre filas y sitúa el núcleo en un extremo lejano. La llave queda a mitad del camino. La prueba de Lune recorre independientemente 100 semillas, confirma las 49 salas conectadas y las 48 conexiones, valida la ruta e intenta usar la llave dos veces.

En Studio revisa que los carteles se lean al acercarte y que dos jugadores puedan recoger la misma llave por separado. El servidor valida la cercanía y el orden de las dos acciones. No certifica cada paso intermedio ni otorga compras o premios monetarios.
