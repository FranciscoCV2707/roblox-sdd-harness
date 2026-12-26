# Tres versiones de un juego de Roblox

La versión 16 conserva **A** como base y prepara **B** y **C** para cambios independientes. La comparación analiza componentes por ruta. La fusión entrega un lugar y un informe nuevos. No modifica los fuentes de Rojo, el lugar abierto, la cuenta, los datos guardados ni la publicación.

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

Cuando no aportas alternativas, B usa una iluminación cálida con tarjeta superior y C una iluminación fría con tarjeta inferior e icono intercambiable. Ambas conservan las mecánicas de la base. La bienvenida dura unos cuatro segundos. El informe distingue variantes locales, importadas y de proveedor. Para usar código generado por tus agentes, compílalo primero con el harness o trae su XML como variante. Generar tres copias por sí solo no llama a un modelo de IA.

La importación sustituye únicamente la variante indicada, retira su evidencia y revisiones y desactiva la fusión anterior. Los archivos entregados se conservan. Usa **Guardar como** en Studio para convertir un `.rbxl` binario en `.rbxlx`. Los límites por XML son 32 MiB, 20,000 instancias, 250,000 nodos y 64 niveles. Los servicios Lighting y StarterGui necesitan nombres estándar para los tratamientos locales. Si ya tienes una pantalla `EntradaVariantes`, aporta ambos lugares personalizados.

## Modos y gasto

| Modo | Comportamiento de `request` |
| --- | --- |
| `eco` | Predeterminado. Solo trabajo local y aprovechamiento de recursos existentes. |
| `hybrid` | Permite pedir ayuda para piezas con evidencia de A y sin una opción medida que alcance la meta. |
| `competitive` | Permite solicitar propuestas a ambos proveedores para componentes modificables. |
| `custom` | Permite únicamente los indicados con `--provider rebirth` o `--provider forgegui`, repetible. |

En cualquier modo, el envío requiere autorización individual y límites suficientes. `generate --private` y `--no-extra-cost` requieren eco. Los proveedores comienzan apagados. Las cifras de `variants budget ID` agregan los centavos de USD del proyecto y separan los créditos, que no son intercambiables. Son reservas locales. No incluyen usos externos no registrados y no limitan la factura del proveedor. No guardes claves en los diseños, archivos o argumentos.

## Integrar Rebirth en B y ForgeGUI en C

Crea un experimento con proveedores habilitados. El ejemplo siguiente **solo previsualiza** los encargos. Sustituye 100 por tu estimación de créditos.

```powershell
.\Roblox.cmd variants generate centro --mode competitive --git --title "Centro de datos"
.\Roblox.cmd variants budget centro
.\Roblox.cmd variants request centro rebirth luces-01 --component luz --prompt "Ilumina el pasillo de servidores sin tocar la economía"
.\Roblox.cmd variants request centro forgegui sello-01 --component entrada --prompt "Icono de servidor de cobre en vista frontal" --credits 100 --import-as sello
```

1. Revisa `allowed_by_mode`, `fits_budget` y `eligible`. Configura cada presupuesto con su guía. Para ejecutar un encargo incluido, añade `--execute --included` a esa misma orden. Si requiere un gasto autorizado, usa `--execute --allow-paid --cents N` con un importe positivo y modo de pago. El harness no compra suscripciones.
2. **B con [Rebirth](rebirth.md).** El comando prepara el encargo y una copia de B. El usuario revisa y envía el texto desde el panel del plugin. Guarda el resultado en XML y usa `variants adopt centro luces-01 --place .\Resultado.rbxlx`. Se comprueba que el encargo corresponda a la B vigente. La revisión no liquida el consumo. Regístralo con `rebirth reconcile` después de confirmar los cargos. No conectes Rojo a la copia mientras trabajas.
3. **C con [ForgeGUI MCP](forgegui.md).** El cliente puede solicitar una imagen de tipo `gui_icon` o `gui_asset`. Si queda en cola, usa `forgegui poll sello-01 --import-as sello`. Si el proveedor no da enlace directo, usa `forgegui import sello .\Icono.png --request sello-01`. Verifica los derechos y vincula un ID ya disponible con `forgegui bind sello --name Sello --roblox-id 123456789`, sustituyendo el número por el ID real. Luego ejecuta `variants icon centro Sello`. Puedes indicar otra ruta XML mediante `--path StarterGui/HUD/Logo` para un ImageLabel o ImageButton. Para interfaces construidas en tiempo de ejecución integra el recurso en el código del proyecto y vuelve a importar la compilación.
4. Revisa el origen de cada pieza con `variants status centro`. Los GLB y ZIP se gestionan mediante los importadores de cada proveedor. Coloca los modelos en una copia del juego en Studio y vuelve a importar su XML. No se suben recursos ni se certifican licencias.

## Contrato común

`variants contract ID --paths` lista rutas y huellas por variante. `--discover` amplía el contrato al detectar diferencias fuera de sus componentes actuales. Agrupa los modelos y pantallas. Si las tres versiones ya estaban guardadas puedes definir el contrato directamente con `generate --contract contrato.json`. Para reemplazarlo después usa `variants contract ID --file contrato.json` antes de registrar evidencias. El cambio invalida las valoraciones y aprobaciones anteriores.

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
- Las piezas con código, eventos remotos o elementos de servidor necesitan revisión específica. Inspecciona el XML y el código antes de ejecutar nada. Tras la revisión humana usa `variants review ID b hud --sha256 HUELLA_DE_LA_PIEZA --reviewed`. La autorización se vincula al lugar y contrato vigentes. La bienvenida interna tiene una excepción limitada a su fuente y ruta exactas.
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

`probe` crea una plantilla JSON y un LocalScript en texto. Instala el script únicamente en ReplicatedFirst de una copia revisada de prueba local. Para cada una de A, B, C y final, repite el mismo recorrido entre 3 y 120 veces y copia los objetos impresos como MUESTRA a `samples`. Completa `device`, `scenario` y `seed`. Conserva `place_sha256` del XML sin instrumentación. El script mide FPS, memoria aproximada y tiempo desde su arranque hasta el primer cuadro cargado. Si tienes una medición externa de CPU, incorpora `cpu_pct` en todas las muestras. El archivo contiene mediciones declaradas y el harness comprueba sus rangos, huella y coherencia.

La puntuación pondera valoración humana (50), imagen (30) y rendimiento (20), renormalizando lo disponible en A. Una alternativa incompleta no gana por omitir datos. Se usan las medianas de mediciones del mismo equipo, escenario, semilla y número de muestras. El rendimiento global por sí solo no decide qué pieza cambiar. Una pérdida superior al 10 % de FPS o un aumento superior al 10 % de memoria o carga, o superior a diez puntos de CPU, bloquea la alternativa. Sin mejora suficiente gana A. El modo híbrido recomienda solo piezas medidas por debajo de la meta del contrato, 80 por defecto.

## Fusionar y recuperar

```powershell
.\Roblox.cmd variants merge taller --auto-fix
.\Roblox.cmd variants audit taller
.\Roblox.cmd variants rollback taller
```

`merge` vuelve a calcular la selección al ejecutar la orden. Reconstruye los enlaces entre objetos y pide a Lune que deserialice el XML y compile cada fuente Luau sin ejecutarla. `--auto-fix` ensaya recuperar grupos de A ante conflictos. Las elecciones explícitas se respetan o se devuelve un error. La salida conserva los pendientes de Studio y permisos.

Repite `probe`, `metrics` y `evidence` para `final`. `audit` comprueba que se reproduce exactamente la fusión. `--strict` señala también mediciones pendientes. `audit --auto-fix` recupera A ante una regresión detectada y devuelve error para dejar constancia del fallo. `rollback` recupera A a petición tuya. Las entregas anteriores siguen en disco.

Activa Git con `--git` al crear o con `variants snapshot ID` después. `variants history ID b` lista los commits de la rama B. `variants restore ID b SHA_COMPLETO` registra otra revisión de B. Para A o final entrega una copia aparte. El repositorio local independiente no tiene remotos ni modifica el Git principal. Solo registra los lugares y sus huellas. Los presupuestos y las evidencias permanecen fuera de las ramas.
