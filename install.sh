#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python 3.11-3.14 is required. Install Python first." >&2
  exit 1
fi
if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] < (3,15) else 1)'; then
  echo "PokuAI requires Python 3.11 through 3.14." >&2
  exit 1
fi

for tool in ffmpeg ffprobe df stat awk; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    if [[ "$tool" == "ffmpeg" || "$tool" == "ffprobe" ]]; then
      echo "Missing $tool. Install it first: sudo apt install ffmpeg (Ubuntu/Debian)." >&2
    else
      echo "Missing required system utility: $tool." >&2
    fi
    exit 1
  fi
done

BASE="${POKUAI_HOME:-$HOME/.local/share/pokuai}"
CONFIG="${POKUAI_CONFIG_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/pokuai}"
VENV="$BASE/venv"

# Keep pip build/download temporary files on persistent storage, not /tmp tmpfs.
INSTALL_TMP_DIR="${POKUAI_TMPDIR:-$BASE/.tmp}"
PIP_CACHE_DIR="${POKUAI_PIP_CACHE_DIR:-${PIP_CACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/pip}}"

MIN_FREE_KB=$((5 * 1024 * 1024))
RECOMMENDED_FREE_KB=$((8 * 1024 * 1024))
CACHE_MIN_FREE_KB=$((1 * 1024 * 1024))
CACHE_RECOMMENDED_FREE_KB=$((2 * 1024 * 1024))

if ! mkdir -p "$BASE" "$INSTALL_TMP_DIR" "$PIP_CACHE_DIR"; then
  echo "Could not create PokuAI storage directories. Check permissions and available disk space." >&2
  exit 1
fi

get_available_kb() {
  df -Pk "$1" | awk 'NR == 2 {print $4}'
}

get_fs_type() {
  df -PT "$1" | awk 'NR == 2 {print $2}'
}

get_device_id() {
  stat -c '%d' -- "$1"
}

format_gib() {
  awk -v kb="$1" 'BEGIN {printf "%.1f GiB", kb / 1024 / 1024}'
}

report_storage() {
  local label="$1"
  local path="$2"
  local minimum_kb="$3"
  local recommended_kb="$4"
  local available_kb fs_type

  if ! available_kb="$(get_available_kb "$path")" || [[ ! "$available_kb" =~ ^[0-9]+$ ]]; then
    echo "[ERROR] Could not determine free storage for $label: $path" >&2
    return 1
  fi
  fs_type="$(get_fs_type "$path")"

  printf '  %-18s %s free (%s)\n' "$label:" "$(format_gib "$available_kb")" "$fs_type"
  printf '  %-18s %s\n' "Location:" "$path"

  if (( available_kb < minimum_kb )); then
    echo "[ERROR] $label has less than the required minimum of $(format_gib "$minimum_kb")." >&2
    echo "        Free at least 5 GB, then run the installer again." >&2
    return 1
  elif (( available_kb < recommended_kb )); then
    echo "[WARNING] $label is below the recommended 8 GB free space." >&2
  else
    echo "[OK] $label storage requirement passed."
  fi
  return 0
}

is_memory_filesystem() {
  [[ "$1" == "tmpfs" || "$1" == "ramfs" ]]
}

echo "========== POKUAI STORAGE PREFLIGHT =========="
echo "Minimum free space:     5 GiB on installation and temporary storage"
echo "Recommended free space: 8 GiB"
echo "Separate pip cache:     at least 1 GiB free"
echo ""

BASE_FS_TYPE="$(get_fs_type "$BASE")"
TMP_FS_TYPE="$(get_fs_type "$INSTALL_TMP_DIR")"
BASE_DEVICE="$(get_device_id "$BASE")"
TMP_DEVICE="$(get_device_id "$INSTALL_TMP_DIR")"
CACHE_DEVICE="$(get_device_id "$PIP_CACHE_DIR")"
CACHE_FS_TYPE="$(get_fs_type "$PIP_CACHE_DIR")"

if is_memory_filesystem "$BASE_FS_TYPE"; then
  echo "[ERROR] PokuAI installation directory is on $BASE_FS_TYPE (memory-backed storage): $BASE" >&2
  echo "        Set POKUAI_HOME to a persistent disk location and retry." >&2
  exit 1
fi
if is_memory_filesystem "$TMP_FS_TYPE"; then
  echo "[ERROR] PokuAI temporary directory is on $TMP_FS_TYPE: $INSTALL_TMP_DIR" >&2
  echo "        Set POKUAI_TMPDIR to a persistent disk location and retry." >&2
  exit 1
fi
if is_memory_filesystem "$CACHE_FS_TYPE"; then
  echo "[ERROR] Pip cache is on $CACHE_FS_TYPE: $PIP_CACHE_DIR" >&2
  echo "        Set POKUAI_PIP_CACHE_DIR to a persistent disk location and retry." >&2
  exit 1
fi

if ! report_storage "Installation disk" "$BASE" "$MIN_FREE_KB" "$RECOMMENDED_FREE_KB"; then
  exit 1
fi

if [[ "$TMP_DEVICE" == "$BASE_DEVICE" ]]; then
  echo "[OK] Temporary workspace shares the installation disk; /tmp will not be used."
else
  if ! report_storage "Temporary disk" "$INSTALL_TMP_DIR" "$MIN_FREE_KB" "$RECOMMENDED_FREE_KB"; then
    exit 1
  fi
fi

if [[ "$CACHE_DEVICE" == "$BASE_DEVICE" || "$CACHE_DEVICE" == "$TMP_DEVICE" ]]; then
  echo "[OK] Pip cache is on an already-checked disk: $PIP_CACHE_DIR"
else
  if ! report_storage "Pip cache disk" "$PIP_CACHE_DIR" "$CACHE_MIN_FREE_KB" "$CACHE_RECOMMENDED_FREE_KB"; then
    exit 1
  fi
fi

# Export paths so pip and its build subprocesses inherit the persistent temp/cache locations.
export TMPDIR="$INSTALL_TMP_DIR"
export TMP="$INSTALL_TMP_DIR"
export TEMP="$INSTALL_TMP_DIR"
export PIP_CACHE_DIR

if [[ "${POKUAI_INSTALL_PREFLIGHT_ONLY:-0}" == "1" ]]; then
  echo ""
  echo "[OK] Storage preflight completed. No packages were downloaded or installed."
  exit 0
fi

mkdir -p "$CONFIG" "$HOME/.local/bin"
if [[ ! -f "$CONFIG/.env" && -f "$ROOT/.env.example" ]]; then
  cp "$ROOT/.env.example" "$CONFIG/.env"
  chmod 600 "$CONFIG/.env"
fi

if [[ -x "$VENV/bin/python" ]]; then
  echo "[INFO] Reusing existing PokuAI virtual environment: $VENV"
else
  "$PYTHON_BIN" -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install --cache-dir "$PIP_CACHE_DIR" "$ROOT"

ln -sf "$VENV/bin/pokuai" "$HOME/.local/bin/pokuai"
PROFILE="$HOME/.profile"
PATH_LINE='export PATH="$HOME/.local/bin:$PATH"'
touch "$PROFILE"
if ! grep -Fq "$PATH_LINE" "$PROFILE"; then
  printf '\n# PokuAI CLI\n%s\n' "$PATH_LINE" >> "$PROFILE"
fi

echo ""
echo "PokuAI installed successfully."
echo "Config: $CONFIG/.env"
echo "Executable: $HOME/.local/bin/pokuai"
echo "Temporary workspace: $INSTALL_TMP_DIR"
echo "Pip cache: $PIP_CACHE_DIR"
echo "Open a new login shell or run: source ~/.profile"
echo "Then run: pokuai doctor"
