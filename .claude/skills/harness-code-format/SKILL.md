---
name: harness-code-format
description: Keep every file the agent writes properly formatted. oxfmt formats JS/TS, JSON, CSS, HTML, Vue, YAML, TOML and Markdown; each other language uses its official formatter (ruff, gofmt, rustfmt, shfmt, clang-format…); languages without one are formatted by hand following these rules. Use when setting up formatting for a stack, when the format hook reports a missing formatter or a syntax error, before handing off a feature, and whenever writing code in a language with no formatter.
---

# harness-code-format

El código que escribe el agente debe quedar con formato, no amontonado. Hay
tres niveles, de más a menos fiable:

| Nivel | Lenguajes | Quién da el formato |
|---|---|---|
| 1. oxfmt | JS, TS, JSX, TSX, JSON, CSS, SCSS, Less, HTML, Vue, Svelte, Astro, GraphQL, YAML, TOML, Markdown, MDX | [oxfmt](https://oxc.rs/docs/guide/usage/formatter.html) (Oxc) |
| 2. Formateador oficial del lenguaje | Python (ruff o black), Go (gofmt), Rust (rustfmt), Shell (shfmt), C y C++ (clang-format), Java (google-java-format), Kotlin (ktfmt), Dart, Swift, Elixir, Terraform, Lua (stylua), Zig, PHP (pint), Ruby (rubocop, solo Layout), C# (csharpier) | La herramienta, si está instalada |
| 3. El agente | SQL, R, Scala, Haskell, XML, Dockerfile, Makefile… y cualquier lenguaje cuyo formateador aún no esté instalado | Tú, con las reglas de §4 |

Todo pasa por `bash scripts/format`. El hook `.claude/hooks/format` lo ejecuta
solo después de cada Edit o Write: no hace falta llamarlo a mano para lo que
editas con esas herramientas.

---

## 1. Reglas

1. **El formateador manda.** En los lenguajes que cubre, no formatees a mano
   ni pases otro formateador encima (nada de Prettier además de oxfmt), y no
   deshagas lo que hizo. Algunas salidas de oxfmt difieren de Prettier a
   propósito ([divergencias conocidas](https://oxc.rs/docs/guide/usage/formatter.html)).
2. **Opciones en el archivo de configuración, nunca como parámetros:**
   `.oxfmtrc.json`, `pyproject.toml` (`[tool.ruff.format]`), `rustfmt.toml`,
   `.clang-format`… oxfmt no acepta parámetros como `--no-semi` y no lee `.prettierrc`.
3. **Después de un Edit o Write, el archivo puede haber cambiado** porque el
   hook le dio formato. Si vas a editarlo otra vez, vuelve a leerlo.
4. **Si el hook avisa de un error de sintaxis**, corrígelo antes de seguir: el
   formateador no pudo leer el archivo.
5. **Escribe ya con una instrucción por línea.** oxfmt, ruff, rustfmt o
   clang-format rehacen los saltos de línea, pero shfmt, gofmt o rubocop
   (Layout) respetan los tuyos: solo arreglan espacios y sangría, y un
   `for …; do if …; fi; done` en una línea seguirá en una línea.
6. **Archivos creados con Bash** (`cat > archivo`, generadores, scripts) no
   pasan por el hook: ejecuta `bash scripts/format <archivos>` después.
7. **Antes de entregar una feature**: `bash scripts/format --check <archivos
   que tocaste>` sin cambios pendientes (checkpoint C10).
8. **No mezcles un formateo masivo con la lógica de una feature.** Si hay que
   formatear código viejo, va en un commit aparte (`style: format`).
9. **Los archivos del harness no se formatean** (`AGENTS.md`, `docs/`,
   `specs/`, `progress/`, `.claude/`, `feature_list.json`…): `scripts/format`
   y `.oxfmtrc.json` los excluyen. Si los cambiara, `apply-template.sh
   --upgrade` los vería como modificados por el proyecto.

---

## 2. Poner en marcha el formato de un stack

Se decide junto con el stack (`docs/stack.md` §5, fila "Lint y formato").
Para instalar lo que falta: `bash scripts/setup-tools --install <herramienta>`
(ver §3). Anota en `docs/stack.md` el formateador elegido.

### JS/TS y web: oxfmt

```bash
pnpm add -D --save-exact oxfmt
```

En `package.json`:

```json
{ "scripts": { "fmt": "oxfmt", "fmt:check": "oxfmt --check" } }
```

- La configuración es `.oxfmtrc.json`, que el harness ya trae con sus
  exclusiones. Ancho de línea por defecto: 100. Para cambiar opciones, añádelas
  ahí (`printWidth`, `singleQuote`, `semi`…). `.editorconfig` también cuenta.
  Ambos son del proyecto: `apply-template.sh --upgrade` no los vuelve a tocar.
- **Si el proyecto ya tenía su `.oxfmtrc.json`**, el harness no lo reemplaza:
  copia en él los `ignorePatterns` de la plantilla (`.claude/**`, `docs/**`,
  `specs/**`, `progress/**`, `AGENTS.md`…). `scripts/format` ya excluye esos
  archivos por su cuenta, pero `pnpm fmt` (oxfmt sin argumentos) no.
- Ordena los campos de `package.json` por defecto. Si no lo quieres:
  `"sortPackageJson": false`. Ordenar imports o clases de Tailwind es opcional
  (`sortImports`, `sortTailwindcss`).
- **Si el proyecto usa Prettier o Biome:** `pnpm exec oxfmt --migrate prettier`
  (o `biome`), revisa la configuración generada y quita el formateador
  anterior. Un solo formateador por lenguaje.
- En el editor: extensión de Oxc o `oxfmt --lsp`, para formatear al guardar.
- Svelte y Astro necesitan además los paquetes `svelte` o `@astrojs/compiler-rs`
  y activar su opción en la configuración.

### Otros lenguajes

| Lenguaje | Formateador | Instalación | Configuración |
|---|---|---|---|
| Python | ruff (o black) | `uv add --dev ruff` | `pyproject.toml` `[tool.ruff]` |
| Go | gofmt | viene con Go | ninguna |
| Rust | rustfmt | `rustup component add rustfmt` | `rustfmt.toml` |
| Shell | shfmt | `brew install shfmt` o `apt install shfmt` | `.editorconfig` |
| C y C++ | clang-format | `apt install clang-format` o `brew install clang-format` | `.clang-format` |
| Java | google-java-format | `brew install google-java-format` | ninguna |
| Kotlin | ktfmt | `brew install ktfmt` | ninguna |
| Dart | dart format | viene con el SDK | `analysis_options.yaml` |
| Swift | swift-format | viene con Swift 6 | `.swift-format` |
| Elixir | mix format | viene con Elixir | `.formatter.exs` |
| Terraform | terraform fmt | viene con Terraform | ninguna |
| Lua | stylua | `brew install stylua` | `stylua.toml` |
| Zig | zig fmt | viene con Zig | ninguna |
| PHP | pint | `composer require --dev laravel/pint` | `pint.json` |
| Ruby | rubocop (Layout) | `bundle add rubocop --group development` | `.rubocop.yml` |
| C# | csharpier | `dotnet tool install csharpier` | `.csharpierrc` |

`bash scripts/format --tools` muestra cuáles están instalados y
`bash scripts/setup-tools` qué falta en este proyecto y cómo instalarlo.

### Activar la comprobación

1. Formatea el proyecto una vez y haz un commit aparte: `bash scripts/format`.
2. En `init.config.sh`: `FORMAT_CMD="bash scripts/format --check"`. Desde ese
   momento `./init.sh` y el CI fallan si queda código sin formato.
3. En `.github/workflows/harness.yml`, instala los formateadores que no vengan
   con las dependencias del proyecto (oxfmt sí viene con `pnpm install`).
   Si un formateador falta, `scripts/format` lo avisa pero no falla.
4. Para excluir rutas propias (código generado, vendorizado): `FORMAT_EXCLUDE`
   en `init.config.sh`, y lo mismo en `ignorePatterns` de `.oxfmtrc.json`.

---

## 3. Cuando el hook avisa

| Aviso | Qué hacer |
|---|---|
| "No hay formateador instalado para X" | Instálalo con `bash scripts/setup-tools --install <herramienta>` (el aviso trae el comando) y vuelve a formatear con `bash scripts/format <archivo>`. Si no se puede instalar, formatea tú (§4) y díselo al humano. |
| "X no tiene formateador automático" | Formatea tú (§4). Si el proyecto usa mucho ese lenguaje, propón un formateador de la tabla de §4.3. |
| "… no pudo formatear …" | Error de sintaxis u otro fallo del formateador: corrige el archivo con la salida que acompaña al aviso. |
| "El proyecto no usa Node…" | Markdown, YAML o JSON en un proyecto sin `package.json`: formatea tú (§4). No crees un `package.json` solo para oxfmt. |

### Instalar con `scripts/setup-tools`

- Lo que va al proyecto o a tu usuario (`pnpm add -D`, `uv add --dev`,
  `uv tool install`, `rustup component add`) se instala sin más.
- Lo que va al sistema (apt, dnf, pacman, brew, winget) puede pedir permisos
  de administrador. **El sistema se los pide al humano**: en Linux sale una
  ventana de contraseña, en macOS la de macOS y en Windows la de "¿Permitir
  cambios?". Ejecútalo con un timeout largo (10 minutos), avisa al humano en
  el chat de que va a salir esa ventana, y no pidas nunca la contraseña en el
  chat ni uses `sudo` directamente.
- Si no hay forma de pedirla (sin escritorio), `setup-tools` da el comando
  exacto: pásaselo al humano para que lo ejecute con `! sudo …` en Claude Code.
- Anota lo instalado en `progress/current.md`. Si cambió `package.json` o
  `pyproject.toml`, el manifiesto y el lockfile van en un commit aparte
  (`chore: add oxfmt`).

---

## 4. Formatear a mano (lenguajes sin formateador)

### 4.1 Reglas generales

1. **Consistencia con el archivo y el proyecto**: si el código existente sigue
   un estilo, mantenlo aunque no sea el tuyo.
2. **Guía de estilo oficial del lenguaje** (§4.2) cuando el archivo es nuevo.
3. **`.editorconfig`**: indentación (espacios o tabuladores y cuántos), salto
   de línea final y sin espacios al final de las líneas.
4. **Líneas de 100 caracteres como máximo.** Parte las expresiones largas por
   operadores o argumentos, con una sangría más.
5. **Una instrucción por línea.** Nada de encadenar sentencias con `;` en la
   misma línea ni de meter un bloque entero en una sola.
6. **Bloques separados**: una línea en blanco entre funciones, clases y
   secciones lógicas; nunca más de una seguida.
7. **Indentación por nivel de anidamiento**, sin mezclar tabuladores y espacios.
8. **Imports o includes al principio**, agrupados (estándar, terceros,
   propios) y en orden alfabético dentro de cada grupo.
9. **Espacios alrededor de operadores** y tras comas; ninguno dentro de
   paréntesis.
10. **Sin código comentado ni restos de depuración.**

### 4.2 Por lenguaje

| Lenguaje | Guía | Puntos clave |
|---|---|---|
| SQL | Simon Holywell, *SQL Style Guide* | Palabras clave en MAYÚSCULAS; una cláusula por línea (`SELECT`, `FROM`, `JOIN`, `WHERE`, `GROUP BY`, `ORDER BY`); columnas una por línea si son más de tres; `JOIN … ON` en su propia línea; 4 espacios |
| R | tidyverse style guide | `<-` para asignar; `snake_case`; espacios alrededor de operadores; 2 espacios; pipes (`|>`) al final de la línea, uno por paso |
| Scala | scalafmt (valores por defecto) | 2 espacios; llaves en la misma línea; un parámetro por línea si no caben |
| Haskell | ormolu | 2 espacios; `where` en su propia línea; imports ordenados |
| XML | — | 2 espacios por nivel; un elemento por línea; atributos en línea mientras quepan |
| Dockerfile | Docker best practices | Una instrucción por línea en MAYÚSCULAS; `RUN` largos partidos con `\` y `&&` al principio de cada línea |
| Makefile | GNU make | Recetas con tabulador; una línea en blanco entre reglas; `.PHONY` junto a su regla |
| Otros | La guía oficial del lenguaje | Si no hay, las reglas generales |

### 4.3 Formateadores que puedes proponer

Si el proyecto usa mucho uno de estos lenguajes, propón su formateador al
humano. Si lo aprueba, se añade a `scripts/format`: una línea en `tools_for` y
otra en `run_tool`.

| Lenguaje | Formateador |
|---|---|
| SQL | sqlfluff (`sqlfluff fix`, pide el dialecto) |
| R | styler |
| Scala | scalafmt |
| Haskell | ormolu o fourmolu |
| OCaml | ocamlformat |
| XML | `xmllint --format` |
| Protocol Buffers | `buf format` |
| Solidity | `forge fmt` |
| Nix | nixfmt |
