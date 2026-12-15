#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-python3}"
if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] < (3,15) else 1)'; then
  echo "PokuAI requires Python 3.11 through 3.14." >&2; exit 1
fi
for tool in ffmpeg ffprobe; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Missing $tool. On macOS, install with: brew install ffmpeg" >&2; exit 1
  fi
done
BASE="${POKUAI_HOME:-$HOME/Library/Application Support/PokuAI}"
CONFIG="${POKUAI_CONFIG_DIR:-$HOME/Library/Application Support/PokuAI}"
VENV="$BASE/venv"
mkdir -p "$BASE" "$CONFIG" "$HOME/.local/bin"
if [[ ! -f "$CONFIG/.env" && -f "$ROOT/.env.example" ]]; then
  cp "$ROOT/.env.example" "$CONFIG/.env"
  chmod 600 "$CONFIG/.env"
fi
"$PYTHON_BIN" -m venv "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install "$ROOT"
ln -sf "$VENV/bin/pokuai" "$HOME/.local/bin/pokuai"
SHELL_NAME="$(basename "${SHELL:-zsh}")"
if [[ "$SHELL_NAME" == "zsh" ]]; then PROFILE="$HOME/.zprofile"; else PROFILE="$HOME/.profile"; fi
PATH_LINE='export PATH="$HOME/.local/bin:$PATH"'
touch "$PROFILE"
if ! grep -Fq "$PATH_LINE" "$PROFILE"; then
  printf '\n# PokuAI CLI\n%s\n' "$PATH_LINE" >> "$PROFILE"
fi
echo "PokuAI installed. Open a new login shell or run: source $PROFILE"
echo "Then run: pokuai doctor"
echo "PokuAI installed. Config: $CONFIG/.env"
echo "Ensure ~/.local/bin is in PATH, then run: pokuai doctor"
