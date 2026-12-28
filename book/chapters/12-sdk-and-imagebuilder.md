# 12. SDK and ImageBuilder

A full build takes a long time and is often unnecessary. OpenWrt publishes
two archives per target that cover the common cases.

| | SDK | ImageBuilder | Full tree |
| --- | --- | --- | --- |
| Input | package recipes | binary packages | everything |
| Output | `.apk` files | images | everything |
| Contains a compiler | yes | no | builds one |
| Can change the kernel configuration | no | no | yes |
| Can add a device | no | no | yes |
| Kernel modules match official builds | yes | yes | only with the same configuration |

![SDK and ImageBuilder in a product build](../diagrams/sdk-ib-flow.svg)

## 12.1 SDK

The SDK contains the compiled toolchain, the staging directory, and the
kernel tree of the official build.

```console
$ tar --zstd -xf openwrt-sdk-25.12.7-x86-64_gcc-14.3.0_musl.Linux-x86_64.tar.zst
$ cd openwrt-sdk-25.12.7-x86-64_gcc-14.3.0_musl.Linux-x86_64
$ ./scripts/feeds update base
$ ./scripts/feeds install libubox ubus
$ cp -r ~/openwrt-linux/examples/hello-ubus package/
$ make defconfig
$ make package/hello-ubus/compile V=s -j$(nproc)
$ ls bin/packages/x86_64/base/hello-ubus*
bin/packages/x86_64/base/hello-ubus-1.0.0-r1.apk
```

The `base` feed is the main repository's `package/` directory at the commit
of the release. The SDK compiles the libraries your package depends on from
source.

Measured on the lab machine: 19 s for `feeds update base`, and 5.9 s for the
kernel module example.

Points to know:

* Kernel modules work, because the SDK contains the kernel tree and its
  vermagic. In the test, `kmod-hello` was built with the SDK and loaded into
  the official kernel.
* Build only the packages you need. `make world` in an SDK with all feeds
  installed builds everything.
* The SDK signs its repository index with a new key. The device will not
  trust it until you install the public key.

## 12.2 ImageBuilder

The ImageBuilder combines existing binary packages into images. It downloads
packages from the official repository and caches them.

```console
$ make info                                    # list profiles
$ make image PROFILE=generic \
      PACKAGES="hello-ubus kmod-hello strace -ppp -ppp-mod-pppoe" \
      FILES=files \
      EXTRA_IMAGE_NAME=lab
```

| Variable | Meaning |
| --- | --- |
| `PROFILE` | device name |
| `PACKAGES` | packages to add; a leading minus removes one |
| `FILES` | directory copied over the root filesystem |
| `BIN_DIR` | output directory |
| `EXTRA_IMAGE_NAME` | text added to file names |
| `DISABLED_SERVICES` | init scripts that will not be enabled |
| `ROOTFS_PARTSIZE` | size of the root partition in MiB |
| `ADD_LOCAL_KEY` | install the local public key in the image |

| Target | Result |
| --- | --- |
| `make info` | profiles and their default packages |
| `make image` | images |
| `make manifest` | package list, without building an image |
| `make package_depends PACKAGE=x` | dependencies of a package |
| `make package_whatdepends PACKAGE=x` | reverse dependencies |

To add your own packages, copy the `.apk` files into `packages/`. To use a
repository server, add its URL to the `repositories` file and the public key
to `keys/`.

The lab image took 63 s with only the SquashFS format, and 93 s with all
formats of the x86 target.

> **ImageBuilder results depend on the repository.** Packages of a stable
> branch are rebuilt when they receive fixes. The same command can therefore
> give another image a month later. Mirror the repository, or keep the `dl/`
> directory, if you must be able to repeat a build. Save the `.manifest`
> with each release.

## 12.3 A two-stage product build

For products on supported hardware that need no kernel changes, this
structure is fast and stays close to upstream:

1. The SDK builds the packages of your feed, once per architecture.
2. A server publishes them as a signed repository.
3. The ImageBuilder creates one image per device from the official packages
   and yours.

A change in one application takes minutes from commit to image. Move to a
full source build when you need another kernel configuration, a new device,
patches in base packages, or different compiler options.

## 12.4 Testing in QEMU

[`examples/qemu-boot-test.py`](../../examples/qemu-boot-test.py) boots an
x86/64 image, waits for a shell on the serial console, and runs commands. It
exits with an error if a command fails:

```console
$ examples/qemu-boot-test.py openwrt-...-combined.img.gz \
      -c 'ubus call hello status' -c 'lsmod | grep hello'
[boot] shell after 22 s
...
```

With `--upgrade`, it also installs a second image with `sysupgrade` and runs
more commands afterwards. [Section 17.6](17-boot-and-upgrade.md#176-a-tested-upgrade)
shows the output.
