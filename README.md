# The OpenWrt Build System

A technical guide for embedded Linux engineers. It explains how OpenWrt turns
a source tree into toolchains, packages, and firmware images, and how to use
it for a real product.

![The build system from configuration to artifacts](book/diagrams/architecture.svg)

* **Version:** OpenWrt 25.12.7, Linux 6.12, GCC 14.3, musl 1.2.5, apk packages.
* **Method:** statements were checked against the source code at the release
  tag. Examples were built and run. [Appendix C](book/chapters/C-references.md#how-the-statements-were-checked)
  lists what was tested and what was not.
* **Format:** 19 chapters and 3 appendices in Markdown, 28 diagrams, working
  examples, and a script that creates a PDF.

## Contents

- [Reading paths](#reading-paths)
- [Table of contents](#table-of-contents)
- [Examples](#examples)
- [Create the PDF](#create-the-pdf)
- [Repository layout](#repository-layout)

## Reading paths

| Your task | Chapters |
| --- | --- |
| Understand the system | [1](book/chapters/01-introduction.md), [2](book/chapters/02-source-tree-and-host.md), [3](book/chapters/03-build-orchestration.md), [4](book/chapters/04-configuration.md) |
| Package an application | [6](book/chapters/06-packages.md), [7](book/chapters/07-feeds.md), [12](book/chapters/12-sdk-and-imagebuilder.md), [labs 1 and 2](book/chapters/18-labs.md) |
| Write a driver | [8](book/chapters/08-kernel-modules.md), [9](book/chapters/09-kernel.md), [lab 3](book/chapters/18-labs.md#lab-3-a-kernel-module) |
| Port a board | [9](book/chapters/09-kernel.md), [10](book/chapters/10-targets-and-devices.md), [11](book/chapters/11-rootfs-and-images.md), [17](book/chapters/17-boot-and-upgrade.md) |
| Ship and maintain a product | [13](book/chapters/13-security.md), [14](book/chapters/14-reproducibility-and-sbom.md), [15](book/chapters/15-ci-cd.md), [17](book/chapters/17-boot-and-upgrade.md), [19](book/chapters/19-capstone.md) |
| Fix a failed build | [3](book/chapters/03-build-orchestration.md), [16](book/chapters/16-debugging-and-testing.md), [Appendix A](book/chapters/A-commands.md) |

## Table of contents

### Part I: Foundations

**[Chapter 1: Introduction and architecture](book/chapters/01-introduction.md)**<br>
What OpenWrt is, how it differs from Yocto and Buildroot, and the object model used in the rest of the book.

- [1.1 Who this book is for](book/chapters/01-introduction.md#11-who-this-book-is-for)
- [1.2 What the build system does](book/chapters/01-introduction.md#12-what-the-build-system-does)
- [1.3 OpenWrt, Buildroot, and Yocto](book/chapters/01-introduction.md#13-openwrt-buildroot-and-yocto)
- [1.4 The object model](book/chapters/01-introduction.md#14-the-object-model)
- [1.5 What changed if you know older OpenWrt](book/chapters/01-introduction.md#15-what-changed-if-you-know-older-openwrt)
- [1.6 How the examples were run](book/chapters/01-introduction.md#16-how-the-examples-were-run)

**[Chapter 2: Source tree and build host](book/chapters/02-source-tree-and-host.md)**<br>
Host requirements, role of every directory, and how several configurations live in one tree.

- [2.1 Host requirements](book/chapters/02-source-tree-and-host.md#21-host-requirements)
- [2.2 Getting the source](book/chapters/02-source-tree-and-host.md#22-getting-the-source)
- [2.3 Directories in Git](book/chapters/02-source-tree-and-host.md#23-directories-in-git)
- [2.4 Directories created by the build](book/chapters/02-source-tree-and-host.md#24-directories-created-by-the-build)
- [2.5 Choosing how to work](book/chapters/02-source-tree-and-host.md#25-choosing-how-to-work)
- [2.6 Keeping local changes](book/chapters/02-source-tree-and-host.md#26-keeping-local-changes)

**[Chapter 3: Build orchestration](book/chapters/03-build-orchestration.md)**<br>
The two passes of GNU Make, `subdir.mk`, stamps, rebuild rules, parallel builds, and a measured full build.

- [3.1 Two passes through one Makefile](book/chapters/03-build-orchestration.md#31-two-passes-through-one-makefile)
- [3.2 The top-level sequence](book/chapters/03-build-orchestration.md#32-the-top-level-sequence)
- [3.3 `subdir.mk`: from directories to targets](book/chapters/03-build-orchestration.md#33-subdirmk-from-directories-to-targets)
- [3.4 Stamps](book/chapters/03-build-orchestration.md#34-stamps)
- [3.5 Clean targets](book/chapters/03-build-orchestration.md#35-clean-targets)
- [3.6 Verbosity and logs](book/chapters/03-build-orchestration.md#36-verbosity-and-logs)
- [3.7 Parallelism](book/chapters/03-build-orchestration.md#37-parallelism)
- [3.8 A measured build](book/chapters/03-build-orchestration.md#38-a-measured-build)

### Part II: Configuration, toolchain, and packages

**[Chapter 4: Configuration and metadata](book/chapters/04-configuration.md)**<br>
How recipes become menus and dependencies; seed files; how to keep a configuration in Git.

- [4.1 The metadata pipeline](book/chapters/04-configuration.md#41-the-metadata-pipeline)
- [4.2 Tristate values](book/chapters/04-configuration.md#42-tristate-values)
- [4.3 Dependencies in menus](book/chapters/04-configuration.md#43-dependencies-in-menus)
- [4.4 Targets, devices, and default packages](book/chapters/04-configuration.md#44-targets-devices-and-default-packages)
- [4.5 Seed files](book/chapters/04-configuration.md#45-seed-files)
- [4.6 Kernel configuration](book/chapters/04-configuration.md#46-kernel-configuration)
- [4.7 Useful targets](book/chapters/04-configuration.md#47-useful-targets)

**[Chapter 5: Host tools and toolchain](book/chapters/05-tools-and-toolchain.md)**<br>
Host tools, the GCC and musl bootstrap, compiler flags, external toolchains, porting to musl.

- [5.1 Host tools](book/chapters/05-tools-and-toolchain.md#51-host-tools)
- [5.2 The cross toolchain](book/chapters/05-tools-and-toolchain.md#52-the-cross-toolchain)
- [5.3 Target flags](book/chapters/05-tools-and-toolchain.md#53-target-flags)
- [5.4 musl](book/chapters/05-tools-and-toolchain.md#54-musl)
- [5.5 External and prebuilt toolchains](book/chapters/05-tools-and-toolchain.md#55-external-and-prebuilt-toolchains)
- [5.6 Using the toolchain by hand](book/chapters/05-tools-and-toolchain.md#56-using-the-toolchain-by-hand)

**[Chapter 6: Packages](book/chapters/06-packages.md)**<br>
Anatomy of a recipe, download and hash rules, build steps, libraries and ABI, variants, procd services.

- [6.1 Anatomy of a recipe](book/chapters/06-packages.md#61-anatomy-of-a-recipe)
- [6.2 Where the source comes from](book/chapters/06-packages.md#62-where-the-source-comes-from)
- [6.3 The build pipeline](book/chapters/06-packages.md#63-the-build-pipeline)
- [6.4 Fields of `Package/<name>`](book/chapters/06-packages.md#64-fields-of-packagename)
- [6.5 Library packages and `InstallDev`](book/chapters/06-packages.md#65-library-packages-and-installdev)
- [6.6 The library check](book/chapters/06-packages.md#66-the-library-check)
- [6.7 What is inside the package](book/chapters/06-packages.md#67-what-is-inside-the-package)
- [6.8 Variants: several packages from one source](book/chapters/06-packages.md#68-variants-several-packages-from-one-source)
- [6.9 Configuration files and services](book/chapters/06-packages.md#69-configuration-files-and-services)
- [6.10 Working on package source](book/chapters/06-packages.md#610-working-on-package-source)
- [6.11 Review checklist](book/chapters/06-packages.md#611-review-checklist)

**[Chapter 7: Feeds](book/chapters/07-feeds.md)**<br>
Feed types, pinning, overrides, and the structure of a product feed.

- [7.1 Configuration](book/chapters/07-feeds.md#71-configuration)
- [7.2 Update and install](book/chapters/07-feeds.md#72-update-and-install)
- [7.3 When two feeds have the same package](book/chapters/07-feeds.md#73-when-two-feeds-have-the-same-package)
- [7.4 A product feed](book/chapters/07-feeds.md#74-a-product-feed)
- [7.5 Feeds in the image](book/chapters/07-feeds.md#75-feeds-in-the-image)
- [7.6 Recording what was used](book/chapters/07-feeds.md#76-recording-what-was-used)

**[Chapter 8: Kernel module packages](book/chapters/08-kernel-modules.md)**<br>
In-tree and out-of-tree modules, loading order, and version binding.

- [8.1 Modules from the kernel source](book/chapters/08-kernel-modules.md#81-modules-from-the-kernel-source)
- [8.2 Out-of-tree modules](book/chapters/08-kernel-modules.md#82-out-of-tree-modules)
- [8.3 Loading order](book/chapters/08-kernel-modules.md#83-loading-order)
- [8.4 Version binding](book/chapters/08-kernel-modules.md#84-version-binding)
- [8.5 Module or built-in?](book/chapters/08-kernel-modules.md#85-module-or-built-in)

### Part III: Kernel, hardware, and images

**[Chapter 9: The kernel](book/chapters/09-kernel.md)**<br>
Patch directories, configuration fragments, build phases, vermagic, and PREEMPT_RT.

- [9.1 Version selection](book/chapters/09-kernel.md#91-version-selection)
- [9.2 From archive to patched tree](book/chapters/09-kernel.md#92-from-archive-to-patched-tree)
- [9.3 Files or patches?](book/chapters/09-kernel.md#93-files-or-patches)
- [9.4 Kernel configuration](book/chapters/09-kernel.md#94-kernel-configuration)
- [9.5 Build steps](book/chapters/09-kernel.md#95-build-steps)
- [9.6 Vermagic](book/chapters/09-kernel.md#96-vermagic)
- [9.7 Developing kernel patches](book/chapters/09-kernel.md#97-developing-kernel-patches)
- [9.8 Real-time kernels](book/chapters/09-kernel.md#98-real-time-kernels)

**[Chapter 10: Targets, devices, and boot chain](book/chapters/10-targets-and-devices.md)**<br>
Targets, subtargets, devices, device tree, flash layouts, boot chain, and how to add a board.

- [10.1 Three levels](book/chapters/10-targets-and-devices.md#101-three-levels)
- [10.2 The device definition](book/chapters/10-targets-and-devices.md#102-the-device-definition)
- [10.3 Device tree](book/chapters/10-targets-and-devices.md#103-device-tree)
- [10.4 Flash layouts](book/chapters/10-targets-and-devices.md#104-flash-layouts)
- [10.5 Boot chain of an ARM64 device](book/chapters/10-targets-and-devices.md#105-boot-chain-of-an-arm64-device)
- [10.6 Building the boot loader](book/chapters/10-targets-and-devices.md#106-building-the-boot-loader)
- [10.7 Adding a device](book/chapters/10-targets-and-devices.md#107-adding-a-device)
- [10.8 Networking features that affect a port](book/chapters/10-targets-and-devices.md#108-networking-features-that-affect-a-port)

**[Chapter 11: Root filesystem and images](book/chapters/11-rootfs-and-images.md)**<br>
Root filesystem assembly, image recipes, metadata, FIT, filesystems, and size analysis.

- [11.1 From packages to a root filesystem](book/chapters/11-rootfs-and-images.md#111-from-packages-to-a-root-filesystem)
- [11.2 Where to put a customization](book/chapters/11-rootfs-and-images.md#112-where-to-put-a-customization)
- [11.3 Image recipes](book/chapters/11-rootfs-and-images.md#113-image-recipes)
- [11.4 Metadata and signature](book/chapters/11-rootfs-and-images.md#114-metadata-and-signature)
- [11.5 FIT images](book/chapters/11-rootfs-and-images.md#115-fit-images)
- [11.6 Filesystem formats](book/chapters/11-rootfs-and-images.md#116-filesystem-formats)
- [11.7 Where the space goes](book/chapters/11-rootfs-and-images.md#117-where-the-space-goes)
- [11.8 Output files](book/chapters/11-rootfs-and-images.md#118-output-files)

**[Chapter 12: SDK and ImageBuilder](book/chapters/12-sdk-and-imagebuilder.md)**<br>
Building packages and images without a full build, and testing them in QEMU.

- [12.1 SDK](book/chapters/12-sdk-and-imagebuilder.md#121-sdk)
- [12.2 ImageBuilder](book/chapters/12-sdk-and-imagebuilder.md#122-imagebuilder)
- [12.3 A two-stage product build](book/chapters/12-sdk-and-imagebuilder.md#123-a-two-stage-product-build)
- [12.4 Testing in QEMU](book/chapters/12-sdk-and-imagebuilder.md#124-testing-in-qemu)

### Part IV: Production quality

**[Chapter 13: Security](book/chapters/13-security.md)**<br>
Compiler hardening measured on real binaries, jails, SELinux, signatures, and verified boot.

- [13.1 Compiler hardening](book/chapters/13-security.md#131-compiler-hardening)
- [13.2 Privileges of services](book/chapters/13-security.md#132-privileges-of-services)
- [13.3 Mandatory access control](book/chapters/13-security.md#133-mandatory-access-control)
- [13.4 Attack surface](book/chapters/13-security.md#134-attack-surface)
- [13.5 Signatures and the chain of trust](book/chapters/13-security.md#135-signatures-and-the-chain-of-trust)
- [13.6 Maintenance](book/chapters/13-security.md#136-maintenance)

**[Chapter 14: Reproducible builds and SBOM](book/chapters/14-reproducibility-and-sbom.md)**<br>
Sources of differences, what to pin, SBOM quality and its gaps, license compliance.

- [14.1 Sources of differences](book/chapters/14-reproducibility-and-sbom.md#141-sources-of-differences)
- [14.2 An experiment](book/chapters/14-reproducibility-and-sbom.md#142-an-experiment)
- [14.3 What to pin](book/chapters/14-reproducibility-and-sbom.md#143-what-to-pin)
- [14.4 Checking your build](book/chapters/14-reproducibility-and-sbom.md#144-checking-your-build)
- [14.5 Software bill of materials](book/chapters/14-reproducibility-and-sbom.md#145-software-bill-of-materials)
- [14.6 License compliance](book/chapters/14-reproducibility-and-sbom.md#146-license-compliance)

**[Chapter 15: Continuous integration](book/chapters/15-ci-cd.md)**<br>
Pipeline levels, a GitLab example, caches, and separation of signing.

- [15.1 What to build, and when](book/chapters/15-ci-cd.md#151-what-to-build-and-when)
- [15.2 A GitLab pipeline](book/chapters/15-ci-cd.md#152-a-gitlab-pipeline)
- [15.3 Caches](book/chapters/15-ci-cd.md#153-caches)
- [15.4 Build machines](book/chapters/15-ci-cd.md#154-build-machines)
- [15.5 Signing and release](book/chapters/15-ci-cd.md#155-signing-and-release)

**[Chapter 16: Debugging and testing](book/chapters/16-debugging-and-testing.md)**<br>
Finding the cause of a failed build, remote debugging, kernel problems, and test levels.

- [16.1 A build fails](book/chapters/16-debugging-and-testing.md#161-a-build-fails)
- [16.2 A program fails on the target](book/chapters/16-debugging-and-testing.md#162-a-program-fails-on-the-target)
- [16.3 Kernel problems](book/chapters/16-debugging-and-testing.md#163-kernel-problems)
- [16.4 Runtime tests](book/chapters/16-debugging-and-testing.md#164-runtime-tests)
- [16.5 What to test for every release](book/chapters/16-debugging-and-testing.md#165-what-to-test-for-every-release)

**[Chapter 17: Boot, upgrade, and recovery](book/chapters/17-boot-and-upgrade.md)**<br>
Boot sequence, overlay, `sysupgrade` in detail, A/B updates, fleets, and recovery.

- [17.1 Boot sequence](book/chapters/17-boot-and-upgrade.md#171-boot-sequence)
- [17.2 The overlay](book/chapters/17-boot-and-upgrade.md#172-the-overlay)
- [17.3 sysupgrade](book/chapters/17-boot-and-upgrade.md#173-sysupgrade)
- [17.4 Platform code](book/chapters/17-boot-and-upgrade.md#174-platform-code)
- [17.5 Compatibility versions](book/chapters/17-boot-and-upgrade.md#175-compatibility-versions)
- [17.6 A tested upgrade](book/chapters/17-boot-and-upgrade.md#176-a-tested-upgrade)
- [17.7 Power loss and A/B updates](book/chapters/17-boot-and-upgrade.md#177-power-loss-and-ab-updates)
- [17.8 Fleet updates](book/chapters/17-boot-and-upgrade.md#178-fleet-updates)
- [17.9 Recovery](book/chapters/17-boot-and-upgrade.md#179-recovery)

### Part V: Practice

**[Chapter 18: Labs](book/chapters/18-labs.md)**<br>
Six guided exercises, from a custom image to a full source build.

- [Lab 1: a custom image without compiling](book/chapters/18-labs.md#lab-1-a-custom-image-without-compiling)
- [Lab 2: a ubus service with the SDK](book/chapters/18-labs.md#lab-2-a-ubus-service-with-the-sdk)
- [Lab 3: a kernel module](book/chapters/18-labs.md#lab-3-a-kernel-module)
- [Lab 4: upgrade test](book/chapters/18-labs.md#lab-4-upgrade-test)
- [Lab 5: reproducibility](book/chapters/18-labs.md#lab-5-reproducibility)
- [Lab 6: full build from source](book/chapters/18-labs.md#lab-6-full-build-from-source)

**[Chapter 19: Capstone: a product on the OpenWrt One](book/chapters/19-capstone.md)**<br>
A complete product project for the OpenWrt One.

- [19.1 Requirements](book/chapters/19-capstone.md#191-requirements)
- [19.2 Repository layout](book/chapters/19-capstone.md#192-repository-layout)
- [19.3 The meta package](book/chapters/19-capstone.md#193-the-meta-package)
- [19.4 The seed](book/chapters/19-capstone.md#194-the-seed)
- [19.5 The build script](book/chapters/19-capstone.md#195-the-build-script)
- [19.6 What a full build produced](book/chapters/19-capstone.md#196-what-a-full-build-produced)
- [19.7 First installation and recovery](book/chapters/19-capstone.md#197-first-installation-and-recovery)
- [19.8 Release checklist](book/chapters/19-capstone.md#198-release-checklist)

### Appendices

**[Appendix A: Command reference](book/chapters/A-commands.md)**<br>
Make goals, scripts, and target commands.

- [Build](book/chapters/A-commands.md#build)
- [Packages](book/chapters/A-commands.md#packages)
- [Kernel](book/chapters/A-commands.md#kernel)
- [Cleaning](book/chapters/A-commands.md#cleaning)
- [Scripts](book/chapters/A-commands.md#scripts)
- [Target](book/chapters/A-commands.md#target)

**[Appendix B: Glossary and checklists](book/chapters/B-glossary-and-checklists.md)**<br>
Terms, and checklists for packages, devices, and releases.

- [Glossary](book/chapters/B-glossary-and-checklists.md#glossary)
- [Checklist: new package](book/chapters/B-glossary-and-checklists.md#checklist-new-package)
- [Checklist: new device](book/chapters/B-glossary-and-checklists.md#checklist-new-device)
- [Checklist: release](book/chapters/B-glossary-and-checklists.md#checklist-release)

**[Appendix C: References](book/chapters/C-references.md)**<br>
Sources, and how each statement was checked.

- [Primary source](book/chapters/C-references.md#primary-source)
- [Documentation](book/chapters/C-references.md#documentation)
- [How the statements were checked](book/chapters/C-references.md#how-the-statements-were-checked)

## Examples

| Path | Content |
| --- | --- |
| [`examples/hello-ubus`](examples/hello-ubus/Makefile) | C daemon with ubus API, UCI configuration, procd service, and its own user |
| [`examples/kmod-hello`](examples/kmod-hello/Makefile) | out-of-tree kernel module |
| [`examples/imagebuilder`](examples/imagebuilder/files/etc/uci-defaults/90-lab) | file overlay with a first-boot script that is safe for upgrades |
| [`examples/qemu-boot-test.py`](examples/qemu-boot-test.py) | boots an x86/64 image, runs commands, and tests `sysupgrade` |

## Create the PDF

```console
$ sudo apt install pandoc graphviz weasyprint
$ python3 scripts/markdown_to_pdf.py
```

The result is `book/openwrt-build-system.pdf`. The script first renders the
diagrams, then checks all figures and links, and stops if one is broken.

| Command | Purpose |
| --- | --- |
| `python3 scripts/markdown_to_pdf.py --check` | check links and figures only |
| `python3 scripts/markdown_to_pdf.py --diagrams-only` | render the diagrams only |
| `python3 scripts/markdown_to_pdf.py --engine chrome` | use Chrome or Chromium instead of WeasyPrint |
| `python3 scripts/markdown_to_pdf.py -o out.pdf book/chapters/06-packages.md` | convert selected chapters |

## Repository layout

```text
README.md                    this file
book/chapters/               text, one file per chapter
book/diagrams/src/           diagram sources (Graphviz .dot, sequence .seq)
book/diagrams/*.svg          rendered diagrams
book/style/print.css         PDF style
book/other/                  local reference documents, not in Git
examples/                    packages and test tools used in the book
scripts/markdown_to_pdf.py   Markdown to PDF
scripts/seqdiag.py           sequence diagram renderer
```
