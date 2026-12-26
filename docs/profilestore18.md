# Perfil de victorias con ProfileStore

Activa el perfil cuando quieras guardar cuántas partidas ganó cada participante y su mejor puntuación al ganar. La integración es opcional. Al omitir `--profiles`, el generador conserva el comportamiento anterior.

## Ensayo con datos temporales

Desde la raíz del proyecto, prepara Rojo y Lune con `python harness.py setup` si aún hacen falta. Descarga el paquete una vez y genera un juego de prueba.

```sh
python harness.py packages install --profiles --download
python harness.py variants auto partida --design examples/venues/tycoon.json --profiles mock
```

Si ya generaste el experimento `partida`, usa `python harness.py variants equip partida --profiles mock` para preparar la extensión sobre su resultado. En PowerShell puedes sustituir `python harness.py` por `.\Roblox.cmd`.

Abre una copia del lugar exportado en Studio y prueba con dos jugadores. Comprueba los atributos de cada `Player` desde la vista de servidor. Completa una ronda con un solo participante activo. Su contador debe aumentar una vez. Un espectador sin participación acreditada conserva su valor. La memoria de prueba termina al cerrar el servidor.

| Atributo de Player | Significado |
| --- | --- |
| `HarnessProfileMode` | `mock` para ensayo en memoria o `live` para perfiles persistentes. |
| `HarnessProfileStatus` | `loading`, `ready`, `failed` o `closed`. Muestra las cifras solo con `ready`. |
| `HarnessProfileWins` | Total de victorias acreditadas del jugador en este almacén. |
| `HarnessProfileBest` | Mayor puntuación de cierre de una ronda ganada con participación acreditada. |

El servidor cuenta los cambios de `VenueWins` en partidas continuas y lee la puntuación de la sala. En campañas, al ganar con crédito de participación se registra `HarnessCampaignBest` y se incrementa `HarnessCampaignWins`. El cliente observa las cifras. No hay un evento remoto para otorgarse victorias.

## Qué se guarda y dónde

El almacén de ProfileStore es `H18_V1_<id-del-diseño>` dentro del universo de Roblox. La clave es `player_<UserId>` y la fila inicial es `{schema = 1, wins = 0, best = 0}`. Usa un ID distinto si quieres separar proyectos dentro del mismo universo. Las copias con el mismo ID y universo comparten estadísticas en modo persistente.

La integración conserva por separado los perfiles anteriores de `Progress_*`, el inventario, los puntos de control, las monedas y las compras. No migra victorias anteriores. Un diseño con guardado propio habilitado mantiene ese comportamiento. La opción `mock` solo afecta a la capa de ProfileStore.

Para solicitar persistencia de estadísticas en servidores publicados necesitas ambas opciones, `--profiles live --allow-live`. La orden prepara archivos locales. La publicación y las pruebas contra datos reales quedan a cargo del propietario. Ensaya primero en un universo de prueba distinto del de producción.

- Studio y los juegos sin universo publicado siempre usan `ProfileStore.Mock`. La copia exportada desactiva la sonda de acceso a datos de Studio que el paquete original ejecuta al iniciar. Se conserva el original en la caché verificada.
- El servidor usa `StartSessionAsync` con cancelación al abandonar, al cerrar o cuando se supera la ventana de 45 segundos. El proveedor consulta la cancelación durante la carga. Una respuesta tardía se libera sin aplicarla.
- Una sesión que falla o pierde el bloqueo deja de contabilizar resultados. La partida puede continuar y el jugador debe volver a entrar para abrir otra sesión. No se crea una fila nueva al fallar la lectura ni se sustituyen registros de esquema desconocido.
- Los cambios entran en `Profile.Data` solo con la sesión activa. ProfileStore administra el autoguardado. El adaptador llama a `EndSession` al salir o cerrar. El estado `ready` indica una sesión disponible y no certifica que el servicio remoto haya confirmado la última escritura.

## Pruebas locales

Las pruebas básicas ejecutan el adaptador real con un proveedor simulado. Cubren dos jugadores, reconexión, participantes que ganan mientras carga su perfil, eventos repetidos, errores, respuestas tardías, pérdida de sesión y cierre.

```sh
python -m unittest discover -s tests -p "test_profile18.py" -v
```

Para incluir la prueba adicional con el código oficial ya instalado, ejecuta en PowerShell lo siguiente.

```powershell
$env:RBX_TEST_PROFILESTORE = "1"
python -m unittest discover -s tests -p "test_profile18.py" -v
Remove-Item Env:RBX_TEST_PROFILESTORE
```

En Linux o macOS antepón `RBX_TEST_PROFILESTORE=1` al comando de pruebas. Se comprueba la huella del paquete y se ejercita su almacén Mock con servicios locales de Lune. Las pruebas no acceden a una experiencia publicada. Las fuentes propias pasan por el análisis de tipos. En la copia de distribución se cambiaron dos comprobaciones de cadena vacía de `RemoveAsync` y `VersionQuery` por comparaciones equivalentes con `""`. La versión de Luau LSP del harness puede verificar así las claves genéricas. Los cambios están señalados en el módulo y se conserva la licencia Apache-2.0.

Consulta la [API de ProfileStore](https://madstudioroblox.github.io/ProfileStore/api/), el [código seleccionado](https://github.com/MadStudioRoblox/ProfileStore/tree/45c9847cbcf1fc260369c50eb335aba7c35aecdd) y el [registro de paquetes](../tools/oss/packages18.lock.json).
