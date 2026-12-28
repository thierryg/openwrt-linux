# 18. Labs

The labs build on each other. Labs 1 to 5 need only a PC with KVM and about
10 GB of disk space. Lab 6 needs about 40 GB. Create a working directory and
set a variable that points to this repository:

```console
$ export BOOK=$HOME/openwrt-linux
$ mkdir -p ~/lab && cd ~/lab
```

## Lab 1: a custom image without compiling

**Goal:** build and boot an image with the ImageBuilder. **Time:** 15 min.

1. Download and verify the ImageBuilder:

   ```console
   $ U=https://downloads.openwrt.org/releases/25.12.7/targets/x86/64
   $ F=openwrt-imagebuilder-25.12.7-x86-64.Linux-x86_64.tar.zst
   $ curl -fLO $U/$F && curl -fLO $U/sha256sums
   $ grep -F $F sha256sums | sha256sum -c -
   $ tar --zstd -xf $F && mv openwrt-imagebuilder-*/ ib && cd ib
   ```

2. Build and boot:

   ```console
   $ make image PROFILE=generic PACKAGES="strace" \
         EXTRA_IMAGE_NAME=lab1 ROOTFS_FILESYSTEM=squashfs
   $ $BOOK/examples/qemu-boot-test.py \
         bin/targets/x86/64/*lab1*-squashfs-combined.img.gz \
         -c 'cat /etc/openwrt_release' -c 'mount | grep overlay'
   ```

**Questions:** Which packages come from the profile, and which from the
target? (`make info`.) What does `/rom` contain?

## Lab 2: a ubus service with the SDK

**Goal:** package a daemon. **Time:** 30 min.

1. Unpack the SDK for the same target, as in
   [section 12.1](12-sdk-and-imagebuilder.md#121-sdk).
2. Copy `$BOOK/examples/hello-ubus` to `package/`, and build it.
3. Copy the `.apk` to `ib/packages/`, and build an image with
   `PACKAGES="hello-ubus"`.
4. Test it:

   ```console
   $ $BOOK/examples/qemu-boot-test.py IMAGE \
         -c "ubus call hello greet '{\"name\":\"you\"}'" \
         -c 'ps w | grep [h]ello'
   ```

**Tasks:**

* Remove `+libubox` from `DEPENDS`, and read the error message.
* Add a method `reset` to the daemon. Raise `PKG_RELEASE`.
* Put the daemon in a jail with `procd_add_jail`.

## Lab 3: a kernel module

**Goal:** understand vermagic. **Time:** 20 min.

1. Build `$BOOK/examples/kmod-hello` with the SDK.
2. Print its metadata with
   `staging_dir/host/bin/apk adbdump --allow-untrusted`, and compare the hash
   with `linux_kernel.vermagic` in the official `profiles.json`.
3. Install it in an image, and check `dmesg`.

**Task:** Set the parameter `who` at boot. (Hint: `MODPARAMS.hello`.)

## Lab 4: upgrade test

**Goal:** prove that a setting survives. **Time:** 15 min.

1. Build two images with different `EXTRA_IMAGE_NAME` and package lists. Use
   `FILES=$BOOK/examples/imagebuilder/files`.
2. Run the test from [section 17.6](17-boot-and-upgrade.md#176-a-tested-upgrade).
3. Change the UCI default script so that it sets the greeting without a
   condition. Repeat, and watch the test fail.

## Lab 5: reproducibility

**Goal:** find a difference. **Time:** 20 min.

1. Unpack the ImageBuilder in two directories, and build the same image in
   both. Compare the hashes.
2. Add `puts(__DATE__ " " __TIME__);` to the example daemon. Build the
   package twice, with one minute in between, and compare the files.
   (Read about `SOURCE_DATE_EPOCH` in the GCC manual before you explain the
   result.)
3. Compare the image's SBOM with its manifest. Which packages are missing?

## Lab 6: full build from source

**Goal:** build everything. **Time:** 1 to 3 hours, mostly waiting.

```console
$ git clone -b v25.12.7 https://git.openwrt.org/openwrt/openwrt.git && cd openwrt
$ cat > .config <<EOF
CONFIG_TARGET_mediatek=y
CONFIG_TARGET_mediatek_filogic=y
CONFIG_TARGET_mediatek_filogic_DEVICE_openwrt_one=y
CONFIG_DEVEL=y
CONFIG_BUILD_LOG=y
EOF
$ make defconfig
$ make download -j8
$ time make -j$(nproc)
```

**Tasks:**

* Run `make` again without changes. How long does it take, and why?
* Run `touch package/network/services/dropbear/Makefile`, then `make`. What is
  rebuilt?
* Change one character in the same file, and compare.
* Add a kernel option with `make kernel_menuconfig CONFIG_TARGET=subtarget`.
  Compare the vermagic before and after.
