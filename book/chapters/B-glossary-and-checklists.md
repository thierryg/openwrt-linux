# Appendix B. Glossary and checklists

## Glossary

| Term | Meaning |
| --- | --- |
| ABI version | suffix in a library package name that changes with the binary interface |
| apk | package manager of OpenWrt since 25.12; not related to Android packages |
| Artifact | image recipe output that is not a normal image, such as a boot loader |
| BL2, BL31 | boot stages of Trusted Firmware-A |
| Board name | first `compatible` string of the device tree |
| Buildroot | OpenWrt's name for its source tree; also a separate project |
| Conffile | file that upgrades must not overwrite |
| DSA | Distributed Switch Architecture, kernel framework for Ethernet switches |
| Failsafe | minimal boot mode without the overlay |
| Feed | external repository of package recipes |
| FIP | Firmware Image Package, container for BL31 and U-Boot |
| FIT | Flattened Image Tree, U-Boot's container for kernel, device tree, and more |
| Host package | program built for the build machine |
| ImageBuilder | tool to create images from binary packages |
| Overlay | writable layer above the SquashFS root |
| PKG_RELEASE | revision of the recipe for one upstream version |
| procd | init process, service supervisor, and hotplug handler |
| Profile | another word for device in the configuration |
| SDK | tool to build packages without the full tree |
| Seed | minimal configuration file |
| Staging directory | sysroot with headers and libraries for the build |
| Stamp | empty file that marks a finished build step |
| Subtarget | variant of a target with its own kernel configuration |
| Sysupgrade | upgrade tool, and the image format for it |
| Target | SoC family |
| UBI, UBIFS | volume management and filesystem for raw NAND |
| ubus | message bus between OpenWrt processes |
| UCI | Unified Configuration Interface, files in `/etc/config` |
| Vermagic | hash of the kernel configuration that binds modules to a kernel |

## Checklist: new package

- [ ] License, source hash, and maintainer are set
- [ ] Builds in a clean tree and with parallel jobs
- [ ] Runtime dependencies are complete, including programs called by scripts
- [ ] Configuration files are listed in `conffiles`
- [ ] The service runs in the foreground under procd, without root
- [ ] The UCI default script does not overwrite user settings
- [ ] No build path or date in the binaries

## Checklist: new device

- [ ] Backup of all original flash partitions
- [ ] Initramfs image boots
- [ ] MAC addresses match the label
- [ ] Buttons, LEDs, and all Ethernet ports work
- [ ] Wi-Fi calibration data is used
- [ ] `sysupgrade` with and without `-n` works
- [ ] Failsafe mode and factory reset work
- [ ] Return to the original firmware is documented

## Checklist: release

- [ ] All inputs are pinned, and `dl/` is archived
- [ ] Clean build without shared caches
- [ ] All expected images exist
- [ ] Manifest and SBOM are complete and compared with the last release
- [ ] Upgrade tested from the oldest supported version
- [ ] Recovery procedure tested on hardware
- [ ] Images are signed on a separate machine
