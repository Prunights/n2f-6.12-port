#!/usr/bin/env python3
"""Run the init control flow against only synthetic syscalls and saved DT properties."""
import ctypes as C
import json
import struct
import sys
from pathlib import Path

G = "/sys/kernel/config/usb_gadget/n2flog"
DT = "/sys/firmware/devicetree/base"
LAB = "oppo,find-n2-flip-mtu3-log"
CHIP = "mediatek,mt6983-mtu3"
ROLE = ("usb-role-switch", "role-switch-default-mode", "extcon", "vbus-supply", "enable-manual-drd", "wakeup-source")
CB = C.CFUNCTYPE(C.c_long, *[C.c_long] * 7)
WDT_NODE = DT + "/watchdog@1c007000"
WDT_DIAG_ON = (b"registered=1 policy=takeover inherited_en=1 inherited_mode=0000005d "
               b"inherited_length=0000f008 mode=22000015 length=0000f808 hw_running=1 "
               b"active=0 timeout=31 pretimeout=0 pings=3 barks=0 boot_handler=1 "
               b"open_timeout=0 reset_cause=unavailable\n")
WDT_DIAG_OFF = (WDT_DIAG_ON.replace(b"inherited_en=1", b"inherited_en=0")
               .replace(b"inherited_mode=0000005d", b"inherited_mode=00000014")
               .replace(b"mode=22000015", b"mode=00000014")
               .replace(b"length=0000f808", b"length=0000f008")
               .replace(b"hw_running=1", b"hw_running=0").replace(b"pings=3", b"pings=0"))


def of(*words):
    return b"".join(x.encode("ascii") + b"\0" for x in words)


def cells(values):
    return struct.pack(f">{len(values)}I", *values)


def addrstr(addr):
    return C.string_at(addr).decode("ascii") if addr else ""


def dirents(names):
    out = bytearray()
    for i, name in enumerate(names, 1):
        b = of(name)
        space = (19 + len(b) + 7) & ~7
        out += struct.pack("<QqHB", i, i, space, 10) + b + b"\0" * (space - 19 - len(b))
    return bytes(out)


class Sim:
    def __init__(self, meta, stock, which=0):
        self.meta = meta
        self.u = meta["uapi"]
        self.system = {v: k.removeprefix("NR_") for k, v in self.u.items() if k.startswith("NR_")}
        rows = sorted(stock.items())
        self.nodes = [DT + p for p, _ in rows]
        self.selected = self.nodes[which]
        self.other = self.nodes[1 - which]
        self.name = ("11201000.usb0", "11211000.usb1")[which]
        self.tty = "/dev/ttyGS3"
        self.tty_dev = "/sys/class/tty/ttyGS3/dev"
        self.data = {"/proc/cmdline": b"\n",
                     "/proc/sys/kernel/osrelease": (meta["kernel_release"] + "\n").encode(),
                     "/sys/class/mem/kmsg/dev": b"1:11\n", self.tty_dev: b"240:3\n",
                     G + "/functions/acm.log/port_num": b"3\n"}
        for i, (_, node) in enumerate(rows):
            name = self.nodes[i]
            fixtures = {"compatible": of(*node["compatible"]), "status": of("disabled"),
                        "dr_mode": of("otg"), "maximum-speed": of(*node["maximum-speed"]),
                        "phys": cells(node["phys"]), "reg": cells(node["reg"]),
                        "vusb33-supply": cells(node["vusb33-supply"]), "clock-names": of(*node["clock-names"])}
            if i == which:
                fixtures.update({"compatible": of(LAB, CHIP), "status": of("okay"),
                                 "dr_mode": of("peripheral"), "phys": cells(node["phys"][:2])})
            self.data.update({name + "/" + k: v for k, v in fixtures.items()})
        p = "/sys/class/udc/" + self.name + "/device/of_node"
        self.data[p + "/compatible"] = of(LAB, CHIP)
        self.data[p + "/reg"] = self.data[self.selected + "/reg"]
        self.entries = [".", "..", self.name]
        self.fds, self.errors, self.mounts, self.mods, self.writes, self.mknods = {}, [], [], [], [], []
        self.dirs, self.links, self.tty_writes = [], [], []
        self.serial_in, self.serial_work, self.module_failure, self.config_exists, self.bind_failure = False, [], None, False, False
        self.echo_stuck, self.raw_verified, self.kmsg_reads = False, False, 0
        self.kmsg_writes = []
        self.term = struct.pack("<4I", 0x100, 4, 0x123, 0x8) + bytes(20)
        self.log_record = b"6,1,123,-;early boot log\n"
        self.fd_next = 20
        self.attrs = {G + "/" + k for k in ("idVendor", "idProduct", "bDeviceClass", "UDC")}
        self.only_mounts = {("proc", "/proc", "proc"), ("sysfs", "/sys", "sysfs"),
                            ("tmpfs", "/dev", "tmpfs"), ("configfs", "/sys/kernel/config", "configfs")}
        self.now, self.exits = 0.0, []
        self.kmsg_policy, self.policy_failure = "ratelimit", False
        self.readback_wrong, self.kmsg_errors = False, []
        self.diagnostic_paths = {f"/sys/class/udc/{self.name}/{k}": v for k, v in {
            "state": b"not attached\n", "current_speed": b"UNKNOWN\n", "function": b"n2flog\n",
            "device/n2f_diag": b"active=1 softconn=1 irq=0 reset=0 link=0 setup=0\n"}.items()}
        self.data.update(self.diagnostic_paths)
        self.data["/proc/sys/kernel/printk_devkmsg"] = b"ratelimit\n"
        self.attrs.add("/proc/sys/kernel/printk_devkmsg")
        self.wdt_paths, self.wdt_attempts, self.wdt_diag_opens = set(), 0, 0
        self.wdt_failure, self.wdt_open_failure, self.wdt_delay = False, False, 0
        self.module_events = []
        if meta.get("wdt_enabled"):
            evidence = json.loads((Path(__file__).resolve().parent.parent / "wdt/dt-watchdog-evidence.json").read_text())
            node = next(n for n in evidence["tables"]["vendor_boot_dtb"][0]["watchdog_nodes"] if n["node"] == "/watchdog@1c007000")["properties"]
            self.data.update({WDT_NODE + "/compatible": of(*node["compatible"]),
                              WDT_NODE + "/reg": cells([int(x, 0) for x in node["reg"]]),
                              meta["wdt_diag_path"]: WDT_DIAG_ON,
                              meta["wdt_core_handle"]: b"Y\n", meta["wdt_core_timeout"]: b"0\n"})
            self.wdt_paths = {WDT_NODE + "/" + k for k in ("compatible", "reg", "status")}
            self.wdt_paths.update(meta[k] for k in ("wdt_module_path", "wdt_diag_path", "wdt_core_handle", "wdt_core_timeout"))
        self.callback = CB(self.enter)

    def enter(self, n, a, b, c, d, e, f):
        try:
            return self.handle(self.system[n], a, b, c, d, e, f)
        except Exception as exc:
            import traceback
            self.errors.append(repr(exc) + "\n" + traceback.format_exc().splitlines()[-3].strip())
            return -self.u["EIO"]

    def handle(self, op, a, b, c, d, e, f):
        u = self.u
        if op == "mount":
            row = (addrstr(a), addrstr(b), addrstr(c))
            assert row in self.only_mounts and row not in self.mounts and f == 0, row
            flags = u["MS_NOSUID"] | u["MS_NOEXEC"]
            if row[1] != "/dev":
                flags |= u["MS_NODEV"]
                assert not e
            else:
                assert addrstr(e) == "mode=0755,size=64k"
            assert d == flags
            self.mounts.append(row)
            return 0
        if op == "openat":
            p = addrstr(b)
            assert a == u["AT_FDCWD"] and d == e == f == 0 and not p.startswith(("/data", "/dev/block/"))
            permitted_optional = {n + "/" + k for n in self.nodes for k in (*ROLE, "vusb33-supply", "status")}
            permitted_optional.update(self.diagnostic_paths)
            permitted_optional.update(self.wdt_paths - {self.meta.get("wdt_module_path")})
            if p in self.wdt_paths:
                if p == self.meta["wdt_module_path"] and self.wdt_open_failure:
                    return -u["ENOENT"]
                if p == self.meta["wdt_diag_path"]:
                    assert self.wdt_attempts == 1
                    self.wdt_diag_opens += 1
                    if self.wdt_diag_opens <= self.wdt_delay:
                        return -u["ENOENT"]
            assert p in self.data or p in self.meta["module_paths"] or p in self.attrs or p in {
                "/sys/class/udc", "/dev/kmsg", self.tty} or p in permitted_optional or p in self.wdt_paths, p
            access = u["O_WRONLY"] if p in self.attrs or p == self.tty else u["O_RDONLY"]
            extra = u["O_NONBLOCK"] if p in {self.tty, "/dev/kmsg"} else 0
            if p == self.tty:
                extra |= u["O_NOCTTY"]
                assert self.tty in self.mknods
            if p == "/sys/class/udc":
                extra |= u["O_DIRECTORY"]
            if p in {"/dev/kmsg", G + "/UDC", "/proc/sys/kernel/printk_devkmsg"}:
                access = c & 0x3
                assert access in (u["O_RDONLY"], u["O_WRONLY"]), (p, c)
            assert c == access | extra | u["O_CLOEXEC"] | u["O_NOFOLLOW"], (p, c)
            if p not in self.data and p in permitted_optional:
                return -u["ENOENT"]
            self.fd_next += 1
            self.fds[self.fd_next] = [p, 0, access]
            return self.fd_next
        if op == "close":
            assert a in self.fds
            del self.fds[a]
            return 0
        if op == "read":
            p, pos, access = self.fds[a]
            assert p != self.tty and access == u["O_RDONLY"] and c > 0, p
            if p == "/dev/kmsg":
                if self.kmsg_errors:
                    return self.kmsg_errors.pop(0)
                self.kmsg_reads += 1
                if self.kmsg_reads > 1:
                    return -u["EAGAIN"]
                data = self.log_record
                assert len(data) <= c
            else:
                data = self.data[p][pos:pos + c]
            C.memmove(b, data, len(data))
            self.fds[a][1] += len(data)
            return len(data)
        if op == "getdents64":
            p, pos, _ = self.fds[a]
            assert p == "/sys/class/udc"
            data = dirents(self.entries) if pos == 0 else b""
            assert len(data) <= c
            C.memmove(b, data, len(data))
            self.fds[a][1] += len(data)
            return len(data)
        if op == "finit_module":
            p, _, access = self.fds[a]
            self.module_events.append(p)
            if self.meta.get("wdt_enabled") and p == self.meta["wdt_module_path"]:
                assert not self.mods and not self.wdt_attempts
                assert access == u["O_RDONLY"] and addrstr(b) == "n2f_lab_takeover=1" and c == d == e == f == 0
                self.wdt_attempts += 1
                return -u["EKEYREJECTED"] if self.wdt_failure else 0
            if self.meta.get("wdt_enabled"):
                assert self.wdt_attempts == 1 and self.wdt_diag_opens > 0
            i = len(self.mods)
            exp = ""
            if "mtu3" in p:
                exp = "n2f_lab_base=0x%x" % int(self.name.split(".")[0], 16)
            assert p == self.meta["module_paths"][i] and access == u["O_RDONLY"] and addrstr(b) == exp and c == d == e == f == 0
            self.mods.append(p)
            return -u["EKEYREJECTED"] if self.module_failure == i else 0
        if op == "mkdirat":
            p = addrstr(b)
            assert a == u["AT_FDCWD"] and p in {G, G + "/configs/c.1", G + "/functions/acm.log"} and c == 0o755
            if p == G and self.config_exists:
                return -u["EBUSY"]
            self.dirs.append(p)
            return 0
        if op == "symlinkat":
            assert (addrstr(a), b, addrstr(c)) == (G + "/functions/acm.log", u["AT_FDCWD"], G + "/configs/c.1/acm.log")
            self.links.append(addrstr(c))
            return 0
        if op == "mknodat":
            p = addrstr(b)
            assert a == u["AT_FDCWD"] and p in {"/dev/kmsg", self.tty} and c == u["S_IFCHR"] | 0o600
            assert d == (1 << 8 | 11) if p == "/dev/kmsg" else d == (240 << 8 | 3)
            self.mknods.append(p)
            return 0
        if op == "ioctl":
            assert self.fds[a][0] == self.tty
            if b == u["TCGETS"]:
                C.memmove(c, self.term, len(self.term))
                self.raw_verified = struct.unpack_from("<4I", self.term)[0:2] == (0, 0) and not struct.unpack_from("<I", self.term, 12)[0]
                return 0
            assert b == u["TCSETS"]
            raw = C.string_at(c, len(self.term))
            assert struct.unpack_from("<4I", raw) == (0, 0, 0x123, 0)
            if not self.echo_stuck:
                self.term = raw
            return 0
        if op == "write":
            p, _, access = self.fds[a]
            if p == "/dev/kmsg":
                assert access == u["O_WRONLY"]
                self.kmsg_writes.append(C.string_at(b, c).decode("ascii", "replace"))
                return c
            assert access == u["O_WRONLY"]
            if p == self.tty:
                assert self.raw_verified and c > 0
                data = C.string_at(b, c)
                amount = self.serial_work.pop(0) if self.serial_work else c
                if amount > 0:
                    self.tty_writes.append(data[:amount])
                return amount
            assert p in self.attrs
            text = C.string_at(b, c).decode("ascii")
            self.writes.append((p, text))
            if p == G + "/UDC":
                assert self.raw_verified and (text == self.name or (self.bind_failure and text == "\n"))
                if self.bind_failure and text != "\n":
                    return -u["EIO"]
                self.data[p] = (("wrong.udc" if self.readback_wrong else text) + "\n").encode()
            elif p == "/proc/sys/kernel/printk_devkmsg":
                assert text == "on\n"
                if self.policy_failure:
                    return -u["EPERM"]
                self.kmsg_policy = "on"
                self.data[p] = text.encode()
            else:
                label = {"idVendor": "VID", "idProduct": "PID", "bDeviceClass": "CLASS"}[p.rsplit("/", 1)[-1]]
                assert text == self.meta["cdc_test_identity"][label]
            return c
        if op == "nanosleep":
            assert struct.unpack("<qq", C.string_at(a, 16)) == (0, 100000000) and not b
            self.now += 0.1
            return 0
        if op == "clock_gettime":
            assert a == u["CLOCK_MONOTONIC"] and c == d == e == f == 0
            C.memmove(b, struct.pack("<qq", int(self.now), int((self.now % 1) * 1e9)), 16)
            return 0
        if op == "exit_group":
            assert a == 111 and b == c == d == e == f == 0
            self.exits.append(a)
            return 0
        raise AssertionError(f"unexpected syscall {op}")


def main():
    lib, meta, stock = C.CDLL(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), json.loads(Path(sys.argv[3]).read_text())["nodes"]
    lib.n2f_test_set_syscall.argtypes = [CB]
    lib.n2f_test_set_syscall.restype = None
    lib.n2f_test_prepare.restype = C.c_int
    lib.n2f_test_step.restype = C.c_char_p
    lib.n2f_test_relay.restype = C.c_long
    lib.n2f_test_iteration.restype = C.c_long
    lib.n2f_test_observe.restype = None
    lib.n2f_test_stop.argtypes = [C.c_int]
    lib.n2f_test_stop.restype = None
    cases = []
    sel_which = 0 if meta["sel_base"] == 0x11201000 else 1

    def run(name, change=None, which=0, loads=0, success=False, relay=False, wdt_loads=None):
        s = Sim(meta, stock, which)
        if change:
            change(s)
        lib.n2f_test_set_syscall(s.callback)
        rc = lib.n2f_test_prepare()
        assert not s.errors, (name, s.errors)
        assert (rc == 0) == success and len(s.mods) == loads, (name, rc, s.mods, lib.n2f_test_step())
        expected_wdt = int(bool(loads or success)) if wdt_loads is None else wdt_loads
        assert s.wdt_attempts == (expected_wdt if meta.get("wdt_enabled") else 0), (name, s.wdt_attempts)
        if success and meta.get("wdt_enabled"):
            assert s.module_events == [meta["wdt_module_path"], *meta["module_paths"]]
        binds = [value for p, value in s.writes if p == G + "/UDC"]
        if success:
            assert binds == [s.name] and len(s.mounts) == 4 and len(s.mknods) == 2 and s.raw_verified
        elif s.bind_failure:
            assert binds == [s.name, "\n"]
        elif s.readback_wrong:
            assert binds == [s.name] and rc == -s.u["EIO"]
        else:
            assert not binds, (name, binds)
        if s.module_failure is not None:
            assert rc == -s.u["EKEYREJECTED"]
        if relay:
            s.serial_work = [3, -s.u["EAGAIN"], len(s.log_record) - 3]
            assert [lib.n2f_test_relay() for _ in range(3)] == [3, -s.u["EAGAIN"], len(s.log_record)-3]
            assert s.kmsg_reads == 1 and b"".join(s.tty_writes) == s.log_record and not s.errors
        cases.append({"case": name, "rc": rc, "observed_module_loads": loads,
                      "wdt_load_attempts": s.wdt_attempts,
                      "udc_write_attempts": len(binds), "stage": lib.n2f_test_step().decode()})
        return s

    run("USB0 relay with partial write and backpressure", loads=6, success=True, relay=True)
    run("USB1 on actual second MAC with nonzero ACM port", which=1, loads=6, success=True)
    run("wrong kernel release", lambda s: s.data.update({"/proc/sys/kernel/osrelease": b"5.10-other\n"}))
    opted = bool(meta["sel_base"])
    run("stock DT baked selection or zero-selector rejection", lambda s: s.data.update({s.selected + "/compatible": of("mediatek,mtu3", CHIP)}), loads=6 if opted else 0, which=sel_which, success=opted)
    run("two opted-in controllers", lambda s: s.data.update({s.other + "/compatible": of(LAB, CHIP)}))
    run("other controller not disabled", lambda s: s.data.update({s.other + "/status": of("okay")}))
    run("host mode rejected", lambda s: s.data.update({s.selected + "/dr_mode": of("host")}))
    run("wakeup control rejected", lambda s: s.data.update({s.selected + "/wakeup-source": b""}))
    run("missing VUSB phandle", lambda s: s.data.pop(s.selected + "/vusb33-supply"))
    run("USB3-first PHY rejected", lambda s: s.data.update({s.selected + "/phys": s.data[s.selected + "/phys"][:4] + struct.pack(">I", 4)}))
    run("missing real host_ck descriptor rejected", lambda s: s.data.update({s.selected + "/clock-names": of("sys_ck")}))
    run("malformed kmsg device number", lambda s: s.data.update({"/sys/class/mem/kmsg/dev": b"1:not-a-number\n"}))
    run("signature rejection stops module sequence", lambda s: setattr(s, "module_failure", 2), loads=3)
    run("no UDC after bounded wait", lambda s: setattr(s, "entries", [".", ".."]), loads=6)
    run("multiple UDCs", lambda s: s.entries.append("other.udc"), loads=6)
    run("wrong UDC MMIO fingerprint", lambda s: s.data.update({f"/sys/class/udc/{s.name}/device/of_node/reg": s.data[s.other + "/reg"]}), loads=6)
    run("do not reuse an existing gadget", lambda s: setattr(s, "config_exists", True), loads=6)
    run("malformed ACM port number", lambda s: s.data.update({G + "/functions/acm.log/port_num": b"999\n"}), loads=6)
    run("termios echo guard", lambda s: setattr(s, "echo_stuck", True), loads=6)
    run("bind error attempts only own gadget unbind", lambda s: setattr(s, "bind_failure", True), loads=6)

    def stock_node(s, two_phy=True):
        s.data.update({s.selected + "/compatible": of(CHIP),
                       f"/sys/class/udc/{s.name}/device/of_node/compatible": of(CHIP),
                       s.selected + "/dr_mode": of("otg")})
        if two_phy:
            s.data[s.selected + "/phys"] = cells([9, 3, 71, 4])
    run("stock node baked base or zero-selector rejection", lambda s: stock_node(s), loads=6 if opted else 0, which=sel_which, success=opted)
    run("UDC binding readback mismatch", lambda s: setattr(s, "readback_wrong", True), loads=6)
    stopped = run("diagnostic policy failure is visible before loading", lambda s: setattr(s, "policy_failure", True))
    lib.n2f_test_stop(-stopped.u["EPERM"])
    assert stopped.exits == [111] and not stopped.fds and not stopped.errors
    assert "n2f: failure_step=unlimited diagnostic kmsg\n" in stopped.kmsg_writes
    assert "n2f: failure_rc=-1\n" in stopped.kmsg_writes

    def actual_stock(s):
        for node, row in zip(s.nodes, (r for _, r in sorted(stock.items()))):
            for key in ("compatible", "dr_mode", "maximum-speed", "clock-names"):
                s.data[node + "/" + key] = of(*row[key])
            for key in ("phys", "reg", "vusb33-supply"):
                s.data[node + "/" + key] = cells(row[key])
            s.data.pop(node + "/status", None)
            for key in ROLE:
                if key in row:
                    s.data[node + "/" + key] = b""
        s.data[f"/sys/class/udc/{s.name}/device/of_node/compatible"] = of(*sorted(stock.items())[sel_which][1]["compatible"])
    run("actual saved stock nodes with absent status and role properties", actual_stock,
        which=sel_which, loads=6 if opted else 0, success=opted)

    s = run("periodic diagnostics do not require enumeration", loads=6, success=True)
    lib.n2f_test_observe()
    assert s.kmsg_policy == "on" and any("reset=0" in x for x in s.kmsg_writes)
    before = len(s.kmsg_writes)
    lib.n2f_test_iteration()
    assert len(s.kmsg_writes) == before
    s.now += 5
    lib.n2f_test_iteration()
    assert len(s.kmsg_writes) > before and not s.errors
    s = run("missing optional controller snapshot remains observable", lambda s: s.data.pop(f"/sys/class/udc/{s.name}/device/n2f_diag"), loads=6, success=True)
    lib.n2f_test_observe()
    assert "n2f: device/n2f_diag=-2\n" in s.kmsg_writes and not s.errors
    s = run("kmsg overrun reports errno and next iteration recovers", loads=6, success=True)
    s.kmsg_errors = [-s.u["EPIPE"]]
    assert lib.n2f_test_iteration() == -s.u["EPIPE"]
    assert "n2f: failure_step=kmsg relay read\n" in s.kmsg_writes
    assert lib.n2f_test_iteration() == len(s.log_record) and not s.errors
    if meta.get("wdt_enabled"):
        diag = meta["wdt_diag_path"]
        s = run("WDT inherited disabled is accepted without a userspace watchdog open",
                lambda s: s.data.update({diag: WDT_DIAG_OFF}), loads=6, success=True)
        assert any("inherited disabled" in x for x in s.kmsg_writes)
        run("WDT wrong compatible rejected before module load",
            lambda s: s.data.update({WDT_NODE + "/compatible": of("mediatek,mt6589-wdt")}))
        run("WDT wrong resource range rejected before module load",
            lambda s: s.data.update({WDT_NODE + "/reg": cells([0, 0x10007000, 0, 0x1000])}))
        run("WDT disabled DT node rejected", lambda s: s.data.update({WDT_NODE + "/status": of("disabled")}))
        run("WDT core runtime override disabled rejected",
            lambda s: s.data.update({meta["wdt_core_handle"]: b"N\n"}))
        run("WDT finite runtime open deadline rejected",
            lambda s: s.data.update({meta["wdt_core_timeout"]: b"30\n"}))
        run("WDT missing runtime policy does not masquerade as configured",
            lambda s: s.data.pop(meta["wdt_core_handle"]))
        run("WDT missing module file stops before USB", lambda s: setattr(s, "wdt_open_failure", True))
        run("WDT signature failure stops before USB", lambda s: setattr(s, "wdt_failure", True), wdt_loads=1)
        s = run("WDT module init success without binding times out",
                lambda s: setattr(s, "wdt_delay", 100), wdt_loads=1)
        assert s.wdt_diag_opens == 20
        s = run("WDT bounded delayed probe succeeds", lambda s: setattr(s, "wdt_delay", 3), loads=6, success=True)
        assert s.wdt_diag_opens == 4
        for label, before, after in [
            ("registration not confirmed", b"registered=1", b"registered=0"),
            ("field substring spoof", b"registered=1", b"fake_registered=1"),
            ("duplicate field", b"registered=1", b"registered=1 registered=1"),
            ("inherited EN mismatch", b"hw_running=1", b"hw_running=0"),
            ("hardware mode EN clear", b"mode=22000015", b"mode=22000014"),
            ("dual mode remained set", b"mode=22000015", b"mode=2200005d"),
            ("userspace active unexpectedly", b"active=0", b"active=1"),
            ("pretimeout remained enabled", b"pretimeout=0", b"pretimeout=15"),
            ("reload not observed", b"pings=3", b"pings=0"),
            ("numeric overflow", b"pings=3", b"pings=4294967296"),
            ("runtime policy not reflected", b"boot_handler=1", b"boot_handler=0"),
        ]:
            run("WDT " + label + " stops before USB",
                lambda s, a=before, b=after: s.data.update({diag: WDT_DIAG_ON.replace(a, b)}), wdt_loads=1)
        run("WDT disabled state with writes is not accepted",
            lambda s: s.data.update({diag: WDT_DIAG_OFF.replace(b"pings=0", b"pings=1")}), wdt_loads=1)
        tokens = ["boot_reason=2", "androidboot.boot_reason=watchdog", "androidboot.bootreason=wdt"]
        s = run("firmware entry reason tokens are preserved without causal attribution",
                lambda s: s.data.update({"/proc/cmdline": ("noise=boot_reason=bad " + " ".join(tokens) + "\n").encode()}),
                loads=6, success=True)
        for token in tokens:
            assert "n2f: entry_boot_reason_token=" + token + "\n" in s.kmsg_writes
        assert not any("entry_boot_reason_token=noise" in x for x in s.kmsg_writes)
        assert any("not proof of this run's eventual reset" in x for x in s.kmsg_writes)
        s = run("periodic WDT snapshots are readonly and independent from enumeration", loads=6, success=True)
        s.data[diag] = WDT_DIAG_ON.replace(b"pings=3", b"pings=8")
        lib.n2f_test_observe()
        assert any("n2f: wdt=" in x and "pings=8 " in x for x in s.kmsg_writes)
        s.data.pop(diag)
        s.now += 5
        lib.n2f_test_iteration()
        assert "n2f: wdt=-2\n" in s.kmsg_writes and not s.errors
        assert len(s.module_events) == 7 and len(s.mods) == 6
    print(json.dumps({"all_passed": True, "runtime_device_or_kernel_used": False,
                      "scope": "same init logic, fake syscalls only; exact mounts and I/O destinations checked", "cases": cases}))


if __name__ == "__main__":
    main()
