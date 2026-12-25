# Progreso del juego generado

La receta del juego admite `"persistence": true`. El generador integra el módulo de progreso en los Hooks de una copia nueva. Conserva la misma clave de diseño mientras necesites que dos versiones publicadas del mismo juego compartan progreso. Los datos se guardan en `Progress_ID`, por UserId y universo. Studio y los lugares locales funcionan en memoria, aunque el acceso a API de Studio esté habilitado.

El servidor suma victorias y recompensas de objetivos confirmados. Publica los atributos `TotalWins`, `TotalXP` y `TotalCoins`. Las monedas acumuladas indican el total ganado. La puntuación, el inventario y los gastos temporales de una ronda se reinician según el diseño. Las compras tienen otro registro.

El esquema 3 acepta los formatos 1 y 2. Valida saldos, estado de campaña, revisiones y propietario. Rechaza esquemas desconocidos y datos corruptos en vez de sustituirlos por cero. Cada ingreso reserva el perfil mediante [UpdateAsync](https://create.roblox.com/docs/cloud-services/data-stores) con un identificador irrepetible y un plazo de 120 segundos. Se guarda cada 35 a 43 segundos, al salir y al cerrar el servidor. Hay tres intentos ante errores de transporte y un plazo de cierre de 24 segundos. La transformación compara dueño, revisión y vencimiento antes de escribir. Ante una sesión incompatible o un fallo persistente se interrumpe la partida afectada.

Si un autoguardado se aplica y se pierde la respuesta, el reintento reconoce la escritura anterior únicamente con la misma sesión vigente, la revisión siguiente y valores idénticos de victorias, XP, monedas y estado de campaña. Conserva en memoria el avance que se produjo durante la espera para el siguiente guardado. La liberación de una sesión exige la revisión original.

Un cierre abrupto puede perder progreso posterior al último guardado confirmado. Comprueba los casos `tools/commercekit/check-profile.luau` con Lune. Para evaluar servicios de Roblox y límites reales usa una experiencia de ensayo autorizada, con datos separados. El harness nunca activa ese acceso ni crea el almacén desde la CLI.


## Retomar una campaña

Con `persistence` activado y el mismo `id` vuelven los siguientes datos.

- **Taller.** Materiales, picos, equipamiento y fichas del mercado.
- **Parcela.** Saldo, orientación y posición de los generadores en la cuadrícula. Reclama una parcela disponible para reconstruirla. La espera de producción empieza de nuevo. El puesto físico queda libre al salir.
- **Historia.** Nodo, encargo pendiente, últimos 64 botones de decisión y finales vistos. Al cambiar el guion se reinician la historia y su hito.
- **Ruta.** Se guardan los hitos de sala. En partidas individuales se reanuda tras la última estación completa y se recalculan puntuación y materiales. Una victoria reinicia la ruta. En cooperativo manda la partida del servidor. Al modificar reglas u orden de los objetivos se reinician ruta e hitos.
- **Tienda.** Se conserva la preferencia de título. El servidor vuelve a comprobar el pase antes de mostrarlo.

La salud de enemigos, el tiempo parcial de un reto y las acciones internas de un circuito se reinician. Las fichas locales de taller y parcela no representan Robux. Las condiciones `PowerOn` y `HasTool` se recalculan desde el perfil y al retirar generadores o vender el último pico.

Ejecuta `python -m unittest discover -s tests -p test_save12.py` para simular una reconexión con el mismo usuario. La prueba usa un almacén en memoria y los adaptadores exportados. Conserva una copia de seguridad y valida las migraciones en un universo de ensayo antes de publicar. Las plantillas anteriores al esquema 3 rechazarán un perfil actualizado.
