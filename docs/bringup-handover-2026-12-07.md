# n2f 6.12 内核移植 · 移交报告

- 生成时间：2026-12-07 00:05（GMT+8）
- 接手对象：后续接手的 AI / 工程师
- 工作区：`E:\新建文件夹`
- 实验树（WSL）：`\\wsl.localhost\Ubuntu-24.04\home\administrator\wb-n2f-6.12-20261206`

---

## 0. 一句话现状

**6.12 内核已能在真机上跑到用户空间并完成 USB 设备端初始化**（MTU3 绑定、UDC 注册、D+ 上拉全部成功，日志有据），**但电脑侧仍未出现串口/枚举**，ACM 绑定后的实际状态未确认。下一步是补 ACM 段标记 + 观察窗口，判断是 configfs 绑定失败、VBUS/端口问题，还是选错控制器。

---

## 1. 目标与边界

| 项 | 内容 |
|---|---|
| 最终目标 | 主线路线让 6.12 内核跑在 Android 上 |
| 当前里程碑 | 让 6.12 在 n2f 上跑起来，并打通一条 USB ACM 日志管道（无 shell、不挂 `/data`） |
| 当前**不**做的事 | 不追 Android 启动、不补显示/UFS/触摸、不写 `dtbo`、不碰 `/data`、不做持久刷机包 |
| 成功判据（本阶段） | 电脑出现 CDC ACM 串口，打开后能看到实时内核日志 |

---

## 2. 设备与已验证事实（不要再重复验证）

| 事实 | 证据来源 |
|---|---|
| 机型 OPPO Find N2 Flip，CPH2437/PGT110，MT6983，`ro.boot.prjname=22021` | `reference/n2f-usb-20261206/` |
| BL 已解锁，`secure: no`；A/B 双槽，当前 A 槽；`boot_a` 分区 0x4000000（64 MB） | `fastboot getvar` 实测 |
| **`fastboot boot` 不被支持**：`Booting FAILED (remote: 'unknown command')`，只下载到内存即丢弃 | 2026-12-06 22:26 实测 |
| **本机有 pstore**：DT 保留内存含 `mblock-11-pstore`；stock 下 `/sys/fs/pstore/console-ramoops-0` 可读（需 `adb root`） | 实读 50 KB 日志 |
| **`boot.img` 的 cmdline 会被厂商 bootconfig 覆盖**：内核实际 cmdline 为 `console=ttynull … root=/dev/ram … console=tty0`，bootconfig 392 B/27 节点 | `pstore-6.12-boot-03.log` |
| 启动时内核用的是 **`vendor_boot` 里的原厂 5.10 设备树**（`Machine model: MT6983Z/TCZA`） | 同上 |
| 原厂 `boot_a`：header v4/1584、cmdline 空、内核 gzip、ramdisk legacy-LZ4(0x184C2102)、签名 4096 | 只读解析 |
| 原厂 usb0 节点：`reg-names=[mac,ippc]`、`phys=[9,3,71,4]`（USB2+USB3 两路）、`clock-names=[sys_ck,host_ck]`、单中断、带 `usb-role-switch`/`wakeup-source`、无 `status` 属性 | `p0/mtu3-stock-dt.json` |
| 原厂 `/spmi@1c015000` 用 **`interrupts-extended`**（`<5 243 4 1>,<0 446 4 0>`，第二项 phandle=0 内核解析不了），**没有** `interrupts` 属性 | 原始 DTB 重解 |
| 回退镜像：`reference/n2f-usb-20261206/boot_a.img`，67,108,864 B，sha256 `1c51bc0387775c09…`（与 SHA256SUMS 一致） | 校验通过 |

---

## 3. 当前进度

| 环节 | 状态 | 证据 |
|---|---|---|
| 6.12 GKI 编译 | ✅ | ACK `android16-6.12-2025-12_r1`，commit `67fe3c9df146f5752b3cd5c69c8e0460221a8018`，6.12.58，ARM64/4K |
| boot v4 封装自校验 | ✅ | 头/偏移/双段解压回原文件全部校验 |
| init 门槛（内核版本 / DT 选择） | ✅ 通过 | `n2f: init start` → `DT gate passed` |
| 6 个模块加载 | ✅ | `m0..m2 ok`，`m3` 后 PMIC/MFD 探测成功；模块加载后总 CRC 286 |
| 时钟（APmixed/TOP/VLP 共 30 个输出） | ✅ | `clk-mt6983-p0.ko` 35 CRC |
| PMIF/SPMI 控制器 | ✅ | `mtk-spmi-pmic 0-05: probe chip id=0x73 done`（说明 SPMI 传输可用） |
| MT6373 MFD + VUSB regulator | ✅ | 同上；MTU3 的 `vusb33` supply 依赖被满足 |
| XSPHY | ✅ | 25 CRC，DT `clock-names=[ref]` → `clk26m` 对齐 |
| MTU3 设备端绑定 | ✅ | `irq 74`、`IP version 0x1006(U3 IP)`、`max_speed: high-speed`、`dma mask: 36 bits` |
| 控制器选择门（烧入基址） | ✅ | 非选中项报 `error -ENODEV: not the selected controller` |
| UDC 注册 | ✅ | `n2f: udc found` |
| D+ 上拉 | ✅ | `gadget (high-speed) pullup D+` |
| **电脑侧枚举 / ACM 串口** | ❌ **当前卡点** | 两轮 usb0/usb1 均无任何新 USB 设备（已按 `USB\VID_*` 全量排查，非过滤遗漏） |
| configfs/ACM 绑定是否成功 | ❓ 未知 | v10 已加标记，尚未上机 |

---

## 4. 架构与数据流

```
LK(原厂) ──启动──> 6.12 GKI(Image, gzip) + 我们封装的 boot v4
                         │  设备树来自 vendor_boot（原厂 5.10 树，不修改）
                         ▼
            通用 ramdisk（legacy-LZ4）覆盖厂商 ramdisk 的 /init
                         ▼
         /init（静态 ARM64，无 libc）
           ├ 挂 proc/sysfs/tmpfs(/dev)
           ├ 打开 /dev/kmsg（读 + 写），此后所有进度写入内核日志
           ├ 校验 kernel release
           ├ DT 门槛：按“烧入的 MAC 基址”或实验标记选唯一控制器
           ├ 依次 finit_module 6 个模块（mtu3 传 n2f_lab_base=0x…）
           ├ 等待 /sys/class/udc 出现（15 s）
           ├ 挂 configfs → 建 gadget/acm.log → 写 VID/PID/UDC
           └ 循环把 /dev/kmsg 转发到 /dev/ttyGSx
```

日志红线：**失败时 init 必须退出触发 panic**，ramoops 控制台区正是在 panic 时落盘。**不要**为了快点重启改成主动 `reboot()`，会丢日志。

---

## 5. 产物清单（均已通过 ABI 校验）

模块（`bringup/p0/*-offline/`）：

| 文件 | 大小 | 导入 CRC | 说明 |
|---|---|---|---|
| `clk-mt6983-p0.ko` | 56,328 | 35 | 2 APmixed + 25 TOP + 3 VLP；含 I²C/USB/PMIF 时钟 |
| `spmi-mtk-pmif.ko` | 69,168 | 56 | MT6983 PMIF；`rcs_irq` 已改为可选 |
| `mtk-spmi-pmic.ko` | 43,784 | 31 | MT6363/MT6373 MFD |
| `mt6373-regulator.ko` | 50,120 | 35 | 含 `mt6373_vusb` |
| `phy-mtk-xsphy.ko` | 24,160 | 25 | 两个 XSPHY provider |
| `mtu3-n2f-device-log.ko` | 153,784 | 104 | gadget-only，无 host/OTG/VBUS 控制符号 |

镜像（`bringup/p0/`）：

| 路径 | 大小 | SHA-256（前 16） | 选中 |
|---|---|---|---|
| `iso-boot-offline-v10-usb0/n2f-6.12-acm-boot.img` | 16,888,257 | `82a4eaac51fbea6e` | USB0 `0x11201000` |
| `iso-boot-offline-v10-usb1/n2f-6.12-acm-boot.img` | 16,888,257 | `91a9cd4938629472` | USB1 `0x11211000` |
| `iso-boot-offline-v9-usb0|usb1/…img` | 16,888,105 | `f0b2633c…` / `88e42012…` | 上一版（可回看） |

ramdisk：`bringup/ramdisk-acm-offline-v10-usb0|usb1/`（含 `validation.json`，21 项模拟用例）

历史日志（**最有价值的证据**）：`bringup/p0/pstore-6.12-boot-01..05.log`

---

## 6. 环境与构建

| 项 | 值 |
|---|---|
| WSL | Ubuntu-24.04，用户 `administrator` |
| 内核树 | `/home/administrator/wb-n2f-6.12-20261206`（`common/` 必须保持干净，构建脚本会断言） |
| 编译器 | `prebuilts/clang/host/linux-x86/clang-r536225/bin/clang`（19.0.1） |
| LZ4 | `prebuilts/kernel-build-tools/linux-x86/bin/lz4`（`-l -12` legacy） |
| Bazel | `tools/bazel`，`PATH` 需含 `<tree>/bin` |

模块构建示例：

```bash
cp <p0>/mtu3-device-ddk/*.h <tree>/n2f/mtu3_dev_log/
tools/bazel build --jobs=3 //n2f/mtu3_dev_log:mtu3_n2f_log
```

ramdisk + 镜像：

```bash
# 生成 ramdisk（--sel-base 决定绑定哪个控制器，0 表示不绑定）
python3 bringup/ramdisk-acm-src/build-acm-ramdisk.py \
  --lab <lab> --common <tree>/common --clang <clang> \
  --work <新目录> --out <lab>/bringup/ramdisk-acm-offline-vN-usb0 \
  --sel-base 0x11201000

# 封装 boot v4（argv: lab, cmdline(可空), ramdisk 目录名, 输出后缀）
python3 bringup/assemble-iso-boot.py <lab> "" ramdisk-acm-offline-vN-usb0 -vN-usb0
```

ABI 校验（每个模块都要过）：

```bash
python3 bringup/verify-ddk-imports.py --reference <lab>/ack-r1-local-build-03/reference-only \
  --out <p0>/xxx-offline --require-alias "<file>.ko=<compatible>" <module.ko>
```

---

## 7. 上机迭代流程（每轮约 3–5 分钟）

```bash
# 1 写入实验镜像（会改 boot_a，属破坏性操作，需用户在场）
fastboot flash boot_a <img>
fastboot reboot
# 2 等待 20–45 s：成功则电脑出现串口；失败会黑屏重启
# 3 用户按住 电源+音量下 进 Fastboot
fastboot flash boot_a E:\新建文件夹\reference\n2f-usb-20261206\boot_a.img
fastboot reboot
# 4 系统起来后取日志
adb root
adb exec-out cat /sys/fs/pstore/console-ramoops-0 > pstore-6.12-boot-0N.log
# 5 查标记
grep 'n2f:' pstore-6.12-boot-0N.log
```

**当前 pstore 是本项目唯一的失败日志通道**，务必每轮都取。

---

## 8. 踩坑清单（按发生顺序，含根因）

1. **`fastboot boot` 不支持**——曾以为可零写入测试；实测 `unknown command`。只能写 `boot_a`。
2. **cmdline 不可用**——写在 boot.img 里的选择参数被厂商 bootconfig 覆盖，内核收到的是原厂 cmdline。改为把基址**烧进 ramdisk**（`--sel-base`）。
3. **原厂 usb0 有两路 PHY**（USB2+USB3）——门槛原来要求“恰好一路”，改为“首路必须 USB2、可跟 USB3”。
4. **原厂节点无 `status` 属性**（缺省即启用）——门槛原来要求显式 `okay`，改为缺省接受。
5. **原厂节点带 `usb-role-switch`/`wakeup-source`**——“实验标记”模式会拒，所以只能走烧入基址路径。
6. **`interrupts-extended` 第二项 phandle=0** 导致 `platform_get_irq_byname("rcs_irq")` 失败 → PMIF deferred → 全链卡死。把 `rcs_irq` 改可选（我们只要 SPMI 传输）。
7. **printk ratelimit 吞日志**——模块标记太密，被吞 7 行；标记之间加 100 ms。
8. **UDC 等待窗口过短**——8 s 不够 deferred probe 重试，延长到 15 s（真机表现：黑屏时长从 ~30 s 变 ~45 s）。
9. **全局状态未复位**——`lab_marker_used` 在模拟器同一进程内跨用例残留，导致误判；进入门槛函数时清零。
10. **条件编译/误删**——`say` 定义在 `#ifndef N2F_SELFTEST` 内导致交叉编译报“used but never defined”；`has()` 被误删。改代码时注意 SELFTEST 分支。

---

## 9. 下一步待排查（按优先级）

**P0 · ACM 绑定是否成功**（最可能）
- v10 已加标记：`gadget dirs` → `ids set` → `tty ready` → `acm bound` / `acm bind failed`。
- 若停在 `tty ready` 之前：多半卡在 `port_num` 读取或 `/sys/class/tty/ttyGSx/dev` 建节点。
- 若 `acm bind failed`：写 `/UDC` 失败，检查 UDC 名称与 `s->udc` 是否一致（日志里 `udc found` 之后应能对上）。

**P1 · 枚举窗口与观测方式**
- 现在都是“启动 40 s 后查一次”，可能错过瞬时枚举。建议**启动期间每 1.5 s 轮询**：`Get-PnpDevice` 全量 `USB\*`，或直接抓 `USB\VID_1D6B*`（gadget 默认 VID）。
- 不要只按 OPPO/MTK/Google 的 VID 过滤——我们用的是 gadget VID。

**P2 · VBUS / 端口归属**
- 两路控制器都试过（usb0/usb1），均无枚举。
- 怀疑：Type-C 的 VBUS/TCPC 路径（`mt6375` + `typec_mux_switch`，需要 I2C 驱动，**我们没装**）。若如此，PHY 拉 D+ 也不会被主机看到，需要补 TCPC 或强制 VBUS 检测通路。
- 验证方法：在 MTU3 绑定时读 `USB_2P_CTRL`/`U2_DEV_REG` 之类状态寄存器（参照 vendor 驱动的 `ssusb_check_clocks` 位置），确认是否处于 U2 session。

**P3 · 若 ACM 通但主机仍看不到**
- 检查 `dmesg` 侧是否有 `gadget: high-speed config #1` 之类绑定完成日志（需要打开 USB gadget 的 verbose）。

---

## 10. 硬约束（接手必须遵守）

1. 不改 `common/`（构建脚本会 assert `git status` 干净）；所有改动放 `bringup/` 与 `n2f/` 暂存目录。
2. 不写 `dtbo`、不改分区表、不碰 `/data`；不生成持久刷机包。
3. 每次写 `boot_a` 前，`reference/.../boot_a.img` 的 SHA 必须复核（`1c51bc03…`）。
4. 失败日志只能靠 pstore；失败路径必须走 panic，不要 `reboot()`。
5. `mtu3` 模块参数 `n2f_lab_base` 为 0 时**不得**绑定任何节点（这条是安全闸，不要放宽）。
6. 不要同时加载新旧版本的时钟子集（`top-clock-offline` 与 `top-clock-spmi-offline` 互斥）。

---

## 11. 目录索引

```
E:\新建文件夹\
├─ reference\n2f-usb-20261206\          # 真机只读快照（boot_a/vendor_boot_a/DTBO/属性）
├─ n2f-6.12-lab\
│  ├─ ack-r1-local-build-03\reference-only\   # 参考 Image / config / Module.symvers / SHA
│  ├─ bringup\
│  │  ├─ verify-ddk-imports.py          # ABI 校验入口
│  │  ├─ assemble-iso-boot.py           # boot v4 封装 + 自校验
│  │  ├─ ramdisk-acm-src\               # init 源码 / 构建脚本 / 21 项模拟测试
│  │  ├─ ramdisk-acm-offline-v10-*\     # CPIO + validation.json
│  │  └─ p0\
│  │     ├─ *-ddk\                      # 各模块源码与 BUILD.bazel（可重编）
│  │     ├─ *-offline\                  # 已验收 .ko + abi-check.json
│  │     ├─ iso-boot-offline-v10-*\     # 当前候选镜像
│  │     ├─ pstore-6.12-boot-01..05.log # 真机启动日志（核心证据）
│  │     └─ *.json                      # DT 提取、时钟链、供电链、测试记录
└─ .workbuddy\memory\                   # 长期记忆：MEMORY.md + 2026-12-06.md
```

---

## 12. 主线路线的外部情报（供决策）

- 公开范围内**没有成熟的 MT6983 整机主线方案**；最接近的是 **MT6895（D8000/8100，同代架构）** 的 initial support 系列（2026-11），能力仅到 initramfs + 串口控制台 + CPU idle；且明确 **原厂 LK 起不了主线 DT**，需 U-Boot chainload / uniLoader。
- 我们现在这条「GKI + 原厂 vendor_boot DT」路线**恰好绕开 LK 的 fixup 问题**，代价是受制于 5.10 设备树与 GKI 驱动边界。
- 若将来要「主线内核跑 Android」，LK/U-Boot 这一关必须单独解决，不是驱动数量问题。
