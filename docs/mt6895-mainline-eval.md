# MT6895-Mainline 项目评估（6.18/7.3 主线内核）

> **2026-12-09纠正：以下是12-01历史评估，不作为当前路线或工作量依据。** 纯上游Linux6.12实际已有Binder/Binderfs（`drivers/android/Kconfig`）和fscrypt（`fs/crypto/Kconfig`）；“主线没有Binder/fscrypt所以Android不行”的论证错误，也不能将旧lowmemorykiller作为现代Android的统一必需条件。真正需要核查的是目标系统的具体接口、vendor驱动、固件及数据兼容性。xaga是Redmi Note11T Pro/Pro+、POCO X4 GT、Redmi K50i系列代号，不是Redmi Note12 Turbo/POCO F5；下文机型混写作废。未经本轮源码核验的历史版本/完成度数字不得当最新事实。当前Android目标参考是另一个项目`BkaNeko/xaga-6.12-kernel`的ACK/GKI6.12方案，不应与本纯主线项目混同；其现成显示源已有MT6983路径/匹配项。跨SoC共享GKI核心及源码复用应优先评估，不因芯片名不同一概排除，也不承诺整套机型镜像通刷。当前证据和重评见`n2f-6.12-lab/00-项目入口与接续.md`顶部。

*2026-12-01 | 用户推荐，评估对 n2f（mt6983）的价值*

---

## 结论先行

**这是真·主线内核移植（Linux 6.18 / 7.3），不是 Android GKI，也不是 OPPO 魔改。**

| 项 | 值 |
|---|---|
| 仓库 | `MT6895-Mainline/linux` ★61 forks 18 |
| 建立 | 2026-08-28（3 个月）|
| 最后 push | 2026-11-27（活跃）|
| 分支 | 8 个：6.18（oplus-qqcandy / xaga）、7.2（pearl/xaga/yuechu）、7.3（xaga）、master |
| 目标设备 | MT6895（天玑8100）：OPPO K10 / 一加 Ace 竞速版（qqcandy）、小米 Redmi K50/Note12 Turbo（xaga）等 |
| 完成度 | qqcandy = **M1 basic boot**（显示/触控/外设还在 M2-M4 占位）|

---

## 一、关键分支详解

### `6.18-mt6895-oplus-qqcandy`（最相关）

- **目标**：OPPO K10（项目 21143）/ 一加 Ace 竞速版（项目 22801）——**OPLUS 设备！**
- 基线：Linux 6.18 主线（不是 Android ACK）
- DTS：`mt6895-oplus-qqcandy.dts`（2190 行），逐行带 provenance 注释，从 OPPO 官方 OSS 树移植
- config：`qqcandy.config`（325 行，**标准 F2FS**，无 OPPO DEDUP 魔改）
- 完成度：**M1 basic boot**——基本启动，显示/触控/外设是注释占位（M2-M4 待做）
- 调试：无 UART console（LK 禁用），靠 **ramoops @0x48090000** 调试

### `7.3-mt6895-xiaomi-xaga`

- Linux 7.3.6（最新主线！）
- 目标：Redmi Note 12 Turbo / Poco F5（xaga）
- 完成度更高（2026-11-25 还在 port charging/ISP/camera）

---

## 二、对 n2f 的价值判断

### ✅ 有利因素

1. **同平台血缘**：MT6895（天玑8100）vs MT6983（天玑9000+）——联发科同代平台，DTS/驱动结构同源。用户说"编译出来的内核很多都能通用"是对的
2. **OPLUS 设备经验**：qqcandy 分支就是给 OPPO/一加设备做的，处理过 OPLUS 的 boot 策略、DVFSRC、charger、VCP 等
3. **主线内核 = 最新优化**：6.18/7.3 直接吃最新调度、内存管理、网络栈——比 GKI 5.10 新 6-8 代
4. **标准 F2FS**：qqcandy.config 用标准 `CONFIG_F2FS_FS=y`，无 OPPO DEDUP 魔改 → 跟我们上一轮讨论的"GKI 清 data 原因"一致，主线内核天然用标准格式

### ❌ 致命问题

1. **不是 Android 内核**：纯 Linux 主线，**没有 Android 必需的补丁**：
   - 无 Binder / Ashmem（Android IPC）
   - 无 Android vendor hook / KMI 符号表
   - 无 fscrypt/FBE 的 Android 适配
   - 无 lowmemorykiller / psi 的 Android 语义
   
2. **设备不对**：qqcandy = MT6895 + OPPO K10（21143/22801），**不是 22823（n2f）**。DTS 要自己 port

3. **完成度低**：qqcandy 卡在 M1 basic boot，显示/触控/相机都还没做

4. **用户空间缺失**：需要配套完整 rootfs（他们有 `rootfs` / `initramfs` 仓库），不是刷个 boot 就能跑 ColorOS

---

## 三、关键判断：这能用在 n2f 上吗？

### 场景 A：跑完整 ColorOS（你要的）—— **不行**

ColorOS 用户空间依赖 Android 内核 ABI（binder / ashmem / vendor hook / KMI），主线 6.18/7.3 没有这些。除非：
- 把整个 Android 内核补丁集（binder/ashmem/fscrypt/lowmemkiller）backport 到主线
- 重编所有 vendor 模块适配新内核
- 这是月级工程

### 场景 B：跑 Linux 发行版（如 postmarketOS）—— **可以**

他们有完整的 rootfs/initramfs 生态，能在 MT6895 设备上跑纯 Linux（无 Android）。但这不是你的目标。

### 场景 C：当补丁源借鉴 —— **高价值**

从他们的 port commit 里学 MT6895/MTK 平台适配：
```
port: adapt VCP allocations to 6.18 and match stock DVFSRC target bits
port: retain local Bluetooth HCI and power sequencing fixes
power: mediatek: port the vendor step/JEITA/FFC charging policy
media: mtk-isp: support request-based PDAF
mfd: create MT6375 and SPMI PMIC IRQ domains with fwnode
```
这些是**主线化 MTK 平台驱动**的现成答案，未来如果要上高版本有参考价值。

---

## 四、对比我们的路线

| 路线 | 内核版本 | Android 兼容 | 完成度 |
|---|---|---|---|
| **官方 OKI / 我们的优化** | 5.10.226/236/245 | ✅ ColorOS 原生 | 高 |
| **WildKernels GKI** | 5.10.269/272 | ✅ GKI 标准 | 高（现成包）|
| **mt6983-development lineage** | 5.10.269 | ⚠️ LineageOS | 中 |
| **MT6895-Mainline** | 6.18/7.3 主线 | ❌ 无 Android 层 | qqcandy M1 basic boot |

**结论**：主线内核是另一个赛道（Linux on phone），不是 ColorOS 内核的替代品。

---

## 五、最终建议

| 你的目标 | 选 |
|---|---|
| ColorOS 上吃最新优化 + 功能全 | **WildKernels GKI 5.10.269**（上次推荐，不变）|
| 学 MTK 平台主线化技巧 | 参考 MT6895-Mainline 的 port commit |
| 跑纯 Linux 发行版 | MT6895-Mainline 完整生态（rootfs/initramfs/libcamera/vaapi）|
| 给 n2f 移植 6.18 主线 + ColorOS | 月级工程，不建议现在做 |

---

*结论：好项目，但不是你的菜——它是"Linux on MT6895"，不是"ColorOS on MT6983"*
