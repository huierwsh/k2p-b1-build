# k2p-b1-build

斐讯 K2P 博通版（B1 / BCM47189，16MB Flash / 128MB RAM）自建固件流水线。

Padavan 只支持 MTK/Ralink，博通机只能走华硕 GPL 源码。这里以 **RT-AC1200G+**（同为 BCM47189 + BCM43227/BCM43c8）为基底，用补丁改成 K2P B1，GitHub Actions 一键出 `.trx`。

## 怎么出固件

1. 进 `Actions` → `Build K2P B1` → `Run workflow`
2. `adapt` 保持 `true`（打 K2P B1 适配补丁）
3. 约 8 分钟（clone 1 分钟 + 编译 6–7 分钟）后到 `Releases` 下载 `k2p-b1-<日期>-<序号>`

注意：`Re-run` 钉在原来那个 commit 上，改了本仓库任何脚本后必须重新 `Run workflow`，否则跑的还是旧代码。

## 编译环境

`make` 跑在 **`ubuntu:16.04` 容器**里，宿主 runner 仍是 `ubuntu-22.04`（只用来跑 action）。

这不是洁癖，是必需：

| 问题 | 22.04 上 | 16.04 容器内 |
| --- | --- | --- |
| kconfig `multiple definition of current_menu` | GCC 11 默认 `-fno-common`，直接挂 | gcc 5.4 默认合并 common 符号，正常 |
| `iptables` autogen 缺 `Autom4te::ChannelDefs` | 工具链自带 autoconf 只有 m4 宏、没有 Perl 模块 | autoconf 2.69 体系完整 |
| `aclocal` 缺 `Automake::Config` | 同上 | automake 1.15 在位 |

容器内做的事全在 `patch/ci-build.sh`：装依赖、把工具链 `bin/` 里的 autotools 改名成 `.disabled`（强制用系统那套，避免 2.61/1.11 的脚本配 2.69/1.15 的模块）、设 `PERL5LIB`、跑 `make`。

## 补丁改了什么（`patch/apply_k2p.py`，13 处）

| 位置 | 改动 | 为什么 |
| --- | --- | --- |
| `release/src-rt/target.mak` | 重写 `RT-AC1200G+` 编译行：删 USB/SAMBA/FTP/打印/媒体服务/PARENTAL2、只中英文、加 `NO_USBSTORAGE` / `BTN_WPS_RST` | K2P 无 USB 口，留着编不过或起不来；reset 键要兼做 WPS |
| `rc/init.c` | GPIO：复位 9、WPS 7、电源灯 3、WPS 灯 10、USB 灯 11 | 原 AC1200G+ 的 GPIO 在 K2P 上对不上，按键/LED 全乱 |
| `rc/init.c` | 去 `usbX1`，去 `update` 加 `noupdate` | 界面不要 USB 图标；华硕服务器不认识 K2P，别去拉固件 |
| `rc/sysdeps/init-broadcom.c` | 端口 `{0,1,2,3,4,8}` → `{4,0,1,2,3,8}` | K2P 背板 WAN 在最右，不改 LAN/WAN 反着 |
| `rc/sysdeps/init-broadcom.c` | 注释 `0:macaddr = et0macaddr` | 不改 2.4G 和 LAN 同 MAC，重启后 2.4G 死 |
| `rc/watchdog.c` | USB3 掉电检查短路 | USB 裁掉后 `stop_usb_program` 没实现，链接报错 |
| `rc/Makefile`、`rc.h`、`rc.c` | 不编 `conn_diag`、去声明与命令表 | 同上，USB 诊断模块依赖已裁掉的符号 |
| `www/Makefile` | `LnxDictPrep` / `gendict.pl` 传 `K2P` | 界面机型名显示 K2P |
| `tools/Lnx_AsusWrtDictPrep/dictctrl.txt` | 追加 `[MODEL] K2P / EN,CN` | 同上，不注册就退化成英文序号 |
| `www/sysdep/RT-AC66U/www/chanspec.js` | `indexOf(...) != -1` → `== 0` | 5G 信道列表判断写错，页面上信道重复 |
| `shared/defaults.c` | `ntp_server0` → `ntp1.aliyun.com` | 默认 NTP 在国内不通，时间不对 |
| `linux-2.6.36/arch/arm/mach-brcm-hnd/board_ns.c` | linux 分区 `size -= 0x130000` | 给原厂 mtd3–mtd6 让位，Factory/MAC 不被 jffs2 格式化 |
| `pppd/pppd/eap.c` | `vallen >= len + sizeof(rhostname)` → `len - vallen >= sizeof(rhostname)` | CVE-2020-8597，rhostname 栈溢出（CVSS 9.8） |

### 为什么没关 HTTPS

恩山帖的建议是 `HTTPS=n`，但 **51610 这份源码不适用**：`httpd/web.c:22184` 的 `ej_get_header_info()` 里裸用了 `do_ssl`，而它的声明在 `#ifdef RTCONFIG_HTTPS` 内；设成 `n` 直接 `error: 'do_ssl' undeclared`。同理其他 11 处 `do_ssl` 引用都带守卫，只有这一处没有。原厂 `RT-AC1200G_BASE` 本身就是 `HTTPS=y`，跟它走最省事。

结果就是后台地址是 `https://192.168.2.1`，首次访问会提示自签证书不受信，点“继续前往”即可。

## 分区策略（为什么 MAC 会自己就对）

华硕默认参数下，内核 `bcmsflash` 分区是硬编码的：

```
boot    0x000000-0x040000
linux   0x040000-0xFF0000   ← 把原厂 mtd1–mtd6 全吞了
rootfs  0x1E1744-0xA20000
jffs2   0xA20000-0xFF0000   ← 盖住 0xEC0000–0xFF0000 那段原厂数据
nvram   0xFF0000-0x1000000
```

原厂 Factory / 出厂数据就在 `0xEC0000–0xFF0000`（大小 `0x130000`）。所以默认固件一开 JFFS2 就会把这块格式化成 jffs2，MAC 就变成 `00:90:xx:...` 之类的占位值。

所以把 linux 分区尾巴往回吐 `0x130000`：

```
boot    0x000000-0x040000
linux   0x040000-0xEC0000
jffs2   0xA30000-0xEC0000
nvram   0xFF0000-0x1000000   ← 中间 0xEC0000-0xFF0000 不动
```

代价：可用空间少 1.19MB（固件本体 + jffs2 都要塞进 `0x40000–0xEC0000`，实测 trx 约 8.7MB），所以不要往里塞大插件。
收益：原厂分区不动，开机就是正确 MAC；以后在原厂/官改/本固件之间来回刷只需一个 `flash` 命令。

前提：刷之前机器上的 mtd3–mtd6 得是原厂那份。已经被梅林/旧华硕固件盖过的，先用 CFE 把备份刷回去（`flash0.data` / `flash0.factory` / `flash0.dev_info` / `flash0.nvram_backup`），`nvram erase` 一下，再刷本固件。

**刷完必须初始化一次**（系统管理 → 恢复/导出/上传设置 → 原厂默认值），因为分区布局变了，旧 nvram 里的分区参数对不上。

## 刷机

1. 电脑固定 IP `192.168.2.2/24`
2. 断电 → 按住复位不放 → 上电，ping 通 TTL=100 即进了 CFE（`http://192.168.2.1`）
3. 开 tftpd，把固件放到它的目录，浏览器访问 `http://192.168.2.1/do.htm?cmd=flash+-noheader+192.168.2.2:xxx.trx+flash0.trx`
4. 看到传输进度后关掉那个页面（别刷新，会重复刷），ping 重新通即写完，页面点 reboot
5. 起来后进后台（`https://192.168.2.1`）初始化一次，再配置

已经是华硕/梅林固件的可以 Web 界面直刷。

## 首次刷机后该验什么

- 端口顺序：网线插 LAN1、LAN2，界面应对应这两个口
- 2.4G MAC 与 LAN MAC 不同且能正常连
- 系统信息里 MAC 是真实 K2P MAC（若是 `00:90:xx` 说明分区没保住）
- reset 键：短按 WPS，长按 10 秒恢复出厂
- 5G 信道页面无重复条目

## 合规与出处

源码来自 ASUS 官方 GPL（`300438251610`，即 382.51610；官方 CDN 上 `300438252272` 已 404，无公开镜像），参数来自恩山论坛 `thread-575973`、`thread-521443`、`thread-698671`。

## 相关仓库

- `huierwsh/padavan` — 小睿家庭云 M1（MT7621A，4.4 内核）
- `huierwsh/Padavan-build` — 小米路由青春版 MI-NANO（MT7628，padavan-ng）
