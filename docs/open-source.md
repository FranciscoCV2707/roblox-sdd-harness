# Selección de dependencias para Roblox

El catálogo y el selector proceden del complemento aportado [Roblox OSS Selector](../tools/oss/LICENSE). El archivo [sources.lock.json](../tools/oss/sources.lock.json) fija 20 revisiones y las huellas de los avisos originales. Incluye 18 licencias raíz MIT y 2 MPL-2.0. Ocho revisiones contienen metadatos de paquete Wally en la raíz.

```powershell
.\Roblox.cmd oss --audit
.\Roblox.cmd oss --query "tycoon colocar racks en parcelas" --brief
.\Roblox.cmd oss --design examples/production/bosque.json --tipo juego --solo-mit --json
.\Roblox.cmd oss --query "ZonePlus patrulla" --bundle
```

La búsqueda local entiende JSON, Markdown y planes SDD. El resumen entrega hasta tres resultados. Con `--tipo guía` puedes localizar paquetes de instrucciones para revisarlos aparte. No se interpretan instrucciones de terceros.

`--bundle` copia los avisos seleccionados y una ficha de evaluación a build/oss. Si hay módulos de juego con manifiesto compartido, crea una propuesta wally.toml con versiones exactas. Repite la orden para comprobar la integridad del paquete. Revisar el aviso raíz no acredita los recursos, los paquetes publicados en un registro ni sus dependencias transitivas. El selector no descarga ni ejecuta código remoto, no instala Wally y nunca añade estas propuestas a una venta.

Antes de incorporar un paquete, compara su contenido y versión con la revisión, revisa sus dependencias, conserva sus avisos y comprueba las condiciones aplicables a los archivos y activos concretos. Para cada cambio ensaya la prueba indicada en candidates.json dentro de una copia. Ninguna propuesta es una autorización comercial.
