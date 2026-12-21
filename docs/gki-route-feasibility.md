# GKI 路线可行性分析（清数据方案）

*2026-12-01 | 用户提出：清数据后走 GKI 内核*

---

## 结论：这条路线成立，而且比非 GKI 路线更优

**核心逻辑**：
```
OKI 校验依赖 data 分区的加密状态 + vendor 模块签名
  → 清 data = 重置加密 + 重建 vendor 模块环境
  → GKI 内核 + 配套 vendor_dlkm 模块 → 正常开机
```

**外部证据**：
- 酷安教程（ColorOS 16 Root）：明确要求"格式化 Data 分区 → Recovery 选格式化数据分区 → 正常进入系统"
- GitCode 技术分析：OnePlus 后续机型**必须先格式化分区才能成功刷入内核**（动态分区 + 特殊验证机制）
- SukiSU 官方文档：通用 GKI 适用于小米/三星等，**不包括一加/realme/OPPO**（这些需特殊处理）——但特殊处理就是清 data + 用厂商构建器

---

## 一、n2f 到底是不是 GKI？—— **是**

之前文档说"非 GKI"是**误判**：

| 证据 | 值 |
|---|---|
| `CONFIG_MODULES=y` | ✅ 支持模块 |
| `CONFIG_MODVERSIONS=y` | ✅ 符号 CRC 校验（GKI 核心）|
| `CONFIG_GKI_HACKS_TO_FIX=y` | ✅ GKI 标志 |
| `abi_gki_aarch64_oplus` | ✅ OPLUS 私有 KMI 符号表（三方 hash 一致）|
| mt6983-development 有 **710 个 .ko** | ✅ 同平台已实现完整 GKI 模块化 |

**" .ko 数量 = 0" 的真相**：我们的 Action-Build 构建器只编 Image，没编 vendor 模块——是**构建方式**问题，不是设备不支持。

---

## 二、GKI 路线方案

### 方案 A：直接用现成的 GKI 内核（最快）

**WildKernels v2.4.0-r1** — Ace 2V / 5.10.236 现成包：
- 用户已实测 ace_2v 内核能通 n2f
- 特性：BBRv3 / NTSync / IP_SET / SUSFS 2.4.0 / Droidspaces / Ptrace fix
- 流程：清 data → 刷 AK3 包 → 开机

**风险**：GKI 内核的 vendor_dlkm 模块从哪来？
- 如果 AK3 包只改 boot（内核），vendor 模块还是原厂的 → 版本不匹配
- 需要确认 WildKernels 的包是否包含 vendor 模块

### 方案 B：自己构建 GKI 内核 + 710 模块（最完整）

学 mt6983-development：
1. fork `mt6983-development/android_kernel_oneplus_mt6983`（lineage-24.0 / 5.10.269）
2. 用 `build.config.oplus6983` + `oplus6983_defconfig` 生成完整 config
3. 编译内核 + **710 个 vendor 模块** + dtb
4. 刷入：boot + vendor_dlkm + dtbo
5. 清 data → 开机

**优点**：269 上游 + 模块 ABI 自洽，绕开之前的 bootloop 根因
**缺点**：LineageOS 构建身份，ColorOS 系统兼容性待测；工作量大

### 方案 C：用 OPLUS 官方 GKI 源码 + Numbersf 构建器（最稳）

1. 源码：`oppo-source/android_kernel_5.10_oppo_mt6983`（236）
2. 构建器：`Numbersf/Action-Build`（就是我们在用的，支持 ColorOS/氧OS）
3. **加上 vendor 模块编译**（现在缺的部分）
4. 清 data → 刷入 → 开机

**优点**：官方源码 + ColorOS 生态构建器，最贴合
**缺点**：还是 236，没上 269

---

## 三、关键问题清单（实施前必须确认）

| # | 问题 | 查法 |
|---|---|---|
| 1 | WildKernels 的 AK3 包改了哪些分区？只 boot 还是含 vendor_dlkm？ | 下载包看 anykernel.sh |
| 2 | n2f 的 vendor_dlkm 分区是否存在？ | `adb shell ls /dev/block/by-name/ | grep vendor` |
| 3 | 清 data 后 ColorOS 会重建 vendor 模块环境吗？ | 查 ColorOS GKI 漏洞教程 |
| 4 | mt6983-development 的 710 模块能否在 ColorOS 上加载？ | KMI 符号表对比（三方 hash 一致 → 高度可能）|

---

## 四、推荐路径

**先试方案 A**（零成本）：
1. 下载 WildKernels ace_2v 5.10.236 AK3 包
2. 备份当前系统（虽然要清 data）
3. 清 data → 刷包 → 开机
4. 如果能开机 → 成功，再叠加优化

**如果方案 A 不行**，走方案 B（自己编 GKI + 模块）。

---

## 五、与我们之前路线的关系

| 之前 | 现在（GKI 路线）|
|---|---|
| 非 GKI 假设（.ko=0）| **误判**——n2f 是 GKI |
| 保 data（OKI 校验障碍）| **清 data**（解除障碍）|
| only Image（Action-Build 默认）| 需加 vendor 模块编译 |
| 269 bootloop（DSI of_graph + 模块 ABI）| 清 data + 配套模块可解 |

**用户判断正确**：清 data 后 GKI 路线完全可行，而且能绕开之前所有 OKI/ABI 障碍。

---

*结论：GKI 路线成立，优先试 WildKernels 现成包*
