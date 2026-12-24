# Una partida de prueba en el ciber

El ejemplo toma el primer objetivo de SUDO! 3.1. Tres ventas de diez monedas despiertan a Pico. Se puede usar sin cuentas externas, servicios de IA, Robux ni recursos subidos. El progreso se borra al salir de la sesión.

## Abrir en Studio

Con Rojo y Lune en el PATH, ejecuta desde la raíz del proyecto.

```sh
lune run tests/luau/run.luau
rojo build default.project.json -o Pico.rbxlx
```

Abre **Pico.rbxlx** como archivo local en Roblox Studio. Pulsa **Jugar** (F5) para controlar un avatar. El servidor construye el escenario al empezar la partida. En modo edición el espacio está vacío. Para iterar con el complemento de Rojo puedes ejecutar `rojo serve` en otro terminal y conectar un lugar vacío de desarrollo.

## Recorrido en Studio

1. Observa el saldo y las ventas en cero. Camina hasta el cubo azul de **Antena** y activa el aviso de proximidad con la tecla, el botón del mando o el toque indicado.
2. Usa la **PC** beige. Mientras procesa el pedido, ve a la **Caja**. Si intentas cobrar antes de cuatro segundos, debe conservarse el saldo. Espera al aviso de entrega y vuelve a interactuar.
3. Comprueba que tanto el saldo como las ventas suben a diez. Repetir el cobro sin otro pedido conserva ambos valores.
4. Completa una segunda vuelta y prueba comprar a **Pico** antes de la tercera. Debes conservar tus veinte monedas. Con tres ventas, regresa al pedestal violeta. Confirma la compra y comprueba que el HUD marca el final con cero de saldo y treinta en ventas. Otra interacción conserva el resultado.
5. En **Servidor y clientes** inicia dos clientes. Haz que A vaya a la caja mientras B acaba de recoger su pedido. B debe continuar en el paso de la PC con saldo cero. Haz que A compre a Pico y comprueba que B todavía puede completar su turno.
6. Reaparece durante una vuelta. El HUD debe ser único y conservar el paso en curso. Detén la sesión y vuelve a jugar para comprobar el reinicio. Repite en el emulador táctil y revisa legibilidad y alcance de los avisos.

En cada sesión registra la revisión de Git, el dispositivo probado, la cantidad de clientes y el resultado observado. Las siete pruebas de Lune cubren reglas de pedidos con un reloj inyectado. PICO-R7 compara dos estructuras en memoria. La replicación, las distancias, la cámara y las interacciones requieren una partida en Studio.

## Qué cambiar para otro juego

| Ruta | Función |
| --- | --- |
| `src/shared/Config.luau` | Importes, duración, alcance y pausa entre acciones. |
| `src/server/Orders.luau` | Estado y reglas independientes del motor. |
| `src/server/Workshop.luau` | Maqueta original de 56 × 48 studs con piezas ancladas. |
| `src/server/Game.server.luau` | Sesiones, avisos de proximidad y verificación de distancia, salud, tiempo y secuencia. |
| `src/client/Hud.client.luau` | Saldo, ventas y siguiente objetivo a partir de atributos replicados. |
| `tests/luau/run.luau` | Casos de aceptación con salida TAP. |

Los directorios `server`, `shared` y `client` se montan en ServerScriptService, ReplicatedStorage y StarterPlayerScripts. Si cambias una regla, actualiza el requisito y su caso de aceptación. El conjunto inicial termina al comprar a Pico. Se comparte una maqueta física con estados individuales. El pedido se representa por su etapa y Pico es una figura estática. El ejemplo deja para otras entregas las parcelas independientes, la grabación de rutas, la automatización, el guardado y la campaña.
