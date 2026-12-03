#!/usr/bin/env bash
# 把 K2P B1 的按键 / LED GPIO 写进 RT-AC1200G+ 的 release/src/router/rc/init.c
# 用法：bash patch/apply-k2p-b1.sh <asuswrt目录>
set -euo pipefail

ROOT="${1:-asuswrt}"
INIT="$ROOT/release/src/router/rc/init.c"
ENV_FILE="$(cd "$(dirname "$0")" && pwd)/k2p-b1.env"

[ -f "$INIT" ] || { echo "[x] 找不到 $INIT"; exit 1; }
[ -f "$ENV_FILE" ] || { echo "[x] 缺少 $ENV_FILE，先 cp patch/k2p-b1.env.example patch/k2p-b1.env 并填值"; exit 1; }

set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

for v in BTN_RST_GPIO BTN_WPS_GPIO LED_PWR_GPIO LED_WPS_GPIO; do
  [ -n "${!v:-}" ] || { echo "[x] $v 未设置"; exit 1; }
done

echo "== 补丁前 =="
grep -n 'btn_rst_gpio\|btn_wps_gpio\|led_pwr_gpio\|led_wps_gpio' "$INIT" | head -20 || true

python3 - "$INIT" <<'PY'
import os, re, sys

path = sys.argv[1]
src = open(path, encoding='utf-8', errors='surrogateescape').read()
mapping = [
    ('btn_rst_gpio', os.environ['BTN_RST_GPIO']),
    ('btn_wps_gpio', os.environ['BTN_WPS_GPIO']),
    ('led_pwr_gpio', os.environ['LED_PWR_GPIO']),
    ('led_wps_gpio', os.environ['LED_WPS_GPIO']),
]

start = src.find('case MODEL_RTAC1200GP:')
if start < 0:
    sys.exit('[x] init.c 里没有 case MODEL_RTAC1200GP:')
nxt = src.find('\t\tcase ', start + 10)
end = nxt if nxt > 0 else start + 6000
block = src[start:end]
changed = 0
for key, val in mapping:
    pattern = r'(nvram_set_int\("%s",\s*)([^)]*)' % key
    block, n = re.subn(pattern, lambda m: m.group(1) + val, block)
    changed += n
    print(f'  {key} -> {val}（{n} 处）')
if changed == 0:
    sys.exit('[x] 一处都没替换到，init.c 结构和预期不同，需要人工看')

open(path, 'w', encoding='utf-8', errors='surrogateescape').write(src[:start] + block + src[end:])
print('[ok] init.c 已写入')
PY

echo "== 补丁后 =="
grep -n 'btn_rst_gpio\|btn_wps_gpio\|led_pwr_gpio\|led_wps_gpio' "$INIT" | head -20 || true
