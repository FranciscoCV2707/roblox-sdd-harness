---
name: modelos-3d-con-permiso
description: Selecciona objetos 3D con permiso para juegos originales de Roblox. Verifica procedencia, licencia, triángulos y medidas, compara siluetas de modelos autorizados y prepara lotes y kits para Studio. Úsala para escenarios, personajes, vehículos, muebles y créditos.
---

# Modelos 3D con permiso

Antes de pedir un recurso, revisa los objetos visibles del plan, su función, escala y estilo. Reutiliza un mismo árbol, banco o farola con varias posiciones y giros. Reserva las mallas más complejas para objetos importantes. Si falta permiso, diseña una alternativa original con piezas y deja el recurso pendiente. Nunca calques un personaje, marca o modelo ajeno sin autorización.

## Flujo compartido en Herdr

Trabaja desde la raíz del harness. Los cuatro clientes consultan el mismo inventario. Evita que cada uno vuelva a buscar o descargar lo que ya está preparado.

1. Usa `.\Roblox.cmd game models --query "street light"` para buscar en el índice local. Con un plan de la versión 32, `.\Roblox.cmd game models mi-juego` muestra candidatos. Revisa la coincidencia, las dimensiones y la licencia. Un parecido aproximado puede ser un objeto distinto.
2. Si se permite acceder a la red, `.\Roblox.cmd game models mi-juego --prepare` toma el primer candidato de cada objeto y reutiliza la biblioteca. Consulta `ready`, `pending` y `reasons`. Si falta una descarga, conserva los resultados válidos y usa piezas provisionales. No hagas reintentos por cada IA.
3. Sigue `IMPORTAR.md` en el lote. Prueba los GLB en una copia de Studio con **Upload to Roblox** desactivado. Para disponer de IDs persistentes reutiliza recursos autorizados o deja que la persona responsable decida si los sube y a qué propietario. Nunca compres, publiques o subas por tu cuenta.
4. Exporta el grupo de modelos desde Studio como XML `.rbxmx`. Mantén sus alias. Usa `.\Roblox.cmd game models mi-juego --studio .agent-team/modelos32/studio.rbxmx` y conserva la ruta del kit devuelta para revisar el plan. Comprueba el propietario, los IDs de mallas y texturas, el aspecto y los créditos antes de aprobarlo. El nombre, las proporciones y la huella local no demuestran quién creó una malla remota.

## Operaciones locales

Para trabajar con archivos propios o diagnosticar un lote, usa Python 3.10 o posterior. No necesitas claves ni paquetes adicionales. Estos ejemplos de PowerShell se ejecutan desde la raíz del repositorio.

```powershell
$m = ".claude/skills/modelos-3d-con-permiso/scripts/modelos.py"
python $m buscar street light --estilo low-poly --json
python $m registrar farola.glb --como Farola --autor "Nombre del creador" --licencia own --prueba farola.blend
python $m revisar
python $m lote --salida .agent-team/modelos32/lote-manual
python $m kit .agent-team/modelos32/studio.rbxmx --salida .agent-team/modelos32/kit
```

Sustituye cada dato de ejemplo por uno comprobado. Para una carpeta independiente coloca `--carpeta RUTA` antes del subcomando. `lote` y `kit` revisan todas las fichas de esa carpeta. El límite es de 64 alias sin colisiones, cada uno con una letra inicial y hasta 39 letras, números o guiones bajos adicionales. Usa caracteres ASCII. El kit admite hasta 16 MiB de XML.

- Para descargar desde Mint ejecuta `python $m traer mint:IDENTIFICADOR --como Banco` con un identificador obtenido en la búsqueda. No atribuyas la titularidad de un archivo descargado a la persona que lo importó.
- Para comparar dos versiones autorizadas usa `python $m comparar original.glb "plan.json#Farola" --imagen vistas.png`. También puedes comparar dos GLB. La prueba considera frente, lado y planta, con giros de 90 grados. Por defecto exige al menos 0.85 de coincidencia en cada silueta y hasta 5 % de desvío en proporciones. Revisa materiales, escala, colisiones y rendimiento móvil en Studio por separado.
- En proyectos privados conserva los datos locales. `RBX_ASSETS_OFFLINE=1`, `RBX_SKILLS_OFFLINE=1` o `RBX_CONFIDENTIAL=1` bloquean la red. Sin modo privado, `buscar --sketchfab` envía las palabras de búsqueda a Sketchfab. Usa únicamente términos públicos y genéricos. Nunca envíes el plan, una idea privada o nombres de clientes.
- Los modelos y sus comprobantes quedan en `.agent-team/modelos32/library`. Conserva las pruebas y comparte únicamente los créditos y datos públicos necesarios. No muestres recibos ni credenciales en prompts, informes o capturas.

Consulta [fuentes y licencias](references/fuentes-y-licencias.md) antes de registrar un archivo de terceros. Si la prueba falta o el modelo cambió, detén su incorporación e indica qué debe comprobarse. Nunca rellenes `--confirmado-por` en nombre de una persona.
