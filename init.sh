#!/usr/bin/env bash
# init.sh — Verificación e inicialización del proyecto (stack-agnóstico)
# Debe terminar con exit code 0 para que el harness esté en estado válido.
set -e

harness_only=false
if [ "$#" -gt 0 ]; then
  if [ "$#" -ne 1 ] || [ "$1" != "--harness-only" ]; then
    echo "Uso: $0 [--harness-only]" >&2
    exit 2
  fi
  harness_only=true
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# En la terminal de un agente el supervisor recibe la política del coordinador.
if [ -n "${HARNESS_WORKER:-}" ] && [ -n "${HARNESS_RUN_DIR:-}" ] &&
   [ -n "${HARNESS_GUARD_MIN:-}" ] && [ "${HARNESS_SUPERVISED:-0}" != 1 ]; then
  exec python3 -I lib/harness/supervisor.py bash "$SCRIPT_DIR/init.sh" "$@"
fi

# El perfil puede llegar del entorno (agent-team lo sube a full si un cambio
# toca CRITICAL_PATHS): se guarda antes de cargar la configuración
PROFILE_FROM_ENV="${HARNESS_PROFILE:-}"

# shellcheck source=./init.config.sh
source ./init.config.sh
export TEST_REPORT_MAX_KIB
source ./scripts/worker-runtime

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ok()   { echo -e "${GREEN}✅ $1${NC}"; }
warn() { echo -e "${YELLOW}⚠️  $1${NC}"; }
fail() { echo -e "${RED}❌ $1${NC}"; exit 1; }

# Controles que el humano exige (REQUIRED_CHECKS en init.config.sh). Sin la
# variable, un comando vacío solo avisa, como siempre; con ella, saltarse uno
# exigido hace fallar init.sh. Los saltados se resumen al final: un verde sin
# tests no acredita pruebas.
REQUIRED_CHECKS="${REQUIRED_CHECKS:-}"
REQUIRED_CHECKS="${REQUIRED_CHECKS//[[:space:]]/ }"
EXTERNAL_INPUT_CHECKS="${EXTERNAL_INPUT_CHECKS:-}"
EXTERNAL_INPUT_CHECKS="${EXTERNAL_INPUT_CHECKS//[[:space:]]/ }"
SKIPPED_CHECKS=""

# Perfil (HARNESS_PROFILE en init.config.sh): lite, standard o full. Cada uno
# exige un mínimo de controles, que se suma a REQUIRED_CHECKS. Entre el del
# proyecto y el del entorno gana el más exigente. Vacío = como siempre.
EFFECTIVE_PROFILE="$(strictest_profile "${HARNESS_PROFILE:-}" "$PROFILE_FROM_ENV")" || exit 1
case "$EFFECTIVE_PROFILE" in
  lite) PROFILE_CHECKS="test" ;;
  standard) PROFILE_CHECKS="build test" ;;
  full) PROFILE_CHECKS="build test lint typecheck format audit" ;;
  *) PROFILE_CHECKS="" ;;
esac
for check in $PROFILE_CHECKS; do
  case " $REQUIRED_CHECKS " in *" $check "*) ;; *) REQUIRED_CHECKS="${REQUIRED_CHECKS:+$REQUIRED_CHECKS }$check" ;; esac
done

for check in $REQUIRED_CHECKS; do
  case "$check" in
    install|build|test|lint|typecheck|format|audit) ;;
    *) fail "REQUIRED_CHECKS en init.config.sh: '${check}' no existe (usa install build test lint typecheck format audit)" ;;
  esac
done
for check in $EXTERNAL_INPUT_CHECKS; do
  case "$check" in
    build|test|lint|typecheck) ;;
    *) fail "EXTERNAL_INPUT_CHECKS en init.config.sh: '$check' no admite recibos" ;;
  esac
done
for check in ${RESULT_CACHE:-}; do
  case "$check" in
    build|test|lint|typecheck) ;;
    *) fail "RESULT_CACHE en init.config.sh: '${check}' no se puede guardar (usa build test lint typecheck)" ;;
  esac
done
# Con HARNESS_COMPACT=1 (lo usan agent-team y los agentes), la salida de cada
# comando va a .harness-logs/<paso>.log y aquí solo se resume: menos texto para
# el modelo, el mismo resultado. Si falla, muestra las líneas de error y el final.
# Tapa lo que parece un secreto antes de enseñarlo (el resumen lo lee un
# modelo). El registro acotado se queda en local, fuera de git. Sin la opción I de
# GNU sed, para que funcione igual en macOS.
redact() {
  sed -E \
    -e 's/(([Aa][Pp][Ii][_-]?)?[Kk][Ee][Yy]|[Tt][Oo][Kk][Ee][Nn]|[Ss][Ee][Cc][Rr][Ee][Tt]|[Pp][Aa][Ss][Ss]([Ww][Oo][Rr][Dd])?)([^A-Za-z0-9[:space:]]{0,3}[[:space:]]*[:=][[:space:]]*["'"'"']?)[^[:space:]"'"'"',;]+/\1\4[oculto]/g' \
    -e 's/([Bb]earer[[:space:]]+)[A-Za-z0-9._~+\/-]{8,}=*/\1[oculto]/g' \
    -e 's/(sk-|sk_live_|ghp_|gho_|ghs_|github_pat_|glpat-|xox[abprs]-|AKIA|AIza)[A-Za-z0-9_-]{8,}/\1[oculto]/g' \
    -e 's#(://[^/:@[:space:]]+:)[^@[:space:]]+@#\1[oculto]@#g'
}

# Recibos (RESULT_CACHE en init.config.sh): si un paso ya pasó con el mismo
# código (lo versionado, lo cambiado y lo nuevo sin ignorar), el mismo comando
# y el mismo perfil, no se repite. Nunca en CI, ni con perfil full, ni con
# HARNESS_FRESH=1 (lo pone agent-team al integrar y al revisor), ni fuera de git.
receipt_key() ( # paso comando
  set -o pipefail
  local file hash
  {
    printf 'v4:%s\0%s\0%s\0%s\0%s\0' "$1" "$2" "${EFFECTIVE_PROFILE:-}" "$REQUIRED_CHECKS" "${TEST_REPORT_FORMAT:-tap}"
    git rev-parse --verify 'HEAD^{tree}' || exit 1
    git diff --no-ext-diff --no-textconv HEAD --binary -- || exit 1
    git ls-files -o --exclude-standard -z |
      while IFS= read -r -d '' file; do
        [ -f "$file" ] && [ ! -L "$file" ] || exit 1
        hash="$(git hash-object --no-filters -- "$file")" || exit 1
        printf '%s\0%s\0' "$file" "$hash"
      done || exit 1
  } | git hash-object --stdin
)

run_step() { # paso comando
  local key="" tmp receipt=".harness-logs/recibos/$1"
  case " ${RESULT_CACHE:-} " in
    *" $1 "*)
      if [[ " $EXTERNAL_INPUT_CHECKS " != *" $1 "* ]] && [ -z "${CI:-}" ] &&
        [ "${HARNESS_FRESH:-0}" != 1 ] && [ "${EFFECTIVE_PROFILE:-}" != full ] &&
        git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        key="$(receipt_key "$1" "$2" 2>/dev/null)" || key=""
        if [ -n "$key" ] && [ -f "$receipt" ] && [ "$(cat "$receipt")" = "$key" ]; then
          if [ "${HARNESS_BRIEF:-0}" = 1 ]; then
            printf 'HARNESS_RECEIPT %s\n' "$1"
          fi
          echo "  $1: el mismo código, comando y perfil ya pasaron (recibo ${receipt}); no se repite. HARNESS_FRESH=1 lo repite"
          return 0
        fi
      fi
      ;;
  esac
  # Sin "||": dentro de él bash ignoraría set -e y un fallo a mitad del
  # comando no pararía. Si falla, init.sh termina aquí, como antes
  rm -f "$receipt"
  if [ "$1" = test ] && [[ " $REQUIRED_CHECKS " = *" test "* ]]; then
    run_required_tests "$2"
  else
    run_step_now "$1" "$2"
  fi
  local after
  if [ -n "$key" ] && after="$(receipt_key "$1" "$2" 2>/dev/null)" && [ "$after" = "$key" ]; then
    mkdir -p .harness-logs/recibos
    [ -f .harness-logs/.gitignore ] || printf '*\n' >.harness-logs/.gitignore
    tmp="$(mktemp "$receipt.XXXXXX")"
    printf '%s\n' "$key" >"$tmp"
    mv -f "$tmp" "$receipt"
  fi
}

# Un archivo nuevo por ejecución. Se comprueba el detalle de los casos.
run_required_tests() (
  local report count
  report="$(mktemp -d "${TMPDIR:-/tmp}/harness-tests.XXXXXX")"
  trap 'rm -rf "$report"' EXIT
  export HARNESS_TEST_REPORT="$report/results"
  (run_step_now test "$1")
  count="$(bash scripts/validate-test-report "${TEST_REPORT_FORMAT:-tap}" "$HARNESS_TEST_REPORT")" ||
    fail "Faltan pruebas acreditadas. Revisa HARNESS_TEST_REPORT y TEST_REPORT_FORMAT en docs/verification.md"
  echo "  Pruebas acreditadas: $count"
)

record_worker_log() {
  [ -n "${HARNESS_OUTPUT_MANIFEST:-}" ] || return 0
  local hash
  hash="$(git hash-object --no-filters -- "$1")"
  printf '%s\t%s\n' "$hash" "$1" >>"$HARNESS_OUTPUT_MANIFEST"
}

step_hint() {
  case "$1" in
    format) echo "Hay código sin formato. Ejecuta: bash scripts/format (skill harness-code-format)" >&2 ;;
    audit) echo "Vulnerabilidades en dependencias sin aceptar. Usa la skill security-vuln-patch para triarlas y parchearlas" >&2 ;;
  esac
}

# Resumen de un paso fallido: primero la causa que informa el propio adaptador
# (límite superado, informe descartado, pausa por recursos), después otras
# líneas de error y al final la cola del registro, sin repetir líneas. No
# cuentan como error los resúmenes positivos (test result: ok, «0 failed»).
failure_summary() { # registro líneas_finales
  awk -v keep="$2" "$(failure_filter)"'
    {
      # La cola es circular. Cada categoría solo necesita sus primeras
      # ocho líneas distintas, incluso si el registro contiene millones.
      $0 = plain($0)
      tail[NR % keep] = $0
      if (causes == 8 || $0 == previous || $0 in seen) next
      previous = $0
      if ($0 ~ /se superó [A-Z_]+|Informe (descartado|inválido)|Pausa por recursos|panicked at|command not found|Traceback \(most recent call last\)/) {
        cause[++causes] = NR
      } else if (others < 8 && !quiet($0) && failing($0)) {
        other[++others] = NR
      } else next
      text[NR] = $0
      seen[$0] = 1
    }
    END {
      first = NR - keep + 1
      for (i = 1; i <= causes; i++) {
        n = cause[i]
        printf "E    %d:%s\n", n, text[n]; printed[n] = 1
      }
      for (i = 1; i <= others && i + causes <= 8; i++) {
        n = other[i]
        if (n >= first) break
        printf "E    %d:%s\n", n, text[n]
      }
      for (n = (first > 1 ? first : 1); n <= NR; n++) {
        if (!printed[n]) printf "T    %s\n", tail[n % keep]
      }
    }
  ' "$1"
}

run_step_now() { # paso comando
  local log status codes
  if [ "${HARNESS_COMPACT:-0}" != 1 ]; then
    set +e
    (set -e; worker_limits; eval "$2") 2>&1
    status=$?
    set -e
    if [ "$status" -ne 0 ]; then step_hint "$1"; fi
    return "$status"
  fi
  mkdir -p .harness-logs
  if [ ! -f .harness-logs/.gitignore ]; then
    printf '*\n' >.harness-logs/.gitignore
    record_worker_log .harness-logs/.gitignore
  fi
  log=".harness-logs/$1.log"
  set +e
  (set -e; worker_limits; eval "$2") </dev/null 2>&1 | bounded_log "$log"
  codes=("${PIPESTATUS[@]}")
  status="${codes[0]}"
  set -e
  [ "${codes[1]}" = 0 ] || fail "No se pudo guardar $log"
  if [ "$(wc -c <"$log")" -ge "$((${LOG_MAX_KIB:-4096} * 1024))" ]; then
    warn "$log alcanzó el límite. Solo se conserva el final"
  fi
  record_worker_log "$log"
  if [ "$status" -ne 0 ]; then
    local summary errors heading
    summary="$(failure_summary "$log" 15 | cut -c1-245 | redact)" || summary=""
    errors="$(sed -n 's/^E//p' <<<"$summary")"
    heading="  $1 falló (exit ${status}, $(wc -l <"$log" | tr -d ' ') líneas)."
    if [ -n "$errors" ]; then
      echo "$heading Líneas con error:"
      printf '%s\n' "$errors"
    else
      echo "$heading"
    fi
    echo "  Final de la salida:"
    sed -n 's/^T//p' <<<"$summary"
    echo "  Registro local: ${log}"
    step_hint "$1"
    return "$status"
  fi
  echo "  ($(wc -l <"$log" | tr -d ' ') líneas de salida en ${log})"
}

skip_check() { # control mensaje
  case " $PROFILE_CHECKS " in
    *" $1 "*) fail "$2, pero el perfil ${EFFECTIVE_PROFILE} lo exige$([ "$EFFECTIVE_PROFILE" = "${HARNESS_PROFILE:-}" ] || printf ' (este cambio toca rutas críticas, CRITICAL_PATHS)'). Rellena el comando en init.config.sh" ;;
  esac
  case " $REQUIRED_CHECKS " in
    *" $1 "*) fail "$2, pero REQUIRED_CHECKS en init.config.sh lo exige. Rellena el comando o, si es decisión del humano, quítalo de REQUIRED_CHECKS" ;;
  esac
  SKIPPED_CHECKS="${SKIPPED_CHECKS:+$SKIPPED_CHECKS, }$1"
  warn "$2"
}

echo ""
echo "══════════════════════════════════════════"
echo "  INIT — ${PROJECT_NAME} (Harness SDD)"
echo "══════════════════════════════════════════"
echo ""

# ── 1. ENTORNO ──────────────────────────────
echo "→ Verificando entorno..."

for tool in "${REQUIRED_TOOLS[@]}"; do
  command -v "$tool" > /dev/null 2>&1 ||
    fail "${tool} no encontrado. Cómo instalarlo: bash scripts/setup-tools (o bash scripts/setup-tools --install ${tool})"
  ok "${tool} disponible ($(command -v "$tool"))"
done

# ── 2. VARIABLES DE ENTORNO ─────────────────
echo ""
echo "→ Verificando variables de entorno..."

if [ "${#REQUIRED_ENV_VARS[@]}" -eq 0 ]; then
  warn "Sin variables de entorno requeridas configuradas en init.config.sh"
else
  if [ ! -f .env ]; then
    if [ -f .env.example ]; then
      warn ".env no encontrado. Copiando desde .env.example..."
      cp .env.example .env
      warn "Edita .env con tus credenciales antes de continuar"
    else
      fail ".env no encontrado y no existe .env.example"
    fi
  else
    ok ".env encontrado"
  fi

  check_env() {
    local var=$1
    if grep -q "^${var}=" .env 2>/dev/null; then
      ok "  ${var} definida"
    else
      warn "  ${var} no definida en .env (puede causar errores en runtime)"
    fi
  }

  for var in "${REQUIRED_ENV_VARS[@]}"; do
    check_env "$var"
  done
fi

# ── 3. DEPENDENCIAS ─────────────────────────
if [ "$harness_only" = false ]; then
  echo ""
  echo "→ Instalando dependencias..."
  if [ -n "$INSTALL_CMD" ]; then
    step_start=$SECONDS
    run_step install "$INSTALL_CMD"
    ok "Dependencias instaladas ($((SECONDS - step_start)) s)"
  else
    skip_check install "INSTALL_CMD vacío en init.config.sh — se salta instalación"
  fi
fi

# ── 4. HARNESS — coherencia del arnés ───────
echo ""
echo "→ Verificando coherencia del harness..."

[ -f AGENTS.md ]             || fail "AGENTS.md no encontrado"
[ -f CLAUDE.md ]             || fail "CLAUDE.md no encontrado"
[ -f CHECKPOINTS.md ]        || fail "CHECKPOINTS.md no encontrado"
[ -f STATUS.md ]             || fail "STATUS.md no encontrado"
[ -f feature_list.json ]     || fail "feature_list.json no encontrado"
[ -f init.config.sh ]        || fail "init.config.sh no encontrado"
[ -f scripts/feature-list-query ] || fail "scripts/feature-list-query no encontrado"
[ -f scripts/validate-feature-gates ] || fail "scripts/validate-feature-gates no encontrado"
[ -f scripts/detect-stack ]  || fail "scripts/detect-stack no encontrado"
[ -f scripts/audit-deps ]    || fail "scripts/audit-deps no encontrado"
[ -f scripts/skills-lock ]   || fail "scripts/skills-lock no encontrado"
[ -f scripts/project-maps ]  || fail "scripts/project-maps no encontrado"
[ -f scripts/stack-check ]   || fail "scripts/stack-check no encontrado"
[ -f scripts/format ]        || fail "scripts/format no encontrado"
[ -f scripts/setup-tools ]   || fail "scripts/setup-tools no encontrado"
[ -f .claude/hooks/format ]  || fail ".claude/hooks/format no encontrado (formatea lo que edita el agente; ver skill harness-code-format)"
[ -f .claude/hooks/guard ]   || fail ".claude/hooks/guard no encontrado (guardián de secretos y skills; ver README §Permisos)"
[ -f progress/current.md ]   || fail "progress/current.md no encontrado"
[ -d specs ]                 || fail "specs/ no encontrado"
[ -d specs/_template ]       || fail "specs/_template/ no encontrado"
[ -f specs/_template/requirements.md ] || fail "specs/_template/requirements.md no encontrado"
[ -f specs/_template/design.md ]       || fail "specs/_template/design.md no encontrado"
[ -f specs/_template/tasks.md ]        || fail "specs/_template/tasks.md no encontrado"
[ -f specs/_template/traceability.md ] || fail "specs/_template/traceability.md no encontrado"
[ -f docs/architecture.md ]  || fail "docs/architecture.md no encontrado"
[ -f docs/conventions.md ]   || fail "docs/conventions.md no encontrado"
[ -f docs/verification.md ]  || fail "docs/verification.md no encontrado"
[ -f docs/specs.md ]         || fail "docs/specs.md no encontrado"
[ -f docs/obsidian.md ]      || fail "docs/obsidian.md no encontrado"
[ -f docs/security.md ]      || fail "docs/security.md no encontrado"
[ -f docs/stack.md ]         || fail "docs/stack.md no encontrado"
[ -f docs/product.md ]       || fail "docs/product.md no encontrado"
[ -f docs/visual-direction.md ]        || fail "docs/visual-direction.md no encontrado"

for agent in leader spec_author explorer implementer reviewer; do
  [ -f ".claude/agents/${agent}.md" ] || fail ".claude/agents/${agent}.md no encontrado"
done
ok "Archivos del harness presentes"

# Ningún secreto versionado: un .env o una clave en git es una fuga, aunque
# después se borre del árbol de trabajo (queda en el historial).
if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  # Plantillas sin valores (.env.example, .sample, .template, .dist, .defaults)
  # y claves públicas (*.pub) no son secretos. SECRETS_ALLOW (init.config.sh)
  # admite rutas concretas por convención del framework, p. ej. el .env de Symfony.
  TRACKED_SECRETS=$(git ls-files -- '.env' '.env.*' '*/.env' '*/.env.*' '*.pem' '*.key' '*.p12' '*.pfx' 'id_rsa*' 'id_ed25519*' |
    grep -Ev '\.env\.(example|sample|template|dist|defaults)$|\.pub$' |
    grep -vxF -f <(printf '%s\n' "${SECRETS_ALLOW:-}" | tr ' ' '\n') || true)
  if [ -n "$TRACKED_SECRETS" ]; then
    fail "Secretos versionados en git: $(echo "$TRACKED_SECRETS" | tr '\n' ' ')— quítalos con 'git rm --cached', ROTA las credenciales (siguen en el historial) y confirma que .gitignore los cubre"
  fi
  if [ -f .env ] && ! git check-ignore -q .env; then
    fail ".env existe pero .gitignore no lo ignora. Añade '.env' a .gitignore antes de continuar"
  fi
  ok "Sin secretos versionados"
  # Los hooks de git protegen con cualquier agente; el guardián, solo con Claude Code
  if [ -d .githooks ] && [ "$(git config --get core.hooksPath || true)" != .githooks ]; then
    warn "Hooks de git del harness sin activar (secretos, skills y push forzado con Codex, Gemini u otros): bash scripts/harness hooks"
  fi
fi

# Validar schema y seleccionar automáticamente node o python3 como runtime JSON
FEATURE_QUERY=(bash scripts/feature-list-query)
"${FEATURE_QUERY[@]}" validate ||
  fail "feature_list.json no cumple el schema documentado en docs/specs.md"
ok "feature_list.json válido"

# Verificar cuántas features hay in_progress: una, salvo que el humano permita
# más con MAX_IN_PROGRESS (init.config.sh)
MAX_ACTIVE="${MAX_IN_PROGRESS:-1}"
case "$MAX_ACTIVE" in
  *[!0-9]*|0) fail "MAX_IN_PROGRESS='${MAX_ACTIVE}' en init.config.sh no es un número mayor que 0" ;;
esac
IN_PROGRESS=$("${FEATURE_QUERY[@]}" count in_progress)
IN_PROGRESS_NAMES=$("${FEATURE_QUERY[@]}" active |
  awk -F '|' '$2 == "in_progress" {printf "%s%s", sep, $1; sep = ", "}')

if [ "$IN_PROGRESS" = "0" ]; then
  ok "Sin features en progreso (sesión limpia)"
elif [ "$IN_PROGRESS" = "1" ]; then
  warn "Feature en progreso: ${IN_PROGRESS_NAMES}"
elif [ "$IN_PROGRESS" -le "$MAX_ACTIVE" ]; then
  warn "Features en progreso (${IN_PROGRESS} de ${MAX_ACTIVE} permitidas): ${IN_PROGRESS_NAMES}"
else
  fail "Más de ${MAX_ACTIVE} feature en in_progress (${IN_PROGRESS}): ${IN_PROGRESS_NAMES}. Deja una y devuelve las demás a spec_ready. Si el humano decide llevar varias en paralelo, cada una en su rama y su copia, que suba MAX_IN_PROGRESS en init.config.sh"
fi

# Verificar aprobación de specs listas/activas y trazabilidad de las completadas
while IFS='|' read -r name status; do
  [ -z "$name" ] && continue
  bash scripts/validate-feature-gates "$name" "$status" ||
    fail "Feature '${name}' no supera los gates de aprobación/trazabilidad"
  ok "Feature '${name}' supera los gates para ${status}"
done < <("${FEATURE_QUERY[@]}" active)

# Specs escritas que esperan al humano: la feature sigue en pending hasta que
# las aprueba (docs/specs.md §Estados)
SPECS_WAITING=""
SPECS_APPROVED=""
while IFS='|' read -r name _ status _; do
  if [ "$status" != pending ] || [ ! -f "specs/${name}/requirements.md" ]; then continue; fi
  if bash scripts/validate-feature-gates "$name" spec_ready >/dev/null 2>&1; then
    SPECS_APPROVED="${SPECS_APPROVED:+${SPECS_APPROVED}, }${name}"
  else
    SPECS_WAITING="${SPECS_WAITING:+${SPECS_WAITING}, }${name}"
  fi
done < <("${FEATURE_QUERY[@]}" plan)
[ -z "$SPECS_WAITING" ] ||
  warn "Specs escritas que esperan tu aprobación (specs/<feature>/requirements.md): ${SPECS_WAITING}"
[ -z "$SPECS_APPROVED" ] ||
  warn "Specs ya aprobadas con la feature aún en pending: ${SPECS_APPROVED}. El leader las pasa a spec_ready"

# Verificar que STATUS.md refleja el conteo real de feature_list.json
DONE_COUNT=$("${FEATURE_QUERY[@]}" count "done")
TOTAL=$("${FEATURE_QUERY[@]}" count all)
DECLARED_COUNTS=$(sed -n 's/.*Features completadas\*\*:[[:space:]]*\([0-9][0-9]*\)\/\([0-9][0-9]*\).*/\1\/\2/p' STATUS.md)

if [ -z "$DECLARED_COUNTS" ]; then
  STATUS_SYNC="NO_MATCH"
elif [ "$DECLARED_COUNTS" = "${DONE_COUNT}/${TOTAL}" ]; then
  STATUS_SYNC="OK"
else
  STATUS_SYNC="MISMATCH:${DECLARED_COUNTS} declarado vs ${DONE_COUNT}/${TOTAL} real"
fi

if [ "$STATUS_SYNC" = "OK" ]; then
  ok "STATUS.md sincronizado con feature_list.json"
elif [ "$STATUS_SYNC" = "NO_MATCH" ]; then
  fail "STATUS.md no tiene la línea 'Features completadas: X/Y' en el formato esperado"
else
  fail "STATUS.md desactualizado (${STATUS_SYNC#MISMATCH:})"
fi

# Actualizaciones del harness pendientes de resolver (apply-template.sh --upgrade)
PENDING_UPGRADES=$(find . -name node_modules -prune -o -name .git -prune -o -name '*.harness-new' -print | sed 's|^\./||')
if [ -n "$PENDING_UPGRADES" ]; then
  warn "Conflictos de actualización del harness sin resolver: $(echo "$PENDING_UPGRADES" | tr '\n' ' ')"
fi

# Copiar una propuesta sin quitar las marcas deja instrucciones contradictorias.
if [ -f AGENTS.md ] && grep -q '^<<<<<<< ' AGENTS.md && grep -q '^>>>>>>> ' AGENTS.md; then
  fail "AGENTS.md contiene marcas de conflicto. Integra las reglas locales y las de la plantilla."
fi

# Riesgos de seguridad aceptados con fecha de revisión vencida
TODAY=$(date +%Y-%m-%d)
EXPIRED_RISKS=$(grep -oE 'revisar:[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2}' docs/security.md |
  sed -E 's/revisar:[[:space:]]*//' | awk -v today="$TODAY" '$0 < today' | wc -l | tr -d ' ')
if [ "$EXPIRED_RISKS" -gt 0 ]; then
  if [ "$harness_only" = true ]; then
    warn "${EXPIRED_RISKS} riesgo(s) aceptado(s) con revisión vencida en docs/security.md"
  else
    fail "${EXPIRED_RISKS} riesgo(s) aceptado(s) con revisión vencida en docs/security.md. Revísalos (renovar con nueva fecha, parchear o quitar) antes de entregar"
  fi
else
  ok "Sin riesgos aceptados vencidos"
fi

# Toda skill instalada está registrada y las de terceros no cambiaron desde su revisión
bash scripts/skills-lock verify ||
  fail "Skills sin registrar o modificadas desde su revisión (ver .claude/skills/skills.lock)"
# Si el proyecto copia sus skills para Codex, Gemini y Antigravity, que esas
# copias no se queden atrás
if [ -f .agents/skills/.harness-copias ]; then
  bash scripts/skills-lock sync-clients --check ||
    fail "Las skills de .agents/skills/ no están al día con .claude/skills/ (bash scripts/skills-lock sync-clients)"
fi

# Herramientas que faltan (scripts/setup-tools): el sandbox de Claude Code
# (settings.json lo activa, pero sin bubblewrap y socat Claude Code arranca
# igual, sin aislamiento y sin avisar), el gestor de paquetes y los
# formateadores del proyecto. Solo avisa: instalar es bash scripts/setup-tools --install
while IFS= read -r line; do
  case "$line" in
    "OK "*) ok "${line#OK }" ;;
    "AVISO "*) warn "${line#AVISO }" ;;
  esac
done < <(bash scripts/setup-tools --summary 2>/dev/null || true)

# Producto (docs/product.md) y, más abajo, dirección visual
# (docs/visual-direction.md). Sin ellos las features y la interfaz salen
# genéricas; los define la skill harness-product-design con el humano.

# Valor de una clave del frontmatter. Tolera CRLF, BOM, comillas, espacios
# finales y comentarios "# …".
frontmatter_value() {
  LC_ALL=C awk -v key="$2" '
    { sub(/\r$/, "") }
    NR == 1 { sub(/^\357\273\277/, "") }
    NR == 1 && /^---[[:space:]]*$/ { fm = 1; next }
    fm && /^---[[:space:]]*$/ { exit }
    fm && index($0, key ":") == 1 {
      sub(/^[^:]*:[[:space:]]*/, "")
      sub(/[[:space:]]*#.*/, "")
      sub(/[[:space:]]+$/, "")
      if ($0 ~ /^".*"$/ || $0 ~ /^\047.*\047$/) $0 = substr($0, 2, length($0) - 2)
      print
      exit
    }
  ' "$1"
}
HUMAN_APPROVAL='^[[:space:]]*-[[:space:]]*\[[xX]\][[:space:]]+Aprobado por humano[[:space:]]+\(fecha:[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2}\)'
# approved, skipped y not-applicable los decide un humano: exigen su casilla.
require_human_approval() {
  grep -Eq "$HUMAN_APPROVAL" "$1" ||
    fail "$1 tiene status: $2 pero falta la aprobación humana marcada con fecha AAAA-MM-DD (solo el humano marca esa casilla)"
}

if [ "$(frontmatter_value docs/product.md harness)" != "product" ]; then
  PRODUCT_STATUS="foreign"
  warn "docs/product.md no es el del harness (falta 'harness: product' en su frontmatter). Si es un documento tuyo, renómbralo y vuelve a aplicar la plantilla"
else
  PRODUCT_STATUS=$(frontmatter_value docs/product.md status)
  case "$PRODUCT_STATUS" in
    approved)
      require_human_approval docs/product.md approved
      ok "Producto definido (docs/product.md)"
      ;;
    skipped)
      require_human_approval docs/product.md skipped
      ok "Producto sin definir por decisión humana (docs/product.md: skipped)"
      ;;
    proposed) warn "Propuesta de producto esperando aprobación humana en docs/product.md" ;;
    pending|"")
      warn "Producto sin definir: pide al leader la skill harness-product-design para que las features no salgan genéricas (o marca status: skipped en docs/product.md, con tu aprobación)"
      ;;
    *) fail "docs/product.md: status '${PRODUCT_STATUS}' desconocido (pending | proposed | approved | skipped)" ;;
  esac
fi
# Una spec aprobada (spec_ready o in_progress) exige el producto definido, salvo
# las features que ya estaban en marcha al instalar este gate (exenta:).
case "$PRODUCT_STATUS" in
  pending|proposed|"")
    PRODUCT_EXEMPT=",$(frontmatter_value docs/product.md exenta | tr -d ' '),"
    EXEMPT_ACTIVE=""
    while IFS='|' read -r fname fstatus; do
      case "$fstatus" in spec_ready|in_progress) ;; *) continue ;; esac
      case "$PRODUCT_EXEMPT" in
        *",${fname},"*) EXEMPT_ACTIVE="${EXEMPT_ACTIVE:+${EXEMPT_ACTIVE}, }${fname}" ;;
        *) fail "La feature '${fname}' está ${fstatus} sin producto definido. Aprueba docs/product.md (harness-product-design) o márcalo skipped con aprobación humana" ;;
      esac
    done < <("${FEATURE_QUERY[@]}" active)
    [ -z "$EXEMPT_ACTIVE" ] ||
      warn "Specs anteriores al gate de producto (exentas): ${EXEMPT_ACTIVE}. Define docs/product.md antes de la siguiente spec"
    ;;
esac

# Estado de la decisión de stack (docs/stack.md), usado abajo
STACK_DECISION=$(frontmatter_value docs/stack.md status)
STACK_EXEMPT=$(frontmatter_value docs/stack.md exenta)
DECISION_FP=$(frontmatter_value docs/stack.md fingerprint)
# Verificar que el perfil de skills corresponde al stack actual (solo avisa:
# las skills ayudan al agente, pero su ausencia no invalida el proyecto)
STACK_PROFILE=".claude/stack-profile.md"
STACK_FP=$(bash scripts/detect-stack --fingerprint 2>/dev/null || echo "error")

if [ "$STACK_FP" = "error" ]; then
  warn "No se pudo detectar el stack con scripts/detect-stack"
elif [ ! -f "$STACK_PROFILE" ]; then
  if [ "$STACK_FP" = "none" ]; then
    ok "Sin manifiestos de stack todavía (perfil de skills no requerido)"
  else
    warn "Stack sin perfil de skills ($(bash scripts/detect-stack --summary)). Consulta python3 harness.py skills --discover"
  fi
else
  PROFILE_FP=$(sed -n 's/^fingerprint:[[:space:]]*\([A-Za-z0-9]*\).*/\1/p' "$STACK_PROFILE" | head -n 1)
  PROFILE_STATUS=$(sed -n 's/^status:[[:space:]]*\([a-z]*\).*/\1/p' "$STACK_PROFILE" | head -n 1)
  PROFILE_MODE=$(sed -n 's/^mode:[[:space:]]*\([a-z]*\).*/\1/p' "$STACK_PROFILE" | head -n 1)
  if [ "$STACK_DECISION" = "migrating" ] && [ "$PROFILE_MODE" = "migration" ]; then
    # Durante la migración el stack cambia en cada fase; el perfil cubre el destino
    if [ "$PROFILE_STATUS" = "proposed" ]; then
      warn "Propuesta de skills para la migración esperando aprobación humana en ${STACK_PROFILE}"
    else
      ok "Perfil de skills en modo migración (se revisa al cerrar migracion-limpieza)"
    fi
  elif [ "$STACK_DECISION" = "migrating" ]; then
    warn "Migración aprobada sin skills para el stack destino. Consulta python3 harness.py skills --discover"
  elif [ "$PROFILE_FP" != "$STACK_FP" ]; then
    warn "El stack cambió desde el último perfil de skills. Consulta python3 harness.py skills --discover"
  elif [ "$PROFILE_STATUS" = "proposed" ]; then
    warn "Propuesta de skills esperando aprobación humana en ${STACK_PROFILE}"
  else
    ok "Perfil de skills al día con el stack"
  fi
fi

# Decisión de stack (docs/stack.md): gate antes de implementar
case "$STACK_DECISION" in
  approved|kept|migrating)
    require_human_approval docs/stack.md "$STACK_DECISION"
    if [ "$STACK_DECISION" = "migrating" ]; then
      # El stack cambia en cada fase: no se compara la huella hasta terminar
      ok "Migración de stack en curso (docs/stack.md §6). Al cerrar migracion-limpieza, harness-stack-advisor la da por terminada"
    elif [ "$STACK_FP" != "error" ] && [ -n "$DECISION_FP" ] && [ "$DECISION_FP" != "$STACK_FP" ]; then
      warn "El stack instalado cambió desde la decisión de docs/stack.md. Revísalo con la skill harness-stack-advisor"
    else
      ok "Stack decidido (docs/stack.md: ${STACK_DECISION})"
    fi
    ;;
  proposed)
    warn "Propuesta de stack esperando aprobación humana en docs/stack.md"
    ;;
  pending|"")
    if [ "$STACK_FP" = "none" ]; then
      warn "Sin stack decidido. Si partes de una idea, pide al leader la skill harness-stack-advisor"
    else
      warn "Stack sin diagnosticar: ejecuta la skill harness-stack-advisor, o marca status: kept con aprobación para conservarlo tal cual"
    fi
    ;;
  *)
    fail "docs/stack.md: status '${STACK_DECISION}' desconocido (pending | proposed | approved | kept | migrating)"
    ;;
esac
if [ "$IN_PROGRESS" != "0" ] && [ "$STACK_DECISION" != "approved" ] && [ "$STACK_DECISION" != "kept" ] &&
  [ "$STACK_DECISION" != "migrating" ]; then
  NOT_EXEMPT=$(printf '%s' "$IN_PROGRESS_NAMES" | tr ',' '\n' | tr -d ' ' |
    grep -vxF -f <(printf '%s\n' "$STACK_EXEMPT" | tr ',' '\n' | tr -d ' ') || true)
  if [ -n "$STACK_EXEMPT" ] && [ -z "$NOT_EXEMPT" ]; then
    warn "La feature '${IN_PROGRESS_NAMES}' empezó antes del gate de stack (exenta). Decide el stack con harness-stack-advisor antes de la siguiente"
  else
    fail "Hay una feature in_progress sin decisión de stack aprobada. Resuelve docs/stack.md (harness-stack-advisor) antes de implementar"
  fi
fi

# Interfaz del proyecto, para la librería de componentes (docs/stack.md §5.1) y la
# dirección visual (docs/visual-direction.md). Solo avisan si el proyecto tiene
# interfaz, según el stack (detect-stack --roles) o las superficies de
# docs/product.md §8 (cubre las apps que sirven HTML desde el servidor).
UI_TECHS=""
UI_KNOWN=true
if ROLES_OUT=$(bash scripts/detect-stack --roles 2>/dev/null); then
  UI_TECHS=$(printf '%s\n' "$ROLES_OUT" |
    awk -F '\t' '$1 == "frontend" || $1 == "mobile" {printf "%s%s", sep, $2; sep = ", "}')
else
  UI_KNOWN=false
fi
if [ -z "$UI_TECHS" ] && [ "$PRODUCT_STATUS" != "foreign" ]; then
  UI_TECHS=$(LC_ALL=C awk '
    { sub(/\r$/, "") }
    /^## / { in8 = ($0 ~ /^## 8\./) }
    in8 && /^[[:space:]]*-[[:space:]]*\[[xX]\][[:space:]]*(Web|M[^[:space:]]*vil|Escritorio)/ {
      sub(/^[[:space:]]*-[[:space:]]*\[[xX]\][[:space:]]*/, ""); sub(/[[:space:]].*/, "")
      printf "%s%s", sep, $0; sep = ", "
    }
    END { if (sep) printf " según docs/product.md §8" }
  ' docs/product.md)
fi
# Librería de componentes: la elige el humano (skill harness-ui-library). Un
# docs/stack.md anterior a esta decisión no tiene la clave: no se avisa.
UI_LIBRARY=$(frontmatter_value docs/stack.md ui_library)
case "$UI_LIBRARY" in
  "") ;;
  pending)
    case "$STACK_DECISION" in
      approved|kept)
        [ -z "$UI_TECHS" ] ||
          warn "Proyecto con interfaz (${UI_TECHS}) sin librería de componentes decidida: elige una, varias o ninguna con la skill harness-ui-library (docs/stack.md §5.1)"
        ;;
    esac
    ;;
  *)
    grep -Eq '^[[:space:]]*-[[:space:]]*\[[xX]\][[:space:]]+Librería elegida por humano[[:space:]]+\(fecha:[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2}\)' docs/stack.md ||
      fail "docs/stack.md tiene ui_library: ${UI_LIBRARY} pero falta la línea 'Librería elegida por humano' marcada con fecha AAAA-MM-DD en §5.1 (solo el humano la marca)"
    if [ "$UI_LIBRARY" = "none" ]; then
      ok "Sin librería de componentes por decisión humana (docs/stack.md §5.1)"
    else
      ok "Librería de componentes elegida (docs/stack.md §5.1: ${UI_LIBRARY})"
    fi
    ;;
esac

if [ "$(frontmatter_value docs/visual-direction.md harness)" != "visual-direction" ]; then
  warn "docs/visual-direction.md no es el del harness (falta 'harness: visual-direction' en su frontmatter). Si es un documento tuyo, renómbralo y vuelve a aplicar la plantilla"
else
  DESIGN_STATUS=$(frontmatter_value docs/visual-direction.md status)
  case "$DESIGN_STATUS" in
    approved)
      require_human_approval docs/visual-direction.md approved
      ok "Dirección visual definida (docs/visual-direction.md: $(frontmatter_value docs/visual-direction.md direction))"
      ;;
    skipped)
      require_human_approval docs/visual-direction.md skipped
      ok "Dirección visual sin definir por decisión humana (docs/visual-direction.md: skipped)"
      ;;
    not-applicable)
      require_human_approval docs/visual-direction.md not-applicable
      if [ -n "$UI_TECHS" ]; then
        warn "docs/visual-direction.md dice not-applicable, pero el proyecto tiene interfaz (${UI_TECHS}). Define la dirección visual con la skill harness-product-design"
      elif [ "$UI_KNOWN" = false ]; then
        warn "No se pudo comprobar si el proyecto tiene interfaz (scripts/detect-stack --roles falló)"
      else
        ok "Proyecto sin interfaz (docs/visual-direction.md: not-applicable)"
      fi
      ;;
    proposed) warn "Propuesta de dirección visual esperando aprobación humana en docs/visual-direction.md" ;;
    pending|"")
      if [ -n "$UI_TECHS" ]; then
        warn "Proyecto con interfaz (${UI_TECHS}) sin dirección visual: define docs/visual-direction.md con la skill harness-product-design antes de la siguiente feature de interfaz"
      elif [ "$UI_KNOWN" = false ]; then
        warn "No se pudo comprobar si el proyecto tiene interfaz (scripts/detect-stack --roles falló). Si la tiene, define docs/visual-direction.md con harness-product-design"
      fi
      ;;
    *) fail "docs/visual-direction.md: status '${DESIGN_STATUS}' desconocido (pending | proposed | approved | skipped | not-applicable)" ;;
  esac
fi

# Higiene del stack: pnpm en JS/TS, lockfile único, versiones fijadas (solo avisa)
while IFS= read -r line; do
  case "$line" in
    "OK "*) ok "Stack: ${line#OK }" ;;
    "AVISO "*) warn "Stack: ${line#AVISO }" ;;
  esac
done < <(bash scripts/stack-check 2>/dev/null || true)

# Mapas del proyecto: grafo para la IA y diagramas para personas (solo avisa)
while IFS= read -r line; do
  case "$line" in
    "OK "*) ok "Mapas: ${line#OK }" ;;
    "AVISO "*) warn "Mapas: ${line#AVISO }" ;;
  esac
done < <(bash scripts/project-maps status 2>/dev/null || true)

# Equipo de agentes con herdr (scripts/agent-team): solo habla si hay algo que
# repartir o en marcha
while IFS= read -r line; do
  case "$line" in "AVISO "*) warn "${line#AVISO }" ;; esac
done < <(bash scripts/agent-team status --summary 2>/dev/null || true)

if [ "$harness_only" = true ]; then
  ok "Estado del harness verificado (${DONE_COUNT}/${TOTAL} features completadas)."
  exit 0
fi

# ── 5. BUILD ─────────────────────────────────
echo ""
echo "→ Build..."
if [ -n "$BUILD_CMD" ]; then
  step_start=$SECONDS
  run_step build "$BUILD_CMD"
  ok "Build exitoso ($((SECONDS - step_start)) s)"
else
  skip_check build "BUILD_CMD vacío en init.config.sh — se salta build"
fi

# ── 6. TESTS ─────────────────────────────────
echo ""
echo "→ Ejecutando tests..."
if [ -n "$TEST_CMD" ]; then
  step_start=$SECONDS
  test_command="$TEST_CMD"
  partial=false
  if [ "${HARNESS_DEVELOPMENT:-0}" = 1 ] && [ -n "${IMPACT_TEST_CMD:-}" ] &&
     [ -z "${CI:-}${HARNESS_WORKER:-}" ] && [ "${HARNESS_FRESH:-0}" != 1 ] &&
     [ "$EFFECTIVE_PROFILE" != full ]; then
    if selected="$(CRITICAL_PATHS="${CRITICAL_PATHS:-}" TEST_IMPACT_BASE="${TEST_IMPACT_BASE:-HEAD}" bash scripts/test-impact)" &&
       [ -n "$selected" ]; then
      IMPACT_FILES=()
      while IFS= read -r test_path; do IMPACT_FILES+=("$test_path"); done < <(printf '%s\n' "$selected" | LC_ALL=C sort -u)
      partial=true
      HARNESS_FRESH=1
      test_command="$IMPACT_TEST_CMD"' "${IMPACT_FILES[@]}"'
      warn "Prueba parcial de desarrollo: ${#IMPACT_FILES[@]} archivos. El cierre requiere la suite completa."
    else
      echo "Impacto incierto: se ejecuta la suite completa"
    fi
  fi
  run_step test "$test_command"
  if [[ " $REQUIRED_CHECKS " = *" test "* ]]; then
    ok "Tests pasados ($((SECONDS - step_start)) s)"
  else
    ok "TEST_CMD terminó correctamente (sin verificar número de casos)"
  fi
else
  skip_check test "TEST_CMD vacío en init.config.sh — se salta tests"
fi

if [ -n "$LINT_CMD" ]; then
  echo ""
  echo "→ Lint..."
  run_step lint "$LINT_CMD"
  ok "Lint sin errores"
else
  skip_check lint "LINT_CMD vacío en init.config.sh — se salta lint"
fi

if [ -n "${FORMAT_CMD:-}" ]; then
  echo ""
  echo "→ Formato..."
  run_step format "$FORMAT_CMD"
  ok "Código con formato"
else
  skip_check format "FORMAT_CMD vacío en init.config.sh — se salta la comprobación de formato (el hook sí formatea lo que edita el agente)"
fi

if [ -n "$TYPECHECK_CMD" ]; then
  echo ""
  echo "→ Typecheck..."
  run_step typecheck "$TYPECHECK_CMD"
  ok "Typecheck sin errores"
else
  skip_check typecheck "TYPECHECK_CMD vacío en init.config.sh — se salta typecheck"
fi

if [ -n "${AUDIT_CMD:-}" ]; then
  echo ""
  echo "→ Auditoría de dependencias..."
  # init.config.sh se carga sin exportar: el auditor es otro proceso
  [ -z "${AUDIT_LEVEL:-}" ] || export AUDIT_LEVEL
  [ -z "${AUDIT_EXCLUDE:-}" ] || export AUDIT_EXCLUDE
  run_step audit "$AUDIT_CMD"
  ok "Auditoría sin nada que bloquee (si faltó alguna herramienta o carpeta, lo dice arriba)"
else
  skip_check audit "AUDIT_CMD vacío en init.config.sh — se salta auditoría de dependencias"
fi

# ── 7. RESUMEN ───────────────────────────────
echo ""
echo "══════════════════════════════════════════"

PENDING_COUNT=$("${FEATURE_QUERY[@]}" count pending)

if [ "${partial:-false}" = true ]; then
  warn "Resultado parcial. Ejecuta la suite completa para cerrar."
else
  echo -e "${GREEN}✅ Todo verde. Listo para trabajar.${NC}"
fi
[ -z "$EFFECTIVE_PROFILE" ] || echo "  Perfil ${EFFECTIVE_PROFILE}: exige ${REQUIRED_CHECKS}"
if [ -n "$SKIPPED_CHECKS" ]; then
  warn "Verde sin: ${SKIPPED_CHECKS}. Lo que no se ejecutó no está verificado (REQUIRED_CHECKS en init.config.sh lo hace obligatorio)"
fi
echo ""
echo "  Features: ${DONE_COUNT}/${TOTAL} completadas | ${PENDING_COUNT} pendientes"
echo ""

if [ "$PENDING_COUNT" -gt 0 ]; then
  echo "  Próxima feature:"
  NEXT_ID=$("${FEATURE_QUERY[@]}" first pending id)
  NEXT_NAME=$("${FEATURE_QUERY[@]}" first pending name)
  NEXT_PRIORITY=$("${FEATURE_QUERY[@]}" first pending priority)
  echo "  [#${NEXT_ID}] ${NEXT_NAME} (${NEXT_PRIORITY:-sin prioridad})"
fi

echo ""
