/* SPDX-License-Identifier: GPL-2.0-only */
#include "acm-uapi.h"
#include "acm-build.h"

typedef unsigned long usize;
typedef unsigned char byte;

#ifdef N2F_SELFTEST
static long (*mock)(long, long, long, long, long, long, long);
void n2f_test_set_syscall(long (*fn)(long, long, long, long, long, long, long)) { mock = fn; }
static long syscall6(long n, long a, long b, long c, long d, long e, long f)
{
    return mock ? mock(n, a, b, c, d, e, f) : -N2F_ENOSYS;
}
#else
#ifndef __aarch64__
#error "The real init must target Linux AArch64"
#endif
static long syscall6(long n, long a, long b, long c, long d, long e, long f)
{
    register long x0 __asm__("x0") = a, x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c, x3 __asm__("x3") = d;
    register long x4 __asm__("x4") = e, x5 __asm__("x5") = f;
    register long x8 __asm__("x8") = n;
    __asm__ volatile("svc 0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x5), "r"(x8) : "memory", "cc");
    return x0;
}
void *memcpy(void *dst, const void *src, usize n)
{
    byte *d = dst; const byte *s = src;
    for (usize i = 0; i < n; ++i) d[i] = s[i];
    return dst;
}
void *memset(void *dst, int value, usize n)
{
    byte *d = dst;
    for (usize i = 0; i < n; ++i) d[i] = (byte)value;
    return dst;
}
#endif
#define S(n,a,b,c,d,e,f) syscall6(N2F_NR_##n,(long)(a),(long)(b),(long)(c),(long)(d),(long)(e),(long)(f))
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
#define G "/sys/kernel/config/usb_gadget/n2flog"
#define DT "/sys/firmware/devicetree/base/soc/"
#define LAB "oppo,find-n2-flip-mtu3-log"
#define CHIP "mediatek,mt6983-mtu3"

static const char *const dt_nodes[] = {DT "usb0@11201000", DT "usb1@11211000"};
static const unsigned int mac_addr[] = {0x11201000, 0x11211000};
static const char *const module_paths[] = {N2F_MODULE_PATHS};
static const char *const module_tries[] = {
    "n2f: m0 ..\n", "n2f: m1 ..\n", "n2f: m2 ..\n",
    "n2f: m3 ..\n", "n2f: m4 ..\n", "n2f: m5 ..\n",
};
static const char *const module_marks[] = {
    "n2f: m0 ok\n", "n2f: m1 ok\n", "n2f: m2 ok\n",
    "n2f: m3 ok\n", "n2f: m4 ok\n", "n2f: m5 ok\n",
};
static const char *const no_role[] = {"usb-role-switch", "role-switch-default-mode", "extcon", "vbus-supply", "enable-manual-drd", "wakeup-source"};

struct n2f_state {
    int kmsg, kmsgw, tty;
    const char *step;
    byte reg[32];
    char udc[96], tty_path[32];
    byte log[8192];
    usize used, sent;
    unsigned long forwarded;
    long last_observation, relay_rc;
};

static void say(struct n2f_state *s, const char *text);
static int set_attr(const char *p, const char *v);
static void observe(struct n2f_state *s, int force);
static usize length(const char *s) { usize n = 0; while (s[n]) ++n; return n; }
static int same(const byte *a, const byte *b, usize n)
{
    for (usize i = 0; i < n; ++i) if (a[i] != b[i]) return 0;
    return 1;
}
static int join(char *out, usize cap, const char *a, const char *b, const char *c)
{
    usize n = 0;
    const char *part[] = {a, b, c};
    for (unsigned j = 0; j < 3; ++j) for (const char *q = part[j]; *q; ++q) {
        if (n + 1 >= cap) return -N2F_ENOSPC;
        out[n++] = *q;
    }
    out[n] = 0; return 0;
}
static int has(const char *s, const char *sub)
{
    usize n = length(sub), total = length(s);
    for (usize i = 0; i <= total && n <= total - i; ++i)
        if (same((const byte *)s + i, (const byte *)sub, n)) return 1;
    return 0;
}
static void say(struct n2f_state *s, const char *text)
{
    if (s && s->kmsgw >= 0) (void)S(write, s->kmsgw, text, length(text), 0, 0, 0);
}
static void say_value(struct n2f_state *s, const char *key, const char *value)
{
    char line[768];
    usize n = 0;
    const char *parts[] = {"n2f: ", key, "=", value, "\n"};
    for (unsigned i = 0; i < COUNT(parts); ++i)
        for (const char *p = parts[i]; *p && n + 1 < sizeof(line); ++p) line[n++] = *p;
    line[n] = 0;
    say(s, line);
}
static void say_number(struct n2f_state *s, const char *key, long value)
{
    char digits[32];
    unsigned long v = value < 0 ? 0ul - (unsigned long)value : (unsigned long)value;
    usize pos = sizeof(digits) - 1;
    digits[pos] = 0;
    do { digits[--pos] = (char)('0' + v % 10); v /= 10; } while (v);
    if (value < 0) digits[--pos] = '-';
    say_value(s, key, digits + pos);
}
static void report_error(struct n2f_state *s, long rc)
{
    say_value(s, "failure_step", s->step ? s->step : "unknown");
    say_number(s, "failure_rc", rc);
}
static int open_path(const char *p, int flags)
{
    return (int)S(openat, N2F_AT_FDCWD, p, flags | N2F_O_CLOEXEC | N2F_O_NOFOLLOW, 0, 0, 0);
}
static void close_fd(int fd) { if (fd >= 0) (void)S(close, fd, 0, 0, 0, 0, 0); }
static void pause_tick(void)
{
    const struct { long seconds, nanoseconds; } t = {0, 100000000};
    (void)S(nanosleep, &t, 0, 0, 0, 0, 0);
}
static long load_attr(const char *path, byte *buf, usize cap)
{
    int fd = open_path(path, N2F_O_RDONLY);
    usize used = 0;
    long n;
    byte extra;
    if (fd < 0) return fd;
    while (used < cap) {
        n = S(read, fd, buf + used, cap - used, 0, 0, 0);
        if (n <= 0) { close_fd(fd); return n < 0 ? n : (long)used; }
        used += (usize)n;
    }
    n = S(read, fd, &extra, 1, 0, 0, 0);
    close_fd(fd);
    return n < 0 ? n : n ? -N2F_ENOSPC : (long)used;
}
static long node_attr(const char *node, const char *key, byte *b, usize n)
{
    char p[256]; int rc = join(p, sizeof(p), node, "/", key);
    return rc ? rc : load_attr(p, b, n);
}
static int text_eq(const byte *b, long got, const char *s, char ending)
{
    usize n = length(s);
    return got == (long)n + 1 && b[n] == (byte)ending && same(b, (const byte *)s, n);
}
static int compatible(const byte *b, long n, const char *name)
{
    usize want = length(name);
    int matches = 0;
    if (n <= 0 || b[n - 1]) return -1;
    for (long i = 0; i < n;) {
        long start = i;
        while (i < n && b[i]) ++i;
        if (i == start) return -1;
        if ((usize)(i - start) == want && same(b + start, (const byte *)name, want)) ++matches;
        ++i;
    }
    return matches;
}
static unsigned int be32(const byte *x)
{
    return ((unsigned)x[0] << 24) | ((unsigned)x[1] << 16) | ((unsigned)x[2] << 8) | x[3];
}
/* Selection comes from the image itself: 0 means no controller is bound. */
static unsigned int lab_base;
static int lab_opt_in;
static int lab_marker_used;
static int lab_selector(void)
{
    lab_base = N2F_SEL_BASE;
    lab_opt_in = N2F_SEL_BASE ? 1 : 0;
    return lab_opt_in;
}

static int fmt_base(char *out, unsigned int v)
{
    static const char pre[] = "n2f_lab_base=0x";
    static const char hex[] = "0123456789abcdef";
    int i = 0, started = 0;
    while (pre[i]) { out[i] = pre[i]; ++i; }
    for (int sh = 28; sh >= 0; sh -= 4) {
        unsigned int d = (v >> sh) & 0xfu;
        if (!started && !d && sh) continue;
        started = 1;
        out[i++] = hex[d];
    }
    out[i] = 0;
    return i;
}

static int admit_dt(struct n2f_state *s)
{
    byte b[192]; long n;
    int chosen = -1, opt = lab_selector();
    if (opt < 0) return -N2F_EINVAL;
    lab_marker_used = 0;
    for (unsigned i = 0; i < COUNT(dt_nodes); ++i) {
        n = node_attr(dt_nodes[i], "compatible", b, sizeof(b));
        int chip = compatible(b, n, CHIP);
        if (chip < 0 || chip > 1) return -N2F_EINVAL;
        if (!chip) continue;
        int lab = compatible(b, n, LAB);
        if (lab < 0 || lab > 1) return -N2F_EINVAL;
        if (lab != 1) continue;
        if (chosen >= 0) return -N2F_EINVAL;
        chosen = (int)i;
        lab_marker_used = 1;
    }
    /* A lab-marked node always wins; the baked base only applies when none exists. */
    if (chosen < 0 && opt) {
        for (unsigned i = 0; i < COUNT(dt_nodes); ++i) {
            n = node_attr(dt_nodes[i], "compatible", b, sizeof(b));
            if (compatible(b, n, CHIP) != 1 || mac_addr[i] != lab_base) continue;
            if (chosen >= 0) return -N2F_EINVAL;
            chosen = (int)i;
        }
    }
    if (chosen < 0) return -N2F_EINVAL;
    lab_base = mac_addr[chosen];
    s->step = "dt:status";
    const char *p = dt_nodes[chosen];
    n = node_attr(p, "status", b, sizeof(b));
    if (lab_marker_used ? !text_eq(b, n, "okay", 0)
                        : (n != -N2F_ENOENT && !text_eq(b, n, "okay", 0))) return -N2F_EINVAL;
    s->step = "dt:speed";
    if (!text_eq(b, node_attr(p, "maximum-speed", b, sizeof(b)), "high-speed", 0)) return -N2F_EINVAL;
    s->step = "dt:mode";
    n = node_attr(p, "dr_mode", b, sizeof(b));
    if (lab_marker_used ? !text_eq(b, n, "peripheral", 0)
                        : (!text_eq(b, n, "peripheral", 0) && !text_eq(b, n, "otg", 0))) return -N2F_EINVAL;
    s->step = "dt:role";
    if (lab_marker_used) {
        if (!text_eq(b, node_attr(dt_nodes[1 - chosen], "status", b, sizeof(b)), "disabled", 0)) return -N2F_EINVAL;
        for (unsigned i = 0; i < COUNT(no_role); ++i)
            if (node_attr(p, no_role[i], b, sizeof(b)) != -N2F_ENOENT) return -N2F_EINVAL;
    }
    s->step = "dt:phys";
    n = node_attr(p, "phys", b, sizeof(b));
    if (n < 8 || n % 8 || !be32(b) || be32(b + 4) != N2F_PHY_TYPE_USB2) return -N2F_EINVAL;
    s->step = "dt:vusb";
    n = node_attr(p, "vusb33-supply", b, sizeof(b));
    if (n != 4 || !be32(b)) return -N2F_EINVAL;
    s->step = "dt:clocks";
    static const byte clocks[] = "sys_ck\0host_ck";
    n = node_attr(p, "clock-names", b, sizeof(b));
    if (n != (long)sizeof(clocks) || !same(b, clocks, sizeof(clocks))) return -N2F_EINVAL;
    s->step = "dt:reg";
    n = node_attr(p, "reg", s->reg, sizeof(s->reg));
    if (n != (long)sizeof(s->reg) || be32(s->reg) || be32(s->reg + 4) != mac_addr[chosen]) return -N2F_EINVAL;
    return 0;
}
static int number(const byte *b, long n, long *i, unsigned max, unsigned *out)
{
    long start = *i;
    unsigned v = 0;
    while (*i < n && b[*i] >= '0' && b[*i] <= '9') {
        unsigned d = b[*i] - '0';
        if (d > max || v > (max - d) / 10) return -N2F_EINVAL;
        v = 10 * v + d; ++*i;
    }
    if (*i == start) return -N2F_EINVAL;
    *out = v; return 0;
}
static long content_len(const byte *b, long n) { return n > 0 && b[n - 1] == '\n' ? n - 1 : n; }
static int char_device(const char *attr, const char *dev)
{
    byte b[48]; long n = load_attr(attr, b, sizeof(b)), i = 0;
    unsigned maj, min;
    if (n < 0) return (int)n;
    n = content_len(b, n);
    if (number(b, n, &i, 4095, &maj) || i == n || b[i++] != ':' ||
        number(b, n, &i, 1048575, &min) || i != n || !maj) return -N2F_EINVAL;
    unsigned raw = (min & 255U) | (maj << 8) | ((min & ~255U) << 12);
    return (int)S(mknodat, N2F_AT_FDCWD, dev, N2F_S_IFCHR | 0600, raw, 0, 0);
}
static int accepted_name(int c)
{
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
           (c >= '0' && c <= '9') || c == ':' || c == '.' || c == '-' || c == '_';
}
static int scan_udc(char *out, usize cap)
{
    byte b[1024]; int hits = 0;
    int fd = open_path("/sys/class/udc", N2F_O_RDONLY | N2F_O_DIRECTORY);
    if (fd < 0) return fd;
    for (;;) {
        long n = S(getdents64, fd, b, sizeof(b), 0, 0, 0);
        if (n < 0) { close_fd(fd); return (int)n; }
        if (!n) break;
        for (long pos = 0; pos < n;) {
            if (n - pos < 20) goto malformed;
            int rec = (int)b[pos + 16] | ((int)b[pos + 17] << 8);
            if (rec < 20 || rec > n - pos) goto malformed;
            byte *name = b + pos + 19;
            int size = 0;
            while (size < rec - 19 && name[size]) ++size;
            if (size == rec - 19 || !size || (usize)size >= cap) goto malformed;
            pos += rec;
            if ((size == 1 && name[0] == '.') || (size == 2 && name[0] == '.' && name[1] == '.')) continue;
            if (++hits > 1) { close_fd(fd); return -N2F_EBUSY; }
            for (int i = 0; i < size; ++i) { if (!accepted_name(name[i])) goto malformed; out[i] = (char)name[i]; }
            out[size] = 0;
        }
    }
    close_fd(fd); return hits == 1 ? 0 : -N2F_ENOENT;
malformed:
    close_fd(fd); return -N2F_EINVAL;
}
static int find_lab_udc(struct n2f_state *s)
{
    char base[256]; byte b[192]; long n;
    int rc = -N2F_ENOENT;
    say(s, "n2f: udc wait\n");
    for (unsigned i = 0; i < 150; ++i) {
        rc = scan_udc(s->udc, sizeof(s->udc));
        if (rc != -N2F_ENOENT) break;
        pause_tick();
    }
    if (rc) {
        say(s, rc == -N2F_EBUSY ? "n2f: udc multiple\n" : "n2f: udc absent\n");
        return rc;
    }
    say(s, "n2f: udc found\n");
    if (join(base, sizeof(base), "/sys/class/udc/", s->udc, "/device/of_node")) return -N2F_ENOSPC;
    n = node_attr(base, "compatible", b, sizeof(b));
    if (compatible(b, n, CHIP) != 1 || (lab_marker_used && compatible(b, n, LAB) != 1)) return -N2F_EINVAL;
    n = node_attr(base, "reg", b, sizeof(b));
    if (n != (long)sizeof(s->reg) || !same(b, s->reg, sizeof(s->reg))) return -N2F_EINVAL;
    return 0;
}
static int make_dir(const char *p) { return (int)S(mkdirat, N2F_AT_FDCWD, p, 0755, 0, 0, 0); }
static int set_attr(const char *p, const char *v)
{
    int fd = open_path(p, N2F_O_WRONLY);
    if (fd < 0) return fd;
    usize len = length(v);
    long n = S(write, fd, v, len, 0, 0, 0);
    close_fd(fd);
    return n < 0 ? (int)n : (usize)n == len ? 0 : -N2F_EIO;
}
struct term { unsigned in, out, control, local; byte line, cc[N2F_NCCS]; };
_Static_assert(sizeof(struct term) == 36, "AArch64 Linux kernel termios layout");
static int configure_acm(struct n2f_state *s)
{
    const char *const dirs[] = {G, G "/configs/c.1", G "/functions/acm.log"};
    int rc;
    s->step = "ACM gadget directories";
    for (unsigned i = 0; i < COUNT(dirs); ++i) if ((rc = make_dir(dirs[i]))) return rc;
    say(s, "n2f: gadget dirs\n");
    s->step = "ACM USB identity";
    if ((rc = set_attr(G "/idVendor", N2F_USB_TEST_VID)) ||
        (rc = set_attr(G "/idProduct", N2F_USB_TEST_PID)) ||
        (rc = set_attr(G "/bDeviceClass", N2F_USB_CDC_CLASS))) return rc;
    say(s, "n2f: ids set\n");
    rc = (int)S(symlinkat, G "/functions/acm.log", N2F_AT_FDCWD, G "/configs/c.1/acm.log", 0, 0, 0);
    if (rc) return rc;
    s->step = "ACM port number";
    byte b[32]; long n = load_attr(G "/functions/acm.log/port_num", b, sizeof(b)), i = 0;
    unsigned port;
    if (n < 0) return (int)n;
    n = content_len(b, n);
    if (number(b, n, &i, 99, &port) || i != n) return -N2F_EINVAL;
    char digits[3], sysdev[96];
    if (port >= 10) { digits[0] = (char)('0' + port / 10); digits[1] = (char)('0' + port % 10); digits[2] = 0; }
    else { digits[0] = (char)('0' + port); digits[1] = 0; }
    if (join(sysdev, sizeof(sysdev), "/sys/class/tty/ttyGS", digits, "/dev") ||
        join(s->tty_path, sizeof(s->tty_path), "/dev/ttyGS", digits, "")) return -N2F_ENOSPC;
    s->step = "ACM tty device";
    if ((rc = char_device(sysdev, s->tty_path))) return rc;
    s->tty = open_path(s->tty_path, N2F_O_WRONLY | N2F_O_NOCTTY | N2F_O_NONBLOCK);
    if (s->tty < 0) return s->tty;
    struct term t;
    if ((rc = (int)S(ioctl, s->tty, N2F_TCGETS, &t, 0, 0, 0))) return rc;
    t.in = t.out = t.local = 0;
    if ((rc = (int)S(ioctl, s->tty, N2F_TCSETS, &t, 0, 0, 0)) ||
        (rc = (int)S(ioctl, s->tty, N2F_TCGETS, &t, 0, 0, 0))) return rc;
    if (t.in || t.out || t.local) return -N2F_EIO;
    say(s, "n2f: tty ready\n");
    s->step = "ACM UDC write";
    rc = set_attr(G "/UDC", s->udc);
    say(s, rc ? "n2f: acm bind failed\n" : "n2f: acm bound\n");
    if (rc) { (void)set_attr(G "/UDC", "\n"); return rc; }
    s->step = "ACM UDC readback";
    byte bound[96];
    n = load_attr(G "/UDC", bound, sizeof(bound));
    if (n < 0) return (int)n;
    n = content_len(bound, n);
    if (n != (long)length(s->udc) || !same(bound, (const byte *)s->udc, (usize)n)) return -N2F_EIO;
    say_value(s, "bound_udc", s->udc);
    return 0;
}

#if N2F_ENABLE_WDT
static void entry_boot_reason(struct n2f_state *s)
{
    byte b[4096];
    long n = load_attr("/proc/cmdline", b, sizeof(b) - 1);
    if (n < 0) { say_number(s, "entry_boot_reason_read_rc", n); return; }
    b[n] = 0;
    int found = 0;
    for (long i = 0; i < n;) {
        while (i < n && (b[i] == ' ' || b[i] == '\n' || b[i] == '\t')) ++i;
        long start = i;
        while (i < n && b[i] != ' ' && b[i] != '\n' && b[i] != '\t') ++i;
        if (start == i) break;
        byte saved = b[i]; b[i] = 0;
        const char *token = (const char *)b + start;
        if ((i - start >= 12 && same(b + start, (const byte *)"boot_reason=", 12)) ||
            (i - start >= 24 && same(b + start, (const byte *)"androidboot.boot_reason=", 24)) ||
            (i - start >= 23 && same(b + start, (const byte *)"androidboot.bootreason=", 23))) {
            say_value(s, "entry_boot_reason_token", token); found = 1;
        }
        b[i] = saved;
    }
    if (!found) say_value(s, "entry_boot_reason_token", "absent");
    say_value(s, "reset_cause_scope", "firmware entry token, not proof of this run's eventual reset");
}

/* Require a unique complete numeric field, never a substring such as fake_registered. */
static int wdt_field(const byte *b, long n, const char *key, unsigned base, unsigned *out)
{
    usize k = length(key);
    int found = 0;
    for (long i = 0; i < n;) {
        while (i < n && (b[i] == ' ' || b[i] == '\n')) ++i;
        long start = i;
        while (i < n && b[i] != ' ' && b[i] != '\n') ++i;
        if (i - start <= (long)k || !same(b + start, (const byte *)key, k) || b[start + k] != '=') continue;
        if (found++) return -N2F_EINVAL;
        unsigned value = 0;
        long pos = start + (long)k + 1;
        if (pos == i) return -N2F_EINVAL;
        for (; pos < i; ++pos) {
            unsigned d = b[pos] >= '0' && b[pos] <= '9' ? (unsigned)(b[pos] - '0') :
                         b[pos] >= 'a' && b[pos] <= 'f' ? (unsigned)(b[pos] - 'a' + 10) : 16;
            if (d >= base || value > (0xffffffffu - d) / base) return -N2F_EINVAL;
            value = value * base + d;
        }
        *out = value;
    }
    return found == 1 ? 0 : -N2F_EINVAL;
}
static int wdt_field_eq(const byte *b, long n, const char *key, unsigned expected)
{
    unsigned value;
    return !wdt_field(b, n, key, 10, &value) && value == expected;
}
static int prepare_wdt(struct n2f_state *s)
{
    const char *node = "/sys/firmware/devicetree/base/watchdog@1c007000";
    byte b[512]; long n;
    s->step = "early WDT DT gate";
    n = node_attr(node, "compatible", b, sizeof(b));
    if (compatible(b, n, "mediatek,mt6983-wdt") != 1 ||
        compatible(b, n, "mediatek,mt6589-wdt") != 1) return -N2F_EINVAL;
    n = node_attr(node, "reg", b, sizeof(b));
    if (n != 16 || be32(b) || be32(b + 4) != 0x1c007000 ||
        be32(b + 8) || be32(b + 12) != 0x100) return -N2F_EINVAL;
    n = node_attr(node, "status", b, sizeof(b));
    if (n != -N2F_ENOENT && !text_eq(b, n, "okay", 0)) return -N2F_EINVAL;
    entry_boot_reason(s);
    s->step = "early WDT runtime core policy";
    n = load_attr(N2F_WDT_CORE_HANDLE, b, sizeof(b));
    if (!text_eq(b, n, "Y", '\n')) return n < 0 ? (int)n : -N2F_EIO;
    n = load_attr(N2F_WDT_CORE_TIMEOUT, b, sizeof(b));
    if (!text_eq(b, n, "0", '\n')) return n < 0 ? (int)n : -N2F_EIO;
    say_value(s, "wdt_runtime_core", "handle_boot_enabled=Y open_timeout=0");
    s->step = "early WDT module";
    int fd = open_path(N2F_WDT_PATH, N2F_O_RDONLY);
    if (fd < 0) return fd;
    int rc = (int)S(finit_module, fd, "n2f_lab_takeover=1", 0, 0, 0, 0);
    close_fd(fd);
    if (rc) return rc;
    s->step = "early WDT probe readback";
    for (unsigned i = 0;; ++i) {
        n = load_attr(N2F_WDT_DIAG, b, sizeof(b) - 1);
        if (n != -N2F_ENOENT || i == 19) break;
        pause_tick();
    }
    if (n < 0) return (int)n;
    n = content_len(b, n); b[n] = 0;
    say_value(s, "wdt_initial", (const char *)b);
    unsigned inherited, mode, pings;
    if (!wdt_field_eq(b, n, "registered", 1) ||
        !has((const char *)b, " policy=takeover ") ||
        !wdt_field_eq(b, n, "boot_handler", 1) ||
        !wdt_field_eq(b, n, "open_timeout", 0) ||
        !wdt_field_eq(b, n, "active", 0) ||
        !wdt_field_eq(b, n, "timeout", 31) ||
        wdt_field(b, n, "inherited_en", 10, &inherited) || inherited > 1 ||
        wdt_field(b, n, "mode", 16, &mode) ||
        wdt_field(b, n, "pings", 10, &pings) ||
        !wdt_field_eq(b, n, "hw_running", inherited) ||
        !!(mode & 1u) != inherited) return -N2F_EIO;
    if (inherited && ((mode & ((1u << 3) | (1u << 6))) ||
                      !wdt_field_eq(b, n, "pretimeout", 0) || pings < 2)) return -N2F_EIO;
    if (!inherited && pings) return -N2F_EIO;
    say_value(s, "wdt_takeover", inherited ? "enabled; confirm recurring pings in later snapshots" :
                                               "inherited disabled; no hardware enable or ping requested");
    return 0;
}
#endif

static int prepare(struct n2f_state *s)
{
    const unsigned safe = N2F_MS_NOSUID | N2F_MS_NODEV | N2F_MS_NOEXEC;
    int rc;
    s->kmsg = s->kmsgw = s->tty = -1; s->used = s->sent = 0;
    s->forwarded = 0; s->last_observation = -5; s->relay_rc = 0;
    s->step = "RAM filesystems";
    if ((rc = (int)S(mount, "proc", "/proc", "proc", safe, 0, 0)) ||
        (rc = (int)S(mount, "sysfs", "/sys", "sysfs", safe, 0, 0)) ||
        (rc = (int)S(mount, "tmpfs", "/dev", "tmpfs", N2F_MS_NOSUID | N2F_MS_NOEXEC, "mode=0755,size=64k", 0))) return rc;
    s->step = "read-write kmsg";
    if ((rc = char_device("/sys/class/mem/kmsg/dev", "/dev/kmsg"))) return rc;
    s->kmsg = open_path("/dev/kmsg", N2F_O_RDONLY | N2F_O_NONBLOCK);
    if (s->kmsg < 0) return s->kmsg;
    s->kmsgw = open_path("/dev/kmsg", N2F_O_WRONLY | N2F_O_NONBLOCK);
    if (s->kmsgw < 0) return s->kmsgw;
    s->step = "unlimited diagnostic kmsg";
    rc = set_attr("/proc/sys/kernel/printk_devkmsg", "on\n");
    if (rc) return rc;
    byte policy[16];
    long policy_n = load_attr("/proc/sys/kernel/printk_devkmsg", policy, sizeof(policy));
    if (!text_eq(policy, policy_n, "on", '\n')) return policy_n < 0 ? (int)policy_n : -N2F_EIO;
#if N2F_ENABLE_WDT
    say(s, "n2f: init start (v12 WDT-only extension)\n");
#else
    say(s, "n2f: init start (v11 diagnostics)\n");
#endif
    s->step = "kernel release";
    byte b[192]; long n = load_attr("/proc/sys/kernel/osrelease", b, sizeof(b));
    if (!text_eq(b, n, N2F_KERNEL_RELEASE, '\n')) { say(s, "n2f: kernel release mismatch\n"); return -N2F_EINVAL; }
    s->step = "selected MTU3 DT";
    if ((rc = admit_dt(s))) { say(s, "n2f: DT gate failed\n"); return rc; }
    say(s, "n2f: DT gate passed\n");
#if N2F_ENABLE_WDT
    if ((rc = prepare_wdt(s))) return rc;
#endif
    say(s, "n2f: loading modules\n");
    for (unsigned j = 0; j < COUNT(module_paths); ++j) {
        s->step = module_paths[j];
        say(s, module_tries[j]);
        int fd = open_path(module_paths[j], N2F_O_RDONLY);
        if (fd < 0) return fd;
        char params[32];
        int plen = has(module_paths[j], "mtu3") ? fmt_base(params, lab_base) : 0;
        rc = (int)S(finit_module, fd, plen ? params : "", 0, 0, 0, 0);
        close_fd(fd);
        if (rc) { say(s, "n2f: module load failed\n"); return rc; }
        say(s, module_marks[j]);
        pause_tick();
    }
    say(s, "n2f: modules loaded\n");
    s->step = "unique matching UDC";
    if ((rc = find_lab_udc(s))) return rc;
    s->step = "ACM configfs";
    rc = (int)S(mount, "configfs", "/sys/kernel/config", "configfs", safe, 0, 0);
    return rc ? rc : configure_acm(s);
}

static void observe_attr(struct n2f_state *s, const char *key, const char *path)
{
    byte b[512];
    long n = load_attr(path, b, sizeof(b) - 1);
    if (n < 0) { say_number(s, key, n); return; }
    n = content_len(b, n);
    b[n] = 0;
    say_value(s, key, (const char *)b);
}
static void observe(struct n2f_state *s, int force)
{
    struct { long seconds, nanoseconds; } now;
    long rc = S(clock_gettime, N2F_CLOCK_MONOTONIC, &now, 0, 0, 0, 0);
    if (rc < 0) { if (force) say_number(s, "clock_error", rc); return; }
    if (!force && now.seconds - s->last_observation < 5) return;
    s->last_observation = now.seconds;
    say_number(s, "heartbeat_s", now.seconds);
#if N2F_ENABLE_WDT
    observe_attr(s, "wdt", N2F_WDT_DIAG);
#endif
    say_number(s, "acm_bytes_accepted", (long)s->forwarded);
    say_number(s, "last_relay_rc", s->relay_rc);
    const char *attrs[] = {"state", "current_speed", "function", "device/n2f_diag"};
    for (unsigned i = 0; i < COUNT(attrs); ++i) {
        char p[256];
        if (!join(p, sizeof(p), "/sys/class/udc/", s->udc, "/")) {
            char path[320];
            if (!join(path, sizeof(path), p, attrs[i], "")) observe_attr(s, attrs[i], path);
        }
    }
}
static long relay_once(struct n2f_state *s)
{
    if (s->sent == s->used) {
        s->step = "kmsg relay read";
        long n = S(read, s->kmsg, s->log, sizeof(s->log), 0, 0, 0);
        if (n <= 0) return n;
        s->used = (usize)n; s->sent = 0;
    }
    s->step = "ACM relay write";
    long n = S(write, s->tty, s->log + s->sent, s->used - s->sent, 0, 0, 0);
    if (n > 0) { s->sent += (usize)n; s->forwarded += (usize)n; }
    return n;
}
static long relay_iteration(struct n2f_state *s)
{
    observe(s, 0);
    long rc = relay_once(s);
    if (rc < 0 && rc != -N2F_EAGAIN && rc != -N2F_EINTR && rc != s->relay_rc)
        report_error(s, rc);
    s->relay_rc = rc;
    return rc;
}
static void stop_init(struct n2f_state *s, int rc)
{
    report_error(s, rc);
    say(s, "n2f: fatal init exit; no partition or data mount attempted\n");
    close_fd(s->tty); close_fd(s->kmsg); close_fd(s->kmsgw);
    (void)S(exit_group, 111, 0, 0, 0, 0, 0);
}

static struct n2f_state state;
#ifdef N2F_SELFTEST
int n2f_test_prepare(void) { return prepare(&state); }
long n2f_test_relay(void) { return relay_once(&state); }
long n2f_test_iteration(void) { return relay_iteration(&state); }
void n2f_test_observe(void) { observe(&state, 1); }
void n2f_test_stop(int rc) { stop_init(&state, rc); }
const char *n2f_test_step(void) { return state.step; }
#else
__attribute__((noreturn)) void _start(void)
{
    if (S(getpid, 0, 0, 0, 0, 0, 0) != 1) {
        (void)S(exit_group, 125, 0, 0, 0, 0, 0);
        for (;;) pause_tick();
    }
    int rc = prepare(&state);
    if (rc) {
        stop_init(&state, rc);
        for (;;) pause_tick(); /* exit_group cannot return on the real kernel */
    }
    say(&state, "n2f: read-only kernel log relay running\n");
    observe(&state, 1);
    for (;;) if (relay_iteration(&state) <= 0) pause_tick();
}
#endif
