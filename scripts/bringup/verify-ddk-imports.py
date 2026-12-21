#!/usr/bin/env python3
"""Verify locally built ARM64 DDK modules against a fixed reference and vendor exports.

n2f 6.12 实验用：只做离线 ABI 校验，不碰设备也不刷机。
校验项：ELF 头 / .modinfo(vermagic, alias, depends) / .BTF / __version_ext_crcs
       / .symtab 里的未定义符号。最后把通过了校验的 .ko 连同 SHA256SUMS 拷到 --out。
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct
import time


def require(test, message):
    # 不抛 Exception 基类，方便上层 except 的时候只抓校验失败
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def modname(name):
    # 内核把 ko 文件名里的 '-' 当 '_' 用，__versions 里注册的名字也是下划线
    return PurePosixPath(name).name.removesuffix('.ko').replace('-', '_')


def parse_exports(data):
    """读 Module.symvers，一行一个导出符号。

    标准格式是 5 列 tab 分隔（有的老树 / 手写文件末尾会多一列空白），
    所以 tab 切出来不够 4 列就退回空白切。
    """
    for line in data.decode('utf-8').splitlines():
        if not line.strip():
            continue
        row = line.split('\t')
        if len(row) < 4:
            row = line.split()
        # 第一列必须是 0x 开头的 8 位 CRC，否则这行就是坏的
        require(len(row) >= 4 and re.fullmatch('0x[0-9a-fA-F]{8}', row[0]), f'Bad Module.symvers row: {line!r}')
        # 顺序：crc, symbol, module, export_type, namespace
        yield row[1], (int(row[0], 16), row[2], row[3], row[4].strip() if len(row) > 4 else '')


def cstring(data, at):
    # ELF 字符串表是 \0 结尾的，这里只用到 ASCII 的 section 名和符号名
    end = data.index(0, at)
    return data[at:end].decode('ascii')


def inspect(path, release, alias_required, exports):
    d = path.read_bytes()

    # 0x7f ELF / 64 位 / 小端，再确认 e_type=ET_REL(1) 和 e_machine=AArch64(183)
    require(d[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<HH', d, 16) == (1, 183), f'{path}: not ELF64 LE AArch64 ET_REL')

    # section 表：e_shoff 在 0x28；e_shentsize/e_shnum/e_shstrndx 在 0x3A 起连排 3 个 half
    at = struct.unpack_from('<Q', d, 40)[0]
    stride, count, strindex = struct.unpack_from('<HHH', d, 58)
    require(stride == 64 and count > 0 and strindex < count and at + stride * count <= len(d), f'{path}: invalid ELF section table')
    # Elf64_Shdr 布局：name(4) type(4) flags(8) addr(8) offset(8) size(8) ...
    headers = [struct.unpack_from('<IIQQQQIIQQ', d, at + i * stride) for i in range(count)]

    def take(header):
        off, size = header[4:6]   # 下标 4/5 就是 sh_offset / sh_size，别数错
        require(off + size <= len(d), f'{path}: section beyond ELF bounds')
        return d[off:off + size]

    names = take(headers[strindex])
    sec = {cstring(names, h[0]): h for h in headers}

    # .modinfo 是 key=value\0key=value\0...，同名 key 可能多条（alias 就是）
    meta = {}
    for item in take(sec['.modinfo']).split(b'\0'):
        if b'=' in item:
            key, val = item.decode('utf-8').split('=', 1)
            meta.setdefault(key, []).append(val)

    name = modname(path.name)
    require(meta.get('name') == [name], f'{path}: name {meta.get("name")} does not match {name}')

    # vermagic 形如 "6.12.58-android16-0-maybe-dirty SMP preempt mod_unload modversions aarch64"
    # 第一段就是 kernel release，必须和参考产物里嵌的完全一致
    vermagic = meta.get('vermagic', [''])[0]
    require(vermagic and vermagic.split()[0] == release and 'modversions' in vermagic.split(), f'{path}: wrong vermagic {vermagic!r}')

    # DT 匹配用的 of alias。pre-4.19 是 of:N*T*C<compat>，之后会多一个 C*，两种都认
    for alias in alias_required:
        require('of:N*T*C' + alias in meta.get('alias', []) or 'of:N*T*C' + alias + 'C*' in meta.get('alias', []), f'{path}: missing OF alias {alias}')

    # 带 CONFIG_DEBUG_INFO_BTF 编出来的 ko 必须有 .BTF，空了说明 BTF 生成那步没跑
    btf = len(take(sec['.BTF']))
    require(btf > 0, f'{path}: empty BTF')

    # 开了 CONFIG_MODVERSIONS + EXTENDED_MODVERSIONS 之后，引用符号的 CRC
    # 不在 __versions 里了，而是拆成两个 section：names 放字符串，crcs 放 u32 数组
    checksums = take(sec['__version_ext_crcs'])
    symbols = [part.decode('ascii') for part in take(sec['__version_ext_names']).rstrip(b'\0').split(b'\0')]
    require(len(checksums) == 4 * len(symbols) and len(set(symbols)) == len(symbols) and 'module_layout' in symbols, f'{path}: invalid EXTENDED_MODVERSIONS data')
    actual = dict(zip(symbols, (v for v, in struct.iter_unpack('<I', checksums))))

    # 逐个和 exports 对 CRC。顺带把 provider / namespace 记下来，
    # 后面拿它跟 .modinfo 的 depends 交叉验证（之前遇到过 depends 写多了的坑）
    imported = {}
    for symbol, crc in actual.items():
        require(symbol in exports and exports[symbol][0] == crc, f'{path}: CRC missing/mismatch for {symbol} ({crc:#010x})')
        _, provider, export, namespace = exports[symbol]
        if namespace:   # 命名空间导入要在 import_ns 里声明过
            require(namespace in meta.get('import_ns', []), f'{path}: missing namespace {namespace} for {symbol}')
        imported[symbol] = {'crc': f'0x{crc:08x}', 'provider': provider, 'export': export, 'namespace': namespace}

    # .symtab 里找未定义符号。st_shndx==0 是 SHN_UNDEF；
    # 高 4 位 st_info 是绑定类型：1=GLOBAL(强引用), 2=WEAK
    # TODO: 0x10 以上的 GNU_UNIQUE(10) 目前没管，6.12 的模块里暂时没见到
    h = sec['.symtab']
    symtab, strtab = take(h), take(headers[h[6]])   # sh_link 指向关联的字符串表
    require(h[9] == 24 and len(symtab) % 24 == 0, f'{path}: invalid symbol entry size')
    undefined = {1: set(), 2: set()}
    for off, kind, _, index, _, _ in struct.iter_unpack('<IBBHQQ', symtab):
        if off and index == 0 and (kind >> 4) in undefined:
            undefined[kind >> 4].add(cstring(strtab, off))

    # 强引用必须都能在 __version_ext_names 里找到，否则就是有符号没走 CRC 校验
    require(undefined[1] <= actual.keys(), f'{path}: unversioned strong imports {sorted(undefined[1] - actual.keys())}')

    # depends 里写的 provider 应该和我们实际解出来的完全一致（去掉 vmlinux）
    deps = {modname(s) for val in meta.get('depends', []) for s in val.split(',') if s}
    expect_deps = {modname(v['provider']) for v in imported.values() if v['provider'] != 'vmlinux'}
    require(deps == expect_deps, f'{path}: metadata dependencies {sorted(deps)} != resolved CRC dependencies {sorted(expect_deps)}')

    record = {
        'file': path.name, 'name': name, 'bytes': len(d), 'sha256': sha(d), 'vermagic': vermagic,
        'of_aliases': meta.get('alias', []), 'checked_dt_aliases': alias_required, 'btf_bytes': btf,
        'module_depends': sorted(deps), 'strong_imports': len(undefined[1]),
        'weak_imports': sorted(undefined[2]), 'crc_imports': len(actual),
        # 尾巴上有没有 "~Module signature appended~\n"，只是记录，不强制
        'signature_trailer': d.endswith(b'~Module signature appended~\n'), 'imports': imported,
    }
    return record, d


def main():
    t0 = time.time()

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--symvers', action='append', type=Path, default=[])
    parser.add_argument('--require-alias', action='append', default=[], help='filename.ko=OF-compatible')
    parser.add_argument('modules', nargs='+', type=Path)
    args = parser.parse_args()

    ref = args.reference
    dst = args.out

    # 先写到 .pending 目录，全部成功再 rename —— 中途挂掉不会留下一个"看起来成功"的 out
    partial = dst.with_name(dst.name + '.pending')
    require(dst.parent.is_dir() and not dst.exists() and not partial.exists(), 'Choose a new output directory under an existing parent')

    aliases = {}
    for item in args.require_alias:
        key, val = item.split('=', 1)
        aliases.setdefault(key, []).append(val)

    module_names = [m.name for m in args.modules]
    owner_names = {modname(k) for k in module_names}
    require(len(set(module_names)) == len(module_names) and set(aliases) <= set(module_names), 'Duplicate or unknown module name')

    # 参考目录的 SHA256SUMS 先验一遍，保证 symvers 没被人动过
    manifest = {name: digest for digest, name in (row.split() for row in (ref / 'SHA256SUMS').read_text().splitlines() if row.strip())}
    base = (ref / 'Module.symvers').read_bytes()
    require(sha(base) == manifest['Module.symvers'], 'Reference Module.symvers hash mismatch')

    # release 和 commit 从 artifact-checks.txt 里抠出来，写进最后的 json
    checked = (ref / 'artifact-checks.txt').read_text()
    version = re.search(r'^Embedded kernel release: (\S+)$', checked, re.M).group(1)
    commit = re.search(r'^Core commit: ([0-9a-f]{40})$', checked, re.M).group(1)
    exports = dict(parse_exports(base))

    # 再叠加 vendor 提供的 symvers（比如 mtu3/usb 这些树外模块导出给别人的符号）
    payload = {}
    provider_tables = {}
    for path in args.symvers:
        d = path.read_bytes()
        require(path.name not in payload, f'Duplicate provider table {path.name}')
        payload[path.name] = d
        provider_tables[path.name] = sha(d)
        for sym, val in parse_exports(d):
            # provider 只能是 vmlinux 或者这次一起交付的模块，不能是系统里某个没带的 ko
            require(val[1] == 'vmlinux' or modname(val[1]) in owner_names, f'Undelivered symbol provider {val[1]}')
            require(sym not in exports or exports[sym] == val, f'Conflicting provider for {sym}')
            exports[sym] = val

    rows = []
    for path in args.modules:
        info, data = inspect(path, version, aliases.get(path.name, []), exports)
        require(path.name not in payload, f'Output collision for {path.name}')
        payload[path.name] = data
        rows.append(info)
        print(f'{path.name}: {info["bytes"]} bytes, {info["crc_imports"]} CRCs pass, deps={info["module_depends"]}, BTF={info["btf_bytes"]}')

    # 落盘。写完再读回来 sha 一遍，防止写到一半磁盘/路径出问题
    partial.mkdir()
    hashes = []
    for name, data in payload.items():
        path = partial / name
        with path.open('xb') as f:
            f.write(data)
        require(sha(path.read_bytes()) == sha(data), f'Copy verification failed for {name}')
        hashes.append(f'{sha(data)}  {name}\n')

    with (partial / 'SHA256SUMS').open('x', encoding='ascii') as f:
        f.writelines(hashes)

    with (partial / 'abi-check.json').open('x', encoding='utf-8') as f:
        json.dump({'scope': 'Offline ABI verification only, not for flashing or for the current 5.10 device', 'reference_commit': commit, 'reference_symvers_sha256': sha(base), 'vendor_symvers_sha256': provider_tables, 'modules': rows}, f, indent=2)
        f.write('\n')

    partial.rename(dst)
    print(f'Verified outputs: {dst}')
    print(f'done in {time.time() - t0:.2f}s')


if __name__ == '__main__':
    main()
