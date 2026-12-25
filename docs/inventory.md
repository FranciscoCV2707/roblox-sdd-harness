# Taller de inventario

El taller ofrece materiales y fichas propias de la sesión. El servidor mantiene una bolsa por jugador. El panel se muestra al acercarte al taller y oculta tu equipamiento al salir de la zona. Los recursos se conservan al reaparecer y se descartan al desconectarte.

| Estación | Acción |
| --- | --- |
| Mina | Extraer un mineral a mano o dos con el pico. Caben 12 minerales. |
| Trueque | Cambiar un mineral por una madera. Caben 8 maderas. |
| Fabricar pico | Consumir dos minerales y una madera. Caben 3 picos. |
| Equipamiento | Equipar o guardar el pico. Una estrella indica que está equipado. |
| Mercader | Entregar un pico sin equipar por 4 fichas. |
| Aserradero | Gastar 2 fichas para conseguir una madera. |

Extrae mineral tres veces, cambia una unidad por madera y fabrica el primer pico. Equípalo y regresa a la mina para comprobar el aumento de extracción. La fabricación y el acto de equipar emiten la señal del hito. Cada objetivo de campaña decide si la acepta.

Los precios, costes, capacidad, condiciones de uso, revisión y frecuencia se comprueban antes de cambiar la bolsa. Las estaciones solo aceptan interacciones cercanas de personajes vivos. Los materiales de este taller no se mezclan con el saldo de la ruta, los perfiles persistentes ni los productos de Roblox. El intercambio es con comerciantes del juego.

## Pruebas

- Ejecuta `lune run tools/gameplay/check-Inventory.luau` en el harness para comprobar fabricación, equipamiento, inventarios independientes, capacidad y transacciones incompletas o repetidas.
- Prueba en Studio con dos jugadores. Solo quien extraiga mineral debe verlo sumado en su panel. Verifica que un pico equipado permanezca tras vender otro de repuesto y que no se vendan más picos de los disponibles.
- Repite el ensayo tras reaparecer y al regresar a la zona. Confirma que veas un solo panel y un solo pico equipado. Al salir del taller ambos dejan de verse.
