#!/usr/bin/env python3
"""Capture pinned public reference text for offline route review; never execute it."""
import argparse
import concurrent.futures
import hashlib
import json
import re
import struct
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen

REPO = "BkaNeko/xaga-6.12-kernel"
PIN = "499570b05bedcdfa3156cc90801ed96e4a7a91c2"
PATHS = [
    "README.md",
    "kernel/xaga/docs/17-gki-rebuild.md",
    "kernel/xaga/docs/13-hardware-boot-fixes.md",
    "kernel/xaga/scripts/gki-reference.sh",
    "kernel/xaga/scripts/gki-device-config.sh",
    "kernel/xaga/scripts/gki-device-build.sh",
    "kernel/xaga/scripts/gki-vendor-config.py",
    "kernel/xaga/scripts/pack-gki-boot.py",
    "kernel/xaga/scripts/pack-gki-vendor-boot.py",
    "kernel/xaga/scripts/modules-load-normal.txt",
    "kernel/xaga/scripts/modules-load-recovery.txt",
    "kernel/xaga/scripts/dtb.sh",
    "kernel/xaga/scripts/toolchain.sh",
]


def fetch(url):
    req = Request(url, headers={"User-Agent": "n2f-offline-route-audit", "Accept": "application/vnd.github+json"})
    with urlopen(req, timeout=90) as response:
        data = response.read()
        return data, response.status, response.geturl()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--review-only", action="store_true", help="review previously captured texts and local evidence without network")
    ap.add_argument("--root", type=Path, help="existing WSL ACK checkout for read-only revision checks")
    args = ap.parse_args()
    if args.review_only:
        assert args.root and args.root.is_dir() and args.out.is_dir()
        review(args.out, args.root)
        return
    assert args.out.parent.is_dir() and not args.out.exists()
    args.out.mkdir()
    # Pin was separately confirmed from the repository commits/main API.
    # This capture uses raw immutable URLs, not the rate-limited REST API.

    def capture(path):
        url = "https://raw.githubusercontent.com/" + REPO + "/" + PIN + "/" + path
        raw, status, final_url = fetch(url)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert status == 200 and len(raw) > 0, path
        name = path.replace("/", "__") + ".txt"
        with (args.out / name).open("xb") as f:
            f.write(raw)
        return {"path": path, "local_file": name, "url": url, "http_status": status,
                "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                "git_blob_computed": blob, "independent_git_blob_comparison": False}

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(capture, PATHS))
    result = {"generated_at": datetime.now().astimezone().isoformat(), "repository": REPO,
              "pinned_commit": PIN,
              "scope": "public pinned source and author reports; no reference scripts executed; no phone access",
              "commit_confirmation": "separate API read in this session; downloader does not re-query HEAD",
              "files": rows,
              "limits": ["author reports are not independent reproduction", "local log paths in upstream documents are not automatically public raw evidence",
                         "no implication that xaga device binaries or DT are compatible with n2f"]}
    with (args.out / "source-manifest.json").open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({"captured": len(rows), "commit": PIN,
                      "pinned_raw_downloads_complete": True, "out": str(args.out)}))


def review(evidence, root):
    lab = Path(__file__).resolve().parent
    report_path = lab / "reference-route-review-20261207.json"
    assert not report_path.exists()
    digest = lambda data: hashlib.sha256(data).hexdigest()
    load = lambda path: json.loads(path.read_text())
    manifest = load(evidence / "source-manifest.json")
    for row in manifest["files"]:
        assert digest((evidence / row["local_file"]).read_bytes()) == row["sha256"]
    remote_file = lambda name: evidence / (name.replace("/", "__") + ".txt")
    scripts = "kernel/xaga/scripts/"
    lists = {}
    for mode in ["normal", "recovery"]:
        path = remote_file(scripts + "modules-load-" + mode + ".txt")
        names = [s.strip() for s in path.read_text().splitlines() if s.strip() and not s.startswith("#")]
        assert len(names) == len(set(names))
        lists[mode] = {"count": len(names), "wdt_first": names[0] == "mtk_wdt.ko", "modules": names}
    ref = lab / "ack-r1-local-build-03/reference-only"
    checksum_rows = [line.split() for line in (ref / "SHA256SUMS").read_text().splitlines() if line.strip()]
    rehashed = {}
    for expected, name in checksum_rows:
        actual = digest((ref / name).read_bytes())
        assert actual == expected, name
        rehashed[name] = actual
    resolved = ET.parse(lab / "ack-r1-local-build-03/manifest-resolved.xml")
    selected = {"common", "build/kernel", "prebuilts/clang/host/linux-x86", "prebuilts/rust", "prebuilts/ndk-r26"}
    revisions = []
    for project in resolved.findall("project"):
        if project.attrib["path"] not in selected:
            continue
        path = root / project.attrib["path"]
        actual = subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
        assert actual == project.attrib["revision"]
        status = subprocess.check_output(["git", "-C", str(path), "status", "--porcelain"], text=True)
        revisions.append({"path": str(path), "commit": actual, "tracked_status": status})
        if project.attrib["path"] == "common":
            assert not status
    assert len(revisions) == 5
    config_text = (ref / "kernel.config").read_text()
    cfg = dict(re.findall(r"^(CONFIG_[A-Z0-9_]+)=(.*)$", config_text, re.M))
    config_keys = ["CONFIG_CC_VERSION_TEXT", "CONFIG_RUSTC_VERSION_TEXT", "CONFIG_ARM64_4K_PAGES", "CONFIG_RUST", "CONFIG_CFI_CLANG", "CONFIG_DEBUG_INFO_BTF", "CONFIG_TRIM_UNUSED_KSYMS", "CONFIG_LTO_NONE", "CONFIG_ANDROID_BINDER_IPC", "CONFIG_SCSI_UFSHCD", "CONFIG_SCSI_UFS_MEDIATEK", "CONFIG_PHY_MTK_UFS", "CONFIG_MTK_IOMMU", "CONFIG_DRM_MEDIATEK"]
    vendor = lab.parent / "reference/n2f-usb-20261206/vendor_boot_a.img"
    data = vendor.read_bytes()
    assert data[:8] == b"VNDRBOOT"
    table_size, count, entry_size, config_size = struct.unpack_from("<4I", data, 2112)
    raw_init = (lab / "bringup/ramdisk-acm-src/n2f-acm-init.c").read_text()
    exec_calls = re.findall(r"S\(exec(?:ve|veat)\b", raw_init)
    assert not exec_calls
    evidence_paths = [
        lab / "ack-r1-local-build/kleaf-build.log", lab / "ack-r1-local-build-02/kleaf-build.log",
        lab / "ack-r1-local-build-03/kleaf-build.log", ref / "artifact-checks.txt",
        lab / "bringup/ramdisk-acm-src/n2f-acm-init.c", lab / "module-audit.txt",
        lab / "bringup/p0/v13-preflight-20261207.json",
        lab.parent / "reference/n2f-usb-20261206/fstab.mt6983",
        lab.parent / "reference/n2f-usb-20261206/boot-layout.txt",
        lab / "bringup/p0/live-v11-usb0-20261207-0638/console-ramoops-0.log",
        remote_file("kernel/xaga/docs/17-gki-rebuild.md"),
        remote_file(scripts + "gki-device-config.sh"),
        remote_file(scripts + "pack-gki-vendor-boot.py"),
    ]
    keywords = ["sys.boot_completed=1", "未清除", "CONFIG_", "Required xaga", "count != 1", "Non-module cpio", "Run /init", "init start", "SANITY CHECK", "failed to register PMU", "does not exist", "no such package", "Build completed successfully", "Full STG", "first_stage_mount", "fileencryption=", "S(mount", "__start", "void _start"]
    evidence_rows = []
    for path in evidence_paths:
        payload = path.read_bytes()
        lines = payload.decode("utf-8").splitlines()
        hits = [{"line": n, "text": text} for n, text in enumerate(lines, 1) if any(k in text for k in keywords)]
        evidence_rows.append({"file": str(path), "bytes": len(payload), "sha256": digest(payload), "selected_lines": hits})
    result = {
        "generated_at": datetime.now().astimezone().isoformat(), "device_contacted": False,
        "reference_commit": PIN, "reference_capture_manifest": str(evidence / "source-manifest.json"),
        "reference_capture_manifest_sha256": digest((evidence / "source-manifest.json").read_bytes()),
        "reference_module_lists": lists, "local_reference_hashes_rechecked": rehashed,
        "local_checkout_revision_checks": revisions,
        "local_config": {k: cfg.get(k, "not enabled") for k in config_keys},
        "local_export_records": len((ref / "Module.symvers").read_text().splitlines()),
        "local_vendor_boot": {"file": str(vendor), "sha256": digest(data), "version": struct.unpack_from("<I", data, 8)[0], "table_bytes": table_size, "fragments": count, "entry_bytes": entry_size, "bootconfig_bytes": config_size},
        "local_init_exec_syscalls": exec_calls,
        "evidence": evidence_rows,
        "findings": [
            {"id": "reference-exists", "level": "source-confirmed", "text": "xaga repository exists; fixed README/docs report 6.12.58 Android boot_completed and retained user data. No independent device reproduction performed."},
            {"id": "same-core", "level": "source-confirmed", "text": "Both choose ACK commit 67fe3c9df146f5752b3cd5c69c8e0460221a8018; toolchain/build and device integration differ. Not a pure upstream mainline claim."},
            {"id": "different-purpose", "level": "source-confirmed", "text": "n2f candidate runs custom diagnostic PID1 without Android exec handoff, UFS driver chain or first-stage partition mounting. Even a fully working USB/90-second diagnostic cannot by itself reach Android."},
            {"id": "no-direct-packer-reuse", "level": "source-confirmed", "text": "xaga vendor_boot packer requires one platform fragment; n2f saved header has two fragments. Direct use is rejected by its layout checks. Need n2f-specific unpack/repack contract, not changing the check to force acceptance."},
            {"id": "build-environment", "level": "bounded-check", "text": "Historical first builds failed on missing Rust then NDK; third build succeeded. Current five checkout revisions match recorded manifest and reference artifacts rehash correctly. This does not certify hardware behavior or full official STG ABI."},
            {"id": "abi-gap", "level": "source-confirmed", "text": "Local trimmed Kleaf reference has 9938 export records, not xaga untrimmed reported 18283. Existing seven modules match local CRCs; no conclusion of corruption from different counts. Full official STG check remains unperformed locally."},
            {"id": "firmware-dt", "level": "unresolved", "text": "Local CPU-feature variation and PMU registration warnings remain; stock base/overlay inventory is not proof of active merged DT or compatibility. Reference xaga DT/platform and firmware ABI fixes must not be copied by chip-name substitution."},
            {"id": "data", "level": "bounded-check", "text": "Reference author's no-data-wipe report contradicts categorical GKI-requires-format assumption. n2f fstab uses F2FS encryption and metadata keys and includes check/formattable/resize paths; preserving n2f data is unverified, and unmodified Android init is not a read-only test."}
        ],
        "next_work": [
            "offline n2f boot-chain inventory: exact generic/vendor ramdisk init, fstab, normal/recovery module selection and DT overlay/LK contracts; do not execute extracted code",
            "derive minimal UFS supplier chain from actual n2f DT and fixed 5.10/6.12 source comparison: clock/power/reset/PHY/IOMMU as actually referenced, not bulk compilation",
            "create evidence-backed Android first-stage plan distinct from diagnostic candidate; test storage identity without mounting/fsck/data/RPMB writes before Android integration",
            "retain v13 as optional bounded WDT/PHY diagnostic; no automatic device test or unrelated lifecycle expansion"
        ],
        "limits": ["Furruka original post URLs were not recovered", "upstream author local raw logs are not present in this capture", "no full STG rerun or complete compiler-binary audit", "no phone read/write or new driver compilation"]
    }
    with report_path.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({"review": str(report_path), "normal_modules": lists["normal"]["count"], "recovery_modules": lists["recovery"]["count"], "local_vendor_fragments": count, "checked_revisions": len(revisions), "reference_hashes_passed": True}))


if __name__ == "__main__":
    main()
