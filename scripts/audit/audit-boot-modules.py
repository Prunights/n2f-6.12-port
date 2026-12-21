#!/usr/bin/env python3
"""Offline n2f first-stage inventory; no device commands, source execution or writes to the capture."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess

LAB = Path(__file__).resolve().parent
SOURCES = {
    "oppo510-core": "7ed9d584cd7f5ef3a176297c2da179764b62476b",
    "oppo510-modules": "10e8ef24de180ae3c5acc30405b4e5551976ceae",
    "xaga612-reference": "499570b05bedcdfa3156cc90801ed96e4a7a91c2",
    "oppo612-x9": "4d505a4292dab3176a45fec66dc85debc362e24c",
}
ROOTS = {
    "watchdog": ["mtk_wdt"],
    "clock-pinctrl": ["clk_common", "clk_mt6983", "pinctrl_mtk_v2", "pinctrl_mt6983"],
    "pmic-power": ["mtk_pmic_wrap", "mtk_spmi_pmic", "spmi_mtk_pmif", "mt6315_regulator", "mt6363_regulator", "mtk_scpsys", "mtk_scpsys_mt6983"],
    "ufs-rpmb": ["phy_mtk_ufs", "ufs_mediatek_mod", "rpmb", "rpmb_mtk"],
    "usb-diag": ["phy_mtk_xsphy", "mtu3", "xhci_mtk_hcd", "tcpc_class", "tcpc_mt6375"],
}
# These names are search hints for split/composite targets, never verified substitutes.
HINTS = {
    "clk_common": ["clk-mtk"],
    "pinctrl_mtk_v2": ["pinctrl-mtk-common-v2"],
    "mtk_scpsys_mt6983": ["mt6983-pm-domains", "mt6983-scpsys"],
    "ufs_mediatek_mod": ["ufs-mediatek"],
    "mtu3": ["mtu3_plat", "mtu3_core"],
    "xhci_mtk_hcd": ["xhci-mtk"],
    "rpmb_mtk": ["mtk-rpmb"],
}
LIMIT = 192 * 1024**2
KO = re.compile(r"\.ko(?:\.[^/\s]+)?$")


def norm(stem):
    return stem.replace("-", "_")


def ko_name(path):
    return norm(KO.sub("", PurePosixPath(path).name))


def align(value, page=4):
    return ((value + page - 1) // page) * page


def u32(buf, offset):
    return struct.unpack_from("<I", buf, offset)[0]


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify_capture(directory, name):
    matches = [row.split()[0] for row in (directory / "SHA256SUMS").read_text("ascii").splitlines() if row.split(maxsplit=1)[-1] == name]
    if matches != [digest(directory / name)]:
        raise ValueError(f"Snapshot SHA-256 mismatch or missing record: {name}")
    return matches[0]


def lz4_block(source):
    output, at = bytearray(), 0
    while at < len(source):
        token = source[at]
        at += 1
        literal = token >> 4
        if literal == 15:
            while True:
                extension = source[at]
                at += 1
                literal += extension
                if extension < 255:
                    break
        if at + literal > len(source) or len(output) + literal > 8 * 1024**2:
            raise ValueError("Invalid legacy LZ4 literal")
        output.extend(source[at:at + literal])
        at += literal
        if at == len(source):
            return output
        distance = source[at] + 256 * source[at + 1]
        at += 2
        if not 0 < distance <= len(output):
            raise ValueError("Invalid legacy LZ4 back-reference")
        run = (token & 15) + 4
        if token & 15 == 15:
            while True:
                extension = source[at]
                at += 1
                run += extension
                if extension < 255:
                    break
        if len(output) + run > 8 * 1024**2:
            raise ValueError("Legacy LZ4 block exceeds 8 MiB")
        start = len(output) - distance
        output.extend(output[start:start + run] if run <= distance else (output[start:] * ((run + distance - 1) // distance))[:run])
    return output


def vendor_cpio(path):
    with path.open("rb") as f:
        header = f.read(4096)
        if header[:8] != b"VNDRBOOT" or u32(header, 8) != 4:
            raise ValueError("Expected a v4 vendor_boot image")
        page, header_size, n = u32(header, 12), u32(header, 2096), u32(header, 24)
        if page != 4096 or header_size != 2128 or not 4 <= n <= path.stat().st_size - page:
            raise ValueError("Unexpected vendor ramdisk extent")
        f.seek(align(header_size, page))
        stream = f.read(n)
    if stream[:4] != b"\x02\x21\x4c\x18":
        raise ValueError("Expected the observed combined legacy LZ4 stream")
    at, output = 4, bytearray()
    while at < len(stream):
        if at + 4 > len(stream):
            raise ValueError("Truncated LZ4 block header")
        n = u32(stream, at)
        if (n == 0 and not any(stream[at:])) or (at + 4 == len(stream) and n == len(output)):
            break
        if not 0 < n <= len(stream) - at - 4:
            raise ValueError(f"Invalid LZ4 block at ramdisk offset {at}")
        output.extend(lz4_block(memoryview(stream)[at + 4:at + 4 + n]))
        if len(output) > LIMIT:
            raise ValueError("Expanded ramdisk exceeds limit")
        at += 4 + n
    return output


def cpio_entries(blob):
    at, trailers = 0, 0
    while at < len(blob):
        if blob[at] == 0:
            at += 1
            continue
        if at + 110 > len(blob) or blob[at:at + 6] not in (b"070701", b"070702"):
            raise ValueError(f"Truncated or unrecognized newc header at {at}")
        n = int(blob[at + 54:at + 62], 16)
        name_n = int(blob[at + 94:at + 102], 16)
        start = at + 110
        end_name = start + name_n
        data = align(end_name)
        if name_n < 1 or data + n > len(blob) or blob[end_name - 1] != 0:
            raise ValueError(f"Invalid newc entry at {at}")
        name = bytes(blob[start:end_name - 1]).decode("utf-8").removeprefix("./")
        at = align(data + n)
        if name == "TRAILER!!!":
            trailers += 1
        else:
            yield name, memoryview(blob)[data:data + n]
    if not trailers:
        raise ValueError("No complete newc trailer")


def modinfo_deps(elf):
    if len(elf) < 64 or bytes(elf[:6]) != b"\x7fELF\x02\x01":
        return None
    tab = struct.unpack_from("<Q", elf, 40)[0]
    es, n, strings = struct.unpack_from("<HHH", elf, 58)
    if es < 64 or not 0 <= strings < n or tab + es * n > len(elf):
        return None
    off, size = struct.unpack_from("<QQ", elf, tab + es * strings + 24)
    if off + size > len(elf):
        return None
    pool = bytes(elf[off:off + size])
    for i in range(n):
        section = tab + es * i
        name = u32(elf, section)
        if pool[name:name + 9] != b".modinfo\x00":
            continue
        off, size = struct.unpack_from("<QQ", elf, section + 24)
        if off + size > len(elf):
            return None
        for field in bytes(elf[off:off + size]).split(b"\x00"):
            if field.startswith(b"depends="):
                return sorted({norm(s) for s in field[8:].decode("ascii", errors="replace").split(",") if s})
    return None


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], timeout=60)


def inventory(index, revision):
    if git(index, "rev-parse", "HEAD").decode("ascii").strip() != revision:
        raise ValueError(f"Unexpected source-index HEAD: {index}")
    stems = defaultdict(list)
    for bpath in git(index, "ls-tree", "-r", "--full-tree", "--name-only", "-z", revision).split(b"\x00"):
        if not bpath:
            continue
        path = PurePosixPath(bpath.decode("utf-8", errors="replace"))
        if path.suffix in {".c", ".S", ".rs"} and not any(p in {"Documentation", "samples", "selftests", "scripts"} for p in path.parts[:-1]):
            stems[norm(path.stem)].append(path.as_posix())
    return stems


def read_ramdisk(capture):
    deps, modules, loads, depmod = {}, defaultdict(list), {}, {}
    for path, data in cpio_entries(vendor_cpio(capture / "vendor_boot_a.img")):
        if KO.search(path):
            modules[ko_name(path)].append(path)
            deps[path] = modinfo_deps(data)
        elif path in {"lib/modules/modules.load", "lib/modules/modules.load.recovery", "lib/modules/modules.dep"}:
            rows = bytes(data).decode("utf-8").splitlines()
            if path.endswith("modules.dep"):
                for row in rows:
                    key, sep, raw = row.partition(":")
                    if sep:
                        depmod.setdefault(ko_name(key.strip()), set()).update(ko_name(d) for d in raw.split())
            else:
                loads[path] = [r.strip() for r in rows if r.strip() and not r.lstrip().startswith("#")]
    normal = loads["lib/modules/modules.load"]
    recovery = loads["lib/modules/modules.load.recovery"]
    baseline = (capture / "vendor-ramdisk-load.txt").read_text("utf-8")
    for key, expected in (("modules.load", normal), ("modules.load.recovery", recovery)):
        starts = next(line for line in baseline.splitlines() if line.startswith(f"[lib/modules/{key}]"))
        section = baseline.split(starts, maxsplit=1)[1].split("\n[", maxsplit=1)[0]
        if section.split() != expected:
            raise ValueError(f"Ramdisk manifest disagrees with prior capture: {key}")
    known, evidence = {}, {}
    for name, paths in modules.items():
        values = [deps[p] for p in paths if deps[p] is not None]
        known[name] = sorted(set(depmod.get(name, set())).union(*(set(v) for v in values)))
        evidence[name] = ("modules.dep" if name in depmod else "") + (" + ELF .modinfo" if values and name in depmod else "ELF .modinfo" if values else "")
    return normal, recovery, modules, known, evidence


def closure(seeds, deps):
    visited = set()
    remaining = list(seeds)
    while remaining:
        name = remaining.pop()
        if name not in visited:
            visited.add(name)
            remaining.extend(deps.get(name, []))
    return sorted(visited)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, default=LAB.parent / "reference" / "n2f-usb-20261206")
    parser.add_argument("--out-dir", type=Path, default=LAB)
    args = parser.parse_args()
    out = args.out_dir.resolve(strict=True)
    if not out.is_dir() or any((out / f).exists() for f in ("module-audit.json", "module-audit.txt")):
        raise ValueError("Use an existing output directory without audit outputs")
    image_sha = verify_capture(args.capture, "vendor_boot_a.img")
    normal, recovery, modules, deps, dep_evidence = read_ramdisk(args.capture)
    repos = {name: inventory(LAB / "source-index" / name, rev) for name, rev in SOURCES.items()}
    counts = Counter(map(ko_name, normal))
    priorities = {name: closure(seeds, deps) for name, seeds in ROOTS.items()}
    audit_names = sorted(set(counts).union(*map(set, priorities.values())))
    items = {}
    for name in audit_names:
        found = {repo: sorted(index.get(name, [])) for repo, index in repos.items() if name in index}
        hints = {repo: sorted({p for alias in HINTS.get(name, []) for p in index.get(norm(alias), [])}) for repo, index in repos.items()}
        items[name] = {
            "normal_positions": [i for i, token in enumerate(normal, 1) if ko_name(token) == name],
            "ramdisk_paths": sorted(modules.get(name, [])),
            "hard_deps_observed": deps.get(name, []),
            "dependency_evidence": dep_evidence.get(name) or None,
            "source_same_stem": found,
            "source_search_hints": {k: v for k, v in hints.items() if v},
        }
    count_paths = lambda prefix: sum(any(ref.startswith(prefix) for ref in items[name]["source_same_stem"]) for name in counts)
    dup = {name: n for name, n in counts.items() if n > 1}
    missing_critical = sorted(set().union(*map(set, priorities.values())) - modules.keys())
    index_summary = {
        "normal_entries": len(normal), "normal_unique_modules": len(counts), "recovery_entries": len(recovery),
        "ramdisk_ko_paths": sum(map(len, modules.values())), "normal_with_dependency_metadata": sum(bool(dep_evidence.get(name)) for name in counts),
        "normal_exact_stem_oppo510": count_paths("oppo510"), "normal_exact_stem_xaga612": count_paths("xaga612"),
        "normal_exact_stem_oppo612_x9": count_paths("oppo612"), "normal_duplicates": dup,
        "priority_deps_not_in_vendor_ramdisk": missing_critical,
    }
    payload = {
        "vendor_boot_sha256": image_sha, "source_commits": SOURCES, "summary": index_summary,
        "priority_roots": ROOTS, "priority_static_closure": priorities, "modules_load_order": normal, "modules": items,
        "boundary": "Exact normalized source basename or explicit search hint; no Kbuild, compatible, firmware, probe or KMI equivalence inferred. Dependencies are only those present in the captured ramdisk metadata, not proof of a complete boot closure.",
    }
    lines = ["n2f / MT6983 6.12 offline first-stage inventory", "", payload["boundary"], "", *(f"{k}: {v}" for k, v in index_summary.items()), "", "Source-index commit pins:", *(f"{k}: {v}" for k, v in SOURCES.items())]
    for group, seeds in ROOTS.items():
        lines += ["", f"[{group}] observed dependency closure ({len(priorities[group])} names): " + ", ".join(priorities[group])]
        for name in seeds:
            row = items[name]
            lines += [f"  {name} | hard-deps: {', '.join(row['hard_deps_observed']) or '-'} | evidence: {row['dependency_evidence'] or '-'}"]
            for key, title in (("source_same_stem", "same stem"), ("source_search_hints", "hint only")):
                for repo, paths in row[key].items():
                    lines += [f"    {repo} ({title}): {', '.join(paths)}"]
    lines += ["", "[Normal load order; duplicates retained]", *[f"{i:03d} {token} | {', '.join(items[ko_name(token)]['source_same_stem']) or 'no exact stem'}" for i, token in enumerate(normal, 1)]]
    with (out / "module-audit.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with (out / "module-audit.txt").open("x", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(f"{k}: {v}" for k, v in index_summary.items()))


if __name__ == "__main__":
    main()
