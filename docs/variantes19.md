# Cuatro variantes y una fusión

## Primera ejecución en local

Desde la raíz del harness, con Python 3.10 o posterior y las herramientas de `setup` instaladas, ejecuta estas órdenes. En PowerShell puedes sustituir `python harness.py` por `.\Roblox.cmd`.

```sh
python harness.py variants auto local19 --design examples/venues/nodo-cero.json --four --clients 4 --private --no-extra-cost --git
python harness.py variants privacy local19
python harness.py variants audit local19
```

Extrae el archivo que figura en `bundle` y abre una copia de `Final/game.rbxlx` en Studio. Cada carpeta de A a D contiene un juego editable y sus fuentes Rojo. `Comparacion.html` muestra las propuestas, los planos de estaciones, los puntos con evidencia y los bloqueos. `Resultado.json` explica qué se eligió. `Licencias.json` resume la procedencia de la fusión. `Multijugador.json` registra el ensayo de contención con clientes simulados para diseños multijugador.

Elige un ID distinto para cada diseño. El historial opcional vive en `.agent-team/variants/ID/variants.git`, aislado de las ramas del repositorio del juego. Sin `--four` se conserva el flujo de tres variantes. Para una campaña prueba `examples/production/bosque.json`. Con lugares XML ya creados usa `variants generate partida --place A.rbxlx --b-place B.rbxlx --c-place C.rbxlx --d-place D.rbxlx`. Esto activa D y conserva la comparación por rutas. El modo clásico sin copias externas cambia iluminación y bienvenida. El modo completo genera mapas, reglas e interfaces a partir de diseños compatibles.

## Propuestas de terceros

Las cuatro plazas nacen **locales**. Los nombres de los proveedores solo se atribuyen tras una importación. A conserva el juego y las piezas esenciales. B puede recibir una pieza de Rebirth. C admite recursos de ForgeGUI. D puede recibir varias piezas de RoPilot de una vez. El usuario opera los plugins en Studio y confirma cada consumo.

Las siguientes órdenes son vistas previas sin envío ni reserva. Usan un experimento separado de la campaña privada.

```sh
python harness.py variants generate taller19 --design examples/venues/restaurant.json --four --mode competitive --git
python harness.py variants privacy taller19
python harness.py variants budget taller19
python harness.py variants request taller19 rebirth turno-b --component mapa --prompt "Propón una nueva distribución para una fonda cooperativa"
python harness.py variants request taller19 forgegui turno-c --component interfaz --credits 100 --prompt "Icono de una bandeja de cobre"
python harness.py variants request taller19 ropilot turno-d --whole-game --rp-credits 2 --prompt "Propón rutas, reglas e indicadores para una cocina de cuatro personas"
```

1. Revisa la [política de privacidad](privacidad19.md) y el [presupuesto global](presupuesto19.md). Las estimaciones son tuyas. Verifica los costos en cada cuenta. El modo `competitive` habilita encargos de tu propio juego. Evita comparar el rendimiento comercial de los servicios. Usa `--mode custom --provider ropilot` si solo quieres esa integración.
2. Tras revisar cada encargo incluido en un plan, autorízalo individualmente con `--execute --included`. Un extra requiere `--execute --allow-paid --cents N`. Para [ForgeGUI](forgegui.md) esto puede generar un cargo real. Para [Rebirth](rebirth.md) y [RoPilot](ropilot.md) crea una reserva y un intercambio local. Entrega **únicamente** los dos archivos de `intercambio/`. La plantilla lleva elementos de ejemplo en lugar de tus scripts. Tú debes comprobar las interfaces requeridas y operar cada plugin manualmente.
3. Guarda en XML el resultado de cada plugin y usa `variants adopt taller19 turno-b --place SalidaB.rbxlx` y `variants adopt taller19 turno-d --provider ropilot --place SalidaD.rbxlx`. D se sustituye en el mismo experimento. Los encargos antiguos de tres plazas usan `--as` y otro experimento. El harness reconstruye el juego a partir de la base local y de los cambios permitidos. Revisa y concilia aparte los cargos reales.
4. Para C importa, evalúa y vincula el recurso con `forgegui bind` según su guía. Usa `variants icon taller19 Insignia` para insertar el icono en la bienvenida clásica o recompilar el HUD de la variante C local intacta. Para el modo completo también puedes usar `--forgegui-icon Insignia` al generar el experimento. Añade el icono una sola vez y vuelve a comparar y fusionar después de cambiar C. Los recursos externos conservan la revisión de derechos pendiente.
5. Inspecciona `variants contract taller19 --paths` y el código. Las piezas sensibles importadas exigen `variants review taller19 d interfaz --sha256 HUELLA --reviewed` tras revisión humana. Cambiar la fuente, el contrato o la versión invalida la revisión. El harness no ejecuta ese código. Después registra pruebas comparables.

No compartas `checkout`, los ZIP completos, la carpeta privada ni el proyecto de producción. La exportación de copias y del resultado se detiene si detecta posibles secretos. `variants privacy` ayuda a localizar la categoría sin imprimir el valor. Mantén los diseños sensibles fuera de este repositorio público.

## Medir diversión y estabilidad

```sh
python harness.py variants playtest taller19 a
python harness.py variants playtest taller19 a --file PartidasA.json
python harness.py variants probe taller19 a
python harness.py variants metrics taller19 a MedidasA.json
python harness.py variants evidence taller19 a interfaz --capture PantallaA.png
```

El primer comando genera una plantilla. Copia el archivo indicado en `template` a `PartidasA.json` y conserva su huella. En el nivel superior rellena `device`, `scenario` y `seed`. Repite de 3 a 120 partidas reales por versión, con la misma cantidad de sesiones, escenario, dispositivo y semilla. Alterna el orden y oculta al participante la procedencia. Evita nombres o identificadores personales. Esta es una sola fila ilustrativa de `sessions`.

```json
{
  "fun": 4,
  "replay": true,
  "completed": true,
  "crashed": false,
  "errors": 0,
  "ratings": {"mapa": 5, "mecanicas": 4, "interfaz": 3}
}
```

`fun` y cada elemento de `ratings` son estrellas enteras de 1 a 5. `replay` indica si la persona volvería a jugar. `completed` registra si terminó el recorrido. `crashed` y `errors` recogen cierres y cantidad de errores. La plantilla muestra todas las piezas del contrato. Repite las órdenes con B, C, D y, tras fusionar, con `final`. Las sesiones se resumen en local. Puedes retirarlas con `--clear`.

- La nota de sesiones de una pieza pondera su mediana de estrellas al 65 %, la mediana de diversión al 15 %, la intención de volver al 10 % y la proporción de sesiones sin incidentes al 10 %. Las estrellas se convierten linealmente a una escala de 0 a 100.
- Los pesos de comparación son 50 para valoración directa, 45 para pruebas de juego, 30 para imagen, 25 para medición técnica de plantilla y 20 para rendimiento. Se normalizan sobre los ejes disponibles en A. Con contenido externo y valoraciones comparables se retira el eje técnico si carece de cobertura común. Ante empates se conserva A.
- Una variante con cierres registrados queda bloqueada. Frente a A se bloquea si pierde más de 10 puntos porcentuales de sesiones estables, más de 15 de finalización o una estrella o más de diversión. Con partidas registradas en A hacen falta observaciones comparables en los demás candidatos para elegirlos. También se mantienen los [controles de regresión de rendimiento](variantes.md#medición-y-comparación).
- El modo local prueba reglas, rutas y composición de interfaz. El harness necesita capturas, métricas y opiniones aportadas por personas para valorar la experiencia en Studio. Las declaraciones se comprueban por formato, compatibilidad y huella. Su veracidad corresponde al equipo.

## Resolver conflictos y revisar la entrega

```sh
python harness.py variants compare taller19
python harness.py variants merge taller19 --auto-fix
python harness.py variants licenses taller19 final --init
python harness.py variants licenses taller19 final --register Registro.json --reviewed --strict
python harness.py variants merge taller19 --auto-fix --require-licenses
python harness.py variants audit taller19 --strict
```

`--auto-fix` reintenta hasta doce combinaciones adicionales en orden de pérdida de puntuación, reservando el último intento para A en las piezas libres. Respeta grupos indivisibles, bloqueos y `--pick`. Descarta combinaciones con referencias, clases o dependencias incompatibles. Comprueba el XML y la sintaxis. Con el contrato generado intacto reconstruye las fuentes en Rojo y comprueba sus tipos y árbol. Si la combinación contiene una pieza externa revisada, incluye la fusión y las candidatas locales verificadas. Las candidatas externas originales quedan en el espacio de revisión. La simulación de código externo queda desactivada. Para un contrato personalizado se entrega el XML y el recibo en `Juego.zip`.

### Permisos y procedencia

`variants licenses ID a` inventaría una versión. Admite también `b`, `c`, `d` y `final`. Conserva procedencia, solicitud cuando se conoce, módulo, huellas y referencias detectadas. La licencia de una biblioteca opcional equipada se documenta además en `Integraciones.json`. El inventario del paquete base corresponde a los lugares anteriores al equipamiento.

Copia el archivo señalado por `--init` a `Registro.json` y complétalo **solo tras verificar los permisos**. Registra responsable, fecha ISO y revisión de runtime. En cada ficha conserva la huella y documenta autor, procedencia, evidencia, licencia, cambios y autorizaciones. Revisa tanto los componentes externos como los IDs de Roblox. Para IA anota también modelo, plan, términos y referencias. Documenta las cargas dinámicas y añade a `declared_ids` los ID observados en formato `rbxassetid://123`, con sus fichas en `assets`. Su huella se calcula sobre la URI UTF-8. Sigue la [guía de derechos](rights.md) para el resto del proyecto.

`--register` conserva el registro en el espacio privado. La entrega incluye estado, procedencia y clase de licencia, sin las pruebas privadas del registro. Repite la fusión para actualizar el recibo empaquetado. Un cambio de lugar, contrato o procedencia exige volver a revisar. `--require-licenses` impide emitir una nueva entrega sin una declaración para esa combinación exacta. El estado `declared` refleja la revisión del responsable. Mantén los avisos y créditos necesarios en el juego antes de publicar.

`audit --strict` falla también por pendientes de licencias, sesiones, capturas o rendimiento. Ante una regresión medida, `audit --auto-fix` recupera A como nueva entrega y comunica el fallo. Las entregas previas se conservan.
