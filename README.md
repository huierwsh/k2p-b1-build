# k2p-b1-build

斐讯 K2P 博通版（B1 / BCM47189，16MB Flash / 128MB RAM）自建固件流水线。

Padavan 只支持 MTK/Ralink，博通机只能走华硕 GPL 源码。这里以 **RT-AC1200G+**（同为 BCM47189 + BCM43227/BCM43c8）为基底，用补丁改成 K2P B1，GitHub Actions 一键出 `.trx`。

## 怎么出固件

1. 进 `Actions` → `Build K2P B1` → `Run workflow`
2. `adapt` 保持 `true`（打 K2P B1 适配补丁）
3. 约 20–40 分钟后到 `Releases` 下载 `k2p-b1-<日期>-<序号>`

第一次跑大概率会在依赖/工具链环节挂（2016 年的构建系统在 ubuntu-22.04 上水土不服），把 `build.log` 丢给我继续修。

## 补丁改了什么（`patch/apply_k2p.py`，12 处）

| 位置 | 改动 | 为什么 |
| --- | --- | --- |
| `release/src-rt/target.mak` | 重写 `RT-AC1200G+` 编译行：删 USB/SAMBA/FTP/打印/媒体服务/PARENTAL2、HTTPS=n、只中英文、加 `NO_USBSTORAGE` | K2P 无 USB 口，留着编不过或起不来 |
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

GPIO 默认值已按恩山帖实测值写死，要改就看 `patch/k2p-b1.env.example`。不想要分区改动就把 `KEEP_FACTORY=0` 传给脚本。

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
rootfs  0x1E16F8-0xA30000
jffs2   0xA30000-0xEC0000
nvram   0xFF0000-0x1000000   ← 中间 0xEC0000-0xFF0000 不动
```

代价：可用空间少 1.19MB（固件本体 + jffs2 都要塞进 `0x40000–0xEC0000`），所以不要往里塞大插件。
收益：原厂分区不动，开机就是正确 MAC；以后在原厂/官改/本固件之间来回刷只需 `flash flash0.trx` 一个命令。

前提：刷之前机器上的 mtd3–mtd6 得是原厂那份。已经被梅林/旧华硕固件盖过的，先用 CFE 把备份刷回去（`flash0.data` / `flash0.factory` / `flash0.dev_info` / `flash0.nvram_backup`），`nvram erase` 一下，再刷本固件。

**刷完必须初始化一次**（系统管理 → 恢复/导出/上传设置 → 原厂默认值），因为分区布局变了，旧 nvram 里的分区参数对不上。

## 刷机

1. 电脑固定 IP `192.168.2.2/24`
2. 断电 → 按住复位不放 → 上电，ping 通 TTL=100 即进了 CFE（`http://192.168.2.1`）
3. 开 tftpd，把固件放到它的目录，浏览器访问 `http://192.168.2.1/do.htm?cmd=flash+-noheader+192.168.2.2:xxx.trx+flash0.trx`
4. 看到传输进度后关掉那个页面（别刷新，会重复刷），ping 重新通即写完，页面点 reboot
5. 起来后进后台初始化一次，再配置

已经是华硕/梅林固件的可以 Web 界面直刷。

## 合规与出处

源码来自 ASUS 官方 GPL（`300438251610`），参数来自恩山论坛 `thread-575973`、`thread-521443`、`thread-698671`。

## 相关仓库

- `huierwsh/padavan` — 小睿家庭云 M1（MT7621A，4.4 内核）
- `huierwsh/Padavan-build` — 小米路由青春版 MI-NANO（MT7628，padavan-ng）
