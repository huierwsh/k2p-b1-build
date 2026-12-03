# k2p-b1-build

斐讯 K2P 博通版（B1 / BCM47189，16MB Flash / 128MB RAM）自建固件流水线。

Padavan 只支持 MTK/Ralink，博通机只能走华硕 GPL 源码。这里以 **RT-AC1200G+**（同为 BCM47189 + BCM43227/BCM43c8）为基底，用补丁改成 K2P B1，GitHub Actions 一键出 `.trx`。

## 怎么出固件

1. 进 `Actions` → `Build K2P B1` → `Run workflow`
2. `adapt` 保持 `true`（打 K2P B1 适配补丁）
3. 约 20–40 分钟后到 `Releases` 下载 `k2p-b1-<日期>-<序号>`

第一次跑大概率会在依赖/工具链环节挂（2016 年的构建系统在 ubuntu-22.04 上水土不服），把 `build.log` 丢给我继续修。

## 补丁改了什么（`patch/apply_k2p.py`，11 处）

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

GPIO 默认值已按恩山帖实测值写死，要改就看 `patch/k2p-b1.env.example`。

## 刷机

1. 电脑固定 IP `192.168.2.2/24`
2. 断电 → 按住复位不放 → 上电，等进入 CFE miniweb（`http://192.168.2.1`）
3. 上传 `*.trx` 刷写，写完自动重启

原厂/官方固件首刷必须走 CFE；已经是华硕系固件的可以 Web 界面直刷。

## 合规与出处

源码来自 ASUS 官方 GPL（`300438251610`），参数来自恩山论坛 `thread-521443`、`thread-698671`。

## 相关仓库

- `huierwsh/padavan` — 小睿家庭云 M1（MT7621A，4.4 内核）
- `huierwsh/Padavan-build` — 小米路由青春版 MI-NANO（MT7628，padavan-ng）
