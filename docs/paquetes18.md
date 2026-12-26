# Equipar una terna local y verificar sus copias

Usa este flujo con los proyectos completos de `variants auto`. La generación base continúa funcionando sin las cuatro bibliotecas externas, sin Wally y sin cuentas de pago. Conserva el diseño, las fuentes y la comparación iniciales. Para importar cambios externos usa el [flujo de variantes](variantes.md).

## Preparación

Desde la raíz del repositorio ejecuta las órdenes de esta guía con Python 3.10 o posterior. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`. La descarga usa Git y requiere conexión a GitHub.

```sh
python harness.py setup
python harness.py packages status
python harness.py packages install --profiles --ui onyx --download
python harness.py packages status
```

Cada paquete indica su revisión, licencia, número de archivos, huella, instalación y verificación. Puedes elegir solo `--profiles`, `--ui fusion` o `--ui onyx`. La instalación verifica los módulos y su licencia antes de moverlos a `.rbx/packages18/`. La generación lee esa caché sin usar la red. Si una huella falla, conserva cualquier edición aparte y mueve solo la carpeta afectada antes de repetir la instalación.

| Módulo | Versión | Dónde se monta | Uso |
| --- | --- | --- | --- |
| [ProfileStore](profilestore18.md) | 1.0.3 | ServerScriptService.Packages.ProfileStore | Registro de victorias y récord por jugador. Licencia Apache-2.0. |
| [Fusion](dashboard18.md) | 0.3.0 | ReplicatedStorage.Packages.Fusion | Estado reactivo y ciclo de vida del panel. Licencia MIT. |
| [OnyxUI](dashboard18.md) | 1.0.4 | ReplicatedStorage.Packages.OnyxUI | Texto y barra de equipo. Licencia MIT. |
| ColorUtils | 1.4.1 | ReplicatedStorage.Packages.ColorUtils | Dependencia de OnyxUI. Licencia MIT. |

Para instalar sin red prepara directorios `ProfileStore`, `Fusion`, `onyx-ui` y `colour-utils` dentro de una misma carpeta. Usa las revisiones del [registro verificado](../tools/oss/packages18.lock.json). Conserva los bytes de Git, incluidos los finales de línea LF. Cada directorio requiere su archivo `LICENSE` y el árbol `src/` o `ProfileStore.luau`, según corresponda. Sustituye `--download` por `--source-dir RUTA`. Puedes llevar solo los paquetes solicitados y sus dependencias.

## Generar, comparar y entregar

```sh
python harness.py variants auto nodo --design examples/venues/nodo-cero.json --profiles mock --ui onyx --clients 4 --no-extra-cost
python harness.py variants audit nodo --integrations
```

1. Se generan A, B y C y se eligen las piezas del proyecto Final. El archivo `Versiones.zip` conserva las cuatro bases y sus evaluaciones.
2. Cuando se solicita un perfil o un panel, se añaden a los cuatro proyectos en otro directorio. Rojo recompila cada copia, Luau LSP revisa el proyecto y Lune deserializa el XML y compila sus fuentes. Se comprueba que las fuentes incluidas coincidan con los módulos previstos.
3. El JSON de salida indica `integrations.place` e `integrations.bundle`. Extrae el ZIP de integraciones y abre una copia de `Final/game.rbxlx`. Comprueba el botón Equipo, las estadísticas del perfil de prueba y los controles del juego en Studio. Las puntuaciones y capturas anteriores a esta etapa solo caracterizan el juego base.
4. `variants audit nodo --integrations` verifica la fusión vigente, la huella del último ZIP equipado y el inventario completo de los cuatro proyectos de esa entrega. Conserva los originales sin modificaciones y usa una copia de trabajo aparte. Tras cambiar la selección vuelve a ejecutar `equip`. La auditoría base sigue disponible con `variants audit nodo`.

Para cambiar de OnyxUI a Fusion en un proyecto existente sin regenerar los mapas, ejecuta lo siguiente.

```sh
python harness.py variants equip nodo --profiles mock --ui fusion
python harness.py variants audit nodo --integrations
```

`equip` necesita las fuentes locales verificables de A, B, C y Final. Las ediciones XML de RoPilot y Rebirth y los lugares importados requieren revisión independiente. El comando no ejecuta su código. Conserva las licencias en `vendor/` cuando compartas los proyectos. El recibo `Integraciones.json` indica las revisiones originales de cada módulo, la selección y el modo de perfil en cada copia. Revisa las [modificaciones del adaptador](profilestore18.md) antes de actualizar la dependencia.

## Qué cubre el multijugador

Para un diseño de dos o más jugadores, `auto` usa el número previsto hasta un máximo de ocho. `--clients N` permite elegir entre dos y ocho, incluso para probar un diseño individual. En un diseño de un jugador la simulación adicional solo se ejecuta si se solicita. Puedes repetirla después con otra cantidad.

```sh
python harness.py variants multiplayer nodo --clients 8
python harness.py multistudio --clients 2
```

El primer comando ejecuta Lune y guarda un informe local independiente del ZIP. El segundo muestra el plan de Studio. Consulta [pruebas con clientes de Studio](multistudio18.md) para ejecutarlas en tu equipo.

| Evidencia | Interpretación |
| --- | --- |
| `Multijugador.json` | Resultados por A, B, C y Final. La fusión reutiliza el ensayo de las mecánicas seleccionadas después de comprobar que el módulo dentro del XML tiene la misma huella. |
| `accepted` y `rejected` | Se disputan acciones en el mismo instante y se reintentan. Solo se acepta una por turno compartido o una por cliente en campañas individuales. |
| `stale_snapshots`, `late_joins` y `reconnects` | Un cliente simulado descarta estados antiguos y un espectador entra tarde. En partidas compartidas se simula también la reincorporación al estado común. |
| `studio=pending` | La lógica se ensayó con un reloj y clientes simulados. Siguen pendientes la red física, el rendimiento en dispositivos, la experiencia visual y cualquier servicio de datos real. |

El ejecutor vuelve a generar las reglas conocidas y coteja cada huella. El escenario contiene parámetros del diseño. Los proyectos anteriores a la versión 18 sin ese escenario se pueden volver a generar con un ID de experimento nuevo. Para ensayar otro número de clientes sobre comandos externos, haz primero una revisión y usa la copia local en Studio.

## Validaciones opcionales con los paquetes instalados

Los tests habituales no descargan módulos. Tras instalar las cuatro dependencias puedes incluir la reconexión con el módulo oficial en modo Mock y la compilación de un proyecto equipado.

```powershell
$env:RBX_TEST_PACKAGES = "1"
$env:RBX_TEST_PROFILESTORE = "1"
python -m unittest discover -s tests -p "test_*18.py"
Remove-Item Env:RBX_TEST_PACKAGES, Env:RBX_TEST_PROFILESTORE
```

En Linux o macOS usa `RBX_TEST_PACKAGES=1 RBX_TEST_PROFILESTORE=1 python3 -m unittest discover -s tests -p 'test_*18.py'`.
