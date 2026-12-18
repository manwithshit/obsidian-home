#!/bin/zsh
set -eu
BASE_DIR="${0:A:h}"

PY_BIN=""
if [[ -x "/usr/bin/python3" ]]; then
  PY_BIN="/usr/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
  PY_BIN="$(command -v python3)"
fi

if [[ -z "$PY_BIN" ]]; then
  echo ""
  echo "  未检测到 Python 3，请先安装后再双击运行。"
  echo "  安装方式：在终端运行 xcode-select --install 或前往 https://www.python.org/downloads/"
  echo ""
  exit 1
fi

if [[ $# -gt 0 ]]; then
  exec "$PY_BIN" "$BASE_DIR/generate_obsidian_home.py" "$@"
else
  exec "$PY_BIN" "$BASE_DIR/generate_obsidian_home.py"
fi
