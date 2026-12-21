#!/usr/bin/env python3
"""Exercise exact driver/core function bodies against fake MMIO/time, never hardware."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path


def function(text, name):
    match = re.search(r"^static [^;{}]*\b" + re.escape(name) + r"\([^;{}]*\)\n\{", text, re.M)
    assert match, name
    start, pos, depth = match.start(), match.end(), 1
    # Selected bodies contain no brace-bearing string literals or nested comments.
    while depth:
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
        pos += 1
    return text[start:pos]


PREAMBLE = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <limits.h>
#include <errno.h>
#include <sys/types.h>
#define __iomem
#define WDOG_HW_RUNNING 0
#define WDOG_ACTIVE 1
#define CONFIG_WATCHDOG_HANDLE_BOOT_ENABLED 1
#define CONFIG_WATCHDOG_OPEN_TIMEOUT 0
#define IS_ENABLED(x) (x)
#define sysfs_emit(buf, ...) snprintf(buf, 4096, __VA_ARGS__)
typedef uint32_t u32;
typedef long long atomic64_t;
typedef int atomic_t;
typedef int64_t ktime_t;
#define KTIME_MAX INT64_MAX
static ktime_t now_ns = 1000000000;
static unsigned open_timeout;
static bool n2f_lab_takeover;
struct watchdog_core_data;
struct watchdog_device {
    unsigned timeout, pretimeout, max_hw_heartbeat_ms;
    unsigned long status;
    void *data;
    struct watchdog_core_data *wd_data;
};
struct watchdog_core_data {
    struct watchdog_device *wdd;
    ktime_t open_deadline, last_keepalive;
};
struct mtk_wdt_dev {
    struct watchdog_device wdt_dev;
    void *wdt_base;
    u32 inherited_mode, inherited_length;
    atomic64_t pings;
    atomic_t barks;
    bool registered;
};
struct device { struct mtk_wdt_dev *data; };
struct device_attribute { int unused; };
static struct mtk_wdt_dev target;
static struct watchdog_core_data core;
static u32 regs[64];
static unsigned nwrite, nread, offsets[32], values[32];
static void *watchdog_get_drvdata(struct watchdog_device *w) { return w->data; }
static void *dev_get_drvdata(struct device *d) { return d->data; }
static void set_bit(unsigned n, unsigned long *s) { *s |= 1ul << n; }
static bool watchdog_hw_running(struct watchdog_device *w) { return !!(w->status & (1ul << WDOG_HW_RUNNING)); }
static bool watchdog_active(struct watchdog_device *w) { return !!(w->status & (1ul << WDOG_ACTIVE)); }
static void atomic64_inc(atomic64_t *p) { ++*p; }
static long long atomic64_read(atomic64_t *p) { return *p; }
static int atomic_read(atomic_t *p) { return *p; }
static unsigned regoff(const void *p) {
    uintptr_t off = (uintptr_t)p - (uintptr_t)regs;
    assert(off < sizeof(regs) && off % 4 == 0);
    return (unsigned)off;
}
static u32 readl(const void *p) { ++nread; return regs[regoff(p) / 4]; }
static void iowrite32(u32 value, void *p) {
    unsigned off = regoff(p);
    assert(nwrite < 32);
    offsets[nwrite] = off; values[nwrite++] = value; regs[off / 4] = value;
}
static ktime_t ktime_get(void) { return now_ns; }
static ktime_t ktime_set(unsigned s, unsigned ns) { return (ktime_t)s * 1000000000 + ns; }
static ktime_t ms_to_ktime(unsigned ms) { return (ktime_t)ms * 1000000; }
static ktime_t ktime_sub(ktime_t a, ktime_t b) { return a - b; }
static ktime_t ktime_add(ktime_t a, ktime_t b) { return a + b; }
static bool ktime_after(ktime_t a, ktime_t b) { return a > b; }
static bool ktime_before(ktime_t a, ktime_t b) { return a < b; }
static unsigned min_not_zero(unsigned a, unsigned b) { return !a ? b : !b ? a : a < b ? a : b; }
'''

TESTS = r'''
static void reset(u32 mode, unsigned pretimeout, bool lab) {
    memset(&target, 0, sizeof(target)); memset(&core, 0, sizeof(core));
    memset(regs, 0, sizeof(regs)); nwrite = nread = 0;
    regs[WDT_MODE / 4] = mode; regs[WDT_LENGTH / 4] = 0x7808;
    target.wdt_base = regs; target.inherited_mode = mode;
    target.inherited_length = regs[WDT_LENGTH / 4];
    target.wdt_dev.data = &target; target.wdt_dev.timeout = WDT_MAX_TIMEOUT;
    target.wdt_dev.pretimeout = pretimeout;
    target.wdt_dev.max_hw_heartbeat_ms = WDT_MAX_TIMEOUT * 1000;
    target.wdt_dev.wd_data = &core; core.wdd = &target.wdt_dev;
    n2f_lab_takeover = lab; open_timeout = 0; now_ns = 1000000000;
}
#define PASS(name) puts(name)
int main(void) {
    reset(0x14, 0, true); mtk_wdt_init(&target.wdt_dev);
    assert(nwrite == 0 && target.pings == 0 && !watchdog_hw_running(&target.wdt_dev));
    assert(regs[WDT_MODE / 4] == 0x14 && regs[WDT_LENGTH / 4] == 0x7808);
    PASS("disabled inherited WDT: no MMIO writes, no enable and no ping");
    reset(0x14, 15, true); mtk_wdt_init(&target.wdt_dev);
    assert(nwrite == 0 && target.pings == 0);
    PASS("disabled WDT remains untouched even with pretimeout capability");
    reset(0x5d, 15, true); mtk_wdt_init(&target.wdt_dev);
    assert(nwrite == 4 && target.pings == 2);
    assert(offsets[0] == WDT_LENGTH && offsets[1] == WDT_RST && offsets[2] == WDT_MODE && offsets[3] == WDT_RST);
    assert(values[0] == 0xf808 && values[1] == WDT_RST_RELOAD && values[3] == WDT_RST_RELOAD);
    PASS("takeover: program 31-second LENGTH and reload before changing MODE");
    assert(values[2] == (0x15 | WDT_MODE_KEY) && target.wdt_dev.pretimeout == 0);
    assert(watchdog_hw_running(&target.wdt_dev) && !watchdog_active(&target.wdt_dev));
    PASS("takeover clears only IRQ/DUAL bits and preserves inherited enabled policy");
    assert(target.inherited_mode == 0x5d && target.inherited_length == 0x7808);
    PASS("inherited MODE/LENGTH evidence survives programming");
    reset(0x80000055, 0, true); mtk_wdt_init(&target.wdt_dev);
    assert(regs[WDT_MODE / 4] == ((0x80000055u & ~(WDT_MODE_IRQ_EN | WDT_MODE_DUAL_EN)) | WDT_MODE_KEY));
    PASS("unrelated MODE bits preserved by takeover");
    reset(0x5d, 15, false); mtk_wdt_init(&target.wdt_dev);
    assert(nwrite == 2 && offsets[0] == WDT_LENGTH && offsets[1] == WDT_RST);
    assert(target.wdt_dev.pretimeout == 15 && regs[WDT_MODE / 4] == 0x5d);
    PASS("non-opt-in legacy branch retains prior mode behavior");
    reset(0x5d, 15, true); mtk_wdt_init(&target.wdt_dev);
    struct device dev = {.data = &target}; char out[4096];
    assert(n2f_diag_show(&dev, NULL, out) == -ENODEV);
    PASS("diagnostic attribute cannot claim registration prematurely");
    target.registered = true; unsigned writes = nwrite; long long pings = target.pings;
    assert(n2f_diag_show(&dev, NULL, out) > 0 && nwrite == writes && target.pings == pings);
    assert(strstr(out, "inherited_en=1") && strstr(out, "reset_cause=unavailable"));
    PASS("diagnostic read is readonly and does not invent a reset cause");
    watchdog_set_open_deadline(&core);
    assert(core.open_deadline == KTIME_MAX && watchdog_need_worker(&target.wdt_dev) && watchdog_worker_should_ping(&core));
    assert(watchdog_next_keepalive(&target.wdt_dev) == 15500000000ll);
    PASS("exact ACK helpers: unopened running WDT, no deadline, 15.5-second next interval");
    if (watchdog_worker_should_ping(&core)) mtk_wdt_ping(&target.wdt_dev);
    assert(target.pings == pings + 1 && offsets[nwrite - 1] == WDT_RST);
    PASS("simulated worker invocation increments reload count");
    open_timeout = 30; watchdog_set_open_deadline(&core); now_ns += 31000000000ll;
    assert(!watchdog_worker_should_ping(&core));
    PASS("finite open timeout override can stop pre-userspace servicing");
    reset(0x14, 0, true); mtk_wdt_init(&target.wdt_dev); watchdog_set_open_deadline(&core);
    assert(!watchdog_need_worker(&target.wdt_dev) && !watchdog_worker_should_ping(&core));
    PASS("exact ACK helpers do not request servicing for inherited disabled WDT");
    return 0;
}
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--common", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    source = Path(__file__).resolve().parent / "mtk_wdt.c"
    driver = source.read_text()
    core_path = args.common / "drivers/watchdog/watchdog_dev.c"
    ack = core_path.read_text()
    assert args.out.parent.is_dir() and not args.out.exists()
    probe = function(driver, "mtk_wdt_probe")
    assert probe.index("inherited_mode = readl") < probe.index("mtk_wdt_init(")
    assert probe.index("inherited_length = readl") < probe.index("mtk_wdt_init(")
    assert probe.index("watchdog_set_drvdata") < probe.index("devm_request_irq")
    assert "if (handle_boot_enabled)\n\t\t\thrtimer_start" in ack
    defines = "\n".join(re.findall(r"^#define WDT_[^\n]+", driver, re.M))
    dnames = ["mtk_wdt_ping", "mtk_wdt_set_timeout", "mtk_wdt_init", "n2f_diag_show"]
    cnames = ["watchdog_past_open_deadline", "watchdog_set_open_deadline", "watchdog_need_worker",
              "watchdog_next_keepalive", "watchdog_worker_should_ping"]
    code = PREAMBLE + defines + "\n" + "\n".join(function(driver, n) for n in dnames)
    code += "\n" + "\n".join(function(ack, n) for n in cnames) + TESTS
    with tempfile.TemporaryDirectory(prefix="n2f-wdt-mock-") as td:
        src, exe = Path(td) / "test.c", Path(td) / "test"
        src.write_text(code)
        subprocess.run(["gcc", "-std=gnu11", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-parameter", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                        str(src), "-o", str(exe)], check=True)
        result = subprocess.run([str(exe)], capture_output=True, text=True, check=True)
    cases = ["probe snapshots before writes and drvdata before IRQ", *result.stdout.splitlines()]
    report = {"all_passed": True, "runtime_device_or_kernel_used": False,
              "scope": "exact selected C function bodies; fake MMIO, atomics, watchdog objects and time; not an ARM64 or scheduler emulation",
              "driver_source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "core_source_sha256": hashlib.sha256(core_path.read_bytes()).hexdigest(),
              "harness_sha256": hashlib.sha256(code.encode()).hexdigest(),
              "sanitizers": ["address", "undefined"], "cases": cases,
              "limitations": ["does not establish hardware register semantics or real keepalive delivery",
                              "core registration timer scheduling is source-checked, not executed"]}
    with args.out.open("x") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(json.dumps({"all_passed": True, "cases": len(cases), "report": str(args.out)}))


if __name__ == "__main__":
    main()
