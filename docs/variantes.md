# Variantes de un juego de Roblox

Los ejemplos de esta guía conservan tres candidatas por compatibilidad. Añade `--four` en `auto` o `generate` para activar D, la plaza opcional de RoPilot. Consulta [la guía de la versión 19](variantes19.md) para configurar las cuatro propuestas, revisar permisos y medir diversión con sesiones de juego.

## Generar y fusionar con una sola orden

Desde PowerShell en la raíz y con las herramientas de `setup` instaladas, ejecuta el siguiente ensayo. En Linux y macOS sustituye `.\Roblox.cmd` por `python3 harness.py`.

```powershell
.\Roblox.cmd variants auto fonda --design examples/venues/restaurant.json --no-extra-cost --git
```

El modo predeterminado es `eco`. La orden usa un solo diseño de `produce`, verifica sus fuentes y crea tres proyectos jugables con mapa, reglas e interfaz propios. Prueba las propuestas de forma secuencial, compara los tres componentes, elige una combinación, la recompila y comprueba el resultado. El generador conserva el juego de partida y A queda como referencia de las comparaciones. El historial Git es opcional.

Extrae `Versiones.zip` en otra carpeta. Cada directorio `A`, `B`, `C` y `Final` incluye `game.rbxlx`, `default.project.json`, sus fuentes y los modelos que usa el proyecto. Pulsa **Jugar** en Studio para construir la escena. El ZIP también incluye el HTML, la comparación en JSON, la decisión, los requisitos pendientes y el inventario de archivos. Antes de distribuir una experiencia revisa los créditos y permisos del diseño original.

### Perfiles, panel de equipo y pruebas multijugador

Los diseños de dos o más jugadores pasan por un ensayo automático de las reglas con Lune. Busca `Multijugador.json` en el ZIP o usa `variants multiplayer fonda --clients 4`. Los experimentos completos permiten además añadir ProfileStore, Fusion y OnyxUI con `variants equip fonda --profiles mock --ui onyx` tras [preparar sus dependencias](paquetes18.md). Abre la copia equipada y consulta la [guía de multijugador en Studio](multistudio18.md) para validar replicación, perfiles y contador de equipo en clientes reales.

### Alcance y compatibilidad

- Los escenarios de restaurante, tycoon y terror y las campañas admiten tres o cuatro propuestas. Las variantes conservan la semilla del diseño, la lógica principal, los límites de jugadores, los sistemas de guardado y los controles compartidos. Las reglas nuevas se ejecutan en el servidor y cada interfaz consulta la regla activa después de la fusión.
- La regla de A activa una racha con acciones aceptadas a cinco segundos o menos de distancia. B ofrece rescate tras una demora de ocho segundos o más. C favorece alternar estaciones. D activa Pulso cada tres acciones válidas y añade tiempo en salas o salto temporal en campañas. En el restaurante afectan la preparación y la paciencia, en el tycoon la capacidad y la temperatura y en terror los ataques y la resistencia. En campañas activan carrera, curación o protección temporal.
- `--query` propone un diseño provisional. Para pedidos precisos utiliza el [formato de producción](produce.md). Inspecciona `versions.scope` y `versions.pending`. Una mecánica fuera de catálogo, un requisito pendiente o una contradicción requieren trabajo adicional. Las reglas de una campaña se ensayan por separado de las actividades en 3D.
- Las versiones se construyen con las plantillas locales. No se llama a otros modelos ni se ejecuta código de archivos importados. Un `.rbxlx` arbitrario no contiene necesariamente la receta de su juego. En ese caso usa el flujo de importación y contratos descrito más abajo.

### Cómo se selecciona cada pieza

El contrato generado separa `mapa`, `mecanicas` e `interfaz`. Los tres son módulos independientes. Con tres candidatas hay 9 evaluaciones y 27 combinaciones. Con cuatro hay 12 evaluaciones y 64 combinaciones. La orden normal recompila la elegida y vuelve a probar combinaciones conservadoras si una pieza impide la integración. Un empate conserva A si participa en el empate. Después se usa el orden B, C y D. Con `--threshold 3` se requieren al menos tres puntos de mejora sobre A. El umbral predeterminado es cero para los proyectos completos y tres para el flujo clásico.

| Pieza | Medición local |
| --- | --- |
| Mapa | En salas se estudian las distancias de cobertura, los accesos y el espacio transitable. En campañas se comprueban suelo, separación, rutas, retornos y espacio para vehículos. El plano del HTML muestra ubicaciones aproximadas en planta. |
| Mecánicas | En partidas continuas se ensayan 256 partidas por propuesta para puntuar y 1,024 para comprobar saldo y victorias. En campaña se usan 32 recorridos para puntuar y 16 rondas para verificar el progreso, más las pruebas de actividades. El balance pesa 60 puntos, el alcance de las ayudas 25 y su frecuencia 15. |
| Interfaz | Hasta 40 puntos por ajuste estimado del texto, 35 por espacio libre medio y 25 por contraste. Se comprueban también las zonas táctiles y los solapamientos del panel principal. |

La estimación técnica se registra por separado de las opiniones humanas. Cuando hay más evidencia, los pesos son 25 para el cálculo técnico, 50 para la valoración humana, 45 para las sesiones de juego, 30 para la imagen y 20 para el rendimiento. Se divide por la suma de pesos disponibles en A. Si hay fuentes externas sin evaluación técnica y valoraciones comparables, se retira el eje técnico. Con solo la estimación técnica, esta determina el resultado. Los bloqueos por incompatibilidad, revisión pendiente o regresiones tienen prioridad sobre los puntos. Una ventaja pequeña en las simulaciones no garantiza que los jugadores prefieran esa variante.

### Revisar, intervenir y volver a medir

```powershell
.\Roblox.cmd variants generate ruta --design examples/production/islas.json --mode hybrid
.\Roblox.cmd variants checkout ruta
.\Roblox.cmd variants contract ruta --paths
.\Roblox.cmd variants evidence ruta a interfaz --capture .\CapturaA.png
.\Roblox.cmd variants evidence ruta b interfaz --capture .\CapturaB.png
.\Roblox.cmd variants evidence ruta c interfaz --capture .\CapturaC.png
.\Roblox.cmd variants compare ruta
.\Roblox.cmd variants merge ruta --pick mapa=c --auto-fix
.\Roblox.cmd variants audit ruta
```

Toma las capturas con el mismo dispositivo y condiciones. Usa `probe` y `metrics` para aportar rendimiento. Sin capturas reales omite las tres líneas de evidencia. `--pick` fija una elección elegible. `audit --strict` exige resolver las mediciones pendientes. Para repetir una combinación de un experimento ya generado, ejecuta `merge` con el mismo ID. Para evaluar otro diseño o regenerar con otra versión de las herramientas, elige un ID nuevo.

### Recursos opcionales

[RoPilot](ropilot.md) puede aportar una propuesta externa en D con `--four`. Con tres candidatas se compara en otro experimento. Usa `variants request ID ropilot ENCARGO --whole-game --actions 15 --prompt "Objetivo"` para una vista previa. El modo híbrido solo permite un componente recomendado con cuota disponible. Para capturas en formato JSON de [Chrrxs](integraciones-roblox.md), cambia `--capture ARCHIVO.png` por `--mcp-result ARCHIVO.json`.

Con `--mode competitive` o `--mode hybrid` puedes previsualizar una petición de Rebirth para `mapa` en B o una de ForgeGUI para `interfaz` en C. El envío de Rebirth se hace desde su plugin. El modo completo utiliza una interfaz creada por Luau al jugar. Para incorporar un icono de ForgeGUI ya importado y enlazado mediante `forgegui bind`, usa `variants auto conicono --design examples/venues/restaurant.json --forgegui-icon Insignia`. Para añadir el recurso después de generar las variantes, ejecuta `variants icon ID Insignia` sobre una C local sin icono previo. El nombre corresponde a tu módulo local. Se verifica el PNG y se usa su identificador de Roblox en C. Solo aparece en la mezcla si se elige esa interfaz. No se consulta la cuenta ni se cambia el presupuesto.

Importar, adoptar o restaurar un XML externo invalida la evaluación automática de esa copia. Las demás pueden conservar sus mediciones. Aporta evidencia comparable y revisa el código antes de seleccionar piezas externas. En el contrato original se comprueba que las fuentes compiladas reproduzcan el XML elegido. Para una mezcla revisada con piezas externas se incluyen Final y las candidatas locales verificadas. Con contratos personalizados se entregan el lugar y el recibo en `Juego.zip`.

## Modo clásico y copias existentes

La ruta clásica conserva **A** como base y prepara **B** y **C** para cambios independientes. La comparación analiza componentes por ruta. La fusión entrega un lugar y un informe nuevos. No modifica las fuentes de Rojo, el lugar abierto, la cuenta, los datos guardados ni la publicación.

## Primer ensayo local

Usa PowerShell desde la raíz del proyecto. En Linux y macOS cambia `.\Roblox.cmd` por `python3 harness.py`. Ejecuta `setup` una vez para disponer de Rojo y Lune. Solo el historial opcional requiere Git.

```powershell
.\Roblox.cmd variants generate taller --mode eco --title "Mi taller" --git
.\Roblox.cmd variants checkout taller
.\Roblox.cmd variants contract taller --paths
.\Roblox.cmd variants compare taller
.\Roblox.cmd variants merge taller --pick luz=b --pick entrada=c
.\Roblox.cmd variants audit taller
```

La opción `--pick` elige una pieza de forma explícita. Si la omites se usa la evidencia. La salida JSON de `merge` indica las rutas de `Comparacion.html`, `Comparacion.json`, `Juego.rbxlx`, `Resultado.json` y `Juego.zip`. El ZIP incluye el lugar y el recibo. Conserva también el proyecto original para seguir desarrollando con Rojo.

Cada ID es único y empieza con una letra minúscula. Admite hasta 40 letras minúsculas, números y guiones. `status taller` muestra procedencia y huellas. Usa **checkout** para editar copias en Studio. Nunca edites los objetos de `.agent-team/variants/`. Los expedientes y el historial viven allí, excluidos de Git y de las plantillas. Los archivos editables y las entregas quedan en `build/variants/`.

## Partir de un juego existente o de un diseño

Por defecto, A se compila desde `default.project.json`. Puedes elegir un lugar de Studio en formato XML versión 4, una propuesta escrita con `--query` o un diseño compatible con `produce`. Para explorar mecánicas diferentes añade `--b-design` y `--c-design`, o usa copias existentes con `--b-place` y `--c-place`. Conserva el mismo objetivo, las rutas, la semilla del diseño y el contrato. Las recetas disponibles determinan qué mecánicas genera `produce`. Para otros géneros usa un proyecto Rojo o XML propio.

```powershell
.\Roblox.cmd variants generate fonda --design examples/venues/restaurant.json --mode hybrid --title "La fonda"
.\Roblox.cmd variants generate islas --design examples/production/islas.json --title "Exploradores"
.\Roblox.cmd variants generate triple --place .\Original.rbxlx --b-place .\VersionB.rbxlx --c-place .\VersionC.rbxlx
.\Roblox.cmd variants import taller b .\TallerEditado.rbxlx
.\Roblox.cmd variants contract taller --discover
```

Al usar únicamente Rojo, un lugar XML o un diseño con `--classic`, si no aportas alternativas, B usa una iluminación cálida con tarjeta superior y C una iluminación fría con tarjeta inferior e icono intercambiable. Ambas conservan las mecánicas de la base. La bienvenida dura unos cuatro segundos. El informe distingue variantes locales, importadas y de proveedor. Para usar código generado por tus agentes, compílalo primero con el harness o trae su XML como variante. Generar tres copias por sí solo no llama a un modelo de IA.

La importación sustituye únicamente la variante indicada, retira su evidencia y revisiones y desactiva la fusión anterior. Los archivos entregados se conservan. Usa **Guardar como** en Studio para convertir un `.rbxl` binario en `.rbxlx`. Los límites por XML son 32 MiB, 20,000 instancias, 250,000 nodos y 64 niveles. Los servicios Lighting y StarterGui necesitan nombres estándar para los tratamientos locales. Si ya tienes una pantalla `EntradaVariantes`, aporta ambos lugares personalizados.

## Modos y gasto

| Modo | Comportamiento de `request` |
| --- | --- |
| `eco` | Predeterminado. Solo trabajo local y aprovechamiento de recursos existentes. |
| `hybrid` | Permite pedir ayuda para piezas con evidencia de A y sin una opción medida que alcance la meta. |
| `competitive` | Permite solicitar propuestas a los tres proveedores para piezas editables y a RoPilot para el juego completo. |
| `custom` | Permite únicamente los indicados con `--provider rebirth`, `--provider forgegui` o `--provider ropilot`, repetible. |

En cualquier modo, el envío requiere autorización individual y límites suficientes. `generate --private` y `--no-extra-cost` requieren eco. Los proveedores comienzan apagados. Las cifras de `variants budget ID` agregan los centavos de USD del proyecto y separan los créditos, que no son intercambiables. Son reservas locales. No incluyen usos externos no registrados y no limitan la factura del proveedor. No guardes claves en los diseños, archivos o argumentos.

## Integrar Rebirth en B y ForgeGUI en C

Crea un experimento con proveedores habilitados. El ejemplo siguiente **solo previsualiza** los encargos. Sustituye 100 por tu estimación de créditos.

```powershell
.\Roblox.cmd variants generate centro --mode competitive --git --title "Centro de datos"
.\Roblox.cmd variants budget centro
.\Roblox.cmd variants request centro rebirth luces-01 --component luz --prompt "Ilumina el pasillo de servidores sin tocar la economía"
.\Roblox.cmd variants request centro forgegui sello-01 --component entrada --prompt "Icono de servidor de cobre en vista frontal" --credits 100 --import-as sello
```

1. Revisa `allowed_by_mode`, `fits_budget` y `eligible`. Configura cada presupuesto con su guía y consulta el [límite conjunto](presupuesto19.md). Para ejecutar un encargo incluido, añade `--execute --included` a esa misma orden. Si requiere un gasto autorizado, usa `--execute --allow-paid --cents N` con un importe positivo y modo de pago. El harness no compra suscripciones.
2. **B con [Rebirth](rebirth.md).** El comando prepara el encargo y una plantilla sintética de la pieza de B. Comparte únicamente los archivos de `intercambio/`. El usuario revisa y envía el texto desde el panel del plugin. Guarda el resultado en XML y usa `variants adopt centro luces-01 --place .\Resultado.rbxlx`. Se comprueba que el encargo corresponda a la B vigente. La revisión no liquida el consumo. Regístralo con `rebirth reconcile` después de confirmar los cargos. No conectes Rojo a la copia mientras trabajas.
3. **C con [ForgeGUI MCP](forgegui.md).** El cliente puede solicitar una imagen de tipo `gui_icon` o `gui_asset`. Si queda en cola, usa `forgegui poll sello-01 --import-as sello`. Si el proveedor no da enlace directo, usa `forgegui import sello .\Icono.png --request sello-01`. Verifica los derechos y vincula un ID ya disponible con `forgegui bind sello --name Sello --roblox-id 123456789`, sustituyendo el número por el ID real. Luego ejecuta `variants icon centro Sello`. Puedes indicar otra ruta XML mediante `--path StarterGui/HUD/Logo` para un ImageLabel o ImageButton. Para interfaces construidas en tiempo de ejecución integra el recurso en el código del proyecto y vuelve a importar la compilación.
4. Revisa el origen de cada pieza con `variants status centro`. Los GLB y ZIP se gestionan mediante los importadores de cada proveedor. Coloca los modelos en una copia del juego en Studio y vuelve a importar su XML. No se suben recursos ni se certifican licencias.

## Contrato común

`variants contract ID --paths` lista rutas y huellas por variante. `--discover` amplía el contrato al detectar diferencias fuera de sus componentes actuales. Agrupa los modelos y pantallas. Si las versiones ya estaban guardadas puedes definir el contrato directamente con `generate --contract contrato.json`. Para reemplazarlo después usa `variants contract ID --file contrato.json` antes de registrar evidencias. El cambio invalida las valoraciones y aprobaciones anteriores.

Ejemplo para un lugar donde existen estas rutas. Sustitúyelas por las de tu juego.

```json
{
  "schema": 1,
  "components": {
    "mapa": {"path":"Workspace/Taller","target":85},
    "hud": {"path":"StarterGui/HUD","group":"interfaz","requires":["datos"]},
    "menu": {"path":"StarterGui/Menu","group":"interfaz"},
    "datos": {"path":"ReplicatedStorage/Shared","keep":true,
              "expects":{"ReplicatedStorage/Shared/Config":"ModuleScript"}}
  }
}
```

- Cada ID identifica una pieza completa. Se admiten hasta 48, sin superposición de padres e hijos. Los nombres ambiguos, los cambios de clase y las referencias externas sin destino bloquean la mezcla. Las altas requieren que exista el padre en A. Los objetos compartidos mediante SharedString necesitan el mismo contenido en la tabla de A.
- `requires` exige la presencia de las otras piezas. `expects` comprueba rutas y clases en el resultado. `group` obliga a elegir un origen común. `keep` fija la pieza de A. Usa estas reglas para mantener juntos los contratos de RemoteEvents, formatos de guardado y economía. La comprobación estructural no prueba la compatibilidad semántica de Luau.
- Las piezas con código, eventos remotos o elementos de servidor necesitan revisión específica. Inspecciona el XML y el código antes de ejecutar nada. Tras la revisión humana usa `variants review ID b hud --sha256 HUELLA_DE_LA_PIEZA --reviewed`. La autorización se vincula al lugar y contrato vigentes. La bienvenida interna tiene una excepción limitada a su fuente y ruta exactas. Los tres módulos del generador completo se reconocen solo en su lugar y contrato originales.
- Usa una copia local de prueba sin conexión a datos reales, con los servicios de API deshabilitados. Comprueba los scripts y las compras antes de jugar. El harness no modifica la configuración de Studio.

## Medición y comparación

```powershell
.\Roblox.cmd variants evidence taller a entrada --capture .\A.png --quality 70
.\Roblox.cmd variants evidence taller b entrada --capture .\B.png --quality 75
.\Roblox.cmd variants evidence taller c entrada --capture .\C.png --quality 88
.\Roblox.cmd variants probe taller a
.\Roblox.cmd variants metrics taller a .\MuestrasA.json
.\Roblox.cmd variants compare taller --threshold 3
```

Las puntuaciones ilustran el formato. Aporta observaciones reales. Puedes indicar solo la imagen o la valoración. Usa `--studio-id ID` en lugar de `--capture` para obtener una captura de la ventana local de Studio en edición. Verifica que corresponda a la variante correcta. `--reference` permite usar un mismo PNG objetivo. Conserva cámara, estado, resolución y referencia idénticos. La revisión técnica identifica problemas de contraste, transparencia, encuadre y parecido. Valora manualmente la diversión y la dirección artística.

`probe` crea una plantilla JSON y un LocalScript en texto. Instala el script únicamente en ReplicatedFirst de una copia revisada de prueba local. Para cada candidata y final, repite el mismo recorrido entre 3 y 120 veces y copia los objetos impresos como MUESTRA a `samples`. Completa `device`, `scenario` y `seed`. Conserva `place_sha256` del XML sin instrumentación. El script mide FPS, memoria aproximada y tiempo desde su arranque hasta el primer cuadro cargado. Si tienes una medición externa de CPU, incorpora `cpu_pct` en todas las muestras. El archivo contiene mediciones declaradas y el harness comprueba sus rangos, huella y coherencia.

La puntuación clásica pondera valoración humana (50), sesiones de juego (45), imagen (30) y rendimiento (20), renormalizando lo disponible en A. Una alternativa incompleta no gana por omitir datos. Se usan las medianas de mediciones del mismo equipo, escenario, semilla y número de muestras. El rendimiento global por sí solo no decide qué pieza cambiar. Una pérdida superior al 10 % de FPS o un aumento superior al 10 % de memoria o carga, o superior a diez puntos de CPU, bloquea la alternativa. Sin mejora suficiente gana A. El modo híbrido recomienda solo piezas medidas por debajo de la meta del contrato, 80 por defecto.

## Fusionar y recuperar

```powershell
.\Roblox.cmd variants merge taller --auto-fix
.\Roblox.cmd variants audit taller
.\Roblox.cmd variants rollback taller
```

`merge` vuelve a calcular la selección al ejecutar la orden. Reconstruye los enlaces entre objetos y pide a Lune que deserialice el XML y compile cada fuente Luau sin ejecutarla. `--auto-fix` prueba hasta doce combinaciones adicionales, reduce la pérdida de puntuación y reserva la última para volver a A en las piezas libres. Las elecciones explícitas se respetan o se devuelve un error. La salida conserva los pendientes de Studio y permisos.

Repite `probe`, `metrics`, `playtest` y `evidence` para `final`. `audit` comprueba que se reproduce exactamente la fusión. `--strict` señala también mediciones y revisiones de derechos pendientes. `audit --auto-fix` recupera A ante una regresión detectada y devuelve error para dejar constancia del fallo. `rollback` recupera A a petición tuya. Las entregas anteriores siguen en disco.

Activa Git con `--git` al crear o con `variants snapshot ID` después. `variants history ID b` lista los commits de la rama B. `variants restore ID b SHA_COMPLETO` registra otra revisión de B. Para A o final entrega una copia aparte. El repositorio local independiente no tiene remotos ni modifica el Git principal. Solo registra los lugares y sus huellas. Los presupuestos y las evidencias permanecen fuera de las ramas.
