#!/usr/bin/env bash
# K2P B1 适配补丁入口：调 apply_k2p.py 改 11 处（GPIO / 端口顺序 / 裁 USB / 机型名 / 中英文 / NTP 等）
# 用法: bash patch/apply-k2p-b1.sh <asuswrt目录>
set -euo pipefail

ROOT="${1:-asuswrt}"
HERE="$(cd "$(dirname "$0")" && pwd)"

[ -d "$ROOT/release/src-rt" ] || { echo "[x] $ROOT 不像 asuswrt 源码根目录"; exit 1; }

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

echo
 echo "=== 关键行为核对 ==="
grep -n 'btn_rst_gpio\|led_pwr_gpio' "$ROOT/release/src/router/rc/init.c" | sed -n '3,6p' || true
grep -n 'RT-AC1200G+ :=' "$ROOT/release/src-rt/target.mak" | cut -c1-120 || true
