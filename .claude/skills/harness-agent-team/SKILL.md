---
name: harness-agent-team
description: Build several features at once by sharing them among the coding agents installed on this machine (Claude Code, Codex, OpenCode, Antigravity) with herdr. Checks whether herdr and the agents are installed, gets a one-time human approval of the team, prepares a batch of features that do not step on each other, then runs scripts/agent-team, which gives each feature its own git worktree, has one agent implement it and a different one review it, fixes rejections, and merges locally what passes ./init.sh. Use when the human wants to go faster, work in parallel, use herdr or several agents, when init.sh says several features can be done at once or are ready to share out, or when a running team needs attention.
---

# harness-agent-team

Varias features a la vez, cada una con su agente, sin perder los controles del
harness: spec aprobada por el humano, TDD, revisión independiente y `./init.sh`
en verde antes de integrar. Solo lo usa el **leader**, desde la copia principal.

Todo pasa por `scripts/agent-team`. **No manejes herdr a mano** para esto: no
escribas en los paneles de los agentes ni contestes sus preguntas.

---

## Cuándo compensa

| Situación | Qué hacer |
|---|---|
| 2 o más features que no dependen entre sí ni tocan lo mismo | Equipo |
| Una sola feature, o todas en cadena | El flujo normal de `leader.md`: aquí no se gana nada |
| Proyecto recién empezado, sin estructura | Primero, de una en una, las que crean la base (bootstrap, `sistema-de-diseno`); después, equipo |
| `docs/stack.md` en `migrating` | `propose` pone 1 a la vez: las fases suelen ir en orden. Si el humano ve que hay fases independientes, sube `max_parallel` |
| Varias features `pending` sin spec | `agent-team specs`: se escriben a la vez y el humano las aprueba juntas |

Más agentes no siempre es más rápido: cada feature gasta cuota de las cuentas del
humano y alguien tiene que aprobar las specs. Empieza con 2 o 3 a la vez.

---

## Fase 0 — Qué hay instalado

```bash
bash scripts/agent-team doctor
```

- **`FALTA herdr`**: di para qué sirve y cómo se instala (lo dice la salida).
  Lo instala el humano. Mientras, sigue con el flujo normal.
- **Agente sin sesión o sin integración de herdr**: pide al humano que lo
  resuelva, o seguid con los demás.
- Con un solo agente también funciona: revisa el mismo, en otra sesión. Dilo:
  la revisión es menos independiente.

## Fase 1 — Aprobar el equipo (una vez por proyecto)

```bash
bash scripts/agent-team propose
```

Escribe `.claude/agent-team.md` con los agentes encontrados. Explica en el chat,
en pocas líneas, lo que el humano tiene que decidir:

1. **Qué agentes usar.** Cada uno recibe el código del proyecto y gasta la cuota de
   su cuenta. OpenCode trabaja sin aislamiento ni guardián.
2. **Cuántas features a la vez** (`max_parallel`, 1 si no dice nada).
3. Que **abra una vez cada agente** en la carpeta del proyecto y acepte confiar en
   ella. Si no, el agente se queda esperando esa respuesta al arrancar.

**PARA** hasta que marque la aprobación. No marques tú las casillas. Si no quiere
equipo, `status: off` y `init.sh` deja de sugerirlo.

A partir de aquí no hace falta volver a preguntar: cuando `init.sh` diga que hay
features listas para repartir, pasa a la Fase 3.

## Fase 2 — Preparar la tanda

Lo que más frena a un equipo son las specs sin aprobar. Prepáralas juntas:

1. Elige las `pending` que vayan a la vez. Si una es muy grande, propón partirla en
   features que se puedan probar por separado.
2. Completa en `feature_list.json` (schema en `docs/specs.md`):
   - `files_affected`: carpetas o archivos que tocará. Sin esto, la feature **va
     sola**. Dos que tocan lo mismo no van a la vez.
   - `depends_on`: nombres de las features que tienen que estar `done` antes.
3. Haz commit de `feature_list.json` y reparte la escritura de las specs:

   ```bash
   bash scripts/agent-team specs                # cuáles faltan
   bash scripts/agent-team specs pagos avisos   # esas (o --all)
   ```

   Cada agente escribe la suya en su copia, sin tocar código ni estados, y el script
   la une a tu rama. Las decisiones de negocio quedan en `## Preguntas para el
   humano`, y hay un resumen corto en `progress/spec_<feature>.md`. Con una o dos
   specs basta con lanzar tú los `spec_author`.
4. Léelas antes que el humano: que no se contradigan entre sí ni con
   `docs/product.md`, y que `files_affected` siga siendo verdad.
5. **PARA**: enséñale las preguntas juntas, con tu recomendación. Responde él,
   ajustas las specs y marca las aprobaciones.
6. Pasa las aprobadas a `spec_ready` y haz commit: cada agente trabaja sobre una
   copia sacada del último commit. Compruébalo con `bash scripts/agent-team plan`.

## Fase 3 — En marcha

Lánzalo **en segundo plano** y sigue atendiendo al humano:

```bash
bash scripts/agent-team run
```

Dile cómo verlos (lo dice la primera línea). `run` hace solo este ciclo y va
metiendo features según quedan huecos y se cumplen dependencias:

```
implementa (agente A) → revisa (agente B) → une con la rama principal y prueba → integra
      ▲                      │ rechazada              │ choca o falla ./init.sh
      └──────────────────────┴────────────────────────┘   (hasta 3 correcciones)
```

Mientras esté en marcha **no edites código ni cambies de rama** en la copia
principal. Puedes preparar specs de la siguiente tanda; haz commit de
`feature_list.json` y `STATUS.md` si los tocas, o no podrá integrar.

Al terminar:

| Sale con | Qué significa | Qué haces |
|---|---|---|
| 0 | Todo lo que podía hacerse está integrado | Fase 4 |
| 3 | Algo necesita al humano (línea `✋`) | Explica qué y dónde mirarlo. Cuando lo resuelva, vuelve a ejecutar `run`: sigue donde estaba |

Lo que puede pedir:

- **Pregunta de un agente** (confianza, permisos, sesión): la contesta el humano en
  herdr. Nunca le digas que acepte sin explicarle qué acepta.
- **"No puede seguir"**: lee el motivo. Si falta una decisión o la spec se
  contradice, se corrige la spec, la vuelve a aprobar el humano y se hace commit.
  En su copia: `bash scripts/agent-team stop <feature>` y luego `start <feature>`.
- **3 correcciones sin aprobar**: lee `progress/review_<feature>.md` en su copia y
  propón cómo seguir: spec más clara, partirla, u otro agente
  (`bash scripts/agent-team fix <feature> <agente>`).
- **El reviewer cambió código**: `bash scripts/agent-team review <feature>` para
  que la revise otro. Enseña antes esos cambios al humano.

## Fase 4 — Cierre

Por cada feature integrada, los pasos 14 a 17 de `leader.md`: resumen en
`progress/history.md`, mapas y `./init.sh --harness-only`. El estado `done` y el
conteo de `STATUS.md` ya los puso el script. Después, commit del cierre.

Cuenta al humano qué se integró, quién lo hizo y quién lo revisó, y qué queda. Nada
se ha subido: el `git push` lo decide el humano.

---

## Órdenes sueltas

| Orden | Para qué |
|---|---|
| `status` | Cómo va cada feature |
| `plan` | Qué puede empezar, qué espera y por qué |
| `specs <feature...>` | Escribir a la vez las specs que faltan |
| `stop [feature]` | Parar una (o todas). Su copia y su rama se conservan |
| `cleanup` | Volver a intentar borrar las copias ya integradas que no se pudieron borrar. Nunca fuerza: si tienen algo sin guardar, se quedan |
| `report` | Tiempo, fallos y salida por fase (instalar, integrar), features que instalaron de más y el disco libre más bajo |
| `start`, `review`, `fix`, `integrate` | Los pasos de `run`, uno a uno |

El estado está en `.agent-team/` (fuera de git). Si se apaga el equipo, `run`
retoma donde estaba. Una copia integrada que herdr no pudo borrar no se
pierde de vista: queda en `.agent-team/cleanup/` con el motivo, y `status`,
`./init.sh` y `cleanup` la muestran. Antes de crear una copia se mira el disco
libre (`MIN_FREE_DISK_MIB` en `init.config.sh`, 2048 por defecto, 0 lo
desactiva). Si no llega, la feature espera con ese motivo.

No se lanzan más agentes que núcleos tiene la máquina, ni con menos memoria
libre que `MIN_FREE_RAM_MIB` (1024 por defecto). `MAX_FIX_ROUNDS` (3 por
defecto) es el tope de rondas de corrección por feature. Codex y Antigravity
buscan las skills en `.agents/skills/`: si están en el equipo, ejecuta
`bash scripts/skills-lock sync-clients` (`doctor` lo recuerda).

Si la rama de una feature toca `CRITICAL_PATHS` (o el proyecto tiene
`HARNESS_PROFILE=full`), se integra con el perfil `full` y no la puede revisar
el mismo agente que la implementó: hace falta otro agente o un humano. Si
`./init.sh` falla igual dos veces seguidas al integrar, no se lanza otra ronda
de corrección: la feature queda esperando al humano con el error. Si un agente falla al arrancar sin haber hecho nada (el modelo
no responde, por ejemplo), se vuelve a lanzar solo.

## Límites

- `files_affected` es una previsión. Si dos features acaban tocando lo mismo, se
  resuelve al integrar: la última en llegar corrige el choque y se revisa otra vez.
- Las copias no incluyen `.env` ni otros archivos ignorados por git. `INSTALL_CMD` de
  `init.config.sh` se ejecuta en cada una al crearla.
- Puertos y bases de datos se comparten: cada agente recibe `HARNESS_WORKER` (1, 2,
  3…) para usar los suyos. Si los tests usan un puerto o una base fijos, haz antes
  que dependan de esa variable.
- Se integra en la rama donde estés. Si `main` está protegida, crea antes una rama.
