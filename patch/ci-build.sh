#!/bin/bash
# 在 ubuntu:16.04 容器内执行的编译脚本（确保不在 workflow 的单引号里写续行符）
set -e
export DEBIAN_FRONTEND=noninteractive

# 16.04 走 ESM，包仍在 archive.ubuntu.com；万一不可用再退 old-releases
if ! apt-get update -qq; then
  echo "[warn] 默认源不可用，切 old-releases"
  sed -i -E 's#https?://(archive|security)\.ubuntu\.com/ubuntu#http://old-releases.ubuntu.com/ubuntu#g' /etc/apt/sources.list
  apt-get update -qq
fi

# 工具链是 i386 ELF，必须先加 i386 架构再 update
dpkg --add-architecture i386
apt-get update -qq

apt-get install -y --no-install-recommends \
  build-essential bison flex gawk gettext autoconf automake libtool pkg-config \
  bc zip unzip xz-utils cpio rsync file git ca-certificates \
  libncurses5-dev libssl-dev liblzo2-dev libxml2-dev zlib1g-dev cmake

# 32 位宿主库 + 可选依赖，缺了不阻断（pngquant 只影响界面图压缩）
apt-get install -y --no-install-recommends \
  libc6:i386 libstdc++6:i386 zlib1g:i386 lib32z1 lib32z1-dev lib32stdc++6 \
  libelf-dev libelf-dev:i386 libelf1:i386 \
  imagemagick pngquant intltool autopoint \
  || echo "[warn] 可选依赖部分缺失，继续编译"

export PERL5LIB="/usr/share/autoconf${PERL5LIB:+:$PERL5LIB}"

cd /work/asuswrt/release/src-rt-9.x/src
export PATH="$PWD/${TOOLCHAIN}/bin:$PATH"

# 工具链自带的 autotools 只打包了 m4/am 宏，缺 Autom4te/Automake 的 Perl 模块，
# 用它们会死在 BEGIN 阶段；统一换成系统那套（aclocal/autoreconf 找系统版本）
TC="$PWD/${TOOLCHAIN}"
for f in aclocal aclocal-1.11 aclocal-1.12 aclocal-1.15 \
         autoconf autoconf-2.61 autoconf-2.69 autoheader autom4te autoreconf \
         automake automake-1.11 automake-1.12 automake-1.15 libtoolize m4; do
  if [ -e "$TC/bin/$f" ]; then
    mv "$TC/bin/$f" "$TC/bin/$f.disabled"
  fi
done
echo "--- 实际使用的 autotools ---"
which aclocal autoconf automake autoreconf
autoconf --version | head -1
automake --version | head -1

gcc --version | head -1
arm-linux-gcc -v 2>&1 | tail -2 || true

set -o pipefail
make "${MODEL}" 2>&1 | tee /work/out/build.log
