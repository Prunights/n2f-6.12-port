# n2f 内核项目 · 背景笔记（对话导入）

> 来源：`n2f内核-历史对话原始记录.md`（75 KB，2026-10-20 导入）
> 用途：把之前那段对话里的结论固化成可复用的上下文，避免重复考古。

---

## 1. 设备与现状

| 项 | 值 |
|---|---|
| 机型 | OPPO Find N2 Flip（代号 n2f） |
| SoC | 天玑 9000+ / MT6983 |
| 机型号 | CPH2437（海外 EX01）/ PGT110（国行 CN01） |
| OPPO 项目号 | **22823** |
| 当前内核 | `5.10.245-Corona`，`#1 SMP PREEMPT`，GCC 11.3.0（Ubuntu 22.04） |
| Root 方案 | SukiSU Ultra + SuSFS v2.0.0（inline hook / 内联钩子） |
| 系统指纹 | `BP2A.250605.015`（Android 15/16 平台） |

现状：用的是一位第三方作者（GitHub `wswzgdg`，昵称"我是我自己的狗"）发布的「欧加真 5.10 系通用内核」，帖子发在一加 13 版块，标注不分 MTK / 高通，一加 Ace 2、Ace 2V（同为天玑 9000 / mt6983）都能吃，所以 n2f 也能用。**已近一年未更新**，作者的说法是"一直没人测试"。

---

## 2. 作者仓库的考古结论（重要，别重复查）

结论：**`5.10.245-Corona` 的源码不在作者任何公开仓库里。**

| 仓库 | 实际内容 | 是否是 n2f 那版 |
|---|---|---|
| `wswzgdg/kernel_common_5.10` | AOSP `kernel_common` 的 fork，默认分支 `android12-5.10-lts`，SUBLEVEL 256。全部历史是上游，只有 3 个自有提交：整树同步 `OnePlus PHK110_16.0.1.300(CN01)`（作者 `pswbuild@oppo.com`，5.10.226，改 164 个文件）、`gki_defconfig` LTO FULL→THIN、`f2fs: fix vendor merge build errors` | ❌ 高通 OPLUS 树，和 MTK 无关 |
| `wswzgdg/A13-5.15-lts` | 空壳，只有一个 `sync-upstream.yml`，每天从 android.googlesource 拉 `android13-5.15-lts` force push | ❌ 5.15 |
| `wswzgdg/Corona-5.15-action` | sm8550 / 5.15 的定制构建工作流，`common.sh` 是完整可参考的打包脚本 | 参考用 |
| `Corona-oplus-kernel/kernel_common_oplus` | **私有仓库**，分支 `android13-5.15-lts`，需 `KERNEL_COMMON_TOKEN` | 5.15 线 |
| `Corona-oplus-kernel/android-kernel-common` | **空仓库**（GitHub 显示 This repository is empty） | 名字对得上，内容为空 |
| `Corona-oplus-kernel/Corona_module` | 公开，AK3 模块仓库 | 打包层 |
| `Corona-oplus-kernel/AnyKernel3` | 公开 | 打包层 |

**推断**：5.10 Corona 源码大概率是另一个私有仓库，出于版权或"没人测试"没公开。`Corona` 这个名字最早绑定 5.15 / sm8550，`5.10.245-Corona` 是品牌名下沉到 5.10 / mt6983 的产物，没有配套的公开 action 仓库。

### 已核实的那 3 个提交（供对照）

- `2b0789f` 2026-05-27 `Synchronize code for OnePlus PHK110_16.0.1.300(CN01)` —— 整树导入 OPPO 官方源码
- `09fca61` `arm64: gki_defconfig: switch LTO from FULL to THIN`
- `f365d89` `f2fs: fix vendor merge build errors`（`f2fs.h` 缺右括号、`inc_valid_block_count` 补 `partial=false`）

---

## 3. 官方源码（自编译的正确起点）

`oppo-source/android_kernel_5.10_oppo_mt6983`，n2f 相关分支：

| 分支 | 提交日期 | 版本 | 内核 |
|---|---|---|---|
| `oppo/mt6983_b_16.0.0_find_n2_flip` | 2026-01-07 | CPH2437_16.0.1.310(EX01) / PGT110_16.0.1.310(CN01) | 5.10.226 |
| `oppo/mt6983_v_15.0.0_find_n2_flip` | 2025-03-12 | 15.0.0.600(EX01) | 5.10.209 |

- 结构是**单树**（不像高通分 common + msm-kernel），`kernel-5.10` 通过 linkfile 挂成 `kernel_platform/common`，配套 `android_kernel_modules_oppo_mt6983`。
- 编译命令：`./kernel_platform/oplus/build/oplus_build_kernel.sh unknown gki`
- 注意参数是 `unknown`（MTK 不用平台代号），不是高通的 `waipio` / `lahaina`。
- OPPO 每发一版 ROM 才推一次源码，n2f 两次提交间隔 9 个多月，这就是"一年没更新"的根源。

---

## 4. 构建方案（已核实的组合）

- **清单**：`Numbersf/Kernel_Manifest_Appendix` 的 `oppo/mt6983` 分支里现成有 `oppo_find_n2_flip_b.xml`
- **工作流**：`Numbersf/Action-Build`（`SukiSU-Ultra` 分支，1.4k star）。工作流会按顺序在 OnePlusOSS → `DYNAMIC_REPO` → Numbersf 附录仓库里找清单，所以填 `DYNAMIC_REPO=Numbersf` + `FILE=oppo_find_n2_flip_b` 即可，不用改工作流
- **打包**：`Numbersf/AnyKernel3`（走 `split_boot` / `unpack_ramdisk` / `write_boot`，不依赖 vendor_boot 结构）

### 工作流已处理的 MTK 5.10 坑（已核实）

- `KERNEL_VERSION == 5.10 && CPU == mt*` 时，`sed 's/select CRYPTO_LZO/depends on CRYPTO_LZO/' mm/oplus_mm/hybridswap_zram/Kconfig`
- 专门的 `Disable GPUEB` 步骤：在 `drivers/gpu/mediatek/Makefile` 删掉 `obj-y.*gpueb`
- MTK 上主动跳过 `CONFIG_BPF_STREAM_PARSER`

### 会踩的坑

- **`Numbersf/SCHED_PATCH` 没有 mt6983 分支**（只有 `sm8750` / `mt6991` / `sm8735`），`SCHED_HMBIRD=true` 会 `exit 11`
- 官方树 `Makefile` 里 `UTS_RELEASE` 的 `-ab$(BUILD_NUMBER)` 被 OPPO 注释掉了
- `abi_gki_aarch64_oplus_internal` 是指向 `../../oplus/config/...` 的软链，缺对应仓库时 ABI 校验会失败
- `fs/f2fs/file.c` 比上游多约 1 万行（OPPO 的 FIXED_OUTPUT 压缩、dedup、cont_pte），后续打补丁容易冲突
- 第一次建议：`FAST_BUILD=true`、`SUSFS_META=-1`、`ZRAM=0`、`KPM=N/A`、调度相关全关，只求能开机
- 只替换 boot 里的 Image，加 `BUILD_SYSTEM_DLKM=0 SYSTEM_DLK_RE_SIGN=0`，别碰模块分区
- 刷机前备份 `boot` / `vendor_boot` / `dtbo`

---

## 5. 版本号的认知

- 5.10 最新 longterm：**5.10.272**（2026-10-15），仍在维护但不是重点长期版本
- 5.10.272 的 ChangeLog 只有 4 个提交，全是 UAF / 校验和 / 网络栈健壮性修复
- 245 → 272 这 27 个版本**没有一个是为了让手机更快**，价值在安全不在性能
- 用户当前 245，官方树 226，自己编出来会是 226；可以用 `RESUBLEVEL` 伪装成 245，但更稳是留空

---

## 6. 魔改风险分级（结论沉淀）

| 档 | 内容 | 风险 |
|---|---|---|
| A | `gki_defconfig` 加配置、LTO THIN、`-O2`、`Wno-error`、内核后缀 `SUFFIX`、BBR + fq | 零风险 |
| B | SUSFS（`susfs4ksu` 的 `gki-android12-5.10` 补丁）、KernelSU/SukiSU、zram 算法（`lz4kd`，需先改 `hybridswap_zram/Kconfig`）、BBR | 低，需验证 |
| C | `cont_pte_hugepage`、sched 调参、`vmscan` 水印、netfilter xt 扩展 | 中，能开机但可能不稳 |
| D | `drivers/gpu/mediatek`、`drivers/misc/mediatek`、`ufs`/`mmc`、设备树、`security/`、`binder_transaction` | 别碰 |

三个硬约束：GKI KMI 符号表、MTK 闭源模块（GPU/ISP/显示/音频 DSP/基带，只针对 5.10.226 编译）、设备树 / dtbo 分区。

**LTS 同步的正确姿势**：不要 `git merge`（f2fs / mm / binder / sched 被 OPPO 大改，冲突解错就是数据损坏）。按目录增量：`net/` ⭐⭐⭐ → `fs/`（除 f2fs）⭐⭐⭐ → `lib/`、`kernel/` ⭐⭐ → `mm/` 慎碰 → `fs/f2fs/`、`drivers/`、`arch/arm64/{pgtable.h,mm}` 别动。

---

## 7. 用户的目标（按对话演进）

1. 想搞清楚作者发的内核源码在哪 → 结论：未公开
2. 想自己编译一版 → 起点确定为 OPPO 官方 mt6983 + Numbersf Action
3. 追问「最多能魔改到什么程度」、能否先同步上游 LTS 再打补丁
4. 具体目标：**游戏 + 日用多应用流畅，兼顾省电**

对应建议顺序：先编原样基线 → 加 SukiSU + SUSFS → 同步 net 的 CVE 补丁 → BBR/IP set → 最后才碰 zram 算法和调度参数，一次一个，每步留 boot 备份。

---

## 8. 一个教训（别再犯）

之前一轮判断里，因为 `kernel_common_5.10` 里放的是 `build.config.msm.waipio/lahaina`（高通配置），就断言它不能用于天玑机器，被用户纠正了。

**纠正后的正确认知**：能不能跑取决于 SoC 平台的驱动、设备树、电源时钟初始化、分区布局，而不取决于源码仓库里放了哪份 build config。作者按 SoC 分组出包，同一个 `mt6983`（Ace 2V / n2f）共用一个 Image 完全合理。

但"能跑"和"是从这个仓库编出来的"是两件事：那个仓库仍不足以单独编出 mt6983 的 Image（缺 MTK 的 dts、gpu、misc 驱动）。

---

## 9. 与本项目另一份分析的关系

`mt6983_分支对比报告.html`（同目录上级）提供了分支层面的量化数据，可直接支撑「用哪个分支做基线」：

- n2f 的 C16 分支 = 5.10.226，比 X5 Pro / Pad 2 的 C16（5.10.236）落后 10 个 LTS 版本、1850 个文件
- n2f 自己的设备树 `oplus6983_22823.dts` 从 C14 到 C16 只差 1 行，说明硬件层已冻结，改内核不用担心设备树对不上
- OPPO 私有改动集中在 `drivers/gpu/drm/oplus/`（12 个文件）+ 面板驱动 `oplus22823_tm_nt37705_fhd_dsi_cmd`
