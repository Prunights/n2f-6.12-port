#!/usr/bin/env python3
"""Compile and verify the offline N2F ACM initramfs; never creates a boot image."""
import argparse
import gzip
import hashlib
import json
import re
import shutil
import stat
import struct
import subprocess
import sys
from pathlib import Path

PIN = "67fe3c9df146f5752b3cd5c69c8e0460221a8018"
SOURCE = Path(__file__).resolve().parent
MODULES = (
    ("top-clock-spmi-offline", "clk-mt6983-p0.ko"),
    ("pmif-controller-offline", "spmi-mtk-pmif.ko"),
    ("mt6373-power-offline", "mtk-spmi-pmic.ko"),
    ("mt6373-power-offline", "mt6373-regulator.ko"),
    ("usb-phy-offline", "phy-mtk-xsphy.ko"),
    ("mtu3-device-offline", "mtu3-n2f-device-log.ko"),
)
SYSCALLS = ("ioctl", "mknodat", "mkdirat", "symlinkat", "mount", "openat", "close",
            "getdents64", "read", "write", "nanosleep", "clock_gettime", "finit_module", "getpid", "exit_group")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def macro(paths, key):
    for path in paths:
        mat = re.search(r"^#define[ \t]+" + re.escape(key) +
                        r"[ \t]+\(?(-?(?:0x[0-9a-fA-F]+|[0-9]+))[UlLu]*\b",
                        path.read_text(encoding="utf-8"), re.M)
        if mat:
            raw = mat[1]
            base = 16 if raw.startswith("0x") else 8 if len(raw) > 1 and raw[0] == "0" else 10
            return int(raw, base)
    raise ValueError(f"no literal in pinned UAPI: {key}")


def generated(common, work, release, sel_base=0, wdt=False):
    inc = common / "include/uapi"
    ag = inc / "asm-generic"
    nums = {"NR_" + n: macro([ag / "unistd.h"], "__NR_" + n) for n in SYSCALLS}
    src = (SOURCE / "n2f-acm-init.c").read_text(encoding="utf-8")
    assert set(re.findall(r"\bS\(([a-z0-9_]+),", src)) - {"n"} == set(SYSCALLS)
    nums["AT_FDCWD"] = macro([inc / "linux/fcntl.h"], "AT_FDCWD")
    for name in ("O_RDONLY", "O_WRONLY", "O_RDWR", "O_CLOEXEC", "O_NOFOLLOW", "O_NOCTTY", "O_NONBLOCK", "O_DIRECTORY"):
        nums[name] = macro([common / "arch/arm64/include/uapi/asm/fcntl.h", ag / "fcntl.h"], name)
    for name in ("MS_NOSUID", "MS_NODEV", "MS_NOEXEC"):
        nums[name] = macro([inc / "linux/mount.h"], name)
    nums["CLOCK_MONOTONIC"] = macro([inc / "linux/time.h"], "CLOCK_MONOTONIC")
    for name in ("ENOENT", "EINVAL", "ENOSYS", "ENOSPC", "EIO", "EBUSY", "EAGAIN", "EINTR", "EPIPE", "EPERM", "EKEYREJECTED"):
        nums[name] = macro([ag / "errno-base.h", ag / "errno.h"], name)
    for group, names in [(ag / "ioctls.h", ["TCGETS", "TCSETS"]), (ag / "termbits.h", ["NCCS"]),
                         (inc / "linux/stat.h", ["S_IFCHR"]), (inc / "dt-bindings/phy/phy.h", ["PHY_TYPE_USB2"])]:
        if not group.is_file() and group.name == "phy.h":
            group = common / "include/dt-bindings/phy/phy.h"
        for n in names:
            nums[n] = macro([group], n)
    assert nums["O_NOFOLLOW"] == 0o100000 and nums["O_DIRECTORY"] == 0o40000 and nums["NCCS"] == 19
    tty = common / "drivers/tty/tty_io.c"
    assert re.search(r'MKDEV\(TTYAUX_MAJOR,\s*1\),\s*1,\s*"/dev/console"', tty.read_text())
    console_major = macro([inc / "linux/major.h"], "TTYAUX_MAJOR")
    serial = common / "drivers/usb/gadget/legacy/serial.c"
    identity = {k: f"0x{v:x}" for k, v in {
        "VID": macro([serial], "GS_VENDOR_ID"), "PID": macro([serial], "GS_CDC_PRODUCT_ID"),
        "CLASS": macro([inc / "linux/usb/ch9.h"], "USB_CLASS_COMM"),
    }.items()}
    paths = ["/modules/" + name for _, name in MODULES]
    (work / "acm-uapi.h").write_text("\n".join(f"#define N2F_{k} {v}" for k, v in sorted(nums.items())) + "\n", encoding="ascii")
    flags = [f"#define N2F_KERNEL_RELEASE {json.dumps(release)}",
             f'#define N2F_USB_TEST_VID {json.dumps(identity["VID"])}',
             f'#define N2F_USB_TEST_PID {json.dumps(identity["PID"])}',
             f'#define N2F_USB_CDC_CLASS {json.dumps(identity["CLASS"])}',
             "#define N2F_MODULE_PATHS " + ", ".join(json.dumps(s) for s in paths),
             f"#define N2F_SEL_BASE {sel_base}ul",
             f"#define N2F_ENABLE_WDT {int(wdt)}",
             '#define N2F_WDT_PATH "/modules/mtk_wdt.ko"',
             '#define N2F_WDT_DIAG "/sys/bus/platform/devices/1c007000.watchdog/n2f_diag"',
             '#define N2F_WDT_CORE_HANDLE "/sys/module/watchdog/parameters/handle_boot_enabled"',
             '#define N2F_WDT_CORE_TIMEOUT "/sys/module/watchdog/parameters/open_timeout"']
    (work / "acm-build.h").write_text("\n".join(flags) + "\n", encoding="ascii")
    meta = {"uapi": nums, "kernel_release": release, "module_paths": paths, "sel_base": sel_base,
            "cdc_test_identity": identity, "console_device": [console_major, 1],
            "wdt_enabled": wdt, "wdt_module_path": "/modules/mtk_wdt.ko",
            "wdt_diag_path": "/sys/bus/platform/devices/1c007000.watchdog/n2f_diag",
            "wdt_core_handle": "/sys/module/watchdog/parameters/handle_boot_enabled",
            "wdt_core_timeout": "/sys/module/watchdog/parameters/open_timeout"}
    (work / "build-inputs.json").write_text(json.dumps(meta, indent=2), encoding="ascii")
    return meta


def input_modules(lab, mtu3_dir=None, wdt_dir=None, phy_dir=None):
    ref = lab / "ack-r1-local-build-03/reference-only"
    enabled = {r[7:-2] for r in (ref / "kernel.config").read_text().splitlines() if r.startswith("CONFIG_") and r.endswith("=y")}
    assert {"BLK_DEV_INITRD", "RD_GZIP", "PROC_FS", "SYSCTL", "SYSFS", "OF_KOBJ", "TTY", "TMPFS",
            "PRINTK", "USB_GADGET", "USB_CONFIGFS", "USB_CONFIGFS_ACM", "USB_LIBCOMPOSITE",
            "USB_F_ACM", "USB_U_SERIAL", "CONFIGFS_FS", "MODULES"} <= enabled
    assert "DEVTMPFS" not in enabled
    sym = sha((ref / "Module.symvers").read_bytes())
    inputs, metadata, releases = {}, [], set()
    modules = list(MODULES)
    if wdt_dir is not None:
        assert {"WATCHDOG", "WATCHDOG_CORE", "WATCHDOG_HANDLE_BOOT_ENABLED"} <= enabled
        assert "CONFIG_WATCHDOG_OPEN_TIMEOUT=0" in (ref / "kernel.config").read_text().splitlines()
        modules.insert(0, ("", "mtk_wdt.ko"))
    for d, name in modules:
        directory = (wdt_dir if name == "mtk_wdt.ko" else
                     mtu3_dir if mtu3_dir is not None and name == "mtu3-n2f-device-log.ko" else
                     phy_dir if phy_dir is not None and name == "phy-mtk-xsphy.ko" else lab / "bringup/p0" / d)
        abi = json.loads((directory / "abi-check.json").read_text())
        assert abi["reference_commit"] == PIN and abi["reference_symvers_sha256"] == sym
        row = next(x for x in abi["modules"] if x["file"] == name)
        data = (directory / name).read_bytes()
        assert len(data) == row["bytes"] and sha(data) == row["sha256"]
        assert row["btf_bytes"] > 0 and not row["signature_trailer"] and row["crc_imports"] > 0
        releases.add(row["vermagic"])
        inputs[name] = data
        metadata.append({"file": f"modules/{name}", "input": str(directory / name), "bytes": len(data),
                         "sha256": row["sha256"], "crc_imports": row["crc_imports"]})
    assert len(releases) == 1
    return inputs, metadata, next(iter(releases)).split(" ", 1)[0], sym


def elf_check(b):
    assert b[:6] == b"\x7fELF\x02\x01"
    kind, machine = struct.unpack_from("<HH", b, 16)
    assert (kind, machine) == (2, 183)
    entry, off = struct.unpack_from("<QQ", b, 24)
    size, count = struct.unpack_from("<HH", b, 54)
    assert size == 56 and 0 < count < 64 and off + size*count <= len(b)
    xp = False
    for i in range(count):
        kind, flags, pos, start, _, filesz, memsz, _ = struct.unpack_from("<II6Q", b, off+i*size)
        assert kind not in (2, 3) and pos+filesz <= len(b)  # No dynamic image or interpreter.
        if kind == 1:
            assert (flags & 3) != 3
            xp = xp or bool(flags & 1 and start <= entry < start+filesz <= start+memsz)
        if kind == 0x6474e551:
            assert not flags & 1
    assert xp
    return {"machine": "AArch64", "static": True, "entry": hex(entry), "bytes": len(b), "sha256": sha(b)}


def newc(rows):
    out = bytearray()
    for i, (name, mode, dmaj, dmin, data) in enumerate([*rows, ("TRAILER!!!", 0, 0, 0, b"")], 1):
        nb = name.encode("ascii") + b"\0"
        fields = (i, mode, 0, 0, 2 if stat.S_ISDIR(mode) else 1, 0, len(data), 0, 0, dmaj, dmin, len(nb), 0)
        out += b"070701" + "".join(f"{x:08x}" for x in fields).encode("ascii") + nb
        out += b"\0" * ((-len(out)) % 4)
        out += data
        out += b"\0" * ((-len(out)) % 4)
    return bytes(out)


def unpack_newc(data):
    rows, offset = [], 0
    while offset + 110 <= len(data):
        assert data[offset:offset+6] == b"070701"
        f = [int(data[offset+6+8*i:offset+14+8*i], 16) for i in range(13)]
        offset += 110
        n, size = f[11], f[6]
        assert n > 0 and offset+n <= len(data) and data[offset+n-1] == 0
        name = data[offset:offset+n-1].decode("ascii")
        offset = (offset+n+3) & ~3
        assert offset+size <= len(data)
        b = data[offset:offset+size]
        offset = (offset+size+3) & ~3
        if name == "TRAILER!!!":
            assert offset == len(data) and not size
            return rows
        assert not name.startswith("/") and ".." not in name.split("/") and f[2:4] == [0, 0]
        rows.append((name, f[1], f[9], f[10], b))
    raise ValueError("missing CPIO trailer")


def main():
    ap = argparse.ArgumentParser()
    for key in ("lab", "common", "clang", "work", "out"):
        ap.add_argument("--" + key, type=Path, required=True)
    ap.add_argument("--sel-base", default="0")
    ap.add_argument("--mtu3-dir", type=Path, help="new ABI-verified diagnostic module directory")
    ap.add_argument("--wdt-dir", type=Path, help="optional ABI-verified early WDT takeover module")
    ap.add_argument("--phy-dir", type=Path, help="optional ABI-verified readonly PHY observer module")
    ap.add_argument("--baseline-dir", type=Path, help="frozen initramfs used for an explicit module-delta check")
    ap.add_argument("--baseline-change", choices=["modules/phy-mtk-xsphy.ko"],
                    help="allow exactly this existing module entry to differ from the frozen baseline")
    args = ap.parse_args()
    assert (args.wdt_dir is None and args.phy_dir is None) or args.baseline_dir is not None, "module diagnostic extension requires a frozen baseline"
    assert args.baseline_change is None or args.phy_dir is not None, "baseline-change is only supported for an explicit PHY observer"
    assert args.phy_dir is None or args.baseline_change == "modules/phy-mtk-xsphy.ko", "PHY observer must explicitly compare only the USB2 PHY module"
    assert args.baseline_change is None or args.baseline_dir is not None, "a changed module must be compared with a frozen baseline"
    assert int(args.sel_base, 0) in (0, 0x11201000, 0x11211000), "unknown MAC selector"
    assert args.work.parent.is_dir() and args.out.parent.is_dir()
    assert not args.work.exists() and not args.out.exists()
    git = ["git", "-C", str(args.common)]
    assert subprocess.check_output([*git, "rev-parse", "HEAD"], text=True, timeout=10).strip() == PIN
    assert not subprocess.check_output([*git, "status", "--porcelain"], timeout=30)
    clang = args.clang
    assert clang.is_file() and (clang.parent / "ld.lld").is_file()
    gcc = shutil.which("gcc")
    assert gcc, "native mock-test compiler is required"
    mods, module_manifest, release, sym = input_modules(args.lab, args.mtu3_dir, args.wdt_dir, args.phy_dir)
    args.work.mkdir()
    inputs = generated(args.common, args.work, release, sel_base=int(args.sel_base, 0), wdt=args.wdt_dir is not None)
    code = SOURCE / "n2f-acm-init.c"
    obj = args.work / "init-aarch64.elf"
    shared = args.work / "acm-init-host-test.so"
    options = ["-I" + str(args.work), "-O2", "-Wall", "-Wextra", "-Werror", "-fno-builtin"]
    subprocess.run([str(clang), "--target=aarch64-linux-gnu", "-B" + str(clang.parent),
                    "-fuse-ld=lld", *options, "-ffreestanding", "-fno-stack-protector",
                    "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-pie",
                    "-nostdlib", "-static", "-Wl,-e,_start,--build-id=none,-z,noexecstack",
                    str(code), "-o", str(obj)], check=True, timeout=60)
    init = obj.read_bytes()
    elf = elf_check(init)
    subprocess.run([gcc, *options, "-DN2F_SELFTEST", "-shared", "-fPIC", str(code), "-o", str(shared)], check=True, timeout=30)
    tests = json.loads(subprocess.check_output([
        sys.executable, str(SOURCE / "test-acm-init.py"), str(shared),
        str(args.work / "build-inputs.json"), str(args.lab / "bringup/p0/mtu3-stock-dt.json")
    ], text=True, timeout=30))
    assert tests["all_passed"] and not tests["runtime_device_or_kernel_used"]
    archive_items = [(d, stat.S_IFDIR | 0o755, 0, 0, b"") for d in ("dev", "proc", "sys", "modules")]
    archive_items += [("dev/console", stat.S_IFCHR | 0o600, *inputs["console_device"], b""),
                      ("init", stat.S_IFREG | 0o755, 0, 0, init)]
    archive_items += [("modules/" + name, stat.S_IFREG | 0o444, 0, 0, data) for name, data in mods.items()]
    raw = newc(archive_items)
    gz = gzip.compress(raw, compresslevel=9, mtime=0)
    assert gzip.compress(raw, compresslevel=9, mtime=0) == gz
    assert unpack_newc(gzip.decompress(gz)) == archive_items
    baseline_proof = None
    if args.baseline_dir is not None:
        baseline = json.loads((args.baseline_dir / "validation.json").read_text())
        assert baseline["reference_commit"] == PIN and baseline["reference_symvers_sha256"] == sym
        assert baseline["selected_mac_base"] == hex(int(args.sel_base, 0))
        assert baseline["kernel_release"] == release and baseline["host_mock_tests"]["all_passed"]
        old_module_rows = {r["file"]: r for r in baseline["module_load_order"]}
        new_module_rows = {r["file"]: r for r in module_manifest}
        assert set(old_module_rows) <= set(new_module_rows), "baseline module was removed"
        baseline_has_wdt = "modules/mtk_wdt.ko" in old_module_rows
        assert not baseline_has_wdt or args.wdt_dir is not None, "baseline WDT takeover must remain present"
        expected_added_modules = ({"modules/mtk_wdt.ko"} if args.wdt_dir is not None and not baseline_has_wdt else set())
        assert set(new_module_rows) - set(old_module_rows) == expected_added_modules
        fields = ("file", "bytes", "sha256", "crc_imports")
        module_changes = [name for name in old_module_rows
                          if {k: old_module_rows[name][k] for k in fields} !=
                             {k: new_module_rows[name][k] for k in fields}]
        expected_module_change = args.baseline_change if args.baseline_change else None
        assert module_changes == ([expected_module_change] if expected_module_change else []), module_changes
        old_gz = (args.baseline_dir / baseline["archive"]["name"]).read_bytes()
        assert sha(old_gz) == baseline["archive"]["sha256"]
        old_rows = {r[0]: r[1:] for r in unpack_newc(gzip.decompress(old_gz))}
        new_rows = {r[0]: r[1:] for r in archive_items}
        assert set(old_rows) <= set(new_rows), "baseline CPIO entry was removed"
        assert set(new_rows) - set(old_rows) == expected_added_modules
        changed = [k for k in old_rows if old_rows[k] != new_rows[k]]
        expected_changed = (["init"] if expected_added_modules else [])
        if expected_module_change:
            expected_changed.append(expected_module_change)
        assert changed == expected_changed, changed
        baseline_proof = {"baseline_directory": str(args.baseline_dir),
                          "baseline_archive_sha256": sha(old_gz),
                          "baseline_modules": len(old_module_rows), "new_modules": len(new_module_rows),
                          "added_entries": sorted(expected_added_modules),
                          "changed_module_entries": list(module_changes),
                          "changed_entries": changed,
                          "unchanged_usb_modules": 6 - len(module_changes),
                          "changed_usb_modules": len(module_changes),
                          "existing_modes_and_devices_unchanged": True}
    assert not subprocess.check_output([*git, "status", "--porcelain"], timeout=30)
    result = {"scope": "offline initramfs only; not a boot image or flash deliverable", "reference_commit": PIN,
              "reference_symvers_sha256": sym, "kernel_release": release, "init_elf": elf,
              "archive": {"name": "n2f-acm-log-ramdisk.cpio.gz", "sha256": sha(gz), "bytes": len(gz),
                          "unpacked_bytes": len(raw), "entries": [x[0] for x in archive_items]},
              "module_load_order": module_manifest, "init_source_sha256": sha(code.read_bytes()),
              "builder_source_sha256": sha(Path(__file__).read_bytes()),
              "test_source_sha256": sha((SOURCE / "test-acm-init.py").read_bytes()),
              "selected_mac_base": hex(int(args.sel_base, 0)), "single_variable_baseline": baseline_proof,
              "diagnostic_contract": {"kmsg_policy": "on with readback", "heartbeat_seconds": 5,
                                      "failure": "stage + errno then PID1 exit",
                                      "hardware_control_changes": args.wdt_dir is not None,
                                      "wdt": "early inherited-only takeover, kernel boot keepalives, no userspace watchdog open" if args.wdt_dir else "not included",
                                      "phy_readonly_observer": args.phy_dir is not None,
                                      "phy_register_write_policy_changed": False,
                                      "usb_hardware_control_changes": False,
                                      "reset_cause_register": "not decoded: no source-verified status definition"},
              "host_mock_tests": tests, "usb_test_identity": inputs["cdc_test_identity"],
              "production_usb_identity": False, "modified_device_tree_written": False,
              "external_connector_selected": False, "boot_image_built": False, "device_tested": False}
    args.out.mkdir()
    (args.out / result["archive"]["name"]).write_bytes(gz)
    with (args.out / "validation.json").open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps({"ARM64_init_bytes": len(init), "archive_bytes": len(gz),
                      "archive_entries": len(archive_items), "CRC_records": sum(m["crc_imports"] for m in module_manifest),
                      "mock_passed": len(tests["cases"]), "runtime_device": False, "output": str(args.out)}))


if __name__ == "__main__":
    main()
