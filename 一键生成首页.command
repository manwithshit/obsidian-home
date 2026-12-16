#!/bin/zsh
set -eu
BASE_DIR="${0:A:h}"
clear
echo "=================================================="
echo "  一键生成专属 Obsidian 可视化工作台首页（0 插件版）"
echo "=================================================="
echo ""
echo "把你的 Obsidian 笔记库文件夹直接拖进这个窗口，然后按回车："
read -r VAULT_PATH
VAULT_PATH="${VAULT_PATH//\\ / }"
VAULT_PATH="${VAULT_PATH#\'}"
VAULT_PATH="${VAULT_PATH%\'}"
VAULT_PATH="${VAULT_PATH#\"}"
VAULT_PATH="${VAULT_PATH%\"}"
VAULT_PATH="$(echo "$VAULT_PATH" | sed 's/[[:space:]]*$//')"

if [[ -z "$VAULT_PATH" ]]; then
  echo "未检测到文件夹路径，已退出。"
  exit 1
fi

/usr/bin/python3 "$BASE_DIR/generate_obsidian_home.py" "$VAULT_PATH"
echo ""
echo "按回车键关闭窗口..."
read -r _
