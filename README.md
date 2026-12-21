# n2f-6.12-port

[English](README.md) | [**中文**](README.zh-CN.md)

Notes from my attempt to port mainline Linux 6.12 to the OPPO Find N2 Flip (MT6983 / Dimensity 9000+).

This is early bring-up. **It does not work yet** — there is no bootable 6.12, let alone a daily-driver build. The repo holds the offline analysis and verification scripts I wrote along the way, my porting notes, a couple of driver sources and some offline check data. No kernel images and nothing flashable.

## Why

The device is a Find N2 Flip (CPH2437 / PGT110), ships with kernel 5.10 and Android 16. Community kernels for it are all modified vendor 5.10 trees, and most of them have been stale for a while.

The route I want to try is to start from ACK 6.12 (`android16-6.12-2025-12_r1`, Linux 6.12.58) and bring back the pieces this board actually needs, one at a time: watchdog first, then clocks, pinctrl, SPMI/PMIC, USB, UFS, display, and Android at the end. If it ever boots properly, that gets me the newer scheduler, memory management and standard F2FS.

Why this route, and how it compares to the alternatives (keep patching 5.10, pure upstream, third-party GKI), is in `docs/kernel-routes-comparison.md` and `docs/mainline-optimization-feasibility.md`. Most notes are in Chinese; the docs index is `docs/README.md`.

## Where it stands

As of 2026-12-17. The full list is in `STATUS.md` (also Chinese). The short version:

**In QEMU the kernel now reaches PID1, writes ramoops and keeps a heartbeat going for close to 100 seconds. On the phone an earlier stage reached userspace and registered the MTU3 device controller, but the host side never enumerated a serial port. Still a long way from booting Android on the device.**

What actually works so far:

- The ACK 6.12.58 r1 reference kernel builds in WSL with Kleaf; hashes of `Image` and `Module.symvers` are recorded.
- The first ported vendor module, `mtk_wdt.ko`, builds against the 6.12 DDK and passes offline checks for vermagic, BTF, OF alias and 25 CRCs. Probe / watchdog feeding / reboot on real hardware are untested.
- `verify-ddk-imports.py` does the module ABI accounting: ELF structure, `.modinfo`, `.BTF`, EXTENDED_MODVERSIONS CRCs and symbol dependency closure. It caught a lot of silly mistakes during module porting.
- The earlier on-device experiment combined 6.12 with a hand-written static `/init` and six modules. Clocks, SPMI/PMIC, XSPHY and MTU3 all probed, UDC registration and D+ pull-up showed up in the log. It got stuck at host-side enumeration: no ACM port ever appeared.
- Later I found a linker problem: the old build used `LDFLAGS_vmlinux=--threads=1`, which overrode the ARM64 link flags and produced an `ET_EXEC` vmlinux with no KASLR relocation. Switching to `LD=ld.lld --threads=1` fixed it, and QEMU now reaches PID1. That fix has not been tested on the phone yet.
- One strict full-tree build went through with 109 core modules and 305 vendor modules, 23,153 CRCs matching. That was against the old core; the full module set has not been re-verified with the new core.

What does not work:

- Failed on-device attempts usually leave no log at all — pstore is often empty, and the only way to read anything is to flash back the stock boot. The root cause of most failures is still unknown.
- The integrated candidate reboots after the first screen on the device (older versions dropped into fastboot). Everything was rolled back.
- Replacing the boot logo with visible logs did not happen. The clear-screen, write barrier and stage logging code is in place, but DSI/CMDQ refresh takeover is not implemented, so I cannot claim anything would appear on the screen.
- Display, touch, UFS mount, charging, camera and modem: none of them are wired up. Android boot has not started.

## Layout

```
README.md                       this file (English)
README.zh-CN.md                 Chinese version
STATUS.md                       milestones and evidence status (Chinese)
docs/                           notes and research, see docs/README.md
  development-log.md            reverse-chronological dev log
  handover-2026-12-06.md        ACK reference build + first WDT module
  bringup-handover-2026-12-07.md  early bring-up: ramdisk + USB ACM
  analysis/mt6983-branch-comparison.html  quantitative comparison of 13 OPPO branches
scripts/
  bringup/                      hand-written /init, ramdisk/boot v4 packing, ABI and boot verifiers
  audit/                        boot-chain / storage / route audits, reference build script
  wdt/                          mtk_wdt port source, BUILD.bazel, policy tests, stock drivers for comparison
data/                           snapshots of offline audit output
```

## Running the scripts

All offline, none of them touch or flash the phone. Python 3.10+, standard library only.

```bash
# module ABI verification
python scripts/bringup/verify-ddk-imports.py \
    --reference <reference artifact dir> \
    --out <fresh output dir> \
    [--symvers <vendor Module.symvers>] \
    [--require-alias file.ko=compatible-string] \
    a.ko b.ko

# offline boot v4 / cpio / dtb parsing, JSON only
python scripts/bringup/verify-n2f-temp-boot.py --help
python scripts/audit/audit-boot-modules.py --help
```

`mtk_wdt.c` needs Android Clang and a Kleaf DDK setup to build.

## Why no images or kernel trees

The ACK and OPPO vendor trees are tens of GB and belong to their upstreams anyway; sync them at the pinned commits yourself. The experiment images were only tried on this one phone and are incomplete, so putting them here would just invite someone to flash them by mistake. Commits, configs and scripts are in the repo, and the audit results under `data/` can be re-checked against them.

## Next

1. Get logs off the phone (WDT takeover / pstore retention) — first things first.
2. Get the fixed core to userspace reliably on the device and pull USB ACM or first-screen logs.
3. Bring back the provider group (clocks, pinctrl, SPMI/PMIC, reset), then UFS and the display refresh path.
4. Android init last.

Every step needs its own verification. Nothing here is a claim that it is usable.

## Misc

- Paths like `E:/`, `F:/`, `\\wsl.localhost\...` in the notes are from my machine at the time; left as-is for the record.
- Driver sources under `scripts/wdt/` belong to their original authors — see file headers.
- No license attached; check the upstream licenses of whatever is reused here.
