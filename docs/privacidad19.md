# Privacidad de proyectos y encargos

Mantén el juego completo en un repositorio privado separado del harness público. El modo confidencial controla las tres integraciones y los encargos del harness a agentes externos. Un plugin instalado por separado puede leer el lugar que abras en Studio. Desconecta Rojo y Team Create, cierra el original y trabaja en otra ventana con la plantilla de intercambio.

## Crear y revisar cuatro candidatas sin conexión a los proveedores

```sh
python harness.py variants auto local19 --four --design examples/venues/nodo-cero.json --private --no-extra-cost
python harness.py variants privacy local19
python harness.py rebirth inspect build/game.rbxlx
```

El último comando permite revisar un XML existente de forma independiente. Cambia la ruta si tu compilación está en otro directorio. La inspección local agrupa indicios por tipo y omite el contenido de las fuentes y los valores detectados.

| Campo | Cómo interpretarlo |
| --- | --- |
| `confidential` | El proyecto tiene bloqueada la salida hacia proveedores. El experimento puede tener restricciones adicionales por modo. |
| `sensitive_counts` | Número de instancias por indicio. Una instancia puede reunir varios. |
| `secret_findings` | Categorías detectadas, como credenciales, cookies, llaves privadas, enlaces a webhooks, correos o identificadores personales. |
| `components` | Clasificación y causas para cada pieza. Se propagan los indicios de los descendientes. |
| `export: blocked` | El contrato, la política, un marcador privado o una posible credencial impiden preparar la pieza. |
| `export: isolated-template` | Solo se admite una plantilla sintética, sujeta a compatibilidad, modo, permisos y presupuesto. |

Las rutas de servidor, comunicaciones, scripts y coincidencias con reglas, economía, progresión o persistencia se clasifican automáticamente como confidenciales. Se puede solicitar una alternativa de una mecánica sin revelar su implementación. Marca la pieza como protegida si también quieres bloquear la preparación de una alternativa. Revisa falsos positivos a mano.

## Aplicar una política local

Crea `privacy.json` en la raíz del proyecto o `.agent-team/privacy.json` en el espacio local. Las listas se acumulan y un bloqueo de cualquiera de los dos archivos prevalece. Evita incluir secretos reales en las listas.

```json
{
  "confidential": true,
  "protected_paths": ["ServerScriptService/Server/Rules"],
  "protected_terms": ["Proyecto Lluvia", "premio oculto"]
}
```

- Con `confidential` en `true` se bloquean los encargos externos de los tres proveedores, incluidos `forgegui probe` y `forgegui poll`. La consulta local de saldos, la inspección, la conciliación y la revisión de copias existentes siguen disponibles. También puedes activar `RBX_CONFIDENTIAL=1` para el proceso.
- Con `false` se mantienen los bloqueos por rutas y términos. La ruta protegida incluye sus hijos. Tampoco se puede encargar un padre que los contenga. Usa rutas lógicas de Studio separadas con `/`. Para señalar código sensible desde Luau usa un comentario `-- @private`.
- Si una tarea SDD lleva `private`, `protected` o `confidential` activado, o si su visibilidad es privada, Rebirth rechaza su uso como encargo. Revisa la descripción y sus criterios antes de solicitar una tarea del tablero.
- Para trabajar solo localmente con un experimento, usa `--private` al crearlo. Si necesitas bloquear también los comandos directos de proveedores, activa el modo confidencial del proyecto. No introduzcas secretos en argumentos de consola. El historial de tu terminal podría conservarlos.

## Encargos de programación

El planificador elige la ejecución local cuando la política es confidencial. El cliente nativo y las consultas de `scripts/agent-team` revisan las instrucciones de salida antes de consultar al agente. Admiten enlaces públicos de documentación, pero bloquean los indicadores conocidos de credenciales, enlaces firmados y términos protegidos. El coordinador Bash evita iniciar agentes interactivos con acceso al árbol completo si se declaran rutas o términos protegidos. En modo confidencial, la selección automática de guías usa el catálogo local.

La política no examina el contenido completo de cada archivo del repositorio al iniciar una sesión de desarrollo. Si la carpeta contiene propiedad intelectual sin clasificar, usa el bloqueo del proyecto antes de iniciar clientes externos. La política no cierra conexiones abiertas previamente ni cambia la configuración de tus aplicaciones.

## Qué se entrega y qué se conserva

[Rebirth](rebirth.md) y [RoPilot](ropilot.md) preparan localmente una carpeta `intercambio/` que contiene únicamente `trabajo.rbxlx` y `encargo.txt`. El XML se crea desde cero. Conserva las clases permitidas y las rutas convencionales del generador. Los nombres personalizados se sustituyen por alias. Los scripts son plantillas sin la implementación privada. Quedan fuera las propiedades originales, los recursos, los atributos, los referents, los demás scripts y las tablas de cadenas compartidas. El texto contiene el objetivo y los criterios revisados por quien prepara el encargo. No incluyas nombres reales ni ejemplos de tu lógica exclusiva.

1. Revisa los dos archivos antes de abrir la plantilla o copiar el texto. El envío en el plugin es manual. La reserva local de un encargo no acredita que se haya enviado.
2. Para pedir código, proporciona únicamente firmas públicas y datos ficticios. El XML aislado no reproduce por sí solo la partida. Conserva los alias y clases de destino. Evita referenciar alias desde el código porque se recuperan los nombres originales al importar.
3. Al regresar, el harness vuelve a construir la plantilla y comprueba sus huellas. En scripts importa únicamente `Source`. En objetos visuales aplica propiedades editadas y permite hijos nuevos sin colisionar con elementos ocultos. Ignora cambios fuera del encargo y rechaza referencias a objetos privados o compartidos que no pueda resolver. Revisa cada fuente recibida.
4. Mantén privados los recibos, las revisiones, las bases y las entregas finales. Las bases locales de Rebirth permanecen en `.agent-team/rebirth/bases/`. RoPilot usa la instantánea de la variante. Solo la subcarpeta `intercambio/` se prepara para el trabajo externo.

Los encargos de versiones anteriores pueden contener el juego completo. Consérvalos en privado, concilia su consumo e inicia un encargo nuevo si necesitas una plantilla aislada. No se aceptan recibos antiguos como prueba de aislamiento.

[ForgeGUI](forgegui.md) recibe parámetros del recurso, incluida la descripción y, si se especifican, las referencias que ya existen en la cuenta. Se bloquean enlaces y coincidencias con los términos protegidos. Puedes agregar los identificadores de recursos privados a `protected_terms`. Verifica visualmente cualquier referencia antes de usarla. El lector no interpreta el contenido de una imagen remota. El PNG indicado con `--reference` se utiliza para la comparación local.

La detección usa reglas y términos locales. Puede omitir datos codificados o secretos de negocio descritos con otras palabras. No controla otros clientes, programas ni acciones manuales. Si tu idea no admite divulgación, conserva activado el modo confidencial y comparte únicamente encargos públicos independientes. Comprueba los términos y permisos del proveedor antes de cada uso comercial.
