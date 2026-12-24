# Convenciones
Escribe Luau estricto y comprueba el formato con StyLua. Usa sufijo .server.luau para scripts del servidor, .client.luau para cliente y .luau para módulos. Evita estados mutables compartidos entre jugadores. Inyecta valores no deterministas en el dominio.

En feature_list.json usa identificador entero, external_id visible y un name estable en minúsculas con guiones. En cada especificación usa R1, R2 y sucesivos. El nombre TAP comienza por un código como RUTA-R1 y una descripción. Declara en rbx.json los casos indispensables. Ejecuta los tests desde tests/luau/run.luau con el plan TAP al final. Para varias variantes de un requisito, usa comprobaciones en una misma prueba o códigos distintos en la tabla de trazabilidad.

Ejemplo de mensaje de Git para el equipo

```text
feat(ruta-de-islas): conserva los saltos de la práctica (R1,R2)
```
