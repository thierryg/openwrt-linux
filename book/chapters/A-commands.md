# Appendix A. Command reference

## Build

| Command | Purpose |
| --- | --- |
| `make menuconfig` | edit the configuration |
| `make defconfig` | expand `.config` with defaults |
| `make download -j8` | fetch all sources |
| `make -j$(nproc)` | build everything |
| `make -j1 V=s` | serial build with all commands |
| `make tools/install`, `make toolchain/install` | first stages only |
| `make package/index` | create repository indexes |
| `make target/linux/install` | images only |
| `make json_overview_image_info` | write `profiles.json` |
| `make checksum` | write `sha256sums` |
| `make val.NAME` | print a Make variable |

## Packages

| Command | Purpose |
| --- | --- |
| `make package/foo/compile V=s` | build a package and its dependencies |
| `make package/foo/{clean,compile}` | rebuild |
| `make package/foo/download` | fetch the source |
| `make package/foo/check FIXUP=1` | check the recipe, correct hashes |
| `make package/foo/prepare QUILT=1` | unpack for patch work |
| `make package/foo/update` | copy quilt patches back |
| `make package/foo/refresh` | rebase patches |

## Kernel

| Command | Purpose |
| --- | --- |
| `make kernel_menuconfig CONFIG_TARGET=subtarget` | edit the kernel configuration |
| `make kernel_oldconfig` | answer new symbols |
| `make target/linux/{clean,prepare} QUILT=1` | unpack for patch work |
| `make target/linux/update` | copy patches back |
| `make target/linux/refresh` | rebase patches |

## Cleaning

| Command | Removes |
| --- | --- |
| `make clean` | target output, logs |
| `make targetclean` | also the toolchain |
| `make dirclean` | also host tools and `tmp/` |
| `make distclean` | also `.config`, `dl/`, feeds |
| `make cacheclean` | the ccache content |

## Scripts

| Script | Purpose |
| --- | --- |
| `scripts/feeds` | manage feeds |
| `scripts/diffconfig.sh` | print a seed configuration |
| `scripts/env` | switch between configurations |
| `scripts/getver.sh` | print the revision |
| `scripts/ext-toolchain.sh` | use an external toolchain |
| `scripts/ext-tools.sh` | use prebuilt host tools |
| `scripts/dl_cleanup.py` | remove old files from `dl/` |
| `scripts/kernel_bump.sh` | copy patches and configurations to a new kernel series |
| `scripts/remote-gdb` | start GDB with the right paths |
| `scripts/sign_images.sh` | sign finished images |
| `scripts/size_compare.sh` | compare package sizes |

## Target

| Command | Purpose |
| --- | --- |
| `apk update`, `apk add foo`, `apk del foo` | manage packages |
| `apk info -L foo` | list files of a package |
| `uci show`, `uci set`, `uci commit` | configuration |
| `service foo restart` | control a service |
| `ubus list -v`, `ubus call`, `ubus monitor` | message bus |
| `logread -f` | system log |
| `sysupgrade -T image`, `sysupgrade image` | test and install an image |
| `firstboot` | erase the overlay |
