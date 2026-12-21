# n2f-6.12-port

**中文** | [English](README.md)

把主线 Linux 6.12 往 OPPO Find N2 Flip（MT6983 / 天玑 9000+）上搬的实验记录。

现在是早期 bring-up，**还不能用**。没有能开机的 6.12，更没有能正常日用的包。这个仓库放的是过程中写的离线分析/校验脚本、移植笔记、几个模块源码和离线验收数据，不带内核镜像，也不带能直接刷的东西。

## 为什么搞这个

机器是 Find N2 Flip（CPH2437 / PGT110），出厂 5.10，系统 Android 16。社区里能用的第三方内核基本都是在厂商 5.10 上改，停更挺久了。

想试的路子是以 ACK 的 6.12（`android16-6.12-2025-12_r1`，Linux 6.12.58）为底，把这块板子实际要用的东西一点点接回来：先 watchdog，再时钟、pinctrl、SPMI/PMIC、USB、UFS、显示，最后跑 Android。真能跑起来的话，调度、内存管理、标准 F2FS 这些都能吃到新东西。

路线为什么这么选，和其它几条路（继续改 5.10、纯 upstream、第三方 GKI）的对比在 `docs/kernel-routes-comparison.md` 和 `docs/mainline-optimization-feasibility.md`。

## 现在到哪了

截至 2026-12-17，完整清单在 `STATUS.md`。简单说：

**6.12 能在 QEMU 里跑到 PID1、写 ramoops、心跳接近 100 秒；真机上前一阶段跑到过用户态，把 MTU3 设备控制器注册起来了，但电脑这边一直枚举不到串口。离手机正常开机还远。**

摸出来的东西：

- ACK 6.12.58 r1 参考内核在 WSL 里用 Kleaf 编过了，`Image`、`Module.symvers` 的哈希都记着。
- 第一个厂商模块 `mtk_wdt.ko` 用 6.12 DDK 编出来了，vermagic、BTF、OF alias、25 项 CRC 都过了离线校验。真机上 probe/喂狗/重启这些还没测。
- 写了 `verify-ddk-imports.py` 做模块 ABI 对账：ELF 结构、`.modinfo`、`.BTF`、EXTENDED_MODVERSIONS CRC、符号依赖闭合，做模块移植的时候靠它排掉不少低级错误。
- 更早一轮真机实验：6.12 加一个自己写的静态 `/init` 和 6 个模块，时钟、SPMI/PMIC、XSPHY、MTU3 都探测到了，UDC 注册、D+ 上拉也有日志。卡在电脑侧枚举，拿不到 ACM 串口。
- 后来定位到一个链接参数的问题：旧构建用 `LDFLAGS_vmlinux=--threads=1` 把 ARM64 必需的链接参数顶掉了，出来的 vmlinux 是 `ET_EXEC`，少 KASLR 重定位。改成 `LD=ld.lld --threads=1` 之后对了，QEMU 能进 PID1。这个修复还没上真机。
- 整树核心加 vendor 模块有一轮严格编译通过（109 + 305 个 KO，23,153 条 CRC 对上）。那是针对旧核心的，新核心还没重新验整群模块。

没搞定的：

- 真机上失败批次基本拿不到日志，pstore 常常是空的，只能回刷原厂 boot 再读，很多失败原因现在还是"未知"。
- 整合版候选在真机上一屏后重启，旧版本还进过 fastboot，全都回退了。
- 首屏把 Logo 换成日志这事没做成。清屏、写屏障、阶段日志代码写了，但 DSI/CMDQ 刷新接管没实现，没法保证屏幕出字。
- 显示、触摸、UFS 挂载、充电、相机、基带，一个都没通。Android 启动没开始。

## 目录

```
README.md
STATUS.md                       里程碑和证据状态
docs/                           笔记和调研，见 docs/README.md
  development-log.md            开发日志，倒序，最新的在最上面
  handover-2026-12-06.md        ACK 参考构建 + 首个 WDT 模块那阶段
  bringup-handover-2026-12-07.md  早期 bring-up：ramdisk + USB ACM 方案
  ...                           路线评估、模块状态、分支调研等
  analysis/mt6983-branch-comparison.html  OPPO 13 个分支的量化对比
scripts/
  bringup/                      自写 /init、ramdisk/boot v4 打包、ABI 和 boot 校验
  audit/                        启动链/存储/路线离线审计，参考内核构建脚本
  wdt/                          mtk_wdt 移植源码、BUILD.bazel、策略测试、对比用原厂驱动
data/                           几份离线审计输出快照
```

## 脚本怎么跑

都是离线工具，不碰手机也不刷机。Python 3.10+，只用标准库。

```bash
# 模块 ABI 校验
python scripts/bringup/verify-ddk-imports.py \
    --reference <参考产物目录> \
    --out <新的输出目录> \
    [--symvers <vendor Module.symvers>] \
    [--require-alias file.ko=compatible字符串] \
    a.ko b.ko

# boot v4 / cpio / dtb 离线解析，只输出 JSON
python scripts/bringup/verify-n2f-temp-boot.py --help
python scripts/audit/audit-boot-modules.py --help
```

`mtk_wdt.c` 要 Android Clang + Kleaf DDK 环境才能编。

## 为什么不放镜像和整棵源码树

ACK 和 OPPO vendor 的树加起来几十 GB，本来也是上游的，按固定 commit 自己同步就行。实验镜像只在这一台机器上试过，功能也不全，放上来容易被当成可刷包，所以不放。原始 commit、配置和脚本都在仓库里，`data/` 里的审计结果可以照着复核。

## 接下来

1. 先解决真机拿不到日志的问题（WDT 接管 / pstore 留存）。
2. 让修好的核心在真机上稳定进用户态，拿到 USB ACM 或者首屏日志。
3. 再把时钟、pinctrl、SPMI/PMIC、reset 这组供应者接回来，然后 UFS、显示刷新链。
4. Android init 放最后。

每一步都得单独验，现在的成果不代表能用。

## 其他

- 文档里出现的 `E:/`、`F:/`、`\\wsl.localhost\...` 是当时本机的路径，原样留着当记录。
- `scripts/wdt/` 里的驱动源码版权归原各自作者，看文件头。
- 没挂开源协议，要复用的话自己确认里面涉及的各家许可。
