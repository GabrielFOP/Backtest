#!/usr/bin/env bash
# Run the Foxbit backtest ETL.

set -euo pipefail

# ---------------------------------------------------------------------------
# Exit codes (must match src/utils/exit_code.py)
# ---------------------------------------------------------------------------
readonly EXIT_SUCCESS=0
readonly EXIT_ERROR=1
readonly EXIT_INTERRUPTED=130

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
readonly RED='\033[0;31m'
readonly GREEN='\033[0;32m'
readonly YELLOW='\033[1;33m'
readonly BLUE='\033[0;34m'
readonly CYAN='\033[0;36m'
readonly NC='\033[0m' # No Color

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly PROJECT_NAME="backtest"
readonly VENV_DIR="${SCRIPT_DIR}/.venv"

cd "${SCRIPT_DIR}"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
log_info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
log_error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }
log_debug() { echo -e "${BLUE}[DEBUG]${NC} $*"; }
log_step()  { echo -e "${CYAN}[STEP]${NC}  $*"; }

command_exists() {
    command -v "$1" >/dev/null 2>&1
}

detect_python() {
    if [[ -n "${PYTHON:-}" ]]; then
        echo "${PYTHON}"
    elif command_exists uv; then
        echo "uv run python"
    elif [[ -x "${VENV_DIR}/bin/python" ]]; then
        echo "${VENV_DIR}/bin/python"
    elif command_exists python3; then
        echo "python3"
    else
        echo "python"
    fi
}

usage() {
    cat <<EOF
Usage: $0 [OPTIONS] [ARGS...]

Foxbit backtest ETL runner.

Options:
  -h, --help        Show this help message
  --check           Run ruff, mypy, and pytest
  --clean           Remove logs/ and database/ directories
  --env             Show environment variables used by the app
  --install         Install dependencies with uv
  --format          Run ruff format on src/ and tests/
  --lint            Run ruff check only
  --test            Run pytest only
  --typecheck       Run mypy only
  --python PATH     Use a specific Python interpreter
  --venv            Use the local .venv explicitly
  --no-venv         Skip uv/.venv, use system Python

Arguments after options are passed to src/main.py.
EOF
}

run_python() {
    local python_cmd="${1}"
    shift
    if [[ "${python_cmd}" == "uv run python" ]]; then
        uv run python "$@"
    else
        PYTHONPATH="${SCRIPT_DIR}/src:${PYTHONPATH:-}" \
            "${python_cmd}" "$@"
    fi
}

run_app() {
    local python_cmd
    python_cmd="$(detect_python)"
    log_info "Running with: ${python_cmd}"
    run_python "${python_cmd}" src/main.py "$@"
}

handle_app_exit() {
    local code="${1}"
    case "${code}" in
        "${EXIT_SUCCESS}")
            log_info "Finished successfully"
            ;;
        "${EXIT_INTERRUPTED}")
            log_warn "Interrupted by user (Ctrl+C)"
            ;;
        "${EXIT_ERROR}")
            log_error "Application failed (see logs for details)"
            ;;
        *)
            log_error "Application exited with code ${code}"
            ;;
    esac
    return "${code}"
}

run_checks() {
    log_step "Running all checks..."
    local python_cmd
    python_cmd="$(detect_python)"

    log_info "ruff check"
    run_python "${python_cmd}" -m ruff check src tests

    log_info "mypy"
    run_python "${python_cmd}" -m mypy src

    log_info "pytest"
    run_python "${python_cmd}" -m pytest

    log_info "All checks passed!"
}

run_format() {
    log_step "Running ruff format..."
    local python_cmd
    python_cmd="$(detect_python)"
    run_python "${python_cmd}" -m ruff format src tests
}

run_lint() {
    log_step "Running ruff check..."
    local python_cmd
    python_cmd="$(detect_python)"
    run_python "${python_cmd}" -m ruff check src tests
}

run_typecheck() {
    log_step "Running mypy..."
    local python_cmd
    python_cmd="$(detect_python)"
    run_python "${python_cmd}" -m mypy src
}

run_tests() {
    log_step "Running pytest..."
    local python_cmd
    python_cmd="$(detect_python)"
    run_python "${python_cmd}" -m pytest
}

clean_data() {
    log_step "Cleaning generated data..."
    local removed=0
    if [[ -d "${SCRIPT_DIR}/logs" ]]; then
        rm -rf "${SCRIPT_DIR}/logs"
        log_info "Removed logs/"
        removed=1
    fi
    if [[ -d "${SCRIPT_DIR}/database" ]]; then
        rm -rf "${SCRIPT_DIR}/database"
        log_info "Removed database/"
        removed=1
    fi
    if [[ "${removed}" -eq 0 ]]; then
        log_warn "Nothing to clean (logs/ and database/ do not exist)"
    fi
}

show_env() {
    log_step "Application environment"
    echo "  PROJECT_NAME=${PROJECT_NAME}"
    echo "  SCRIPT_DIR=${SCRIPT_DIR}"
    echo "  PYTHONPATH=${SCRIPT_DIR}/src:${PYTHONPATH:-}"
    echo "  LOGS_DIR=${LOGS_DIR:-${SCRIPT_DIR}/logs}"
    echo "  DATABASE_DIR=${DATABASE_DIR:-${SCRIPT_DIR}/database}"
    echo "  PYTHON=${PYTHON:-$(detect_python)}"
    if [[ -f "${SCRIPT_DIR}/.env" ]]; then
        log_info ".env file exists"
    else
        log_warn ".env file not found"
    fi
}

install_deps() {
    log_step "Installing dependencies..."
    if command_exists uv; then
        uv sync
    else
        log_error "uv is not installed. Please install uv or use a virtual environment."
        exit "${EXIT_ERROR}"
    fi
}

# ---------------------------------------------------------------------------
# Main argument parser
# ---------------------------------------------------------------------------
main() {
    local positional_args=()
    local python_override=""
    local use_venv=false
    local no_venv=false
    local app_exit_code="${EXIT_SUCCESS}"

    while [[ $# -gt 0 ]]; do
        case "$1" in
            -h|--help)
                usage
                exit "${EXIT_SUCCESS}"
                ;;
            --check)
                run_checks
                exit "${EXIT_SUCCESS}"
                ;;
            --clean)
                clean_data
                exit "${EXIT_SUCCESS}"
                ;;
            --env)
                show_env
                exit "${EXIT_SUCCESS}"
                ;;
            --install)
                install_deps
                exit "${EXIT_SUCCESS}"
                ;;
            --format)
                run_format
                exit "${EXIT_SUCCESS}"
                ;;
            --lint)
                run_lint
                exit "${EXIT_SUCCESS}"
                ;;
            --test)
                run_tests
                exit "${EXIT_SUCCESS}"
                ;;
            --typecheck)
                run_typecheck
                exit "${EXIT_SUCCESS}"
                ;;
            --python)
                if [[ -z "${2:-}" ]]; then
                    log_error "--python requires a path"
                    exit "${EXIT_ERROR}"
                fi
                python_override="$2"
                shift 2
                ;;
            --venv)
                use_venv=true
                shift
                ;;
            --no-venv)
                no_venv=true
                shift
                ;;
            --)
                shift
                positional_args+=("$@")
                break
                ;;
            -*)
                log_error "Unknown option: $1"
                usage
                exit "${EXIT_ERROR}"
                ;;
            *)
                positional_args+=("$1")
                shift
                ;;
        esac
    done

    # Apply Python overrides
    if [[ -n "${python_override}" ]]; then
        PYTHON="${python_override}"
        export PYTHON
    elif [[ "${use_venv}" == true && -x "${VENV_DIR}/bin/python" ]]; then
        PYTHON="${VENV_DIR}/bin/python"
        export PYTHON
    elif [[ "${no_venv}" == true ]]; then
        if command_exists python3; then
            PYTHON="python3"
        else
            PYTHON="python"
        fi
        export PYTHON
    fi

    run_app "${positional_args[@]}" || app_exit_code=$?
    handle_app_exit "${app_exit_code}"
    exit "${app_exit_code}"
}

main "$@"
