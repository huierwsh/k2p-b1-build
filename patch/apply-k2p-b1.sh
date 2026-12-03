#!/usr/bin/env bash
# K2P B1 适配入口：先修宿主机 gcc 兼容，再打 13 处功能补丁
# 用法: bash patch/apply-k2p-b1.sh <asuswrt目录>
set -euo pipefail

ROOT="${1:-asuswrt}"
HERE="$(cd "$(dirname "$0")" && pwd)"

[ -d "$ROOT/release/src-rt" ] || { echo "[x] $ROOT 不像 asuswrt 源码根目录"; exit 1; }

# 第一步：gcc 版本兼容（不依赖任何开关，必须做）
bash "$HERE/00-host-gcc-fix.sh" "$ROOT"

# 第二步：功能补丁，GPIO 可被 patch/k2p-b1.env 覆盖
if [ -f "$HERE/k2p-b1.env" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$HERE/k2p-b1.env"
  set +a
  echo "[i] 已加载 patch/k2p-b1.env（覆盖 GPIO）"
else
  echo "[i] 没有 patch/k2p-b1.env，用脚本内置的 K2P B1 默认值"
fi

python3 "$HERE/apply_k2p.py" "$ROOT"
