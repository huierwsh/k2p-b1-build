#!/usr/bin/env python3
# K2P B1 适配补丁：把华硕 RT-AC1200G+ 源码改成 K2P B1(博通 BCM47189) 可用
# 用法: python3 patch/apply_k2p.py <asuswrt根目录>
# GPIO 可用环境变量覆盖: BTN_RST_GPIO / BTN_WPS_GPIO / LED_PWR_GPIO / LED_WPS_GPIO / LED_USB_GPIO
# 分区保留可用 KEEP_FACTORY=0 关掉（默认开）
import glob
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "asuswrt"

TARGET_MAK = f"{ROOT}/release/src-rt/target.mak"
INIT_C = f"{ROOT}/release/src/router/rc/init.c"
INIT_BC = f"{ROOT}/release/src/router/rc/sysdeps/init-broadcom.c"
WATCHDOG = f"{ROOT}/release/src/router/rc/watchdog.c"
RC_MAKEFILE = f"{ROOT}/release/src/router/rc/Makefile"
RC_H = f"{ROOT}/release/src/router/rc/rc.h"
RC_C = f"{ROOT}/release/src/router/rc/rc.c"
WWW_MAKEFILE = f"{ROOT}/release/src/router/www/Makefile"
DICTCTRL = f"{ROOT}/release/src/router/tools/Lnx_AsusWrtDictPrep/dictctrl.txt"
DEFAULTS = f"{ROOT}/release/src/router/shared/defaults.c"
BOARD_NS = f"{ROOT}/release/src-rt-9.x/src/linux/linux-2.6.36/arch/arm/mach-brcm-hnd/board_ns.c"
PPPD_EAP = f"{ROOT}/release/src/router/pppd/pppd/eap.c"

# 注意：HTTPS 必须 =y。51610 的 httpd/web.c:22184 里 ej_get_header_info() 裸引用 do_ssl，
# 而 do_ssl 的声明在 #ifdef RTCONFIG_HTTPS 内；设 HTTPS=n 会直接报 undeclared。
# 原厂 RT-AC1200G_BASE 本身就是 HTTPS=y。
K2P_TARGET = (
    'export RT-AC1200G+ := IPV6SUPP=y ARM=y BCM57=n AUTODICT=y BBEXTRAS=y EBTABLES=y '
    'PARENTAL2=n GRO=y APP="none" DNSMQ=y SHP=y NVRAM_64K=y RTAC1200G=y BCMWL6=y BCMWL6A=y '
    'TUNEK="n" BCM5301X=n LANWAN_LED=n OPTIMIZE_XBOX=n MDNS=y DUMP_OOPS_MSG=y DEBUGFS=n '
    'BCM9=y TEMPROOTFS=y BTN_WPS_ALLLED=n BTN_WPS_RST=y REBOOT_SCHEDULE=y JFFS2=y JFFS2LOG=n '
    'HTTPS=y SSH=y ODMPID=n LAN50=y ATCOVER=n GETREALIP=n SW_HW_AUTH=y NATNL_AIHOME=n UTF8_SSID=y '
    'NO_USBSTORAGE=y NO_SAMBA=y NO_FTP=y NOIPTV=y BUILD_NAME="RT-AC1200G+" VPNC=n PROXYSTA=y '
    'NEW_USER_LOW_RSSI=y REPEATER=y DISABLE_REPEATER_UI=y MULTICASTIPTV=n QUAGGA=y\n'
)

GPIO = {
    "btn_rst_gpio": os.environ.get("BTN_RST_GPIO", "9|GPIO_ACTIVE_LOW"),
    "btn_wps_gpio": os.environ.get("BTN_WPS_GPIO", "7|GPIO_ACTIVE_LOW"),
    "led_pwr_gpio": os.environ.get("LED_PWR_GPIO", "3|GPIO_ACTIVE_LOW"),
    "led_wps_gpio": os.environ.get("LED_WPS_GPIO", "10"),
    "led_usb_gpio": os.environ.get("LED_USB_GPIO", "11|GPIO_ACTIVE_LOW"),
}

report = []


def read(path):
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(text)


def apply(name, path, fn, required=True):
    if not os.path.exists(path):
        report.append((name, "缺文件", path))
        if required:
            sys.exit(f"[x] 缺文件: {path}")
        return
    text = read(path)
    new, n = fn(text)
    if n == 0:
        report.append((name, "未命中", path))
        if required:
            sys.exit(
                f"[x] {name} 一处都没改到: {path}\n    源码结构可能和预期不同，需要人工核对"
            )
        return
    write(path, new)
    report.append((name, f"改了 {n} 处", path))


def locate_chanspec():
    """chanspec.js 在不同机型目录里可能是符号链接，按内容找真实文件"""
    candidates = [
        f"{ROOT}/release/src/router/www/sysdep/RT-AC66U/www/chanspec.js",
        f"{ROOT}/release/src/router/www/sysdep/RT-AC1200G+/www/chanspec.js",
    ]
    for p in candidates:
        if os.path.isfile(p) and os.path.getsize(p) > 2000:
            return p
    for p in glob.glob(f"{ROOT}/release/src/router/www/**/*chanspec*.js", recursive=True):
        try:
            if os.path.getsize(p) > 2000 and "indexOf(_cur_channel)" in read(p):
                return p
        except OSError:
            pass
    d = f"{ROOT}/release/src/router/www/sysdep"
    if os.path.isdir(d):
        names = sorted(os.listdir(d))
        print(f"[!] {d} 下有 {len(names)} 个机型目录，含 RT-AC 的：", [n for n in names if "RT-AC" in n][:10])
    d2 = f"{ROOT}/release/src/router/www/sysdep/RT-AC66U"
    if os.path.isdir(d2):
        print(f"[!] {d2} 下：", sorted(os.listdir(d2)))
    return None


# 1. target.mak —— K2P 精简编译参数
def f_target(text):
    pattern = re.compile(
        r"export RT-AC1200G\+ := \$\(RT-AC1200G_BASE\)[^\n]*\n"
        r"(export RT-AC1200G\+ \+= [^\n]*\n)?"
    )
    return pattern.subn(K2P_TARGET, text, count=1)


# 2. init.c —— GPIO、去 usbX1、去 update
def block_rtac1200gp(text):
    start = text.find("case MODEL_RTAC1200G:\n\tcase MODEL_RTAC1200GP:")
    if start < 0:
        return None, None
    end = text.find("\n\t\tbreak;", start)
    return start, (end if end > 0 else start + 4000)


def f_init_c(text):
    changed = 0
    start, end = block_rtac1200gp(text)
    if start is None:
        return text, 0
    block = text[start:end]
    for key, val in GPIO.items():
        block, n = re.subn(
            r'(nvram_set_int\("%s",\s*)([^)]*)' % key, lambda m, v=val: m.group(1) + v, block
        )
        changed += n
    block, n = re.subn(
        r'add_rc_support\("mssid 2\.4G 5G usbX1"\);',
        'add_rc_support("mssid 2.4G 5G");',
        block,
    )
    changed += n
    block, n = re.subn(
        r'add_rc_support\("update"\);',
        '/* add_rc_support("update"); */ add_rc_support("noupdate");',
        block,
        count=1,
    )
    changed += n
    return text[:start] + block + text[end:], changed


# 3+4. init-broadcom.c —— 端口顺序、2.4G 与 LAN MAC 同址
def f_init_bc(text):
    changed = 0
    text, n = re.subn(
        r"const int ports\[SWPORT_COUNT\] = \{ 0, 1, 2, 3, 4, 8 \};",
        "const int ports[SWPORT_COUNT] = { 4, 0, 1, 2, 3, 8 };",
        text,
        count=1,
    )
    changed += n
    text, n = re.subn(
        r'(?m)^([ \t]*)nvram_set\("0:macaddr", nvram_safe_get\("et0macaddr"\)\); // \(2\.4GHz\)',
        r'\1/* 与 LAN MAC 重复会导致 2.4G 掉线 */ // nvram_set("0:macaddr", nvram_safe_get("et0macaddr")); // (2.4GHz)',
        text,
        count=1,
    )
    changed += n
    return text, changed


# 5. watchdog.c —— USB3 掉电检查短路
def f_watchdog(text):
    return re.subn(
        r"(\n\t)if \(u3_chk_life < 20\) \{",
        r"\1if (0 && u3_chk_life < 20) { /* usb 已裁掉 */",
        text,
        count=1,
    )


# 6. rc/Makefile —— 不编 conn_diag
def f_rc_makefile(text):
    text, n1 = re.subn(
        r"(?m)^OBJS \+= \$\(if \$\(wildcard conn_diag\.c\),conn_diag\.o,prebuild/conn_diag\.o\)",
        "# K2P: usb 已裁掉, 不编 conn_diag\n# &",
        text,
        count=1,
    )
    text, n2 = re.subn(
        r"(?m)^(\t@cd \$\(INSTALLDIR\)/sbin && ln -sf rc conn_diag)",
        r"#\1",
        text,
        count=1,
    )
    return text, n1 + n2


# 7. rc.h / rc.c —— 去掉 conn_diag 声明与命令表项
def f_rc_h(text):
    return re.subn(
        r"(?m)^(extern int conn_diag_main\(int argc, char \*argv\[\]\);)",
        r"// \1",
        text,
        count=1,
    )


def f_rc_c(text):
    return re.subn(
        r'(?m)^(\t\{ "conn_diag",\s*conn_diag_main\s*\},)',
        r"// \1",
        text,
        count=1,
    )


# 8. www/Makefile —— 界面机型名改成 K2P
def f_www_makefile(text):
    text, n1 = re.subn(
        r"dictctrl\.txt \$\(BUILD_NAME\) HdrMapping\.txt",
        "dictctrl.txt K2P HdrMapping.txt",
        text,
        count=1,
    )
    text, n2 = re.subn(
        r"\./gendict\.pl \$\(BUILD_NAME\) \$\$F",
        "./gendict.pl K2P $$F",
        text,
        count=1,
    )
    return text, n1 + n2


# 9. dictctrl.txt —— 注册 K2P 机型名
def f_dictctrl(text):
    if "[MODEL]\nK2P\n" in text:
        return text, 1
    return text.replace("[END]", "[MODEL]\nK2P\nEN,CN\n\n[END]", 1), 1


# 10. chanspec.js —— 修信道列表 indexOf 判断
def f_chanspec(text):
    return re.subn(r"indexOf\(_cur_channel\) != -1", "indexOf(_cur_channel) == 0", text)


# 11. defaults.c —— 默认 NTP 换国内源
def f_defaults(text):
    return re.subn(
        r'\{ "ntp_server0", "pool\.ntp\.org"',
        '{ "ntp_server0", "ntp1.aliyun.com"',
        text,
        count=1,
    )


# 12. board_ns.c —— linux 分区尾部让出 0x130000
def f_board_ns(text):
    return re.subn(
        r"(?m)^(\t\t)bcm947xx_flash_parts\[nparts\]\.offset = vmlz_off;\n",
        r"\1/* K2P: 给原厂 mtd3-mtd6 让出 0x130000，否则 jffs2 会格式化掉 Factory/MAC */\n"
        r"\1bcm947xx_flash_parts[nparts].size -= 0x130000;\n"
        r"\1bcm947xx_flash_parts[nparts].offset = vmlz_off;\n",
        text,
        count=1,
    )


# 13. pppd/eap.c —— CVE-2020-8597 (rhostname 栈溢出)
def f_eap(text):
    return re.subn(
        r"if \(vallen >= len \+ sizeof \(rhostname\)\) \{",
        "if (len - vallen >= sizeof (rhostname)) { /* CVE-2020-8597 */",
        text,
    )


apply("target.mak 编译参数", TARGET_MAK, f_target)
apply("init.c GPIO/功能", INIT_C, f_init_c)
apply("init-broadcom.c 端口/MAC", INIT_BC, f_init_bc)
apply("watchdog.c USB 检查", WATCHDOG, f_watchdog)
apply("rc/Makefile conn_diag", RC_MAKEFILE, f_rc_makefile)
apply("rc.h conn_diag", RC_H, f_rc_h)
apply("rc.c conn_diag", RC_C, f_rc_c)
apply("www/Makefile 机型名", WWW_MAKEFILE, f_www_makefile)
apply("dictctrl.txt 机型名", DICTCTRL, f_dictctrl)
apply("defaults.c NTP", DEFAULTS, f_defaults)
apply(
    "board_ns.c 保留原厂分区",
    BOARD_NS,
    f_board_ns,
    required=os.environ.get("KEEP_FACTORY", "1") != "0",
)
apply("pppd/eap.c CVE-2020-8597", PPPD_EAP, f_eap, required=False)

chanspec = locate_chanspec()
if chanspec:
    apply("chanspec.js 信道", chanspec, f_chanspec, required=False)
else:
    report.append(("chanspec.js 信道", "未找到，跳过", "5G 信道页面可能重复，不影响启动"))

print("\n=== 补丁结果 ===")
failed = 0
for name, res, path in report:
    print(f"  {res:<12} {name:<28} {path}")
    if res.startswith(("缺文件", "未命中")):
        failed += 1
print("=== 完成 ===")

if failed:
    sys.exit(f"[x] {failed} 项未改动，上面已列出，需要核对")
