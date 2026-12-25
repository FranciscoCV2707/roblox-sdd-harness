# Progreso del juego generado

La receta del juego admite `"persistence": true`. El generador integra el módulo de progreso en los Hooks de una copia nueva. Conserva la misma clave de diseño mientras necesites que dos versiones publicadas del mismo juego compartan progreso. Los datos se guardan en `Progress_ID`, por UserId y universo. Studio y los lugares locales funcionan en memoria, aunque el acceso a API de Studio esté habilitado.

El servidor suma victorias y recompensas de objetivos confirmados. Publica los atributos `TotalWins`, `TotalXP` y `TotalCoins`. Las monedas acumuladas indican el total ganado. La puntuación, el inventario y los gastos temporales de una ronda se reinician según el diseño. Las compras tienen otro registro.

El esquema 2 migra perfiles de prueba con `schema=1`, `wins` y `points` a victorias y experiencia. Rechaza esquemas desconocidos y datos corruptos en vez de sustituirlos por cero. Cada ingreso reserva el perfil mediante [UpdateAsync](https://create.roblox.com/docs/cloud-services/data-stores) con un identificador irrepetible y un plazo de 120 segundos. Se guarda cada 35 a 43 segundos, al salir y al cerrar el servidor. Hay tres intentos ante errores de transporte y un plazo de cierre de 24 segundos. La transformación compara dueño, revisión y vencimiento antes de escribir. Ante una sesión incompatible o un fallo persistente se interrumpe la partida afectada.

Si un autoguardado se aplica y se pierde la respuesta, el reintento reconoce la escritura anterior únicamente con la misma sesión vigente, la revisión siguiente y valores idénticos de victorias, XP y monedas. Conserva en memoria el avance que se produjo durante la espera para el siguiente guardado. La liberación de una sesión exige la revisión original.

Un cierre abrupto puede perder progreso posterior al último guardado confirmado. Comprueba los casos `tools/commercekit/check-profile.luau` con Lune. Para evaluar servicios de Roblox y límites reales usa una experiencia de ensayo autorizada, con datos separados. El harness nunca activa ese acceso ni crea el almacén desde la CLI.
