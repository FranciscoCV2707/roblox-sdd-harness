# Guard · Restauración local en Roblox Studio

Guard conserva una referencia de las propiedades de las piezas que elijas. Puedes corregir cambios accidentales en un juego de cualquier género, aunque lo hayas creado fuera del laboratorio. Trabaja sobre una copia local sin publicar. La referencia dura lo que dura esa sesión del plugin.

## Preparar el plugin

Con Lune y Rojo disponibles en la terminal, ejecuta desde la raíz del proyecto. Crea primero la carpeta `build` si aún no existe.

```sh
lune run tools/lab/plugin/check.luau
rojo build tools/lab/plugin/default.project.json -o build/Guard.rbxmx
```

En Studio abre la carpeta local de plugins desde el menú de plugins. Cierra Studio, copia ahí `Guard.rbxmx` y vuelve a abrirlo. Busca la barra **Guard**. El modelo agrupa el script del plugin y su módulo de estado. Mantenlos juntos y fuera de los archivos del juego. Para desinstalar el plugin cierra Studio y retira esa copia de la carpeta de plugins.

Consulta la [guía de plugins de Studio](https://create.roblox.com/docs/studio/plugins) y la [referencia del historial de cambios](https://create.roblox.com/docs/reference/engine/classes/ChangeHistoryService).

## Recuperar una configuración

1. Abre una copia de desarrollo en modo edición con `PlaceId` y `GameId` iguales a cero. Abre **Salida** y selecciona directamente entre 1 y 128 objetos `Part`, `MeshPart` o `SpawnLocation` de Workspace. Deben estar desbloqueados y libres de uniones y transmisores de contacto.
2. Pulsa **Registrar** cuando la configuración sea correcta. La referencia incluye `CanTouch`, `CanCollide`, `CanQuery` y, para los puntos de aparición, `Enabled`.
3. Después de una modificación, selecciona las mismas instancias y pulsa **Diagnóstico**. En Salida revisa cada propiedad, su valor actual y el valor propuesto. Si se sustituyó una pieza o cambió su padre, la operación se bloquea.
4. Pulsa **Restaurar** solo si quieres aplicar el conjunto de cambios revisado. Una modificación de la selección o de las propiedades observadas exige un diagnóstico nuevo. Guard vuelve a leer los valores y comprueba el resultado. El historial de Studio agrupa la corrección para deshacerla en una sola acción.
5. Pulsa **Olvidar** para descartar la referencia antes de registrar otra. Salir del plugin también la elimina.

Guard deja intactos los scripts, la posición, el tamaño y los demás atributos. Su alcance se limita a la selección. No recorre el mapa ni guarda o publica el lugar. Si cambia una pieza ajena a la selección, Guard carece de una referencia para ella. Si falla una escritura, intenta revertir las que ya hizo y cancelar la operación del historial. Si Salida indica que la reversión quedó sin confirmar, revisa la copia antes de guardarla.

## Prueba en una copia desechable

Registra una pieza y un punto de aparición. Cambia `CanTouch` y `Enabled`, diagnostica y restaura. Comprueba ambos valores, deshaz la corrección y vuelve a diagnosticar. Cambia la selección antes de restaurar y comprueba que la segunda corrección se bloquee. Repite con la simulación activa y verifica que el plugin la rechace.

Lune comprueba las referencias, los límites, el orden de las escrituras y la reversión con objetos de prueba. El informe conserva `studio` en `pending` hasta que compruebes en Studio la barra, las propiedades reales y el historial.
