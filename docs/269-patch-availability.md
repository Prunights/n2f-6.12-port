# 269 上游补丁可用性评估（实操版）

*2026-11-30 23:35 | 基于 GitHub API 实际拉取的 14 步 merge 数据*

---

## 一、14 步 merge 的真实体量

| Step | 版本 | 文件数 | 增/删 | 主力目录 |
|---|---|---|---|---|
| S5 | 246 | 300 | +4991/-2304 | drivers:189, fs:51, arch:30 |
| S6 | 247 | 300 | +3995/-2189 | drivers:183, net:44, fs:27 |
| S7 | 249 | 300 | +7710/-32563 | drivers:258, arch:30 |
| S8 | 252 | 300 | +5493/-2666 | drivers:210, fs:39, arch:32 |
| S9 | 255 | 251 | +6576/-3543 | drivers:207, arch:28 |
| S10 | 257 | 171 | +10524/-8774 | drivers:61, net:31, fs:20 |
| S11 | 260 | 300 | +11803/-6972 | drivers:266, arch:25 |
| S12 | 264 | 300 | +10919/-7074 | drivers:253, arch:33 |
| S13 | 269 | 300 | +12860/-6284 | drivers:267, arch:29 |
| **S14** | **ACK-2026-10** | **12** | **+366/-202** | **fs:5, net:5, security:1, drivers:1** |

**结论**：S5-S13 每步 250+ 个 drivers/arch 文件——**正是我们一直跳过的厂商大改区**（MTK 闭源驱动 + OPPO 私有 arch）。整体 cherry-pick = 重演 272 bootloop。

**唯一例外 = S14（2026-10 安全补丁）：只有 12 个文件，全是纯安全修复。**

---

## 二、S14 的 12 个文件逐条判定

| 文件 | 内容 | 判定 |
|---|---|---|
| `fs/f2fs/compress.c` | FUSE-BPF unlinked file 修复 | ❌ **跳过**（OPPO f2fs 大改区）|
| `fs/f2fs/f2fs.h` | 同上 | ❌ **跳过** |
| `fs/fuse/dev.c` | （0 新增，纯删除）| ❌ 手机不用 FUSE-BPF |
| `fs/fuse/inode.c` | （0 新增，纯删除）| ❌ 同上 |
| `fs/incfs/vfs.c` | lockdep subclass 修正（3 行）| ⚠️ 低价值，incfs Android 用 |
| `net/bluetooth/rfcomm/core.c` | 加锁修复 UAF（5 行）| ✅ **可合**（我们已合 184 net commit，需查是否重复）|
| `net/core/sock.c` | `sk_flags` socket lock 修复（8 行）| ✅ **可合**（高价值 CVE 类）|
| `net/nfc/llcp.h/.c/_sock.c` | NFC 释放竞态重写（107 行）| ⚠️ n2f 有 NFC，但改动大需评估 |
| `security/selinux/hooks.c` | pstore/securityfs/functionfs 例外（5 行）| ✅ **可合**（安全策略修复）|
| `drivers/hid/hid-logitech-hidpp.c` | USB HID 竞态（6 行）| ❌ 手机不用 USB HID 鼠标 |

### 高价值可白嫖（3 个）

```c
// net/core/sock.c — socket 锁竞态（CVE 级）
if (!sock_flag(sk, SOCK_TIMESTAMP)) {
    lock_sock(sk);
    sock_enable_timestamp(sk, SOCK_TIMESTAMP);
    ...
}

// net/bluetooth/rfcomm/core.c — UAF 加锁
rfcomm_lock();
if (!s) { rfcomm_unlock(); }
...

// security/selinux/hooks.c — pstore 读取权限
!strcmp(sb->s_type->name, "pstore") ||
!strcmp(sb->s_type->name, "securityfs") ||
!strcmp(sb->s_type->name, "functionfs")
```

**注意**：我们已合 236→245 的 184 个 net commit，这几个 2026-10 的修复大概率**没重复**（时间上晚一年）。需要先 diff 确认。

---

## 三、为什么 S5-S13 不能整体用

CPH2437（折叠屏）的 mt6983 树：
- `drivers/` 里 MTK 闭源驱动（display/camera/connectivity/thermal）——OPPO 私有，上游改动会破坏 ABI
- `arch/arm64/` MTK 平台代码——之前 272 bootloop 的直接原因
- `fs/f2fs/` OPPO 大改（fadvise 私货标记）——UPSTREAM_NOTES 明确说要保留 vendor 版

**证据**：`269早期崩溃-可疑名单.md` §2.12 已实证 x5p 与 n2f 同 commit 同树 hash，OPPO 就是一份共享源码——**这不是换基线能解决的，是上游 merge 与 MTK 私货的固有矛盾**。

---

## 四、最终方案

### 主线（稳）

```
236 基线（x5p 树 = n2f 树，已合 630 安全 commit）
  → 白嫖 S14-ACK 的 3 个纯安全修复（net/core/sock.c, net/bluetooth/rfcomm, security/selinux）
  → 叠加已验证优化（le9 + pixie + workflow 开关）
  → 加新优化（BBRv3 / Ptrace fix / SUSFS 2.4.0）
  → 逐项编译验证
```

### 269 整机路线（独立工程，不动主线）

如果要真上 269，需同时解决：
1. DSI of_graph 连 `panel_in5`（22823 主屏）
2. 重编 710 个 vendor 模块配套
3. 折叠屏 DTS 验证（mt6983-development 只在 Nord3 直板验证过）

这不是 cherry-pick 能解决的，是独立项目。

---

## 五、下一步

要不要我把 S14 的 3 个安全补丁（net/core/sock.c + rfcomm + selinux）做成 patch，先 diff 确认与现有 630 commit 不重复，然后应用到 236 基线编译？

---

*评估完 | 数据来自 GitHub API 实拉 14 步 merge commit*
