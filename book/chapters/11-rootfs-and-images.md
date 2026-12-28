# 11. Root filesystem and images

## 11.1 From packages to a root filesystem

![Sequence of root filesystem and image creation](../diagrams/image-sequence.svg)

`make package/install` (in `package/Makefile`) creates the root filesystem
with the **same package manager** that runs on the device:

1. The packages selected with `y` are written to a list.
   `base-files`, `libc`, and `kernel` are pinned to the versions of this
   build.
2. The host `apk` installs them from the local package directory into
   `build_dir/target-*/root-<board>`, without running scripts.
3. A copy is kept as `root.orig-<board>`.
4. The `files/` directory of the tree, if present, is copied over it.
5. The `postinst` scripts run on the host with `IPKG_INSTROOT` set.
6. Init scripts are enabled, which creates the links in `/etc/rc.d/`.
7. Temporary files are removed, and all timestamps are set to
   `SOURCE_DATE_EPOCH`.

The package database is in the image, so `apk` on the device knows
everything that is installed. A file added through `files/` belongs to no
package.

If a package provides an init script that must not start by default, disable
it in a UCI default, or with `CONFIG_...` options that some packages offer.
In the ImageBuilder, use `DISABLED_SERVICES`.

## 11.2 Where to put a customization

| Need | Mechanism |
| --- | --- |
| Program, service, default configuration | package in your feed |
| Setting for every unit of a product | UCI defaults script in a package |
| Setting for one board model | script in `/etc/board.d/`, or a UCI default that tests `board_name` |
| Quick experiment | `files/` directory |
| Secret or identity of one unit | none of these; provision at production time |

The `files/` directory applies to **all** devices of the build. It is not
versioned, does not appear in the manifest, and its permissions are copied
as they are. Private keys in a firmware image are readable by everyone who
has the image.

## 11.3 Image recipes

An image recipe is a pipeline. Each step is a Make macro named
`Build/<step>`, which changes the file `$@` in place:

```make
IMAGE/sysupgrade.bin := append-kernel | pad-to 128k | append-rootfs | \
	pad-rootfs | append-metadata
```

`|` is not a shell pipe. `include/image.mk` splits the text at this
character and calls the macros in sequence.

| Step | Effect |
| --- | --- |
| `kernel-bin` | start with the kernel binary |
| `append-dtb` | append the device tree |
| `lzma`, `gzip`, `zstd` | compress the current content |
| `uImage lzma` | add a legacy U-Boot header |
| `fit lzma <dtb>` | create a FIT image |
| `append-kernel`, `append-rootfs` | append a finished part |
| `pad-to 128k` | fill to a multiple of the size |
| `pad-rootfs` | align, and add the JFFS2 end marker |
| `append-ubi` | create and append a UBI image |
| `sysupgrade-tar` | tar archive with `kernel` and `root`, for NAND |
| `check-size` | compare with `IMAGE_SIZE` |
| `append-metadata` | add device information and optional signature |

Common steps are in `include/image-commands.mk`; vendor formats are in each
target's `image/` directory. You can define your own `Build/my-step`.

> **`check-size` does not fail the build.** If an image is too big, the step
> prints `WARNING: Image file ... is too big` and deletes the file. The build
> ends successfully, and the image is missing. A CI job has to check that
> the expected files exist.

To see each command, run `make target/linux/install V=s -j1`.

## 11.4 Metadata and signature

`append-metadata` attaches a JSON object to the image:

```json
{
  "metadata_version": "1.1",
  "compat_version": "1.0",
  "supported_devices": ["openwrt,one"],
  "version": {
    "dist": "OpenWrt",
    "version": "25.12.7",
    "revision": "r33553-be3d18fc70",
    "target": "mediatek/filogic",
    "board": "openwrt_one"
  }
}
```

`fwtool` writes it as a trailer behind the image, where boot loaders and
flash tools ignore it. Read it on the host with:

```console
$ staging_dir/host/bin/fwtool -i - openwrt-...-sysupgrade.itb
```

`sysupgrade` refuses an image whose `supported_devices` does not contain the
board name.

If the build has a key **and** a certificate (`key-build` and
`key-build.ucert`), the step also signs the image. A standard build has no
certificate, and a standard device does not require a signature. See
[section 13.5](13-security.md#135-signatures-and-the-chain-of-trust).

x86 images carry no metadata. On x86, `sysupgrade` prints
`Image metadata not present` and checks only the partition table. You can
write an image for the wrong product to an x86 machine without a warning.

## 11.5 FIT images

A FIT (Flattened Image Tree) contains several components with hashes, and
configurations that combine them. The recipe for the OpenWrt One:

```make
KERNEL := kernel-bin | gzip
IMAGE/sysupgrade.itb := append-kernel | \
	fit gzip $$(KDIR)/image-$$(firstword $$(DEVICE_DTS)).dtb external-with-rootfs | \
	pad-rootfs | append-metadata
```

![Object model of a FIT image](../diagrams/fit-image.svg)

`external-with-rootfs` places the data behind the tree and adds the SquashFS
as a third component. The boot loader loads the kernel and device tree. The
kernel's `fitblk` driver then finds the same FIT image through `rootdisk`
and offers the root filesystem as `/dev/fit0`. Kernel and root filesystem
are therefore always written and verified as one unit.

The hashes protect against flash errors. They do not protect against an
attacker, who can compute them again. For that, the boot loader has to
verify a **signature** on the configuration.

## 11.6 Filesystem formats

| Format | Used for |
| --- | --- |
| SquashFS (xz, 256 KiB blocks) | read-only root, default for almost all devices |
| JFFS2 | overlay on raw NOR flash |
| UBIFS | overlay on NAND |
| ext4 | x86 and SD cards; writable root without overlay |
| F2FS | overlay on block devices with enough space |
| initramfs (cpio) | installation, recovery, and tests; runs from RAM |
| `targz` | root filesystem archive for containers and NFS |

An ext4 root filesystem has no `/rom`, so factory reset and failsafe
recovery do not work as on other devices. Prefer SquashFS for products.

A larger SquashFS block compresses better but needs more memory and time for
each random read. The option is `CONFIG_TARGET_SQUASHFS_BLOCK_SIZE`.

## 11.7 Where the space goes

The x86/64 lab image contains 140 packages, 18.0 MiB of installed files, in
a SquashFS of 5.5 MiB. The largest files before compression:

| File | Size |
| --- | ---: |
| `i915.ko` (graphics driver) | 4.0 MB |
| `strace` | 1.2 MB |
| `libnftables.so` | 0.78 MB |
| `grub-bios-setup` | 0.77 MB |
| `libc.so` | 0.53 MB |
| `libmbedcrypto.so` | 0.45 MB |
| `busybox` | 0.41 MB |

Measure before you optimize:

```console
$ cd build_dir/target-*/root-*/
$ find . -type f -printf '%s %p\n' | sort -rn | head -20
```

Then, in this order: remove packages you do not need; replace large ones
(for example a `-full` variant); remove kernel drivers; reduce kernel
options such as `CONFIG_KERNEL_KALLSYMS` and `CONFIG_KERNEL_DEBUG_INFO`; and
only then test LTO or the removal of unused library symbols
(`CONFIG_USE_MKLIBS`), which produces libraries that packages installed later
may not be able to use.

## 11.8 Output files

| File in `bin/targets/<board>/<subtarget>/` | Content |
| --- | --- |
| `*-sysupgrade.*` | upgrade from a running OpenWrt |
| `*-factory.*` | first installation from the vendor's firmware |
| `*-initramfs-*` | complete system in RAM |
| `*.manifest` | installed packages with versions |
| `*.bom.cdx.json` | software bill of materials |
| `profiles.json` | machine-readable list of devices, images, hashes, and vermagic |
| `sha256sums` | hashes of all files |
| `config.buildinfo`, `feeds.buildinfo`, `version.buildinfo` | inputs of the build |
| `packages/` | target-specific packages, including kernel modules |

Scripts should read `profiles.json` instead of parsing file names. An extract
from the lab image:

```json
{
  "linux_kernel": {
    "release": "1",
    "vermagic": "4ccadfe0a10b67abfe7925d582844108",
    "version": "6.12.122"
  },
  "source_date_epoch": 1797698925,
  "target": "x86/64",
  "version_code": "r33553-be3d18fc70",
  "version_number": "25.12.7"
}
```
