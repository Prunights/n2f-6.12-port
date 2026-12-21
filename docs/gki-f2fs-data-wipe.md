# GKI 刷入必须清 data 的真正原因：f2fs 魔改实证

*2026-12-01 | 用户假说验证*

---

## 结论：你的判断基本正确，但"用户空间"要说准

**准确表述**：不是"用户空间不是标准 f2fs"，而是 **OPPO 魔改了内核态 f2fs 驱动 + on-disk 格式**，标准 GKI 内核的 f2fs 驱动无法正确读写 OPPO 格式化过的 `/data`。

---

## 一、社区铁证

`cctv18/oppo_oplus_realme_sm8750`（欧加真 SM8750/MT6991 通用内核）README 原文：

> **"由于绿厂魔改内核f2fs代码，导致欧加真机型刷入GKI内核后不清空data分区就无法正常开机。"**

他们的解决方案（待实现项）：

> **"为 GKI 移植官方内核的f2fs源码，使 GKI 内核可以和官方 OKI 内核一样，刷入后可保留数据正常开机，不需要清空data。"**

这是社区公认的原因，不是推测。

---

## 二、本地源码实证（我 10-20 的排查不够深）

### 我当时的结论（片面）
> "内核源码里不存在 OPPO 私有的 /data 磁盘格式或加密方案，所以'必须格式化'大概率不是格式不兼容，而是二进制/模块层面的兼容性问题"

**错在哪**：只查了特性位和 fs/crypto，**没查 f2fs 的核心数据结构和 on-disk 行为**。

### 现在补齐的数据（OPPO 236 vs 上游 5.10.236）

| 文件 | OPPO | 上游 | 差异 |
|---|---|---|---|
| **`fs/f2fs/file.c`** | **8650** | 4407 | **+4243 行（翻倍）** |
| `f2fs.h` | 5204 | 4182 | +1022 |
| `super.c` | 4687 | 4221 | +466 |
| `segment.c` | 5548 | 5273 | +275 |
| `checkpoint.c` | 1944 | 1715 | +229 |
| `inode.c` | 1052 | 901 | +151 |
| `gc.c` | 2214 | 2116 | +98 |
| `dir.c` | 1194 | 1113 | +81 |

**核心魔改 = DEDUP（去重）+ 固定输出压缩**：

```c
#define F2FS_FEATURE_DEDUP  0x80000000   ← OPPO 私有磁盘特性位（上游没有）
#define DEDUP_COMPARE_PAGES 10
#define DEDUP_MIN_SIZE      65536
#define F2FS_MOUNT_COMPRESS_CACHE 0x40000000

#ifdef CONFIG_F2FS_FS_COMPRESSION_FIXED_OUTPUT
  FAULT_COMPRESS_FIXED_OUTPUT / LIMIT_RATIO / GET_DNODE ...
```

`file.c` 里全是：
- `f2fs_drop_deduped_link()` — 去重 inode 的硬链接管理
- `__revoke_deduped_inode_begin/end()` — 去重 inode 的回收
- `FI_REVOKE_DEDUP` / `dedup_wq` / `DEDUP_CLONE_META/DATA` — 一整套去重元数据操作
- `F2FS_FEATURE_COMPRESSION_FIXED_OUTPUT` — 固定块大小压缩（可能改变 on-disk 布局）

### 为什么我当时的检查漏了

我查了"挂载时是否校验未知特性位"——super.c 只查 BLKZONED，所以 **DEDUP 位不会阻止挂载**。

**但**：挂载成功 ≠ 正确读写。标准 GKI 的 f2fs：
- 不认识 `FI_REVOKE_DEDUP` 标志 → 遇到 OPPO 格式化的去重 inode 时行为未定义
- 不认识固定输出压缩的 on-disk 布局 → 读到的是错的数据
- `f2fs.h` 里 `f2fs_inode_info` 结构体私有字段 → 内存布局不同

**结果**：能挂载，但读写错乱 → data 挂载后崩溃/数据损坏 → 系统卡死/重启。

---

## 三、完整因果链（多因素，f2fs 是主因）

```
OPPO 用魔改 f2fs 格式化 /data
  （DEDUP + 固定输出压缩 + 私有 inode 标志）
        ↓
标准 GKI 内核的 f2fs 驱动：
  ├─ 能识别 superblock（不校验未知特性位）→ 挂载不会直接失败
  ├─ 但不认识私有 inode 状态 → 读写语义错乱
  └─ 不认识固定压缩布局 → 数据解析错误
        ↓
/data 挂载后异常 → init 阶段崩溃 → 卡第一屏/重启
```

**次要因素**（我 10-20 排查的那些）：
- vermagic / vendor_dlkm 模块加载失败 → 加密栈缺模块
- CONFIG_BLK_INLINE_ENCRYPTION / DM_DEFAULT_KEY 配置差异
- 这些也会导致 /data 解不开，但 f2fs 是**主因**（社区共识 + 源码实证）

---

## 四、对我们决策的影响

### 验证了我之前 GKI 路线的判断

`GKI路线可行性.md` 里写的"清 data = 重置加密 + 重建 vendor 模块环境"——**漏了 f2fs**。补上：

**清 data 的真正作用**：用**标准 GKI 的 f2fs** 重新格式化 /data，消除 OPPO 魔改格式的残留。这样新内核读写的是自己能理解的格式。

### 三种选择

| 路线 | 是否清 data | 原因 |
|---|---|---|
| ① 官方 OKI / 我们基于官方源码魔改 | 不清 | f2fs 是 OPPO 版，自洽 |
| ② 标准/优化 GKI | **必须清** | 标准 f2fs 读不了 OPPO 格式 |
| ③ GKI + 移植 OPPO f2fs 源码 | 不清（理论上）| cctv18 项目正在做，未实现 |

**你的情况**：选 ② 清 data 是正确且必要的，不是为了"绕过校验"，是为了**让新内核用标准 f2fs 重新格式化 data**。

---

## 五、一个额外推论

这解释了为什么之前 269 内核（基于 lineage 树）刷 n2f 会一屏重启——**除了 DSI of_graph，f2fs 不匹配也是叠加因素**：

- lineage-269 树的 f2fs：可能保留了 OPPO 私货（270方向调研说 f2fs 私货标记 9 处都在）
- 但如果构建配置/模块体系不同，DEDUP 功能可能没编进去 → 处理 OPPO 格式的 data 时行为不一致

---

*结论：用户判断正确，f2fs 魔改是 GKI 必须清 data 的主因，社区+源码双重证实*
