# 16. Debugging and testing

## 16.1 A build fails

Start with the first error, not the last line. With parallel jobs, the real
message is often far above.

```console
$ make -j1 V=s package/foo/{clean,compile} 2>&1 | tee foo.log
```

`V=s` shows all commands. `V=sc` also makes
Ninja, kbuild, and U-Boot print full command lines.
With `CONFIG_BUILD_LOG=y`, each step writes its own file:
`logs/package/foo/compile.txt`.

| Message | Likely cause | Action |
| --- | --- | --- |
| `Hash of the downloaded file does not match` | changed upstream archive, or truncated file | compare with upstream; do not just update the hash |
| `missing dependencies for the following libraries` | `DEPENDS` incomplete | add the library package |
| `Patch failed!  Please fix ...` | patch does not match the new version | rebase with quilt |
| `No rule to make target` in `package/...` | package not installed from its feed | `scripts/feeds install` |
| Error only with `-j` greater than 1 | missing dependency in the package's build system | `PKG_BUILD_PARALLEL:=0` as a workaround |
| Host include paths in the compiler command | build system ignores the cross environment | fix the arguments of configure or CMake |
| Kernel configuration stops with a question | new kernel symbol | `make kernel_oldconfig`, commit the result |
| Image missing, build successful | `check-size` removed it | look for `too big` in the log |

![Decision path for a failed build](../diagrams/debug-flow.svg)

### Clean levels

Use the smallest one that solves the problem:

| Command | Removes |
| --- | --- |
| `make package/foo/clean` | one package |
| `make target/linux/clean` | kernel build |
| `make clean` | all target output, keeps the toolchain |
| `make targetclean` | the same, plus the toolchain |
| `make dirclean` | the same, plus host tools |
| `make distclean` | everything, **including `.config`, `dl/`, and feeds** |

## 16.2 A program fails on the target

**Logs.** `logread -f` shows the system log, `dmesg` the kernel log. Add
`procd_set_param stderr 1` to capture the error output of a service.

**Services.** `ubus call service list '{"name":"hello"}'` shows the command
line, state, and exit code that procd knows.

**ubus.** `ubus monitor` shows the messages between processes.

**System calls.** `strace -f -p $(pidof hello-ubus)`.

### Remote debugging

The build strips programs before packaging, but unstripped files stay in
`staging_dir/target-*/root-<board>/`. Build with debug information:

```text
CONFIG_DEBUG=y
CONFIG_GDB=y
CONFIG_PACKAGE_gdbserver=y
```

On the target, then on the host:

```console
# gdbserver :9000 /usr/sbin/hello-ubus
```

```console
$ ./scripts/remote-gdb 192.168.1.1:9000 \
      staging_dir/target-x86_64_musl/root-x86/usr/sbin/hello-ubus
```

`remote-gdb` selects the cross GDB and sets the search path for libraries.
It accepts a core file in place of the address.

**The program on the target must come from the same build as the file on the
host.** Otherwise addresses do not match, and the backtrace is misleading.

### Sanitizers

GCC's address sanitizer is available with glibc only
(`CONFIG_PACKAGE_libasan`). It is usually easier to build the program for
the host with CMake and test it there with sanitizers. `libubox`, `ubus`,
and `uci` all build on a normal Linux distribution.

## 16.3 Kernel problems

| Tool | Setting |
| --- | --- |
| Symbols in backtraces | `CONFIG_KERNEL_KALLSYMS` |
| Function tracing | `CONFIG_KERNEL_FTRACE` and related |
| Debug files | `CONFIG_KERNEL_DEBUG_INFO`, `CONFIG_COLLECT_KERNEL_DEBUG` |
| Dynamic debug | `CONFIG_KERNEL_DYNAMIC_DEBUG` |
| Performance | `CONFIG_KERNEL_PERF_EVENTS`, package `perf` |

Resolve an address with the unstripped kernel:

```console
$ scripts/faddr2line vmlinux.debug mtk_poll_rx+0x1a4/0xb20    # in the kernel tree
```

After a crash, a normal reboot loses the log. Reserve memory for `ramoops`
in the device tree, so that `/sys/fs/pstore` contains the last kernel
messages after a warm restart. For production devices this is the most useful
debugging feature per line of configuration.

## 16.4 Runtime tests

| Level | Platform | Finds |
| --- | --- | --- |
| Unit | host | logic errors |
| Package | container with the root filesystem archive | missing files and libraries |
| System | QEMU x86/64 | init, UCI, ubus, upgrade |
| Hardware | device in a test rack | drivers, boot loader, flash, radio |

A container test is fast. The `targz` root filesystem can be imported
directly:

```console
$ docker import openwrt-...-rootfs.tar.gz owrt:lab
$ docker run --rm owrt:lab /usr/sbin/hello-ubus -h
/usr/sbin/hello-ubus: unrecognized option: h
usage: /usr/sbin/hello-ubus [-g greeting]
```

The program starts, so its libraries are present and the CPU is supported.
There is no procd, no ubus, and no OpenWrt kernel in this setup.

QEMU tests cover much more. The script in `examples/` needed 22 s from power
on to the shell, and about 42 s for a complete `sysupgrade` with reboot.

For hardware tests, a rack needs a remote power switch, a serial console,
and a TFTP server for each device. The test starts an initramfs image from
the boot loader, so that a broken image cannot make the device unusable.
Test frameworks such as `labgrid` manage these resources.

## 16.5 What to test for every release

1. The image boots, and no service is in a restart loop.
2. `sysupgrade` from the **oldest supported** version keeps the
   configuration.
3. `sysupgrade` from the previous version, with power loss at a random time.
4. Factory reset and failsafe mode work.
5. The previous version can be installed again.
6. Memory and overlay use stay constant over days.
7. The set of open ports and running root processes has not changed without a
   reason.
8. The manifest differs from the previous release only where intended.
