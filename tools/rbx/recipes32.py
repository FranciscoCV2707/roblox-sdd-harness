"""Consejos originales por disciplina. Solo se amplían las fichas ya pertinentes.

Las cantidades son casos de prueba, no nuevos requisitos de la idea. No se
descarga texto, no se agregan puntos al contrato y no se ejecutan servicios.
"""
import re

from . import select30


# Casos reutilizados entre disciplinas solo si la tarea lo justifica.
CASES = {
    "eventos": """Haz una tabla de transiciones con el estado inicial, la entrada y el único cambio permitido.
Prueba cada transición con un evento válido, una repetición y uno fuera de orden. Guarda la versión antes y
después, además del resultado visible. Si la vista difiere de la regla corregida, vuelve a dibujar desde el
estado confirmado. Un acuse tardío de la versión 3 nunca debe reemplazar a la 4.""",
    "tiempo": """Inyecta el reloj para probar el límite sin esperas reales. Para un umbral de ejemplo de 2 s,
comprueba los resultados en 1.99, 2 y 2.01. Decide qué sucede en el instante exacto y conserva esa regla tras
una pausa. Multiplicar cambios por cuadros altera el resultado al bajar la frecuencia. Repite el mismo
recorrido a 30 y a 60 cuadros por segundo y compara el estado tras el mismo tiempo total.""",
    "equipo": """Cuando intervengan dos jugadores, reproduce una carrera por el último recurso. A y B ven la misma
versión y actúan casi al mismo tiempo. Invierte el orden de llegada. Cuenta los cambios reales y las respuestas
que ve cada jugador. El servidor elige el resultado conforme al contrato y comunica el estado vigente a quien
llegó tarde. Un bloqueo en una pantalla deja abierta la carrera desde la otra.""",
    "sesion": """Identifica qué datos pertenecen a la cuenta, a la partida y al personaje. Simula una salida con trabajo
pendiente y la vuelta inmediata del mismo jugador. Antes de aplicar una respuesta asíncrona comprueba que sigue
viva la sesión que la inició. Limpia la reserva al salir sin borrar la del usuario que volvió. Observa el valor
confirmado antes del cierre y léelo otra vez en la segunda sesión.""",
    "regla": """Aísla en Luau la decisión que pueda expresarse como entrada y salida. Usa datos pequeños elegidos a
mano. Anota el resultado esperado antes de llamar a la función para evitar repetir el mismo cálculo en la prueba.
Incluye una entrada válida, una ausente y una justo en el límite. Prueba aparte el adaptador que aplica la decisión
al personaje. Un cálculo correcto puede acabar aplicado al jugador equivocado.""",
    "ciclo": """Asigna un dueño a cada conexión, temporizador, instancia temporal y transición. Enlaza su limpieza a
un único cierre que se pueda llamar dos veces. Activa y abandona la escena 10 veces, incluida una salida durante
la transición. Mide el número de objetos y conexiones activos al volver al punto de partida. Si crece en cada
vuelta, identifica quién retiene el primer objeto que debía haber desaparecido.""",
    "medir": """Compara una ruta base y la misma ruta con el cambio habilitado. Mantén la cámara, el número de
jugadores y el dispositivo. Separa la primera carga de las repeticiones con recursos en memoria. Registra el
tiempo de cuadro habitual y los picos durante la acción, además de las instancias vivas. Un promedio estable
puede ocultar una pausa justo al activar el efecto. Reduce primero el trabajo que coincide con ese pico.""",
    "tomas": """Para comparar imágenes fija posición, orientación, campo visual, hora y estado del juego. Guarda una
toma del momento de decisión y otra del resultado en escritorio y móvil. Cambia una sola variable entre intentos
y anota qué detalle se gana y cuál se pierde. Identifica el dispositivo y el tamaño útil. Si solo hay una vista
previa o una captura del arranque, deja pendiente la comprobación durante el juego.""",
    "movil": """Haz el recorrido en una pantalla estrecha en vertical y en horizontal. Activa a la vez el texto más
largo admitido y el aviso de mayor prioridad. Revisa si aún se distingue el objetivo, queda visible la zona de
movimiento y se puede actuar con una mano. Repite en escala de grises y con movimiento reducido. Acompaña cada
cambio crítico de color con una diferencia de forma, posición o texto.""",
    "sustituto": """Revisa el origen de cada recurso requerido por esta tarea. Usa únicamente los alias autorizados para
la experiencia. Prueba el caso de recurso ausente, carga lenta y retirada después de mostrarse. Prevé una
alternativa local legible que conserve la acción disponible e informa de lo que queda por validar. Un sustituto
permite ensayar el flujo, pero no acredita la calidad o los derechos del recurso definitivo.""",
}

# Pautas específicas y ensayos. Las reglas se incorporan enteras, sin cortar una comprobación por la mitad.
DEEP = {
    "luz": ("tomas movil medir ciclo", """
Bloquea primero la escena con cielo y una dirección dominante. Coloca un avatar en la entrada, el primer cruce y la meta. En cada posición busca el borde que separa la figura del fondo. Si se funden, mueve la dirección o cambia la claridad del fondo antes de sumar otra lámpara.
Pon una pieza de referencia clara, una gris y una oscura junto al objeto más importante durante la prueba. Ajusta exposición hasta conservar detalle en los dos extremos. Retíralas al finalizar. Subir el brillo global para rescatar una sola esquina puede borrar el relieve en todas las demás.
Ensaya iluminación puntual en fuentes pequeñas, de cono para orientar y de superficie cuando deba leerse un plano. Dibuja el alcance desde el emisor hasta la puerta o el suelo. Comprueba el lado opuesto de un muro delgado y reduce alcance o cambia la orientación si se ilumina otro cuarto.
Apaga las sombras locales durante una vuelta. La ruta y los peligros deben distinguirse todavía por contraste y forma. Recupera las sombras una a una y conserva las que dan profundidad necesaria. Repite a calidad baja. Un acceso que solo se descubre por una sombra puede desaparecer en un teléfono.
Si la hora cambia, revisa el inicio, el punto intermedio y el final del intervalo más oscuro. Cruza de interior a exterior y regresa. Verifica que las luces temporales recuperan su valor previo y que salir de una zona no restaura ajustes que ya controla la siguiente.
Desactiva resplandor, corrección de color y niebla por separado. Revisa señales claras sobre cielos brillantes y obstáculos oscuros sobre suelo oscuro. Si un efecto elimina la lectura de un peligro en un cruce, ajusta primero su intensidad y la separación del fondo en ese cruce.
"""),
    "interfaz": ("movil tomas ciclo eventos", """
Dibuja la jerarquía con la pantalla en uso. Elige para esta tarea una acción primaria, una lectura persistente y un aviso transitorio. Muestra detalles por demanda. Adapta un motivo real del mundo a la forma de un icono, su borde o su transición en vez de cubrir cada dato con otra tarjeta idéntica.
Toma el rectángulo útil después de los márgenes de la plataforma. Si mide 568 × 260, el tope del 20 % equivale a 29 536 píxeles cuadrados de HUD. Reúne rectángulos visibles de primer nivel y cuenta sus intersecciones una sola vez. Revisa por separado los solapes que dejan una acción inaccesible.
Respeta un área táctil de al menos 44 × 44 px para las acciones del jugador. Si un icono pequeño requiere un área mayor, comprueba que sus bordes no pisan la acción vecina. Prueba pulsaciones en centro y esquinas. Reserva salto, movimiento y accesos de la plataforma antes de repartir el espacio.
Al estrechar la ventana cambia filas, orden o cantidad de detalles antes de encoger todo con UIScale. Prueba 0, 99 y 10 000 en el mismo contador y una traducción de doble longitud. Tras el diseño mide AbsolutePosition, AbsoluteSize y TextBounds. Revisa también recortes de los contenedores padre.
Conecta una sola activación por intención. Abre, cancela y reabre mientras se reproduce la transición. Devuelve el foco al botón de origen y bloquea los controles de fondo mientras la ventana sea modal. Al conectar un mando, comprueba que todas las salidas tienen una ruta de selección y regreso.
Prueba inicio vacío, carga lenta, resultado y rechazo del servidor en la misma pantalla. Conserva espacio para un mensaje largo sin mover el botón bajo el dedo. Si el jugador gira el teléfono con teclado abierto, recalcula los límites y desplaza el campo activo hasta que se vean el texto y la confirmación.
"""),
    "combate": ("regla eventos tiempo equipo", """
Separa preparación, contacto y recuperación. Anota cuándo puede cancelarse la acción y en qué transición se consume el recurso. Para un inicio en 0, contacto en 0.3 s y recuperación en 0.8 s prueba cancelar antes y después del contacto. El resultado nunca debe cobrar dos veces el mismo intento.
El cliente expresa dirección e intención. El servidor obtiene atacante, equipo, coste, alcance y estado vigentes. Comprueba que la dirección es finita y admisible y que existe línea de visión desde el origen permitido. Prueba un objetivo detrás de una pared y otro detrás del propio atacante.
En una detección por volumen agrupa las piezas por personaje antes de resolver el impacto. Si un brazo y el torso entran en la misma ventana, aplica la regla una sola vez por objetivo y ataque. Para proyectiles rápidos comprueba el segmento entre dos muestras para detectar un obstáculo delgado.
Define el orden entre bloqueo, reducción de daño y derrota. Con 10 de vida ensaya impactos de 9, 10 y 11 y conserva el resultado esperado para cada defensa. Si llegan dos impactos al límite de la vida, aplica el desempate del plan y comprueba que se emite un único resultado de derrota.
Distingue aviso anticipado, confirmación y rechazo. Conserva la respuesta visual inmediata cuando el plan la pida, pero muestra el cambio de vida definitivo tras confirmación. Con demora de red comprueba que el efecto previsto puede desaparecer sin causar una segunda reacción ni dejar inmóvil al personaje.
Interrumpe el ataque al reaparecer, perder la herramienta o cerrar la ronda. Una animación que termine tarde no debe activar una ventana antigua. Verifica que la siguiente vida comienza sin blancos retenidos, conexiones repetidas ni inmunidad residual y que un segundo cliente observa el mismo resultado.
"""),
    "economia": ("regla eventos equipo sesion", """
Representa cantidades en unidades enteras de la moneda definida. Documenta un único momento de redondeo. Calcula por separado precio base, modificadores y total. Compara el resultado mostrado antes de confirmar con el cargo aceptado por el servidor. Verifica el último nivel disponible y una mejora inexistente.
Usa ejemplos de monedas del juego y operaciones simuladas. Con saldo 10 y precio 10 espera saldo 0 y una entrega. Con saldo 9 espera 9 y cero entregas. Prueba una cantidad nula, negativa y fraccionaria cuando se exigen enteros. Un rechazo conserva saldo, nivel y contenido del inventario.
Calcula desde la tabla vigente del servidor el coste de la operación solicitada. Si cambia el precio durante la confirmación, actualiza la vista y solicita una decisión nueva. Asocia cargo y entrega a la misma operación. Repite una petición tras perder su respuesta y recupera el resultado ya registrado.
Modela el flujo de una sesión. Para un ingreso de 12 monedas por minuto y un gasto de 2 quedan 10. Una mejora de 50 que añade 5 por minuto tarda 10 minutos adicionales en recuperarse. Compara esa espera con la duración prevista, también para quien omitió una recompensa opcional.
Traza la fuente y el destino de cada cambio con un motivo y el saldo previo y posterior dentro de la simulación. Al cerrar la sesión comprueba que saldo inicial más entradas menos salidas coincide con el final. Distingue transferencias de creación de moneda para evitar inflar la medida de ingresos.
Ensaya la capacidad llena antes de descontar. Si la entrega falla a mitad, conserva un resultado recuperable o revierte el cambio según el contrato. Repite el proceso desde el estado intermedio y verifica tanto la cantidad entregada como el saldo. No conectes compras reales ni agregues monetización.
"""),
    "guardado": ("regla eventos sesion tiempo", """
Encapsula el almacenamiento tras un adaptador sustituible en pruebas. Usa perfiles ficticios. Distingue una lectura válida sin perfil de un error temporal. Solo la primera permite crear valores iniciales. Ante un fallo de lectura bloquea la escritura del perfil vacío y avisa de que los datos siguen pendientes.
Registra la versión de datos junto al contenido y migra una copia en pasos pequeños. Prueba formatos 1, 2 y actual, un campo ausente y una versión futura. Aplica dos veces la misma migración. El saldo, los identificadores de copias únicas y el progreso deben mantenerse idénticos tras la segunda aplicación.
Valida tipos, límites y relaciones antes de confirmar. Una mascota equipada debe existir en la colección. Una cadena donde se espera un número no acredita saldo cero. Si una referencia rota impide cargar, conserva el original para recuperación y separa ese diagnóstico de un fallo de conexión.
Si empleas UpdateAsync, diseña una transformación sin esperas ni efectos externos. Simula que vuelve a evaluarse con un registro más reciente. Comprueba la propiedad de la sesión y la revisión almacenada. Una escritura de la sesión anterior nunca debe borrar el avance de quien ingresó después.
Agrupa los cambios pendientes y distribuye las escrituras entre jugadores. Captura la revisión al iniciar y limpia solo lo confirmado. Si se modifica la revisión 5 mientras se guarda la 4, el próximo guardado debe incluir la 5. Simula falta de presupuesto con espera creciente y número finito de intentos.
Coordina salida y cierre de servidor para que compartan la escritura pendiente. Inyecta un fallo al cerrar y otro tras guardar antes de recibir acuse. Distingue los estados confirmado, pendiente y agotado. Al volver a cargar, compara el inventario completo, la última recompensa y la versión con el registro durable.
"""),
    "npc": ("tiempo ciclo equipo medir", """
Define el propósito específico del personaje. Distingue reposo, desplazamiento, acción y recuperación si la tarea los necesita. Anota una condición de entrada y una salida para cada estado. Simula pérdida del objetivo durante el trayecto. El personaje debe regresar a una conducta útil sin repetir la acción fallida.
Separa detección de decisión. Prueba un objetivo delante, detrás, justo al límite de distancia y tras una pared. Conserva por un intervalo acotado la última posición percibida si el diseño admite memoria. Dibuja durante el ensayo la posición recordada y comprueba que no se actualiza a través del muro.
Ajusta el tamaño del agente a lo que realmente colisiona. Recorre un paso estrecho, una escalera y una puerta baja. Comprueba primero si el destino sigue disponible y si el tramo corto está libre. Un resultado de búsqueda antiguo debe descartarse al cambiar de destino o reemplazar el personaje.
Durante el trayecto reacciona a bloqueos que aún estén por delante. Si el avance medido en varias muestras es mínimo, recalcula con espera y límite de intentos. Prueba cerrar la única puerta, abrir una segunda y volver a cerrar ambas. Define un destino seguro cuando no haya camino disponible.
Para una interacción exclusiva identifica qué personaje reserva el objeto y hasta cuándo. Haz llegar a dos agentes a la vez. Si el primero se retira, libera su turno una sola vez y deja avanzar al siguiente. Una animación tardía no puede volver a ocupar la plaza de otro personaje.
Distribuye el cálculo entre cuadros en lugar de repetir la búsqueda completa para cada actor activo. Ensaya con 1 y 10 agentes y con la cantidad objetivo del diseño. Registra búsquedas iniciadas, canceladas y completadas. Comprueba que al desactivar una zona se detienen las búsquedas pendientes.
"""),
    "sonido": ("sustituto ciclo medir tiempo", """
Define para cada evento quién debe oírlo, dónde se origina y cuánto debe durar. Un aviso personal se localiza en el cliente correspondiente. Un emisor espacial debe seguir al objeto apropiado. Coloca dos oyentes a diferente distancia y comprueba que cada uno percibe solo los avisos previstos.
Prueba la fuente a distancia mínima, intermedia y lejana. Ajusta la caída de volumen al tamaño real del espacio. Cruza el borde de la zona varias veces y comprueba la transición en ambos sentidos. El volumen de un bucle anterior no debe reaparecer cuando ya se está oyendo la zona siguiente.
Vincula el sonido de una acción al mismo identificador del evento confirmado. Distingue predicción local y repetición recibida del servidor. Reproduce una acción aislada y una ráfaga de 10. Cuenta inicios reales, limita las voces simultáneas y conserva los avisos de mayor importancia para el jugador.
Separa controles de ambiente, música y señales. Cambia un grupo de su valor inicial a silencio y de vuelta en mitad de una transición. Comprueba que el cambio no altera la mezcla de los demás. Ensaya al máximo de actividad con volumen de escucha prudente y revisa si los avisos quedan enterrados.
Cuando un recurso tarde en cargar, decide si el sonido todavía corresponde al evento. Descarta una confirmación caducada. Para un ambiente persistente inicia una única voz cuando siga siendo válida la zona. Prueba entrar y salir antes de la carga y verifica que al volver no quedan dos bucles.
Prepara una señal visual para cualquier decisión que dependa del sonido. Realiza una vuelta con audio silenciado y otra con auriculares. Anota el evento, la posición y el instante de una omisión. Contar instancias activas no demuestra que la mezcla se entienda. Deja pendiente la escucha si falta evidencia.
"""),
    "mascotas": ("regla eventos sesion ciclo", """
Distingue especie, copia individual y estado equipado. Crea dos copias de la misma especie con identificadores distintos. Cambia el nombre y el avance de una, equipa la otra y vuelve a abrir la colección. Compara los dos registros por identidad estable, incluso si se invirtió el orden de la lista.
Si el diseño incluye una tirada, separa la tabla de pesos del origen del azar. Con pesos de ejemplo 70, 25 y 5 usa enteros de 1 a 100 y comprueba 1, 70, 71, 95, 96 y 100. Enumera el intervalo entero para detectar huecos o dobles asignaciones. El servidor decide la tirada durante la partida.
Antes de adquirir una copia comprueba capacidad y coste con datos vigentes. Asigna una identidad única al resultado y confirma el cambio antes de revelar la animación. Reabre la pantalla justo al recibir la respuesta. Un segundo toque sobre la misma apertura debe devolver la misma copia sin repetir el coste.
Calcula los efectos desde la lista vigente de compañeros activos. Equipa, sustituye, desequipa y repite el ciclo 3 veces. Verifica el valor inicial tras la última retirada. Si se permite renacer, prueba por separado cada dato que permanece y cada dato reiniciado, también con la última ranura ocupada.
Para el seguimiento define ranuras relativas al personaje y ajusta la altura al terreno. Ensaya una curva cerrada, una escalera y una reaparición lejana. Evita que la mascota empuje al jugador o invada la cámara. Tras un salto de posición coloca la copia visual cerca del dueño antes de continuar el suavizado.
Diferencia variantes con silueta, postura o gesto además de color. Prueba dos especies a la distancia habitual de juego y en la miniatura de la colección. Comprueba que el modelo retirado deja de seguir al jugador y que al desaparecer el avatar se retiran sus efectos sin borrar el registro de inventario.
"""),
}

# Cada ficha conserva su acción concreta. Compartir ensayos por área evita 152
# copias de las mismas reglas y permite contrastar la tarea con datos de prueba.
AREAS = {
    "animacion": ("tiempo ciclo", """
Elige la articulación que inicia el gesto y distingue anticipación, contacto y retorno. Prueba poses al 0, 50 y 100 % con el avatar del proyecto.
Interrumpe el movimiento en cada pose y restaura las prioridades usadas al empezar. Comprueba que el siguiente gesto conserva el apoyo de los pies y no hereda un giro de cámara.
"""),
    "codigo": ("regla eventos", """
Traza una acción desde la entrada hasta el cambio visible. Asigna un solo dueño a la escritura y separa el módulo puro de los adaptadores de cliente y servidor.
Arranca el módulo dos veces en una prueba aislada. Una entrada debe provocar una sola llamada. Comprueba el orden de inicialización si el segundo arranque duplica manejadores.
"""),
    "compras": ("sesion eventos", """
Trabaja con un catálogo y recibos ficticios. Modela decisión pendiente, cancelación y entrega confirmada. Comprueba que cerrar una ventana nunca acredite un artículo.
Reprocesa dos veces el mismo recibo simulado y comprueba una entrega durable. Inyecta un fallo entre registro y acuse. Nunca abras compras reales ni alteres la posibilidad de jugar gratis.
"""),
    "controles": ("movil eventos", """
Define las acciones antes de vincular teclas o gestos. Mientras una pulsación sigue activa cambia de ratón a toque y abre una ventana. Al cerrar debe quedar liberada.
Ensaya 2 cambios de dispositivo consecutivos y mide una única activación por gesto. Recupera la selección de mando al volver de una ventana modal.
"""),
    "convivencia": ("equipo sesion", """
Separa lo que ve el emisor de lo permitido para cada receptor. Usa entradas ficticias para simular un filtro ausente o tardío y conserva el contenido oculto si falla.
Revoca el permiso de una cuenta de prueba en mitad de una acción. Comprueba en dos clientes que la decisión se aplica en servidor y que el registro omite mensajes y datos personales.
"""),
    "diseno": ("regla tiempo", """
Escribe en una frase la decisión del jugador y qué cambia cuando actúa. Simula 3 vueltas desde un estado nuevo. Si siempre conviene no actuar, revisa incentivo, coste o señal.
Prueba el primer objetivo sin instrucciones adicionales y registra el primer error. Distingue un fallo de comprensión de una ejecución difícil y ajusta una sola variable por ensayo.
"""),
    "efectos": ("tiempo ciclo medir", """
Elige el instante exacto que debe leerse. Haz que la forma indique origen, trayectoria y final. Revisa el evento aislado y luego 5 eventos simultáneos desde la cámara de juego.
Con movimiento reducido sustituye sacudidas por un indicador estable. Al alejarse reduce partículas decorativas antes que señales de peligro. Comprueba la escena sin transparencia acumulada.
"""),
    "generos": ("regla eventos", """
Representa una vuelta específica de la mecánica del diseño con tres estados observables. Ensaya una vía válida, un fallo recuperable y el reintento desde el último estado permitido.
Comprueba el reinicio después de una interrupción en el paso intermedio. Evita conceder dos veces el progreso y conserva una salida alcanzable aunque falte un participante o recurso.
"""),
    "interaccion": ("equipo eventos", """
Sitúa 2 objetos utilizables casi a la misma distancia. Fija un desempate estable para que el indicador y la acción señalen al mismo objeto mientras cambia el ángulo.
Aleja el objetivo justo antes de confirmar. Revalida alcance, permiso y estado en servidor. Retira la señal si el objeto desaparece y conserva la entrada disponible para el siguiente objeto.
"""),
    "lanzamiento": ("tomas sustituto", """
En una copia local identifica versión, lugar de inicio y dependencias. Haz 2 arranques limpios con el mismo paquete y coteja la primera pantalla, el acceso y la partida.
Ensaya volver al paquete anterior con perfiles de prueba. Señala qué migraciones lo impedirían. Prepara la evidencia para el titular sin cambiar visibilidad, publicar ni comprar.
"""),
    "misiones": ("eventos sesion", """
Anota cuál es la primera acción que hace avanzar cada objetivo. Ejecuta los pasos en orden inverso y luego repite el primero. Comprueba el contador y el texto en cada transición.
Abandona justo antes de la entrega y vuelve dos veces. Contrasta el marcador con el registro de recompensas y comprueba si se puede repetir la misión según el diseño.
"""),
    "modelos": ("tomas sustituto medir", """
Mide ancho, alto y fondo en studs junto al avatar. Revisa frente, perfil y una vista oblicua. Coloca el pivote sobre el apoyo real. Una puerta debe girar sobre la bisagra.
Duplica el objeto y gíralo 90 grados. Comprueba la unión entre módulos, caras superpuestas y normales. Recorre el contorno para detectar colisiones invisibles y evita scripts en recursos.
"""),
    "multijugador": ("equipo sesion", """
Define qué información conoce cada participante al entrar tarde. Abre 2 clientes ficticios con estados de partida distintos y compara solo los campos que deben compartir.
Fuerza una salida en el último instante de una acción conjunta. Reasigna el rol o cancela la acción según el contrato. Comprueba que la nueva ronda no hereda participantes ausentes.
"""),
    "mundo": ("tomas medir", """
Traza el recorrido entre aparición, primera acción y regreso. Coloca referencias de silueta distinta en los cruces y prueba ambos sentidos sin flechas temporales.
Recorre con un avatar real cada paso estrecho. Comprueba 2 rutas desde el mismo origen con carga parcial. Una referencia lejana puede quedar invisible antes de cargar su zona.
"""),
    "musica": ("sustituto ciclo tiempo", """
Usa únicamente pistas originales autorizadas. Identifica los cambios de estado que justifican una transición y comprueba una vuelta completa del bucle a volumen prudente.
Cruza 2 veces el mismo límite antes de terminar el fundido. Debe quedar activa una sola mezcla del estado actual. Prueba la misma acción en silencio y conserva las señales de juego.
"""),
    "personajes": ("tomas ciclo", """
Compara la escala del personaje con puertas, asientos y herramientas. Revisa reposo, desplazamiento y la postura de mayor extensión en 2 tamaños de cuerpo admitidos.
Busca piezas que atraviesan la malla al doblar articulaciones y efectos que sigan al avatar retirado. Repite después de cambiar el accesorio más grande y reaparecer.
"""),
    "produccion": ("sustituto regla", """
Para cada salida registra origen, dependencia necesaria y prueba que la consume. Reproduce la preparación 2 veces desde una copia limpia y compara el inventario de archivos.
Retira una dependencia de ensayo y localiza el primer paso que debe avisar. Evita que una copia antigua en caché haga pasar una versión incompleta.
"""),
    "progresion": ("regla sesion", """
Fija un umbral ficticio de 100 puntos. Ensaya 99, 100, 101 y un salto de varios niveles. Compara niveles, premios y excedente con el diseño.
Al reiniciar, separa valores persistentes y temporales. Repite la última recompensa recibida, verifica la protección frente a duplicados y comprueba si sigue disponible el primer objetivo válido.
"""),
    "red": ("equipo eventos", """
El servidor identifica al emisor y valida tipo, tamaño, permiso, posición y frecuencia antes de mutar estado. Prueba una solicitud inválida en un simulador local y comprueba que nada cambió.
Entrega dos cambios en orden inverso, omite uno y pide una instantánea. El cliente debe converger al estado autorizado sin repetir avisos ni mostrar datos de otro jugador.
"""),
    "rendimiento": ("medir ciclo", """
Separa coste de CPU, renderizado y red. Registra una ruta de 30 segundos con una única carga variable y busca el primer cuadro fuera del objetivo del proyecto.
Desactiva un grupo de efectos por ensayo. Si el pico continúa, restaura el grupo antes de cambiar otro. Comprueba que las optimizaciones conservan señales de peligro y acciones disponibles.
"""),
    "revision": ("regla medir", """
Reduce el fallo a la secuencia mínima y registra versión, estado inicial, acción, esperado y observado. Comprueba primero que el ensayo falla sobre la versión anterior.
Repite la acción 3 veces tras la corrección, incluida una ejecución en sesión nueva. Distingue evidencia simulada de una partida real y anota expresamente qué quedó sin ejecutar.
"""),
    "seguimiento": ("eventos sesion", """
Define cada métrica por evento, ventana y denominador. Ensaya con 5 sesiones ficticias de las que solo 2 completan el objetivo. Verifica el conteo y el caso de cero participantes.
Duplica un evento y entrega otro tarde. Recalcula el total sin guardar nombres o mensajes. Mantén el ensayo local sin habilitar servicios de telemetría.
"""),
    "texturas": ("tomas medir", """
Compara una cuadrícula de 2 por 2 con un módulo aislado. Localiza costuras, estiramientos y cambios de escala. Inspecciona normales y rugosidad bajo luz frontal y rasante.
Aléjate hasta la cámara habitual y reduce resolución en una copia. Comprueba parpadeos y lectura del material antes de elegir una textura más pesada. Usa mapas con permiso.
"""),
}

# Los temas de ciertas fichas son más específicos que su área principal.
SPECIAL = {
    "roblox-combat-systems-engineer": "combate", "roblox-combat-tools": "combate",
    "roblox-save-chaos": "guardado", "roblox-bots-npcs": "npc", "roblox-ui-maker": "interfaz",
    "roblox-purchase-check": "compras", "roblox-teleport-matchmaking": "multijugador",
    "roblox-tactical-hud-killstreaks": "interfaz", "roblox-physics-and-ownership": "interaccion",
    "roblox-map-lag": "rendimiento", "roblox-player-analytics": "seguimiento",
    "roblox-leak-hunt": "rendimiento", "roblox-stream-check": "mundo",
    "roblox-inventory": "interaccion", "roblox-trading-system": "interaccion",
    "roblox-localization": "interfaz", "roblox-localization-specialist": "interfaz",
    "roblox-store-art-pack": "produccion", "roblox-thumbnails": "produccion",
    "roblox-quest-system": "misiones", "roblox-lessons": "generos",
}


def sections(name, area, text):
    category = SPECIAL.get(name, area)
    if name in {"roblox-character-design", "roblox-inventory-system"} and re.search(
        r"\b(?:mascotas?|pets?|criaturas?|huevos?|eggs?)\b", " ".join(select30.clauses(text))
    ):
        category = "mascotas"
    keys, rules = DEEP[category] if category in DEEP else AREAS[category]
    for line in rules.strip().splitlines():
        yield line
    for key in keys.split():
        yield " ".join(CASES[key].splitlines())
