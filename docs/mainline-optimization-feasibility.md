# 从 MT6895-Mainline 移植"主线优化"到 n2f 的可行性

*2026-12-01 | 回答：能否为 n2f 移植全部主线优化/补丁，或完全移植主线*

---

## 结论（分三档）

| 目标 | 可行性 | 说明 |
|---|---|---|
| **完全移植主线 6.18/7.3 到 n2f 跑 ColorOS** | ❌ **不可行** | 主线无 Android 层（binder/ashmem/KMI/vendor hook/fscrypt），ColorOS 起不来 |
| **移植项目的 MTK 平台修复到我们 5.10 内核** | ⚠️ **少量可用** | 大部分是 6.18 API 专用，backport 到 5.10 要重写 |
| **移植"主线内核性能优化"到 5.10** | ✅ **已经在做** | 就是我们 236→269 的 6403 commit cherry-pick |

---

## 一、先看这个项目的 commit 到底是什么

qqcandy 分支 100 个 commit 分类：

| 类别 | 数 | 内容 |
|---|---|---|
| **DTS/设备树** | 12 | mt6895 板级配置、PMIC、时钟、充电 |
| **port: 适配** | 6 | VCP 分配适配 6.18、DVFSRC target bits、蓝牙 HCI、boot policy |
| config | 5 | defconfig / qqcandy.config |
| display/media | 5 | AV1 OBU backport、VCP encoding、DSI 黑屏 |
| connectivity | 2 | wifi power-on race、蓝牙 BTIF |
| power | 1 | 充电策略 |
| input | 2 | 触控 DDIC 检测 |
| **其他** | 67 | 主线 6.18 自带的提交（bump/merge/revert）|

### 关键洞察

**这 100 个 commit 里，绝大多数是"让 6.18 主线能在 MT6895 板子上跑"的适配**，不是"性能优化补丁"：

```
port: adapt VCP allocations to 6.18 API          ← 6.18 专用，5.10 没有这个 API
port: match stock DVFSRC target bits             ←  DVFSRC 寄存器适配
media: backport AV1 OBU stream format            ← 给 6.18 VCP 解码器用的
arm64: dts: give UFS and GPU clocks              ← 6.18 DTS binding
clk: allow restricting clk_disable_unused()      ← 6.18 时钟框架
```

**没有**这类东西：
- ❌ 调度器优化（EEVDF 之类）
- ❌ 内存管理优化（MGLRU 之类——6.18 自带，不需要他们 port）
- ❌ 网络栈优化（BBRv3 之类——主线自带）
- ❌ 省电黑科技

**它的价值 = 平台 bring-up 参考，不是优化补丁源。**

---

## 二、为什么"完全移植主线"跑不了 ColorOS

### Android 内核 ≠ Linux 主线

主线 6.18/7.3 缺这些 ColorOS 必需的东西：

| 缺失 | 后果 |
|---|---|
| Binder | App 间 IPC 全废，Android framework 起不来 |
| Ashmem / memfd shim | 共享内存失效 |
| Android KMI (abi_gki_aarch64_oplus) | vendor .ko 符号对不上 |
| vendor hook (477 处) | OPLUS 调度/DVFS/显示 hook 全丢 |
| fscrypt Android 适配 | /data 加密解不开 |
| lowmemorykiller / psi Android 语义 | 内存管理失效 |
| CONFIG_ANDROID / ANDROID_KABI_RESERVE | vendor 模块 ABI 破坏 |

**要补齐**：把整个 Android 内核补丁集（数万行）backport 到 6.18，再重编 710 个 vendor 模块——月级工程，且必然踩 ABI 语义混装（272 bootloop 的放大版）。

### 即使做成了，f2fs 问题还在

主线 6.18 用**标准 f2fs**，OPPO data 是**魔改 f2fs**（DEDUP + 固定压缩，上一轮实证）→ 必须清 data。这倒不是新问题。

---

## 三、什么是真正能"吃主线优化"的方式

### 已经在做的：5.10 范围内的上游补丁

我们分析过：**236→269 有 6403 个上游 commit**（41.5% 安全 + 30.9% 特性 + 20.1% bugfix）。

这 6403 个里能 cherry-pick 到我们 236 基线的（NET/CRYPTO/FS 非 f2fs/BLOCK/KERNEL），就是我们能吃到的"主线优化"——**不需要通过 MT6895-Mainline 这个项目**。

### 真正跨大版本（5.10→6.18）的优化

比如：
- **EEVDF 调度器**（6.6 引入，替代 CFS）
- **MGLRU 成熟版**（5.18+）
- **new revertible futex / fs_lock**
- **BPF 新特性**

这些 backport 到 5.10 **风险极高**：
- 依赖 6.x 的基础设施（rcu/cgroup/mm API 全变了）
- 与 OPPO vendor hook 冲突（hook 打在老调度器结构上）
- 与 ColorOS 的 710 个 vendor 模块 ABI 不匹配

**结论**：跨大版本 backport 优化 = 另一个"272 bootloop"级别工程，不建议。

---

## 四、这几类"优化"从哪拿最现实

| 优化 | 最佳来源 | 原因 |
|---|---|---|
| **网络（BBRv3/IP_SET/TTL）** | WildKernels GKI 包 | 现成，已验证 |
| **省电（RCU lazy/BOEFFLA）** | 我们 cherry-pick 的 ztc1997 补丁 | 已做 |
| **内存（MGLRU）** | 269 ACK 的 `CONFIG_LRU_GEN`（默认关）| 上游成熟版 |
| **I/O（ADIOS/SSG）** | firelzrd/adios、我们已移植 SSG | 社区成熟 |
| **调度（EEVDF）** | ❌ 别碰 | 与 Android vendor hook 冲突 |
| **MTK 平台修复** | MT6895-Mainline | 仅供 6.18 平台参考，5.10 用不上 |

---

## 五、最终判断

**问：能为 n2f 移植全部主线内核的优化和补丁吗？**
答：不能"全部"——因为：
1. MT6895-Mainline 的项目主体是"平台 bring-up"（让主线跑起来），不是性能优化
2. 真正的主线优化在 6.x 内核里，跨版本 backport 到 5.10 = 语义混装风险
3. 能安全吃到的主线的东西，我们已经通过 236→269 cherry-pick 在吃了

**问：完全移植主线呢？**
答：跑 ColorOS 不行（缺 Android 层）。跑 Linux 发行版可以，但那是另一个项目（postmarketOS 类），不是你要的。

**务实路线不变**：WildKernels GKI 5.10.269（吃现成的全套优化）+ 清 data。

---

*结论：MT6895-Mainline 是"Linux on phone"平台适配参考，不是 ColorOS 优化补丁源*
