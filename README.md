# k2p-b1-build

斐讯 K2P **博通版（B1，BCM47189）**的固件自动编译仓库。

硬件是博通那一套，Padavan / OpenWrt 都进不去（无线驱动闭源），所以这里编的是
**华硕 RT-AC1200G+ 的 GPL 源码**——K2P B1 的硬件跟 RT-AC1200G+ 基本同源，
市面上的 K2P 博通固件（梅林、K2P_B1_ASUSWRT）也都是从这份源码出来的。

## 怎么出固件

1. 进 Actions → `Build K2P B1` → **Run workflow**
2. 首次跑把 `gpio_patch` 留着 `false`（先拿到和社区版一致的“纯净”固件）
3. 等 40~60 分钟
4. 产物：
   - **Releases**：tag `k2p-b1-<日期>-<run号>`，下 `.trx` 直接刷
   - **Artifacts**：`K2P-B1-<日期>-<run号>`，含 `.trx` 和 `build.log`（编译失败先看这个）

只挂了 `workflow_dispatch`，不点按钮不会编，也不会发版。

## 固件口径

- 源码：`clockzhong/ASUSWRT_RT-AC1200GPlus`（官方 GPL 300438251610 的完整镜像）
- 编译：`release/src-rt-9.x/src` 下 `make RT-AC1200G+`
- 工具链：源码自带 `toolchains/hndtools-arm-linux-2.6.36-uclibc-4.5.3`（32 位），
  runner 上装了 i386 库才能跑
- 插件：没加，编出来就是官方那套（无去广告、无代理插件）

## GPIO 补丁（可选）

K2P B1 的 reset / WPS 按键、电源 / WPS 灯，GPIO 编号跟 RT-AC1200G+ 不一定相同。
要改就：

1. 在有 SSH 的机器上拿真值：`nvram get btn_rst_gpio`、`btn_wps_gpio`、`led_pwr_gpio`、`led_wps_gpio`
2. `cp patch/k2p-b1.env.example patch/k2p-b1.env`，把值填进去
3. 提交，然后 Run workflow 时把 `gpio_patch` 勾上

`k2p-b1.env` 已在 `.gitignore` 里，不会误提交。脚本会打印替换前后对照，编完看一眼日志就知道改没改对。

## 刷机

- 已经是梅林 / 华硕固件：后台「系统管理 → 固件升级」直接刷
- 原厂固件：先进 CFE miniweb（PC 固定 `192.168.2.2/24`，按住 Reset 上电），
  用 tftp 把 `.trx` 放到 `192.168.2.2`，浏览器访问
  `http://192.168.2.1/do.htm?cmd=flash+-noheader+192.168.2.2:<固件名>.trx+flash0.trx`，
  然后等，千万别刷新或断电
- 刷前建议备份各分区，至少备份 CFE / nvram

刷机有风险，刷坏了自己负责。

## 相关仓库

- `huierwsh/padavan`：K2P **A1/A2（MT7621）** + 小睿 M1 的 4.4 固件，与本仓库**不能互刷**
- `huierwsh/Padavan-build`：小米路由青春版 MI-NANO（MT7628）的 padavan-ng 流水线
