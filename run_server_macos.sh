#!/usr/bin/env bash
# ---------------------------------------------------------------
#  Gomoku server launcher (macOS)
#
#    ./run_server_macos.sh                          GUI mode
#    ./run_server_macos.sh --no-gui                 headless, 15 x 15
#    ./run_server_macos.sh --no-gui --board-size 19 headless, 19 x 19
#    ./run_server_macos.sh --help                   all options
#    ./run_server_macos.sh --install                dependencies only
#    ./run_server_macos.sh --test                   pytest instead of the server
#
#  Creates .venv and installs requirements.txt on first run, then prints the
#  address players have to enter in their client before starting the server.
# ---------------------------------------------------------------

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SERVER_DIR="${SCRIPT_DIR}"
VENV_DIR="${SERVER_DIR}/.venv"
VENV_PYTHON="${VENV_DIR}/bin/python"
MINIMUM_PYTHON="3.11"
DEFAULT_PORT=8000

if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "[run] ERROR: this script must be run on macOS. Use run.bat or run.ps1 on Windows." >&2
    exit 1
fi

if [[ ! -f "${SERVER_DIR}/server.py" ]]; then
    echo "[run] ERROR: server entry point was not found: ${SERVER_DIR}/server.py" >&2
    exit 1
fi

needs_install=0

if [[ ! -x "${VENV_PYTHON}" ]]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "[run] ERROR: python3 was not found. Install Python ${MINIMUM_PYTHON} or newer first." >&2
        exit 1
    fi
    if ! python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 11))'; then
        echo "[run] ERROR: Python ${MINIMUM_PYTHON} or newer is required." >&2
        exit 1
    fi
    echo "[run] Creating virtual environment in .venv ..."
    python3 -m venv "${VENV_DIR}"
    needs_install=1
fi

# The GUI needs Tkinter, which Homebrew ships as a separate formula.
if ! "${VENV_PYTHON}" -c "import fastapi, uvicorn" >/dev/null 2>&1; then
    needs_install=1
fi

if [[ "${needs_install}" -eq 1 || "${1:-}" == "--install" ]]; then
    echo "[run] Installing requirements ..."
    "${VENV_PYTHON}" -m pip install --quiet --upgrade pip
    "${VENV_PYTHON}" -m pip install -r "${SERVER_DIR}/requirements.txt"
fi

if [[ "${1:-}" == "--install" ]]; then
    echo "[run] Dependencies are ready."
    exit 0
fi

if [[ "${1:-}" == "--test" ]]; then
    shift
    echo "[run] python -m pytest $*"
    exec "${VENV_PYTHON}" -m pytest "$@"
fi

# ---------------------------------------------------------------
#  Address players have to enter
# ---------------------------------------------------------------
lan_address() {
    local interface address
    for interface in en0 en1 en2; do
        address="$(ipconfig getifaddr "${interface}" 2>/dev/null || true)"
        if [[ -n "${address}" ]]; then
            printf '%s' "${address}"
            return 0
        fi
    done
    return 1
}

port="${DEFAULT_PORT}"
previous=""
for argument in "$@"; do
    if [[ "${previous}" == "--port" ]]; then
        port="${argument}"
    fi
    previous="${argument}"
done

if address="$(lan_address)"; then
    echo "[run] Clients connect to: ws://${address}:${port}"
    echo "[run] Enter that address in the client settings; do not append /ws."
else
    echo "[run] WARNING: no LAN address found. Is this Mac connected to a network?" >&2
fi
echo "[run] The server stops when this window closes; Control-C shuts it down cleanly."
echo

echo "[run] python server.py $*"
exec "${VENV_PYTHON}" "${SERVER_DIR}/server.py" "$@"
