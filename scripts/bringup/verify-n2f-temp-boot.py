#!/usr/bin/env python3
"""Read-only N2F boot-chain audit. Output JSON only; never assemble a boot image."""
import argparse
from collections import Counter
import gzip
import hashlib
import importlib.util
import io
import json
import re
import struct
import sys
from pathlib import Path, PurePosixPath

A_IMAGES = ("boot_a.img", "init_boot_a.img", "vendor_boot_a.img", "dtbo_a.img",
            "vbmeta_a.img", "vbmeta_system_a.img", "vbmeta_vendor_a.img")
LAB_ALIAS = b"oppo,find-n2-flip-mtu3-log\0"
REFERENCE = "67fe3c9df146f5752b3cd5c69c8e0460221a8018"
DOCS = {
    "generic_boot": "https://source.android.com/docs/core/architecture/partitions/generic-boot",
    "vendor_boot": "https://source.android.com/docs/core/architecture/partitions/vendor-boot-partitions",
    "fastboot_protocol": "https://android.googlesource.com/platform/system/core.git/+/38eaa324945c709fa0271e8a326444cdfb075275/fastboot",
}


def need(condition, why):
    if not condition:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def aligned(n, p=4096):
    return (n + p - 1) // p * p


def get(data, off, length, label):
    need(0 <= off <= len(data) and 0 <= length <= len(data) - off, f"invalid {label} extent")
    return data[off:off+length]


def load_decoder(lab):
    source = lab / "audit-boot-modules.py"
    spec = importlib.util.spec_from_file_location("n2f_archive_decoder", source)
    sys.dont_write_bytecode = True
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def verified_file(directory, name):
    path = directory / name
    rows = [(digest, PurePosixPath(filename.lstrip("*")).as_posix())
            for row in (directory / "SHA256SUMS").read_text("ascii").splitlines() if row.strip()
            for digest, filename in (row.split(maxsplit=1),)]
    expected = [digest.lower() for digest, f in rows if f == name]
    keep = path.read_bytes()
    checksum = sha(keep)
    need(expected == [checksum], f"SHA256 mismatch or duplicate manifest row: {name}")
    return keep, {"bytes": len(keep), "sha256": checksum}


def encoding(b):
    if b.startswith(b"\x02\x21\x4c\x18"):
        return "legacy-lz4"
    if b.startswith(b"\x1f\x8b"):
        return "gzip"
    if b.startswith((b"070701", b"070702")):
        return "newc"
    return "unrecognized"


def unpack_legacy(archive, helper):
    need(encoding(archive) == "legacy-lz4", "not legacy LZ4")
    out, pos = bytearray(), 4
    while pos < len(archive):
        need(pos + 4 <= len(archive), "invalid LZ4 block header")
        n = u32(archive, pos)
        if (n == 0 and not any(archive[pos:])) or (pos + 4 == len(archive) and n == len(out)):
            break
        need(0 < n <= len(archive) - pos - 4, "invalid LZ4 block length")
        out.extend(helper.lz4_block(memoryview(archive)[pos+4:pos+4+n]))
        need(len(out) <= helper.LIMIT, "expanded archive too large")
        pos += n + 4
    return out


def boot_v4(data):
    need(len(data) >= 4096 and data[:8] == b"ANDROID!", "not an Android boot image")
    k, r, hs, version, s = (u32(data, p) for p in (8, 12, 20, 40, 1580))
    need(hs == 1584 and version == 4 and k > 0 and r > 0, "unexpected boot_a v4 header")
    at = 4096
    kp, rp = get(data, at, k, "kernel"), get(data, at+aligned(k), r, "boot ramdisk")
    get(data, at+aligned(k)+aligned(r), s, "boot signature")
    info = {"header_version": version, "page_bytes": at, "kernel_bytes": k, "ramdisk_bytes": r,
            "kernel_codec": encoding(kp), "ramdisk_codec": encoding(rp), "boot_signature_bytes": s}
    return info, kp, rp


def vendor_layout(data):
    need(data[:8] == b"VNDRBOOT" and len(data) >= 4096 and u32(data, 8) == 4, "not vendor boot v4")
    page, vr, hs, dt, tbl, count, es, cfg = (u32(data, i) for i in (12, 24, 2096, 2100, 2112, 2116, 2120, 2124))
    need(page == 4096 and hs == 2128 and 0 < count <= 64 and es >= 108 and es*count == tbl, "invalid vendor header table")
    vr_at = aligned(hs, page)
    dt_at = vr_at + aligned(vr, page)
    table_at = dt_at + aligned(dt, page)
    ram = get(data, vr_at, vr, "vendor ramdisk")
    dt_bytes = get(data, dt_at, dt, "vendor DT")
    table = get(data, table_at, tbl, "vendor table")
    get(data, table_at + aligned(tbl, page), cfg, "boot config")
    rows = []
    for i in range(count):
        off = i*es
        size, start, kind = struct.unpack_from("<III", table, off)
        fragment = get(ram, start, size, "fragment")
        name = table[off+12:off+44].split(b"\0", 1)[0].decode("ascii", errors="replace")
        rows.append({"slot": i, "name": name, "type": kind, "offset": start, "bytes": size,
                     "starts_with_legacy_lz4": encoding(fragment) == "legacy-lz4",
                     "only_lz4_magic": fragment == b"\x02\x21\x4c\x18"})
    return {"header_version": 4, "page_bytes": page, "ramdisk_bytes": vr, "codec": encoding(ram),
            "dt_offset": dt_at, "dt_bytes": dt, "lab_alias_present": LAB_ALIAS in dt_bytes,
            "bootconfig_bytes": cfg, "fragments": rows,
            "bytes_after_last_tbl_extent": vr - max(r["offset"]+r["bytes"] for r in rows)}


def overlay_layout(data):
    magic, size, hs, es, total, off, page, ver = struct.unpack_from(">8I", data)
    need(magic == 0xd7b7ab1e and hs >= 32 and off >= hs and es >= 32 and
         0 < total <= 128 and off + total*es <= size <= len(data), "invalid DTBO table")
    entries = []
    for i in range(total):
        length, begin, ident, rev, *custom = struct.unpack_from(">8I", data, off+i*es)
        dt = get(data[:size], begin, length, "DTBO entry")
        need(begin >= off + total*es and len(dt) >= 40 and struct.unpack_from(">II", dt)[0] == 0xd00dfeed
             and 40 <= struct.unpack_from(">II", dt)[1] <= len(dt), "not a complete FDT overlay")
        entries.append({"index": i, "id": ident, "revision": rev, "custom": custom,
                        "bytes": length, "lab_alias_present": LAB_ALIAS in dt})
    return {"header_version": ver, "page_bytes": page, "table_bytes": size, "entries": entries,
            "matching_projects_in_id_or_custom": {str(p): [r["index"] for r in entries
                if p == r["id"] or p in r["custom"]] for p in (22021, 22823)},
            "bootloader_selected_entry": "not_verified"}


def release_in_modinfo(data):
    if len(data) < 64 or bytes(data[:6]) != b"\x7fELF\x02\x01":
        return None
    table = struct.unpack_from("<Q", data, 40)[0]
    es, count, ix = struct.unpack_from("<HHH", data, 58)
    if es < 64 or ix >= count or table + es*count > len(data):
        return None
    at, n = struct.unpack_from("<QQ", data, table+ix*es+24)
    pool = bytes(get(data, at, n, "ELF section-name table"))
    for i in range(count):
        off = table + es*i
        k = u32(data, off)
        if pool[k:k+9] != b".modinfo\0":
            continue
        start, size = struct.unpack_from("<QQ", data, off+24)
        meta = bytes(get(data, start, size, "ELF modinfo"))
        m = re.search(rb"(?:^|\x00)vermagic=([A-Za-z0-9._+\-]+)(?:[ \x00])", meta)
        return m[1].decode("ascii") if m else None
    return None


def fstab_flags(raw):
    rows = []
    for line in bytes(raw).decode("utf-8", errors="replace").splitlines():
        cols = line.partition("#")[0].split()
        if len(cols) >= 3 and cols[1] == "/data":
            flags = {x for v in cols[4:] for x in v.split(",")}
            rows.append({"filesystem": cols[2], "explicit_first_stage_mount": "first_stage_mount" in flags,
                         "latemount": "latemount" in flags})
    return rows


def scan_archive(blob, helper):
    paths, init, fstab, orders, mod_versions = [], [], [], [], Counter()
    ko_paths = set()
    for raw, data in helper.cpio_entries(blob):
        name = raw.lstrip("/")
        paths.append(name)
        base = PurePosixPath(name).name
        if name in ("init", "system/bin/init", "first_stage_ramdisk/init", "first_stage_ramdisk/system/bin/init"):
            init.append({"path": name, "bytes": len(data), "ELF_header": bytes(data[:4]) == b"\x7fELF", "sha256": sha(data)})
        if base.startswith("fstab"):
            fstab.append({"path": name, "data_mount_entries": fstab_flags(data)})
        if base in ("modules.load", "modules.load.recovery"):
            n = sum(bool(line.partition(b"#")[0].strip()) for line in bytes(data).splitlines())
            orders.append({"path": name, "lines_with_entries": n})
        if helper.KO.search(name) and name not in ko_paths:
            ko_paths.add(name)
            mod_versions[release_in_modinfo(data) or "not_parsed"] += 1
    return {"entries": len(paths), "distinct_ko_paths": len(ko_paths),
            "ko_vermagic_release_counts": dict(mod_versions), "init_entries": init,
            "fstab_entries": fstab, "module_load_lists": orders}, paths


def main():
    cli = argparse.ArgumentParser()
    for name in ("lab", "capture", "out"):
        cli.add_argument("--" + name, type=Path, required=True)
    a = cli.parse_args()
    need(a.out.parent.is_dir() and not a.out.exists(), "output must be a new file in the audit directory")
    helper = load_decoder(a.lab)
    images = {}
    for name in A_IMAGES:
        _, images[name] = verified_file(a.capture, name)
    device, _ = verified_file(a.capture, "device.txt")
    wanted = {"kernel", "ro.product.model", "ro.boot.slot_suffix", "ro.boot.prjname"}
    info = dict((k, v) for line in device.decode().splitlines() for k, sep, v in (line.partition("="),) if sep and k in wanted)
    need(wanted == info.keys() and info["ro.boot.slot_suffix"] == "_a", "not the captured A-slot identity")
    boot, k, gen = boot_v4((a.capture / "boot_a.img").read_bytes())
    with gzip.GzipFile(fileobj=io.BytesIO(k)) as f:
        kernel = f.read(128*1024**2 + 1)
    need(len(kernel) <= 128*1024**2, "expanded kernel too large")
    release = re.search(rb"Linux version ([A-Za-z0-9._+\-]+) ", kernel)
    need(release and release[1].decode("ascii") == info["kernel"], "kernel banner does not match snapshot")
    boot["embedded_kernel_release"] = release[1].decode("ascii")
    del kernel, k
    initial, _ = scan_archive(unpack_legacy(gen, helper), helper)
    need(not any((a.capture / "init_boot_a.img").read_bytes()), "expected the saved empty init_boot")
    vendor = vendor_layout((a.capture / "vendor_boot_a.img").read_bytes())
    full = helper.vendor_cpio(a.capture / "vendor_boot_a.img")
    vendor["full_decoded_bytes"] = len(full)
    old, _ = scan_archive(full, helper)
    del full
    dtbo = overlay_layout((a.capture / "dtbo_a.img").read_bytes())
    for name in A_IMAGES[-3:]:
        with (a.capture / name).open("rb") as f:
            header = f.read(256)
        need(header[:4] == b"AVB0" and len(header) == 256, f"invalid {name} header")
        auth, aux = struct.unpack_from(">QQ", header, 12)
        need(auth+aux+256 <= images[name]["bytes"], f"invalid {name} body extent")
        images[name]["format"] = "AVB0"
        images[name]["signature_verified"] = False
    fst, _ = verified_file(a.capture, "fstab.mt6983")
    fstab = {"path": "fstab.mt6983", "data_mount_entries": fstab_flags(fst)}
    initrd = a.lab / "bringup/ramdisk-acm-offline"
    verdict = json.loads((initrd / "validation.json").read_text())
    need(verdict["reference_commit"] == REFERENCE and not verdict["device_tested"], "unexpected initramfs provenance")
    rd = (initrd / verdict["archive"]["name"]).read_bytes()
    need(sha(rd) == verdict["archive"]["sha256"], "lab ramdisk hash mismatch")
    rdview, rdpaths = scan_archive(gzip.decompress(rd), helper)
    need(rdpaths == verdict["archive"]["entries"] and len(rdview["init_entries"]) == 1, "lab init inventory mismatch")
    pic, picmeta = verified_file(a.lab / "ack-r1-local-build-03/reference-only", "Image")
    need(pic[56:60] == b"ARM\x64", "reference is not an uncompressed ARM64 Image")
    output = {"scope": "archived bytes and public format/protocol only; no bootloader or device execution",
        "captured_android_identity": info, "saved_A_slot_images": images, "boot_a": boot,
        "init_boot_a": {"all_zero": True, "used_as_generic_ramdisk_in_archived_files": False},
        "boot_generic_ramdisk": initial, "vendor_boot_a": vendor, "vendor_full_ramdisk_inventory": old,
        "captured_fstab": fstab, "dtbo_a": dtbo,
        "lab": {"kernel_commit": REFERENCE, "reference_Image": picmeta, "release": verdict["kernel_release"],
                "ramdisk": verdict["archive"], "ramdisk_codec": encoding(rd), "ramdisk_inventory": rdview},
        "comparison": {"stock_ramdisk_codecs_match_lab": boot["ramdisk_codec"] == vendor["codec"] == encoding(rd),
            "stock_dt_has_lab_alias": vendor["lab_alias_present"] or any(v["lab_alias_present"] for v in dtbo["entries"]),
            "lab_init_overwrite_or_stock_vendor_suppression": "not_verified",
            "archive_inventory_does_not_prove_which_vendor_fragments_are_selected": True},
        "gates": {"offline_backup_integrity": "pass", "reference_kernel_and_lab_ramdisk_hashes": "pass",
            "bootloader_unlock": "user_confirmed_already_unlocked",
            "device_accepts_ram_boot_for_matching_6_12_components": "not_verified",
            "runtime_vendor_ramdisk_and_dt_selection_are_isolated": "not_verified",
            "external_usb_port_and_usb_logging": "not_verified", "reboot_to_existing_5_10": "not_verified"},
        "decision": "hold_no_device_test", "device_contacted": False, "image_assembled": False,
        "documents": DOCS}
    with a.out.open("x", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps({"saved_images_verified": len(images), "kernel": boot["embedded_kernel_release"],
                      "boot_generic_codec": boot["ramdisk_codec"], "init_boot_is_zero": True,
                      "old_vendor_ko_releases": old["ko_vermagic_release_counts"],
                      "stock_data_fstab_entries": fstab["data_mount_entries"], "overlays": dtbo["matching_projects_in_id_or_custom"],
                      "readiness": output["decision"], "device_contacted": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
