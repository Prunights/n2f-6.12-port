# n2f-6.12-port

把主线 Linux 6.12 内核移植到 **OPPO Find N2 Flip（天玑 9000+ / MT6983）** 的个人研究与工程实验仓库。

> 项目状态：**早期 bring-up，未达到可用状态。** 当前没有能日常使用的镜像，也没有能启动 Android 桌面的 6.12 内核。
> 本仓库只包含**离线分析/校验工具、移植笔记、部分模块源码和离线验收数据**，不包含厂商源码树、内核镜像和任何可直接刷写的产物。

---

## 1. 项目背景

手上的设备是 OPPO Find N2 Flip（CPH2437 / PGT110，MT6983），出厂内核 5.10，系统为 Android 16。第三方可用的内核基本停在厂商 5.10 分支上，近一年没有更新。这个项目想验证一条更激进的路：

- 以 Android Common Kernel 的 **6.12** 分支（`android16-6.12-2025-12_r1`，Linux 6.12.58）为基础；
- 逐步把 MT6983 / 这块板子上真正需要的驱动（WDT、时钟、pinctrl、SPMI/PMIC、USB、UFS、显示……）移植过来；
- 最终目标是跑起 Android，拿到新内核在调度、内存管理、文件系统（标准 F2FS）上的收益。

路线选择、和其他方案（继续魔改 5.10、纯主线 Linux、第三方 GKI）的对比见 [`docs/kernel-routes-comparison.md`](docs/kernel-routes-comparison.md) 与 [`docs/mainline-optimization-feasibility.md`](docs/mainline-optimization-feasibility.md)。

## 2. 当前进展（截至 2026-12-17）

详细里程碑、证据和未完成项见 [`STATUS.md`](STATUS.md)。一句话概括：

**6.12 内核已经能在 QEMU 里完整跑起来（进入 PID1、写 ramoops、连续心跳近 100 秒），也曾在真机上跑到用户态并把 MTU3 设备控制器注册起来；但离“能在手机上正常开机使用”还有很长距离。**

已完成并有离线证据的部分：

| 阶段 | 结果 | 证据类型 |
|---|---|---|
| ACK 6.12.58 r1 参考内核 | Kleaf `//common:kernel_aarch64` 本地实编成功，产物 `Image` / `Module.symvers` 固定哈希 | 编译日志、SHA256SUMS |
| 模块级移植（WDT） | 首个厂商模块 `mtk_wdt.ko` 在 6.12 DDK 下编出，vermagic / BTF / OF alias / 25 项 CRC 全部通过离线 ABI 校验 | 离线校验脚本 + 报告 |
| 离线 ABI 工具链 | 自写 `verify-ddk-imports.py`，逐项核对 ELF、`.modinfo`、`.BTF`、EXTENDED_MODVERSIONS CRC、符号依赖 | 本仓库 `scripts/bringup/` |
| 真机跑到用户态（早期实验） | 6.12 + 自写静态 `/init` + 6 个模块，时钟/SPMI/PMIC/XSPHY/MTU3 探测成功，UDC 注册、D+ 上拉成功 | pstore 内核日志 |
| 链接缺陷定位与修复 | 发现旧构建用 `LDFLAGS_vmlinux=--threads=1` 覆盖了 ARM64 必需链接参数，产物是 `ET_EXEC` 且缺 KASLR 重定位；改为 `LD=ld.lld --threads=1` 后得到正确 `ET_DYN`，QEMU 中进入 PID1 | 单变量对照实验、独立复核报告 |
| 整树核心 + vendor 模块群 | 严格编译通过，109 个核心模块 + 305 个 vendor 模块共 23,153 条 CRC 对账一致（针对旧核心批次） | 离线 ABI 审计 JSON |

尚未完成 / 受阻的部分：

- 真机启动 6.12 后电脑侧 **USB 枚举 / ACM 日志串口没有出现**，目前拿不到实时日志，只能靠失败后回刷原厂 boot 读 pstore（多数失败批次 pstore 为空）；
- 整合版候选镜像在真机上表现为“一屏后重启”，**没有可归因的启动日志**，已全部回退原厂 5.10 内核；
- 首屏把 Logo 替换成可见日志的需求**未实现**：DSI/CMDQ 刷新接管、活动 buffer / 格式 / IOVA 仍未闭环；
- 显示、触摸、UFS 挂载、充电、相机、基带等全部未进入可用状态；
- **Android 启动、日常使用均未达成**。

## 3. 仓库结构

```
.
├── README.md
├── STATUS.md                     # 里程碑清单：已验证 / 未验证 / 阻塞
├── docs/
│   ├── development-log.md        # 开发日志（原始记录，倒序，含失败与回退）
│   ├── handover-2026-12-06.md    # 阶段交接报告：ACK 参考构建与首个 WDT 模块
│   ├── bringup-handover-2026-12-07.md  # 6.12 早期 bring-up：ramdisk + USB ACM 方案
│   ├── module-status-and-android-route.md # 各模块价值评估与 Android 启动路线
│   ├── n2f-context.md            # 设备与内核分支背景调研
│   ├── kernel-routes-comparison.md
│   ├── mainline-optimization-feasibility.md
│   ├── gki-route-feasibility.md / gki-f2fs-data-wipe.md
│   ├── mt6895-mainline-eval.md   # 同代 MT6895 主线项目的参考评估
│   ├── 5.10-portable-optimizations.md / 269-patch-availability.md / 236-to-269-span-analysis.md / opt236-porting-notes.md  # 旧 5.10 路线的前期调研
│   └── analysis/
│       └── mt6983-branch-comparison.html   # OPPO 官方 13 个内核分支的量化对比
├── scripts/
│   ├── bringup/
│   │   ├── n2f-acm-init.c        # 静态 ARM64 /init：挂载伪文件系统、加载模块、建 ACM gadget
│   │   ├── build-acm-ramdisk.py  # 打 ramdisk（legacy-LZ4 cpio）
│   │   ├── test-acm-init.py      # 离线测试
│   │   ├── assemble-iso-boot.py  # 封装 boot v4 镜像
│   │   ├── verify-ddk-imports.py # 模块 ABI 校验（带注释的版本）
│   │   └── verify-n2f-temp-boot.py
│   ├── audit/
│   │   ├── audit-boot-modules.py
│   │   ├── audit-android-storage.py
│   │   ├── audit-reference-route.py
│   │   ├── refresh-project-status.py
│   │   └── build-ack-reference.sh
│   └── wdt/
│       ├── mtk_wdt.c, BUILD.bazel, test-wdt-policy.py
│       └── sources/              # 对比用的原厂 5.10 / OPPO 6.12 / xaga 6.12 同名驱动
└── data/                         # 离线审计输出快照（模块审计、项目状态、路线复核）
```

## 4. 怎么用这些脚本

脚本都只做**离线**分析或校验，不读写手机、不刷机。

```bash
# 校验本地编出来的 kernel modules 是否和参考内核 ABI 一致
python scripts/bringup/verify-ddk-imports.py \
    --reference <参考产物目录: Image/symvers/SHA256SUMS/artifact-checks.txt> \
    --out <新的输出目录> \
    [--symvers <vendor Module.symvers>] \
    [--require-alias file.ko=compatible字符串] \
    path/to/a.ko path/to/b.ko

# 离线解析 boot v4 / cpio / dtb 等，只输出 JSON
python scripts/bringup/verify-n2f-temp-boot.py --help
python scripts/audit/audit-boot-modules.py --help
```

依赖：Python 3.10+（仅标准库）；`mtk_wdt.c` 需要 Android Clang + Kleaf DDK 环境。

## 5. 为什么仓库里没有镜像和完整源码

- ACK 6.12 与 OPPO vendor 源码树加起来有数十 GB，且属于各自的上游项目，应由使用者按固定 commit 自行同步，不适合放进仓库；
- 实验镜像只对本机这一台测试机验证过、且功能不完整；把它们放进仓库容易被误当成可刷写产物，所以不提供；
- 只要拿到能复现的原始 commit、配置与脚本，审计结果可以按 `data/` 里的记录逐项复核。

`.ko`、`Image`、`*.img`、日志目录均已通过 `.gitignore` 排除。

## 6. 后续计划

1. 补上真机启动时的日志留存手段（WDT 接管 / pstore），先解决“看不到日志”的问题；
2. 让 6.12 在真机上稳定进入用户态并拿到 USB ACM 或首屏日志；
3. 恢复成组供应者（时钟、pinctrl、SPMI/PMIC、reset），再做 UFS 与显示刷新链；
4. 最后才是 Android init 与完整启动。

以上每一步都还需要独立验证，**目前的成果不构成任何“可用性”承诺**。

## 7. 说明

- 本仓库内容来自个人开发过程整理，文档中出现的 `E:/`、`F:/`、`\\wsl.localhost\...` 等是本机原始路径，仅作记录；
- `scripts/wdt/sources/`、`scripts/wdt/mtk_wdt.c` 中的原始驱动版权归各自作者（见文件头）；
- 未附加开源许可证，如需复用请自行确认涉及的各方许可。
