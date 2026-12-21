#!/usr/bin/env python3
"""Assemble an offline candidate boot v4 image from pinned artifacts.

Inputs are already-verified files only:
  - ACK 6.12.58 arm64 Image (reference-only/Image)
  - ACM log ramdisk CPIO (ramdisk-acm-offline/*.cpio.gz, gzip)
  - stock boot_a header values for format parity (read-only)

Output is written under bringup/p0/iso-boot-offline/. Nothing is sent to a device.
"""
import gzip
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

PAGE = 4096
LZ4 = "/home/administrator/wb-n2f-6.12-20261206/prebuilts/kernel-build-tools/linux-x86/bin/lz4"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    lab = Path(sys.argv[1])
    p0 = lab / "bringup/p0"
    out = p0 / ("iso-boot-offline" + (sys.argv[4] if len(sys.argv) > 4 else ""))
    ref = lab.parent / "reference/n2f-usb-20261206"
    assert out.parent.is_dir() and not out.exists(), "choose a new candidate directory"

    stock_path = ref / "boot_a.img"
    saved_hashes = {name: digest for digest, name in
                   (row.split() for row in (ref / "SHA256SUMS").read_text().splitlines() if row.strip())}
    with stock_path.open("rb") as f:
        stock_sha = hashlib.file_digest(f, "sha256").hexdigest()
        assert stock_sha == saved_hashes[stock_path.name], "rollback boot backup hash mismatch"
        f.seek(0)
        stock = f.read(PAGE * 2)
    assert stock[:8] == b"ANDROID!" and struct.unpack_from("<I", stock, 40)[0] == 4
    stock_hdr_size = struct.unpack_from("<I", stock, 20)[0]
    stock_os = struct.unpack_from("<I", stock, 16)[0]
    stock_sig = struct.unpack_from("<I", stock, 1580)[0]
    stock_cmdline = stock[44:44 + 1536].rstrip(b"\0")
    assert stock_hdr_size == 1584 and stock_sig == 4096 and stock_cmdline == b""

    # --- ramdisk: same legacy-LZ4 framing as the stock vendor/generic ramdisks
    rd_dir = lab / ("bringup/" + (sys.argv[3] if len(sys.argv) > 3 else "ramdisk-acm-offline"))
    validation = json.loads((rd_dir / "validation.json").read_text())
    assert validation.get("boot_assembly_allowed", True), "ramdisk is review-only; its core/host integration gate is not complete"
    source_gz = rd_dir / "n2f-acm-log-ramdisk.cpio.gz"
    cpio = gzip.decompress(source_gz.read_bytes())
    assert len(cpio) > 12 * 1024 and cpio[:6] in (b"070701", b"070702")
    assert sha(source_gz.read_bytes()) == validation["archive"]["sha256"]
    assert validation["host_mock_tests"]["all_passed"] and not validation["device_tested"]
    with tempfile.TemporaryDirectory(prefix="_ramdisk-", dir=out.parent) as temp:
        packed = Path(temp) / "ramdisk.cpio"
        packed.write_bytes(cpio)
        lz4_path = packed.with_suffix(".cpio.lz4")
        lz4 = subprocess.run([LZ4, "-l", "-12", "-f", str(packed), str(lz4_path)],
                             capture_output=True, text=True, timeout=60)
        assert lz4.returncode == 0, lz4.stderr
        ramdisk = lz4_path.read_bytes()
        assert struct.unpack_from("<I", ramdisk, 0)[0] == 0x184C2102, "not legacy LZ4"
        back = subprocess.run([LZ4, "-d", "-c", str(lz4_path)], capture_output=True, timeout=60)
        assert back.returncode == 0 and back.stdout == cpio, "LZ4 roundtrip mismatch"

    # --- kernel: stock boot_a stores a gzip-compressed Image, so match it
    image = (lab / "ack-r1-local-build-03/reference-only/Image").read_bytes()
    assert image[0x38:0x3C] == b"ARM\x64", "not an arm64 Image"
    kernel = gzip.compress(image, compresslevel=9, mtime=0)
    assert kernel[:2] == b"\x1f\x8b"

    # --- header v4 (1584 bytes, padded to PAGE)
    hdr = bytearray(PAGE)
    hdr[0:8] = b"ANDROID!"
    struct.pack_into("<I", hdr, 8, len(kernel))
    struct.pack_into("<I", hdr, 12, len(ramdisk))
    struct.pack_into("<I", hdr, 16, stock_os)
    struct.pack_into("<I", hdr, 20, stock_hdr_size)
    struct.pack_into("<I", hdr, 40, 4)
    cmdline = sys.argv[2].encode() if len(sys.argv) > 2 else b""
    assert len(cmdline) < 1536, "cmdline too long"
    hdr[44:44 + len(cmdline)] = cmdline
    struct.pack_into("<I", hdr, 1580, 0)  # no AVB boot signature

    body = bytes(hdr) + kernel
    body += b"\0" * (-len(body) % PAGE)
    body += ramdisk
    image_bytes = body

    # --- verify with an independent reader
    g = lambda o: struct.unpack_from("<I", image_bytes, o)[0]
    assert image_bytes[:8] == b"ANDROID!" and g(40) == 4 and g(20) == 1584
    assert g(8) == len(kernel) and g(12) == len(ramdisk) and g(1580) == 0
    assert image_bytes[44:44 + len(cmdline)] == cmdline and image_bytes[44 + len(cmdline)] == 0
    k_off = PAGE
    r_off = PAGE + ((len(kernel) + PAGE - 1) // PAGE) * PAGE
    assert r_off % PAGE == 0 and r_off + len(ramdisk) == len(image_bytes)
    assert image_bytes[k_off:k_off + 2] == b"\x1f\x8b"
    assert struct.unpack_from("<I", image_bytes, r_off)[0] == 0x184C2102
    assert gzip.decompress(image_bytes[k_off:k_off + len(kernel)]) == image
    assert subprocess.run([LZ4, "-d", "-c"], input=image_bytes[r_off:], capture_output=True).stdout == cpio

    name = "n2f-6.12-acm-boot.img"
    total = len(image_bytes)
    assert total <= stock_path.stat().st_size, "candidate exceeds backed-up boot partition size"
    out.mkdir()
    (out / name).write_bytes(image_bytes)
    report = {
        "scope": "offline-assembled candidate boot.img; never sent to a device, not a flash package",
        "file": name,
        "bytes": total,
        "sha256": sha(image_bytes),
        "header": {"version": 4, "header_size": 1584, "os_version": hex(stock_os),
                   "signature_size": 0, "cmdline": cmdline.decode(), "page_size": PAGE},
        "rollback_backup": {"path": str(stock_path), "sha256": stock_sha, "hash_verified": True},
        "candidate_validation_sha256": sha((rd_dir / "validation.json").read_bytes()),
        "selected_mac_base": validation.get("selected_mac_base"),
        "kernel_lineage": "Android Common Kernel android16-6.12, not an upstream-only kernel",
        "kernel": {"source": "ack-r1-local-build-03/reference-only/Image",
                   "image_sha256": sha(image), "image_bytes": len(image),
                   "gz_sha256": sha(kernel), "gz_bytes": len(kernel)},
        "ramdisk": {"source": source_gz.name, "cpio_sha256": sha(cpio), "cpio_bytes": len(cpio),
                    "lz4_sha256": sha(ramdisk), "lz4_bytes": len(ramdisk),
                    "format": "legacy LZ4 (0x184C2102)", "matches_stock_format": True},
        "stock_parity": {"header_version": 4, "header_size": 1584, "empty_cmdline": not cmdline,
                         "gzip_kernel": True, "legacy_lz4_ramdisk": True,
                         "stock_signature_bytes": stock_sig,
                         "difference": "no AVB boot signature; unsigned test image"},
        "known_gaps": [
            "this bootloader rejected fastboot boot; this image does not provide zero-write temporary boot",
            "device tree in vendor_boot stays the stock 5.10 tree; Android hardware support is incomplete",
            "this candidate revision has not been booted; USB enumeration and retained logs require device evidence",
            "the controller selector is baked into init; boot header cmdline is not trusted",
            "gadget bind/pullup are not proof of electrical attach, host enumeration or ACM data transfer",
        ],
        "device_contacted": False,
        "sent_to_device": False,
    }
    (out / "boot-img-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"OK {name} {total} bytes sha256={report['sha256']}")
    print(f"kernel gz {len(kernel)} ramdisk lz4 {len(ramdisk)} cpio {len(cpio)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
