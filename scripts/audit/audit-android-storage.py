#!/usr/bin/env python3
"""Offline boot/DT/source inventory. Never executes captured binaries or contacts a device."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
from datetime import datetime, timezone

LAB = Path(__file__).resolve().parent
REF = LAB.parent / 'reference/n2f-usb-20261206'
spec = importlib.util.spec_from_file_location('audit', LAB / 'audit-boot-modules.py')
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
sha = lambda b: hashlib.sha256(b).hexdigest()

def lz4(stream):
    assert stream[:4] == b'\x02\x21\x4c\x18'
    at, out = 4, bytearray()
    while at < len(stream):
        n = a.u32(stream, at)
        if (n == 0 and not any(stream[at:])) or (at + 4 == len(stream) and n == len(out)):
            break
        assert 0 < n <= len(stream) - at - 4
        out.extend(a.lz4_block(memoryview(stream)[at+4:at+4+n]))
        assert len(out) < a.LIMIT
        at += 4 + n
    return out

def inventory(blob):
    rows, texts = [], {}
    for name, value in a.cpio_entries(blob):
        raw = bytes(value)
        row = {'name': name, 'size': len(raw), 'sha256': sha(raw)}
        if raw[:4] == b'\x7fELF':
            row['elf_machine'] = struct.unpack_from('<H', raw, 18)[0]
        if name in ('init', 'init.real'):
            row['selected_strings_not_runtime_proof'] = [v.decode('ascii') for v in re.findall(rb'[ -~]{6,}', raw) if re.search(rb'KernelSU|kernelsu|init.real|first.stage|FirstStage|/system/bin/init|/metadata/gsi|/gsi/', v)][:70]
        rows.append(row)
        if raw[:4] != b'\x7fELF' and re.search(r'(^|/)(init[^/]*\.rc|fstab[^/]*|modules\.(load[^/]*|dep|softdep)|ueventd[^/]*\.rc)$', name):
            texts[name] = raw.decode('utf-8', errors='replace')
    return {'entries': rows, 'texts': texts}

def fdt(blob):
    magic, total, so, ss, _, _, _, _, ssize, stsize = struct.unpack_from('>10I', blob)
    assert magic == 0xd00dfeed and total <= len(blob)
    strings, nodes, stack, at = blob[ss:ss+ssize], {}, [], so
    while at < so + stsize:
        token = struct.unpack_from('>I', blob, at)[0]; at += 4
        if token == 1:
            end = blob.index(0, at)
            stack.append(blob[at:end].decode()); at = a.align(end + 1)
            nodes['/' + '/'.join(stack[1:])] = {}
        elif token == 2:
            stack.pop()
        elif token == 3:
            size, off = struct.unpack_from('>II', blob, at); at += 8
            name = strings[off:strings.index(0, off)].decode()
            nodes['/' + '/'.join(stack[1:])][name] = blob[at:at+size]
            at = a.align(at + size)
        elif token == 4:
            pass
        elif token == 9:
            break
        else:
            raise ValueError(('FDT token', token, at))
    return nodes

STRING_PROPERTIES = {
    'compatible', 'model', 'status', 'device_type', 'name', 'label',
    'regulator-name', 'bootargs', 'stdout-path', 'target-path',
}

def decode(raw, prop=None):
    # FDT has no in-band type tags. Never infer strings from printable bytes:
    # big-endian 32000 (clk32k) is 00 00 7d 00 and fooled the old heuristic.
    if prop in STRING_PROPERTIES or (prop and prop.endswith('-names')):
        assert raw and raw[-1] == 0, ('unterminated DT string', prop)
        return raw[:-1].decode('utf-8').split('\0')
    if len(raw) % 4 == 0:
        return list(struct.unpack('>' + 'I' * (len(raw)//4), raw))
    return {'hex': raw.hex()}

def source(repo, rev, path):
    raw = subprocess.check_output(['git', '-C', str(repo), 'show', rev + ':' + path], timeout=60)
    text = raw.decode('utf-8', errors='replace')
    return {'revision': rev, 'path': path, 'sha256': sha(raw), 'text': text}

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=LAB / 'android-storage-audit-20261207-v3.json')
    args = parser.parse_args()
    out = args.output
    assert out.parent.is_dir()
    assert not out.exists(), 'Keep previous evidence immutable'
    report = {'generated_at': datetime.now(timezone.utc).isoformat(), 'device_contacted': False,
              'scope': 'Offline inventory, no build, no mount, no execution of extracted binaries',
              'dsu_baseline': {'status': 'user-confirmed boot on 5.10', 'image_path': None, 'image_sha256': None},
              'capture_sha256': {n: a.verify_capture(REF, n) for n in ['boot_a.img', 'vendor_boot_a.img', 'dtbo_a.img']}}
    boot = (REF / 'boot_a.img').read_bytes()
    assert boot[:8] == b'ANDROID!' and a.u32(boot, 40) == 4
    ro = 4096 + a.align(a.u32(boot, 8), 4096)
    report['generic_ramdisk'] = inventory(lz4(boot[ro:ro+a.u32(boot,12)]))
    report['vendor_ramdisk'] = inventory(a.vendor_cpio(REF / 'vendor_boot_a.img'))
    vb = (REF / 'vendor_boot_a.img').read_bytes()
    off = 4096 + a.align(a.u32(vb,24),4096)
    dt = vb[off:off+a.u32(vb,2100)]
    assert struct.unpack_from('>I',dt)[0] == 0xd7b7ab1e
    _, _, _, entrysize, count, entriesoff, _, _ = struct.unpack_from('>8I',dt)
    trees = []
    for i in range(count):
        size, start = struct.unpack_from('>II',dt,entriesoff+i*entrysize)
        nodes = fdt(dt[start:start+size])
        ph = {decode(p['phandle'])[0]: n for n,p in nodes.items() if 'phandle' in p}
        selected = {n:p for n,p in nodes.items() if 'ufs' in n.lower() or b'ufs' in p.get('compatible',b'').lower()}
        provider_paths = set()
        links = []
        for name, props in selected.items():
            for key, raw in props.items():
                if key.endswith('-supply') and len(raw) == 4:
                    val = decode(raw)[0]; provider = ph.get(val)
                    links.append({'consumer':name,'property':key,'provider':provider,'phandle':val})
                    if provider: provider_paths.add(provider)
                if key in ['clocks','phys','resets','power-domains','iommus','interconnects']:
                    cells = decode(raw); pos = 0
                    countkey = {'clocks':'#clock-cells','phys':'#phy-cells','resets':'#reset-cells','power-domains':'#power-domain-cells','iommus':'#iommu-cells','interconnects':'#interconnect-cells'}[key]
                    while pos < len(cells):
                        val=cells[pos]; provider=ph.get(val)
                        assert provider and countkey in nodes[provider], (name,key,val)
                        nargs=decode(nodes[provider][countkey])[0]
                        assert pos+1+nargs<=len(cells)
                        links.append({'consumer':name,'property':key,'provider':provider,'phandle':val,'args':cells[pos+1:pos+1+nargs]})
                        provider_paths.add(provider); pos+=1+nargs
        for provider in tuple(provider_paths):
            parent = provider.rsplit('/', 1)[0]
            while parent:
                if parent in nodes:
                    provider_paths.add(parent)
                parent = parent.rsplit('/', 1)[0]
        trees.append({'index':i,'sha256':sha(dt[start:start+size]),'scope':'base DT only, not live merged tree',
                      'node_count':len(nodes),'ufs_nodes':{n:{k:decode(v,k) for k,v in p.items()} for n,p in selected.items()},
                      'fixed_clock_nodes':{n:{k:decode(v,k) for k,v in p.items()} for n,p in nodes.items() if p.get('compatible') == b'fixed-clock\0'},
                      'links':links,'direct_providers_and_ancestors':{n:{k:decode(v,k) for k,v in nodes[n].items()} for n in sorted(provider_paths)}})
    report['base_dt']=trees
    overlay = (REF / 'dtbo_a.img').read_bytes()
    assert struct.unpack_from('>I', overlay)[0] == 0xd7b7ab1e
    _, _, _, es, cnt, eo, _, _ = struct.unpack_from('>8I', overlay)
    overlays = []
    for i in range(cnt):
        size, start, ident, revision, *custom = struct.unpack_from('>8I', overlay, eo+i*es)
        onodes = fdt(overlay[start:start+size])
        relevant = set()
        for name, props in onodes.items():
            if 'ufs' in name.lower() or any(b'ufs' in v.lower() for v in props.values()) or props.get('target') in [struct.pack('>I', p) for p in [631,225,44,22,226,227,335,147]]:
                relevant.add(name)
                fragment = '/' + name.strip('/').split('/')[0]
                relevant.update(n for n in onodes if n == fragment or n.startswith(fragment + '/'))
        overlays.append({'index':i,'id':ident,'rev':revision,'custom':custom,'sha256':sha(overlay[start:start+size]),'node_count':len(onodes),'related_nodes':{n:{k:decode(v,k) for k,v in onodes[n].items()} for n in sorted(relevant)}})
    report['overlays_static_related_nodes']=overlays
    repo=LAB/'source-index/oppo510-core'; rev=a.SOURCES['oppo510-core']
    paths=['drivers/scsi/ufs/Makefile','drivers/scsi/ufs/vendor/Makefile','drivers/scsi/ufs/ufs-mediatek.c','drivers/scsi/ufs/ufs-mediatek.h','drivers/phy/mediatek/phy-mtk-ufs.c']
    report['sources']=[source(repo,rev,p) for p in paths]
    ack=Path('/home/administrator/wb-n2f-6.12-20261206/common')
    ackrev='67fe3c9df146f5752b3cd5c69c8e0460221a8018'
    report['sources'] += [source(ack,ackrev,p) for p in ['drivers/ufs/host/ufs-mediatek.c','drivers/ufs/host/ufs-mediatek.h','drivers/ufs/host/ufs-mediatek-sip.h','drivers/phy/mediatek/phy-mtk-ufs.c','drivers/ufs/host/Kconfig']]
    config=(LAB/'ack-r1-local-build-03/reference-only/kernel.config').read_text()
    report['config']=[line for line in config.splitlines() if re.search(r'CONFIG_.*(UFS|SCSI|BLK_DEV_SD|DM_|F2FS|EROFS|EXT4|INLINE_ENCRYPTION|FS_ENCRYPTION|MEDIATEK|MTK|RPMB)',line)]
    report['local_provider_sources'] = []
    for relative in ['bringup/p0/top-clock-spmi-ddk/clk-mt6983-i2c-parent.c', 'bringup/p0/mt6373-power-ddk/mt6373-regulator.c', 'bringup/p0/sources/oppo510-core/drivers/clk/mediatek/clk-mt6983.c', 'bringup/p0/sources/oppo510-core/include/dt-bindings/clock/mt6983-clk.h']:
        raw = (LAB / relative).read_bytes()
        report['local_provider_sources'].append({'path':relative,'sha256':sha(raw),'text':raw.decode()})
    texts = report['vendor_ramdisk']['texts']
    first = texts['first_stage_ramdisk/fstab.mt6983']
    snapshot = (REF/'fstab.mt6983').read_text()
    report['fstab_comparison'] = {'first_stage_sha256':sha(first.encode()),'snapshot_sha256':sha(snapshot.encode()),'snapshot_only_rows':sorted(set(snapshot.splitlines())-set(first.splitlines())),'first_stage_only_rows':sorted(set(first.splitlines())-set(snapshot.splitlines()))}
    normal=texts['lib/modules/modules.load'].splitlines()
    recovery=texts['lib/modules/modules.load.recovery'].splitlines()
    report['load_lists']={'normal_entries':len(normal),'normal_unique':len(set(normal)),'recovery_entries':len(recovery),'recovery_only':sorted(set(recovery)-set(normal)),'normal_only':sorted(set(normal)-set(recovery))}
    assert decode(bytes(8)) == [0,0]
    assert decode(b'ufs\0', 'clock-names') == ['ufs']
    assert decode(struct.pack('>I', 32000), 'clock-frequency') == [32000]
    assert decode(b'abc\0', 'reg') == [0x61626300]
    assert decode(b'') == []
    assert 'system/bin/ueventd' not in texts
    assert len(normal) == 220 and len(recovery) == 233
    assert len(overlays) == 6
    u=trees[0]['ufs_nodes']['/ufshci@112b0000']
    assert u['freq-table-hz'] == [0]*10
    assert u['clock-names'] == ['ufs_hd_haxi','ufs_fde','ufs','ufs_mbist','ufs_hf_fmem']
    assert all(sha(s['text'].encode()) == s['sha256'] for s in report['sources'])
    report['self_checks'] = 'passed: property-directed strings, numeric 32000/printable cells, zero cells, empty property, ELF excluded from text, load counts, overlay count, UFS frequency/clock arrays, source hashes'
    report['dt_decoding_policy'] = 'Known string properties and *-names are strings; otherwise aligned values are raw u32 cells and unaligned values are hex. Unrecognized vendor properties are not assigned semantic types.'
    report['known_limits']=['No live DT selection or overlay merge established','No DSU image bytes supplied; user confirmation is not a local image hash','Direct DT provider links only, not transitive provider closure','No hardware function verified by this audit']
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'output':str(out),'sha256':sha(out.read_bytes()),'generic_entries':len(report['generic_ramdisk']['entries']),'vendor_entries':len(report['vendor_ramdisk']['entries']),'dt_trees':len(trees),'sources':len(report['sources'])},ensure_ascii=False))

if __name__ == '__main__':
    main()
