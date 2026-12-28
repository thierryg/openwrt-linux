#!/usr/bin/env python3
"""Boot an OpenWrt x86/64 image in QEMU and run commands on its console.

    qemu-boot-test.py IMAGE.img[.gz] [-c COMMAND]... [--log FILE]
                      [--upgrade NEW.img.gz [-u COMMAND]...]

The image is copied first, so the original never changes. The exit status
is 0 when the guest reached a shell and every command returned 0.
With --upgrade, the guest then downloads NEW from this host, checks it with
"sysupgrade -T", upgrades, reboots, and runs the -u commands.
Requires qemu-system-x86_64; KVM is used when /dev/kvm is accessible.
"""
import argparse
import functools
import gzip
import http.server
import os
import re
import selectors
import shutil
import subprocess
import sys
import tempfile
import threading
import time

PROMPT = re.compile(rb"root@[\w().-]+:[^\r\n]*# ")


class Console:
    def __init__(self, process, log):
        self.process, self.log = process, log
        self.buffer = b""
        self.selector = selectors.DefaultSelector()
        self.selector.register(process.stdout, selectors.EVENT_READ)

    def wait(self, pattern, timeout):
        deadline = time.monotonic() + timeout
        while True:
            match = pattern.search(self.buffer)
            if match:
                seen = self.buffer[:match.start()]
                self.buffer = self.buffer[match.end():]
                return seen, match
            left = deadline - time.monotonic()
            if left <= 0:
                sys.exit(f"timeout waiting for {pattern.pattern!r}")
            if self.selector.select(left):
                data = os.read(self.process.stdout.fileno(), 65536)
                if not data:
                    sys.exit("QEMU exited early")
                self.log.write(data)
                self.buffer += data

    def send(self, text):
        self.process.stdin.write(text.encode() + b"\n")
        self.process.stdin.flush()

    def run(self, command, timeout=60):
        # The quotes keep the echoed command line from matching.
        self.send(f"echo __BEG''IN; {command}; echo __RC''=$?")
        output, match = self.wait(re.compile(rb"__RC=(\d+)\r?\n"), timeout)
        self.wait(PROMPT, 10)
        text = output.decode(errors="replace").replace("\r", "")
        return text.partition("__BEGIN\n")[2], int(match.group(1))


    def shell(self, timeout):
        """Wait for the console after a boot; return the elapsed seconds."""
        start = time.monotonic()
        self.wait(re.compile(rb"Please press Enter to activate this console"), timeout)
        time.sleep(8)          # let first-boot jobs finish
        self.send("")
        self.wait(PROMPT, 20)
        self.run("dmesg -n 1")
        return time.monotonic() - start


def run_all(console, commands):
    failed = 0
    for item in commands:
        output, status = console.run(item)
        print(f"\n# {item}\n{output}", end="")
        if status:
            print(f"[exit status {status}]")
            failed += 1
    return failed


def serve(directory):
    """Serve a directory on a free loopback port; return the port."""
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=directory))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("-c", "--command", action="append", default=[])
    parser.add_argument("--upgrade", metavar="NEW", help="image to upgrade to")
    parser.add_argument("-u", "--after-upgrade", action="append", default=[],
                        metavar="COMMAND")
    parser.add_argument("--log", default=os.devnull, help="save the raw console")
    parser.add_argument("--boot-timeout", type=int, default=120)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp, open(args.log, "wb") as log:
        disk = os.path.join(tmp, "disk.img")
        opener = gzip.open if args.image.endswith(".gz") else open
        with opener(args.image, "rb") as source, open(disk, "wb") as target:
            # OpenWrt appends metadata after the gzip member.
            try:
                shutil.copyfileobj(source, target)
            except gzip.BadGzipFile:
                pass
        command = ["qemu-system-x86_64", "-m", "256", "-smp", "2", "-nographic",
                   "-drive", f"file={disk},format=raw,if=virtio",
                   "-nic", "user,model=virtio-net-pci,net=192.168.1.0/24"]
        if os.access("/dev/kvm", os.R_OK | os.W_OK):
            command[1:1] = ["-accel", "kvm", "-cpu", "host"]
        process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        failed = 0
        try:
            console = Console(process, log)
            print(f"[boot] shell after {console.shell(args.boot_timeout):.0f} s")
            failed += run_all(console, args.command)
            if args.upgrade and not failed:
                folder, name = os.path.split(os.path.abspath(args.upgrade))
                # 192.168.1.2 is the host as seen from QEMU's user network.
                url = f"http://192.168.1.2:{serve(folder)}/{name}"
                failed += run_all(console, [f"wget -q -O /tmp/new.img.gz {url}",
                                            "sysupgrade -T /tmp/new.img.gz"])
                if not failed:
                    console.send("sysupgrade /tmp/new.img.gz")
                    seconds = console.shell(args.boot_timeout)
                    print(f"\n[upgrade] shell after {seconds:.0f} s")
                    failed += run_all(console, args.after_upgrade)
        finally:
            process.kill()
            process.wait()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
