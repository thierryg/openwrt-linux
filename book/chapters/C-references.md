# Appendix C. References

## Primary source

This book describes the source code of OpenWrt **v25.12.7** (revision
`r33553-be3d18fc70`). When the book and the source disagree, the source is
right. The most useful files:

| File | Subject |
| --- | --- |
| `Makefile`, `include/toplevel.mk` | entry points, two-pass start |
| `include/subdir.mk` | recursion and dependencies |
| `include/package.mk`, `include/package-pack.mk` | package engine |
| `include/kernel-defaults.mk`, `include/kernel-build.mk` | kernel |
| `include/image.mk`, `include/image-commands.mk` | images |
| `scripts/package-metadata.pl` | metadata to Kconfig and Make |
| `target/linux/generic/PATCHES.md` | rules for kernel patches |
| `package/base-files/files/sbin/sysupgrade` | upgrade |

## Documentation

* OpenWrt developer guide: <https://openwrt.org/docs/guide-developer/start>
* OpenWrt repository: <https://git.openwrt.org/openwrt/openwrt.git>
* Releases, SDK, and ImageBuilder: <https://downloads.openwrt.org/releases/>
* GNU Make manual: <https://www.gnu.org/software/make/manual/>
* Kconfig language: <https://docs.kernel.org/kbuild/kconfig-language.html>
* U-Boot documentation: <https://docs.u-boot.org/>
* Trusted Firmware-A: <https://trustedfirmware-a.readthedocs.io/>
* Reproducible Builds: <https://reproducible-builds.org/docs/>
* CycloneDX: <https://cyclonedx.org/specification/overview/>
* musl, differences from glibc: <https://wiki.musl-libc.org/functional-differences-from-glibc.html>

## How the statements were checked

| Method | Used for |
| --- | --- |
| Reading the source at the tag | rules, variables, defaults, file formats |
| Build with the official SDK | chapters 5, 6, 8 |
| Build with the official ImageBuilder | chapters 11, 12, 14 |
| Boot and upgrade in QEMU/KVM | chapters 6, 8, 17 |
| Full source build for the OpenWrt One | chapters 3, 19 |
| Not tested | hardware installation, secure boot, SELinux, PREEMPT_RT, A/B updates, the CI file on a server |
