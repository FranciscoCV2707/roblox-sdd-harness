#!/usr/bin/env bash
# Los trabajos de Herdr se ejecutan en worktrees propios.
PROJECT_NAME="Roblox SDD Harness"
REQUIRED_TOOLS=("python3" "git")
REQUIRED_ENV_VARS=()
MAX_IN_PROGRESS=1
MIN_FREE_RAM_MIB=1024
MIN_FREE_DISK_MIB=2048
WORKTREE_GROWTH_MIB=256
WORKER_JOBS=1
TEAM_RAM_PER_AGENT_MIB=1024
TEAM_LOAD_CEILING_PERCENT=85
MAX_FIX_ROUNDS=1
LOG_MAX_KIB=2048
TEST_REPORT_MAX_KIB=1024
HARNESS_PROFILE="full"
CRITICAL_PATHS="src/server/* src/shared/* default.project.json tools/rbx/*"
REQUIRED_CHECKS="test"
# La instalación de herramientas se pide explícitamente desde la copia principal.
INSTALL_CMD=""
BUILD_CMD="python3 harness.py build"
TEST_REPORT_FORMAT="tap"
TEST_CMD="python3 harness.py test"
LINT_CMD="python3 harness.py lint"
TYPECHECK_CMD="python3 harness.py typecheck"
FORMAT_CMD="python3 harness.py format-check"
AUDIT_CMD="python3 harness.py audit"
