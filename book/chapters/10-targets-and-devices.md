# 10. Targets, devices, and boot chain

## 10.1 Three levels

![Object model of target, subtarget, and device](../diagrams/target-model.svg)

| Level | Example | Defines |
| --- | --- | --- |
| Target (board) | `mediatek` | SoC family, kernel series, features, base packages |
| Subtarget | `filogic` | architecture, CPU type, kernel options |
| Device (profile) | `openwrt_one` | device tree, image formats, extra packages |

All devices of a subtarget share one kernel binary and one set of packages.
What differs is the device tree and the image layout. This is why OpenWrt
can publish images for hundreds of devices from one build.

The target's `Makefile`:

```make
ARCH:=arm
BOARD:=mediatek
BOARDNAME:=MediaTek ARM
SUBTARGETS:=filogic mt7622 mt7623 mt7629
FEATURES:=dt-overlay emmc fpu gpio nand pci pcie rootfs-part separate_ramdisk squashfs usb

KERNEL_PATCHVER:=6.12

include $(INCLUDE_DIR)/target.mk
DEFAULT_PACKAGES += \
	kmod-leds-gpio kmod-gpio-button-hotplug

$(eval $(call BuildTarget))
```

The subtarget's `target.mk` overrides the architecture:

```make
ARCH:=aarch64
SUBTARGET:=filogic
BOARDNAME:=Filogic 8x0 (MT798x)
CPU_TYPE:=cortex-a53
DEFAULT_PACKAGES += fitblk kmod-crypto-hw-safexcel wpad-basic-mbedtls uboot-envtools
KERNELNAME:=Image dtbs
```

`FEATURES` controls what the menus offer: `squashfs`, `nand`, and `emmc`
enable image types, `usb` and `pci` make drivers selectable, and
`source-only` prevents official images.

## 10.2 The device definition

Devices are `define` blocks in `target/linux/<board>/image/*.mk`. There are
about 2600 in 25.12.7. A simple one, for a MIPS router with a vendor boot
loader:

```make
define Device/tplink_archer-c7-v2
  $(Device/tplink-16mlzma)
  SOC := qca9558
  DEVICE_MODEL := Archer C7
  DEVICE_VARIANT := v2
  DEVICE_PACKAGES := kmod-usb2 kmod-usb-ledtrig-usbport kmod-ath10k-ct \
	ath10k-firmware-qca988x-ct
  TPLINK_HWID := 0xc7000002
  SUPPORTED_DEVICES += archer-c7
  IMAGES += factory-us.bin factory-eu.bin
  IMAGE/factory-us.bin := tplink-v1-image factory -C US
  IMAGE/factory-eu.bin := tplink-v1-image factory -C EU
endef
TARGET_DEVICES += tplink_archer-c7-v2
```

`$(Device/tplink-16mlzma)` expands a shared definition. This is Make's
version of inheritance: the text of the parent is inserted, and later lines
override it.

| Variable | Meaning |
| --- | --- |
| `DEVICE_VENDOR`, `DEVICE_MODEL`, `DEVICE_VARIANT` | shown to users, written to `profiles.json` |
| `DEVICE_DTS` | device tree file without extension |
| `DEVICE_PACKAGES` | packages added or removed for this device |
| `SUPPORTED_DEVICES` | names accepted by `sysupgrade`; default `<vendor>,<model>` |
| `KERNEL`, `KERNEL_INITRAMFS` | recipe for the kernel part |
| `IMAGES`, `IMAGE/<name>` | image files and their recipes |
| `ARTIFACTS`, `ARTIFACT/<name>` | other files, such as boot loaders |
| `IMAGE_SIZE`, `KERNEL_SIZE` | limits |
| `BLOCKSIZE`, `PAGESIZE`, `UBINIZE_OPTS` | flash geometry |
| `DEVICE_COMPAT_VERSION`, `DEVICE_COMPAT_MESSAGE` | incompatible layout changes, see [section 17.5](17-boot-and-upgrade.md#175-compatibility-versions) |

Recipes are pipelines and are explained in
[chapter 11](11-rootfs-and-images.md#113-image-recipes).

## 10.3 Device tree

The device tree describes the board to the kernel. OpenWrt keeps device
trees that are not upstream in `target/linux/<board>/dts/`. For the build
and upgrade system, four parts matter:

```dts
/ {
	compatible = "openwrt,one", "mediatek,mt7981";

	chosen {
		rootdisk = <&ubi_fit_volume>;
	};
};
```

* **`compatible`**: the first entry becomes the board name
  (`/tmp/sysinfo/board_name`). Scripts for network setup, LEDs, and upgrades
  select the device by this name, and `sysupgrade` compares it with
  `supported_devices` in the image.
* **`chosen`**: here it tells the `fitblk` driver which volume contains the
  running image.
* **Partitions**: the flash layout.
* **`nvmem` cells**: locations of MAC addresses and Wi-Fi calibration data.

Aliases such as `led-boot`, `led-failsafe`, `led-running`, and `led-upgrade`
tell OpenWrt which LED shows the system state.

## 10.4 Flash layouts

![Flash layouts of three device classes](../diagrams/flash-layouts.svg)

| Class | Kernel | Root filesystem | Writable data |
| --- | --- | --- | --- |
| Small SPI-NOR (`ath79`) | raw, at the start of `firmware` | SquashFS directly behind the kernel | JFFS2 in the rest of `firmware` |
| NAND with UBI (`filogic`) | FIT image in a UBI volume | SquashFS inside the same FIT image | UBIFS in volume `rootfs_data` |
| Block device (`x86`, SD, eMMC) | file or raw partition | SquashFS in a partition | ext4 or F2FS behind it, through a loop device |

NAND flash has bad blocks and needs error handling and wear leveling, which
UBI provides. A raw partition on NAND should exist only where the boot ROM
requires it.

## 10.5 Boot chain of an ARM64 device

The OpenWrt One has two flash chips, and a switch selects the one to boot
from. The chain from NAND:

![Boot chain of the OpenWrt One](../diagrams/boot-chain.svg)

| Stage | Built from | Stored in |
| --- | --- | --- |
| Boot ROM | in the SoC | mask ROM |
| BL2 | `package/boot/arm-trusted-firmware-mediatek` | partition `bl2`, 1 MiB |
| BL31 + U-Boot (FIP) | the same, plus `package/boot/uboot-mediatek` | UBI volume `fip` |
| Kernel, device tree, SquashFS | `target/linux/mediatek` | UBI volume `fit` |
| Recovery image | the same, as initramfs | UBI volume `recovery` |

BL2 initializes the DDR memory and reads the FIP. BL31 is the secure monitor
that stays in memory at EL3. U-Boot loads the FIT image and checks the
hashes in it.

The NAND partitions from the device tree:

```dts
partition@0 {
	label = "bl2";
	reg = <0x0 0x100000>;
};

partition@580000 {
	label = "ubi";
	reg = <0x100000 0xFF00000>;
};
```

(The node name `partition@580000` does not match its `reg` property; the
kernel uses `reg`.)

The SPI-NOR chip holds a complete, independent recovery system:

| Partition | Offset | Size | Content |
| --- | --- | --- | --- |
| `bl2-nor` | `0x000000` | 256 KiB | BL2 |
| `factory` | `0x040000` | 768 KiB | MAC addresses and calibration |
| `fip-nor` | `0x100000` | 512 KiB | BL31 and U-Boot |
| `recovery` | `0x180000` | 12.5 MiB | initramfs image |

A write-protect jumper protects it. This is a good pattern for a product:
the recovery path shares no storage with the system that gets upgraded.

## 10.6 Building the boot loader

U-Boot packages use `include/u-boot.mk`:

```make
define U-Boot/mt7981_openwrt_one-snand
  NAME:=OpenWrt One NAND
  BUILD_SUBTARGET:=filogic
  BUILD_DEVICES:=openwrt_one
  UBOOT_CONFIG:=mt7981_openwrt-one-spi-nand
  UBOOT_IMAGE:=u-boot.fip
  BL2_BOOTDEV:=spim-nand-ubi
  BL2_SOC:=mt7981
  BL2_DDRTYPE:=ddr4
  DEPENDS:=+trusted-firmware-a-mt7981-spim-nand-ubi-ddr4
endef
```

`BUILD_DEVICES` selects the package automatically when the device is
selected. The result goes to `staging_dir/target-*/image/`, where image
recipes find it.

On many other devices OpenWrt keeps the vendor's boot loader and builds none.

`package/boot/uboot-tools/uboot-envtools` installs `fw_printenv` and
`fw_setenv` with a configuration for the device, so that Linux can read and
change U-Boot variables.

## 10.7 Adding a device

1. **Collect data on the original firmware**: boot log, flash layout
   (`cat /proc/mtd`), GPIO numbers, MAC addresses. Back up **all** flash
   partitions. Calibration data is unique for each unit and cannot be
   downloaded.
2. **Find the closest supported device** with the same SoC.
3. **Write the device tree**: memory, console, flash, buttons, LEDs,
   Ethernet, Wi-Fi.
4. **Boot an initramfs image** over TFTP or the serial console. It runs from
   RAM and writes nothing to flash.
5. **Define the image** in `image/*.mk`.
6. **Add board scripts** in `base-files/`:

   | File | Content |
   | --- | --- |
   | `etc/board.d/01_leds` | LED triggers |
   | `etc/board.d/02_network` | LAN and WAN ports, MAC addresses |
   | `lib/upgrade/platform.sh` | upgrade method |

7. **Test the complete cycle**: installation from the original firmware,
   `sysupgrade` with and without `-n`, failsafe mode, factory reset, and
   recovery through the boot loader.

For the OpenWrt One, the network script contains one line for the board:

```sh
openwrt,one)
	ucidef_set_interfaces_lan_wan eth1 eth0
	;;
```

These scripts write `/etc/board.json` at the first boot, and
`config_generate` creates the default UCI files from it.

## 10.8 Networking features that affect a port

**DSA.** Ethernet switches are described in the device tree, and each port
is a network interface (`lan1`, `lan2`, `wan`). UCI configures bridges and
VLANs on them. The older `swconfig` driver model remains for a few targets.

**Flow offload.** With nftables, established connections can bypass most of
the network stack. Software offload works on all hardware. Hardware offload
needs a driver such as the MediaTek PPE engine. `firewall4` enables them
with the `flow_offloading` and `flow_offloading_hw` options in
`/etc/config/firewall`. Packets on this path do not pass the normal
qdiscs and most nftables rules, so traffic shaping and per-packet accounting
do not work together with hardware offload.
