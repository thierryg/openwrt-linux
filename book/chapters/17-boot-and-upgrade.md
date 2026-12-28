# 17. Boot, upgrade, and recovery

The build system creates images. This chapter explains what they do on the
device, because upgrade and recovery decide many build options.

## 17.1 Boot sequence

![Boot sequence from kernel to services](../diagrams/boot-sequence.svg)

1. The kernel mounts the read-only SquashFS and starts `/sbin/init`, a part
   of procd.
2. `init` mounts `/proc`, `/sys`, and `/dev`, starts the watchdog, and loads
   the modules in `/etc/modules-boot.d/`.
3. `/etc/preinit` runs the hooks in `/lib/preinit/`. They detect the board,
   wait for a failsafe request, and call `mount_root`.
4. `mount_root` finds the writable storage, formats it if necessary, and
   creates the overlay.
5. procd takes over as PID 1 and processes `/etc/inittab`, which starts
   `/etc/init.d/rcS`.
6. The scripts in `/etc/rc.d/S*` start in numeric order. `S10boot` loads the
   modules and runs `/etc/uci-defaults/`.

From the QEMU log, shortened:

```text
[    1.641317] Run /sbin/init as init process
[    1.942705] init: - preinit -
[    6.151440] mount_root: overlay filesystem in /dev/loop0 has not been formatted yet
[    6.275092] mount_root: switching to ext4 overlay
[    6.741795] procd: - early -
[    7.273030] procd: - ubus -
[    7.336547] procd: - init -
```

About four seconds between `preinit` and `mount_root` are mostly the time in
which the system waits for a key press for failsafe mode.

## 17.2 The overlay

```text
/rom        SquashFS, read-only
/overlay    ext4, F2FS, JFFS2, or UBIFS, writable
/           overlayfs: lower=/, upper=/overlay/upper
```

Changing a file copies it to `/overlay/upper`. Deleting a file from `/rom`
creates a marker, and its space is not freed.

| Command | Effect |
| --- | --- |
| `firstboot` | erase the overlay; factory state after reboot |
| `ls /overlay/upper` | everything that changed since installation |
| `df -h /overlay` | free space |

Installing an upgraded package with `apk` stores a second copy in the
overlay while the old one stays in SquashFS. Large updates belong in a new
image.

## 17.3 sysupgrade

![Sequence of sysupgrade](../diagrams/sysupgrade-sequence.svg)

1. **Copy** the image to `/tmp`, that is, to RAM.
2. **Validate** it: signature (if required), metadata, and
   `platform_check_image`.
3. **Save** the configuration to `/tmp/sysupgrade.tgz`.
4. **Hand over** to procd over ubus. procd stops all services and replaces
   itself with `/lib/upgrade/stage2`.
5. **Switch to RAM**: stage 2 terminates all processes, copies the necessary
   tools to a RAM filesystem, and makes it the root.
6. **Write** with `platform_do_upgrade`, and store the configuration archive
   where the new system will find it.
7. **Reboot.** `mount_root` of the new system unpacks the archive into the
   fresh overlay.

| Option | Meaning |
| --- | --- |
| `-n` | do not keep the configuration |
| `-T` | test the image only |
| `-l` | list the files that would be kept |
| `-b`, `-r` | create or restore a backup archive |
| `-u` | skip files equal to those in `/rom` |
| `-k` | include a list of installed packages in the backup |
| `-i` | ask before each step |
| `-F` | write even if the check fails; can make the device unusable |

### Which files are kept?

* configuration files of packages (`conffiles`) that have been changed;
* files listed in `/lib/upgrade/keep.d/*`;
* files listed in `/etc/sysupgrade.conf`.

**Everything else is lost**, including packages installed later. If your
package stores state outside `/etc/config`, install a file in
`/lib/upgrade/keep.d/`.

A configuration file kept from the old version meets the program of the new
version. Migration is the job of the package: a script in
`/etc/uci-defaults/` runs after every upgrade and can convert old options.

## 17.4 Platform code

`/lib/upgrade/platform.sh` in each target implements two functions:

```sh
platform_check_image() {
	# return 0 to accept, 1 to reject (-F overrides), 74 to reject always
}

platform_do_upgrade() {
	case "$(board_name)" in
	openwrt,one|\
	...)
		fit_do_upgrade "$1"
		;;
	*)
		nand_do_upgrade "$1"
		;;
	esac
}
```

Shared implementations exist for raw NOR (`default_do_upgrade`), NAND and
UBI (`nand_do_upgrade`), eMMC (`emmc_do_upgrade`), and FIT images
(`fit_do_upgrade`).

## 17.5 Compatibility versions

When a new release changes the flash layout or makes old configurations
unusable, the device recipe raises `DEVICE_COMPAT_VERSION`:

| Change | Example | Effect of `sysupgrade` |
| --- | --- | --- |
| minor | 1.0 → 1.1 | refuses to keep the configuration; needs `-n` |
| major | 1.1 → 2.0 | refuses; a manual procedure is necessary |

The device's own value is in UCI, `system.@system[0].compat_version`.
`DEVICE_COMPAT_MESSAGE` should tell the user what to do.

## 17.6 A tested upgrade

The example script booted the lab image, changed a setting, and installed a
second image that contains one more package:

```console
$ examples/qemu-boot-test.py lab.img.gz --upgrade lab2.img.gz \
    -c "uci set hello.main.greeting='guten tag'; uci commit hello; ..." \
    -u 'which tcpdump' -u 'ubus call hello status'
[boot] shell after 22 s
...
[upgrade] shell after 42 s

# which tcpdump
/usr/bin/tcpdump

# ubus call hello status
{
	"greeting": "guten tag",
	"calls": 0,
	"uid": 877
}
```

The new package is there, and the changed setting survived. The console
shows the stages of the upgrade:

```text
upgrade: Saving config files...
upgrade: Commencing upgrade. Closing all shell sessions.
upgrade: Sending TERM to remaining processes ...
upgrade: Sending KILL to remaining processes ...
upgrade: Switching to ramdisk...
upgrade: Performing system upgrade...
upgrade: Writing image to /dev/vda1...
upgrade: Writing image to /dev/vda2...
upgrade: Upgrading bootloader on /dev/vda...
upgrade: Upgrade completed
upgrade: Rebooting system...
```

An earlier run of this test found a real defect: the UCI default script of
the example image overwrote the user's setting after the upgrade.
[Section 6.9](06-packages.md#69-configuration-files-and-services) shows the
correction. Only a test that changes a setting **and** upgrades can find
this.

## 17.7 Power loss and A/B updates

Standard `sysupgrade` overwrites the running system. If power fails while it
writes, the device does not boot. What helps is an independent recovery
path, such as the recovery volume and SPI-NOR chip of the OpenWrt One, or
the TFTP mode of many boot loaders.

Devices that nobody can reach need two complete system slots:

![A/B update with boot counter](../diagrams/ab-update.svg)

1. The update is written to the inactive slot while the system runs.
2. The boot loader is told to try the new slot, with a limited number of
   attempts.
3. The new system starts, tests itself, and confirms success.
4. Without confirmation, the boot loader returns to the old slot.

OpenWrt has no generic A/B framework. Several devices have two firmware
partitions from their vendor, and their `platform.sh` uses them. Some targets
reset a boot counter at the end of the boot (`/etc/init.d/bootcount` in
`ipq806x`, for example). For your own product, you need to add:

* a flash layout with two slots, and a boot loader environment with
  `bootcount`, `bootlimit`, and `altbootcmd`;
* a `platform_do_upgrade` that writes the inactive slot;
* a health check that resets the counter only when the product **works**, for
  example when it has reached its server;
* a rule for configuration data when the system falls back to the old
  version.

RAUC, SWUpdate, and Mender are established frameworks for this. Compare the
effort of integrating one with that of writing your own.

## 17.8 Fleet updates

| Subject | Recommendation |
| --- | --- |
| Rollout | groups of growing size, with a stop rule |
| Transport | HTTPS with verification, plus a signature on the image |
| Version choice | the device reports board name and version; the server decides |
| Downgrade | allow it on purpose only, to prevent rollback attacks |
| Reporting | success is a report from the **new** version |
| Time | random delay, so that not all devices restart at once |

The `owut` tool and the *Attended Sysupgrade* service build a custom image on
a server with the packages that the device has. You can host the server
(`asu`) yourself.

## 17.9 Recovery

Try these in order:

| Situation | Method |
| --- | --- |
| Wrong configuration | failsafe mode: press the button when the LED blinks, connect to 192.168.1.1, `mount_root`, repair |
| Broken overlay | failsafe mode, then `firstboot` |
| System does not start | recovery image, if the device has one |
| No recovery image | boot loader: TFTP, web page, or serial console |
| Boot loader damaged | external programmer for the flash chip, or the SoC's own USB or serial mode |

For the OpenWrt One, U-Boot selects the path by button: with one button it
starts the recovery system, and with the other it installs an image from a
USB drive.
