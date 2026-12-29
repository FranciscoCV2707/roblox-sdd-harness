# Adaptar piezas cuando cada juego usa nombres distintos

Usa `variants adapt` si A contiene `Workspace/Mapa` y el mapa de B vive en `Workspace/Imports/Isla`. El comando arma una copia de A con las piezas que indiques. La simulación deja el expediente intacto. `--apply` sustituye **solo la alternativa seleccionada** y conserva su XML original. Admite las plazas B a F que existan en el experimento.

Todo ocurre en local con Python y Lune. El comando no abre Studio, ejecuta código del juego, contacta proveedores, envía archivos ni publica. Puedes empezar con copias XML de Roblox en un nuevo experimento o trabajar en uno existente.

## Probar un mapa y su lógica juntos

El ejemplo parte de dos lugares propios, `A.rbxlx` y `B.rbxlx`. En A, `Workspace/Mapa` es una carpeta con otra carpeta llamada `Entrada`. En B ambas están en `Workspace/Imports/Isla` y `Workspace/Imports/Isla/Entrada`. El módulo de A se llama `Workspace/Motor` y el de B se llama `Workspace/Imports/Reglas`. Guarda este contrato en `Contrato.json`.

```json
{
  "schema": 1,
  "components": {
    "mapa": {
      "path": "Workspace/Mapa",
      "group": "juego",
      "requires": ["logica"],
      "expects": {"Workspace/Mapa/Entrada": "Folder"}
    },
    "logica": {"path": "Workspace/Motor", "group": "juego"}
  }
}
```

Desde la raíz del repositorio ejecuta los comandos siguientes. En un experimento existente puedes instalar el contrato con `variants contract ID --file Contrato.json` antes de generar la plantilla. Cambiarlo invalida las revisiones y la evidencia previas.

```sh
python harness.py variants generate islas23 --place A.rbxlx --b-place B.rbxlx --contract Contrato.json --private --no-extra-cost
python harness.py variants contract islas23 --paths
python harness.py variants adapt islas23 b --template > Plan.json
```

En PowerShell 5.1 usa `python harness.py variants adapt islas23 b --template | Set-Content Plan.json -Encoding utf8`. Edita **solo** el valor de `mapping` en el plan. Cada clave es el ID de un componente del contrato y cada valor es su ruta exacta en B.

```json
{
  "mapa": "Workspace/Imports/Isla",
  "logica": "Workspace/Imports/Reglas"
}
```

```sh
python harness.py variants adapt islas23 b --file Plan.json
python harness.py variants licenses islas23 b --init
```

Revisa la huella de `checks.place_sha256`, las piezas en `blocked` y la procedencia del donante. Los bloqueos por código siguen vigentes para la fusión. El plan queda vinculado al experimento, a la plaza y a las huellas de A, del contrato, del donante y de su procedencia. Si alguno cambia, genera otra plantilla.

## Aplicar con evidencia de permisos

Antes de aplicar, comprueba los derechos del lugar original y de cada pieza, incluso si carece de ID remoto. Completa la plantilla indicada por `template` de `licenses` según la [guía de permisos](variantes19.md#permisos-y-procedencia). El comando siguiente usa una copia privada ya revisada llamada `Registro.json`. Sin declaración vigente puedes seguir simulando.

```sh
python harness.py variants licenses islas23 b --register Registro.json --reviewed --strict
python harness.py variants adapt islas23 b --file Plan.json --apply
python harness.py variants contract islas23
python harness.py variants licenses islas23 b --init
```

B ahora contiene la base A, con las dos ramas adaptadas y el resto de A intacto. Las piezas descartadas siguen en el original. El XML previo se conserva como `.agent-team/variants/islas23/objects/<original_sha256>.rbxlx`. El archivo privado `objects/<receipt_sha256>.json` conserva el plan y la procedencia previa. Guarda ambos junto con el expediente. Una aplicación invalida la entrega vigente y las revisiones y pruebas de la candidata reemplazada. La nueva candidata y el resultado final requieren revisión propia.

Inspecciona el módulo, sus llamadas y sus rutas antes de usar `variants review islas23 b logica --sha256 HUELLA --reviewed` con la huella exacta de `logica` en B. Para probar esa combinación usa `variants merge islas23 --pick mapa=b`. El grupo incluye `logica`. Revisa los permisos de la entrega con `variants licenses islas23 final --init` y registra la evidencia correspondiente antes de repetir la fusión con `--require-licenses`. Comprueba el resultado en Studio y registra pruebas comparables antes de `variants audit islas23 --strict`.

## Límites de la adaptación

- El destino debe existir en A con la misma clase. Se conservan su nombre y sus padres. Las rutas de origen distinguen mayúsculas. No se admiten nombres ambiguos, orígenes anidados entre sí, piezas protegidas con `keep`, grupos incompletos ni referencias hacia ramas ausentes de `mapping`.
- Se comprueban referencias de Roblox, clases, dependencias, interfaces declaradas y colisiones de identidad. Si el contrato descubierto usaba una ruta exclusiva del donante que desaparecería, define un contrato explícito con los destinos de A y vuelve a generar el plan.
- Lune deserializa el resultado y compila los scripts sin ejecutarlos. No reescribe cadenas de Luau ni puede deducir rutas dinámicas, claves de guardado o compatibilidad del protocolo de red. Revisa esas dependencias y las licencias por separado. Los paquetes enlazados y fuentes remotas deben resolverse antes de importar.
