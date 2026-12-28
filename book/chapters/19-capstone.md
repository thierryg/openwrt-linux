# 19. Capstone: a product on the OpenWrt One

This chapter combines the book into one project: a small gateway with its
own service, built from source, tested, and updatable.

## 19.1 Requirements

| Subject | Decision |
| --- | --- |
| Hardware | OpenWrt One (MediaTek MT7981B, 2 × Cortex-A53, 1 GiB RAM) |
| Base | OpenWrt 25.12.7, unchanged main tree |
| Application | `hello-ubus`, as a placeholder for the product's agent |
| Security | all programs PIE, stronger stack protector, service without root |
| Update | `sysupgrade`, keeps settings; recovery system in separate flash |
| Records | manifest, SBOM, configuration, feed commits |

## 19.2 Repository layout

The product repository contains no copy of OpenWrt:

```text
gateway/
├── openwrt.commit            exact commit of the main tree
├── feeds.conf                feeds with commits
├── configs/openwrt-one.seed
├── feed/
│   ├── hello-ubus/
│   └── gateway-defaults/     meta package: dependencies and UCI defaults
├── patches/                  patches for the main tree, ideally empty
├── tests/
└── build.sh
```

![Data flow of the product build](../diagrams/capstone.svg)

## 19.3 The meta package

```make
include $(TOPDIR)/rules.mk

PKG_NAME:=gateway-defaults
PKG_VERSION:=1.0
PKG_RELEASE:=1
PKG_LICENSE:=GPL-2.0-only

include $(INCLUDE_DIR)/package.mk

define Package/gateway-defaults
  SECTION:=base
  CATEGORY:=Base system
  TITLE:=Gateway product selection and defaults
  DEPENDS:=+hello-ubus +luci-ssl
  PKGARCH:=all
endef

define Build/Compile
endef

define Package/gateway-defaults/install
	$(INSTALL_DIR) $(1)/etc/uci-defaults
	$(INSTALL_BIN) ./files/90-gateway $(1)/etc/uci-defaults/
endef

$(eval $(call BuildPackage,gateway-defaults))
```

## 19.4 The seed

```text
CONFIG_TARGET_mediatek=y
CONFIG_TARGET_mediatek_filogic=y
CONFIG_TARGET_mediatek_filogic_DEVICE_openwrt_one=y
CONFIG_PACKAGE_gateway-defaults=y
CONFIG_PKG_ASLR_PIE_ALL=y
CONFIG_PKG_CC_STACKPROTECTOR_STRONG=y
CONFIG_JSON_CYCLONEDX_SBOM=y
CONFIG_IMAGEOPT=y
CONFIG_VERSIONOPT=y
CONFIG_VERSION_DIST="Gateway"
CONFIG_VERSION_NUMBER="1.0.0"
CONFIG_VERSION_REPO="https://updates.example.com/gateway/1.0.0"
CONFIG_DEVEL=y
CONFIG_BUILD_LOG=y
```

## 19.5 The build script

```sh
#!/bin/sh
# Usage: build.sh [make arguments]
set -eu
cd "$(dirname "$0")"
top=$PWD
commit=$(cat openwrt.commit)

[ -d openwrt ] || git clone https://git.openwrt.org/openwrt/openwrt.git
git -C openwrt fetch origin
git -C openwrt checkout --force --detach "$commit"

for p in patches/*.patch; do
	[ -e "$p" ] && git -C openwrt apply --index "$top/$p"
done

sed "s|@TOP@|$top|" feeds.conf > openwrt/feeds.conf
cp configs/openwrt-one.seed openwrt/.config

cd openwrt
./scripts/feeds update -a
./scripts/feeds install -p product -a
./scripts/feeds install luci-ssl
make defconfig

# Kconfig drops unknown symbols silently: verify that all requests survived.
missing=0
while read -r line; do
	case "$line" in CONFIG_*=[ym]) ;; *) continue ;; esac
	grep -qxF "$line" .config || { echo "dropped: $line" >&2; missing=1; }
done < "$top/configs/openwrt-one.seed"
[ "$missing" = 0 ]

make download -j8
make -j"$(nproc)" "$@"

# check-size deletes oversized images without failing the build.
ls bin/targets/mediatek/filogic/*openwrt_one-squashfs-sysupgrade.itb
```

`feeds.conf` contains `src-link product @TOP@/feed`, and the other feeds with
their commits.

This script is a template. The parts it is made of were run separately for
this book; the combined product build was not.

## 19.6 What a full build produced

The build from [section 3.8](03-build-orchestration.md#38-a-measured-build)
used the unmodified base system for the same device, without the product
feed. Its main files in `bin/targets/mediatek/filogic/`, without the prefix
`openwrt-mediatek-filogic-openwrt_one-`:

| File | Size | Use |
| --- | ---: | --- |
| `squashfs-sysupgrade.itb` | 11.0 MB | upgrade, and installation from USB |
| `initramfs.itb` | 9.0 MB | recovery system |
| `factory.ubi` | 22.8 MB | complete UBI partition for NAND |
| `snand-factory.bin` | 23.9 MB | complete NAND content |
| `snand-preloader.bin` | 0.24 MB | BL2 for NAND |
| `snand-bl31-uboot.fip` | 1.0 MB | BL31 and U-Boot for NAND |
| `nor-factory.bin` | 10.6 MB | complete SPI-NOR content |

The `.manifest` lists 133 packages, and the SBOM has the same number of
components, 71 of them with a CPE identifier.

`mkimage -l` shows the structure of the upgrade image (shortened):

```text
FIT description: ARM64 OpenWrt FIT (Flattened Image Tree)
Created:         Sat Dec 19 16:48:45 2026
 Image 0 (kernel-1)   Kernel Image, gzip compressed, 5.87 MiB, load 0x44000000
 Image 1 (fdt-1)      Flat Device Tree, 28.78 KiB, load 0x43f00000
 Image 2 (rootfs-1)   Filesystem Image, 4.55 MiB
 Default Configuration: 'config-1'
  Kernel:       kernel-1
  FDT:          fdt-1
  Loadables:    rootfs-1
```

The date is `SOURCE_DATE_EPOCH`, not the time of the build. The images carry
hashes, but no signature.

**The vermagic differs from the official build.** Both use Linux 6.12.122:

| Build | Vermagic |
| --- | --- |
| Official 25.12.7 for `mediatek/filogic` | `d8fec27422a1f85c9ef6749beff86102` |
| Own build with default packages | `14899056ced08de36e9b7aad3b86abea` |

The source and the target files were the same. The configurations differ,
above all because the official build selects every kernel module package. Kernel modules from openwrt.org cannot be installed on
this image. This confirms [section 9.6](09-kernel.md#96-vermagic): a product
built from source needs its own module repository.

## 19.7 First installation and recovery

This procedure comes from the U-Boot environments in
`package/boot/uboot-mediatek`. It was **not tested on hardware** for this
book. Compare it with the current OpenWrt One documentation before you use
it.

| Boot switch | Button held at power-on | Action |
| --- | --- | --- |
| NAND | none | normal start; recovery system if that fails |
| NAND | front | recovery system from NAND, then TFTP |
| NAND | back | install `squashfs-sysupgrade.itb` from USB |
| NOR | none | recovery system from SPI-NOR |
| NOR | front | rewrite NAND from USB: `snand-preloader.bin` and `factory.ubi` |

The USB drive needs a FAT filesystem in the first partition, and the files
must keep the **exact default names**, for example
`openwrt-mediatek-filogic-openwrt_one-squashfs-sysupgrade.itb`. A release
build, or one with another `CONFIG_VERSION_DIST`, creates other names, so
rename the files. For TFTP, the device uses 192.168.11.11 and expects the
server at 192.168.11.23.

The last row erases the whole UBI partition, including the user's data and
settings. The calibration data in SPI-NOR is not touched.

A failed upgrade can therefore be repaired in two independent ways: with the
recovery volume in NAND, and with the system in write-protected SPI-NOR.

## 19.8 Release checklist

1. Tag the product repository.
2. Build in a clean container without shared caches.
3. Compare the manifest with the previous release, and explain each
   difference.
4. Compare the SBOM with the manifest, then scan it.
5. Run the QEMU tests with the same feed on x86/64.
6. On hardware: install, upgrade from the previous version, factory reset,
   recovery from NOR.
7. Sign, and archive sources, `dl/`, configuration, and keys' identifiers.
8. Release to a small group first.
