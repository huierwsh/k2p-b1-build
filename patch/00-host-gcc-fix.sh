#!/usr/bin/env bash
# 宿主机 gcc 兼容性修复：Ubuntu 22.04 的 GCC 11 默认 -fno-common，
# 2016 年的 kconfig 会把 current_menu 定义在头文件里，导致
#   multiple definition of `current_menu'; mconf.o: first defined here
# 给宿主侧编译加 -fcommon 即可。
# 用法: bash patch/00-host-gcc-fix.sh <asuswrt目录>
set -euo pipefail

ROOT="${1:-asuswrt}"
MK="$ROOT/release/src/router/config/Makefile"

if [ ! -f "$MK" ]; then
  echo "[x] 找不到 $MK"
  exit 1
fi

if grep -q 'fcommon' "$MK"; then
  echo "[i] config/Makefile 已有 -fcommon，跳过"
  exit 0
fi

python3 - "$MK" <<'PY'
import sys

path = sys.argv[1]
src = open(path, encoding="utf-8", errors="surrogateescape").read()
anchor = "LIBS = -lncurses\n"
if anchor not in src:
    sys.exit("[x] config/Makefile 里没找到 LIBS 行，结构不符")
add = (
    "# K2P: 宿主机 GCC10+ 默认 -fno-common，老 kconfig 的 current_menu 会重复定义\n"
    "override HOSTCFLAGS += -fcommon\n"
)
src = src.replace(anchor, anchor + add, 1)
open(path, "w", encoding="utf-8", errors="surrogateescape").write(src)
print("[ok] config/Makefile 已加 override HOSTCFLAGS += -fcommon")
PY
