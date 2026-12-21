# opt/clean-236 优化移植文档

*2026-10-23 | 基于 OPPO x5p 官方 5.10.236 纯净源码*

## 一、项目概述

| 项 | 内容 |
|---|---|
| **基线** | `oppo-source/android_kernel_5.10_oppo_mt6983` @ x5p (5ae8ca94e) |
| **分支** | `oppo/mt6983_b_16.0.0_find_n2_flip_opt236` |
| **原则** | 不搞猎奇合并，只叠加经过社区验证的优化，每步编译验证 |
| **工具链** | Action-Build (SukiSU-Ultra) + AnyKernel3 打包 |
| **设备** | OPPO Find N2 Flip (PGT110 / MT6983) |

## 二、优化清单（按集成顺序）

### 第 1 波：workflow 开关（无需改源码）

| 优化 | 功能 | 来源 | 状态 |
|---|---|---|---|
| BBG (Baseband Guard) | 关键分区写保护 | vc-teahouse/Baseband-guard ★295 | ✅ |
| Unicode 修复 | 不可见字码点绕过漏洞修补 | workflow 内置 | ✅ |
| LZ4 更新 | 压缩算法更新 | workflow 内置 | ✅ |
| DroidSpaces | Android 空间管理 | workflow 内置 | ✅ |
| ReKernel | 内核增强框架 | workflow 内置 | ✅ |
| CCM | 附加优化 | workflow 内置 | ✅ |
| HMBird 调度器 | CPU 调度优化 | workflow 内置 | ❌ 不适用 5.10 |

### 第 2 波：外部补丁（改源码）

| 优化 | 功能 | 来源 | 状态 |
|---|---|---|---|
| **le9 工作集保护** | 内存压力下保护匿名页+文件缓存 | hakavlad/le9-patch ★228 | ✅ |
| **pixie TCP 抢网** | TCP 拥塞控制算法 | marywangran/pixie ★36 | ✅ |
| **Kcompressd 0.5** | 异步内存压缩/换出 | firelzrd/kcompressd-unofficial ★32（原版 MediaTek Qun-Wei Lin） | ✅ |

### 待做（第 3 波：5.15 移植）

| 优化 | 功能 | 来源 | 状态 |
|---|---|---|---|
| ZRAM-IR | ZRAM 增量压缩 | Bai 5.15 树 | ⏳ |
| 小米 EXTREM | ZRAM 扩展功能 | Bai 5.15 树 | ⏳ |
| SSG 调速器 | I/O 调度优化 | Bai 5.15 树 | ⏳ |
| schedhorizon | CPU 调度器 | Bai 5.15 树 | ⏳ |

## 三、移植详情

### 3.1 le9 工作集保护

**来源**：[hakavlad/le9-patch](https://github.com/hakavlad/le9-patch) ★228
**补丁**：`le9ec_patches/le9ec-5.10.patch`（416 行，5 文件）
**功能**：新增 `vm.anon_min_kbytes` / `vm.file_min_kbytes` sysctl，内存压力下硬保护匿名页和干净文件页

**移植方法**：
```bash
# GNU patch 应用（先 dry-run 确认所有 hunk 匹配）
patch -p1 --dry-run < le9ec-5.10.patch
patch -p1 < le9ec-5.10.patch
```

**修改文件**：
| 文件 | 变化 |
|---|---|
| `mm/vmscan.c` | +91 行（工作集保护逻辑） |
| `kernel/sysctl.c` | +21 行（sysctl 接口） |
| `mm/Kconfig` | +63 行（ANON_MIN_KBYTES 配置项） |
| `include/linux/mm.h` | +4 行 |
| `Documentation/admin-guide/sysctl/vm.rst` | 文档更新 |

**运行时调优**：
```bash
# 保护 256MB 匿名页
echo 262144 > /proc/sys/vm/anon_min_kbytes
# 保护 512MB 文件缓存
echo 524288 > /proc/sys/vm/file_min_kbytes
```

**移植难点**：无（官方 5.10 版补丁，直接应用）

---

### 3.2 pixie TCP 抢网

**来源**：[marywangran/pixie](https://github.com/marywangran/pixie) ★36
**文件**：`tcp_pixie.c`（149 行）
**功能**：基于采样的 TCP 拥塞控制算法，维持有效带宽

**移植方法**：集成到内核源码
```
net/ipv4/tcp_pixie.c     — 新增（149 行）
net/ipv4/Kconfig         — 加 TCP_CONG_PIXIE 选项
net/ipv4/Makefile        — 加编译规则
```

**Kconfig 写法**（踩坑记录）：
```kconfig
config TCP_CONG_PIXIE
    tristate "PIXIE TCP congestion control"
    default y
    help                          # ← 注意：是 help 不是 ---help---
      PIXIE is a TCP congestion control algorithm...
```

**踩坑**：最初用了旧式 `---help---` 格式导致 Kconfig 解析失败（`unknown statement "PIXIE"`），改为标准 `help` 后通过。

**运行时使用**：
```bash
echo pixie > /proc/sys/net/ipv4/tcp_congestion_control
```

---

### 3.3 Kcompressd 0.5（异步内存压缩）

**来源**：
- 原版：Qun-Wei Lin（MediaTek）— **发哥亲儿子，天生适配 MT6983**
- 增强版：[firelzrd/kcompressd-unofficial](https://github.com/firelzrd/kcompressd-unofficial) ★32

**补丁**：`0001-linux6.12.44-kcompressd-unofficial-0.5.patch`（343 行）
**功能**：将 kswapd 的压缩/换出任务卸载到独立线程 `kcompressd`，避免同步压缩阻塞内存回收

**原理**：
```
kswapd（LRU 扫描 + 决策）
  ↓ 把待换出页扔进 FIFO
kcompressd（异步压缩 + 写出）← PF_MEMALLOC | PF_KSWAPD
  ↓
zswap/zram/swap
```

**5.10 移植适配**（核心工作）：

| 6.12 API | 5.10 适配 | 说明 |
|---|---|---|
| `struct folio *` | `struct page *` | 5.10 的 folio 不成熟 |
| `folio_get/put` | `get_page/put_page` | |
| `folio_unlock` | `unlock_page` | |
| `folio_test_anon` | `PageAnon` | |
| `zswap_store(folio)` | `frontswap_store(page)` | 5.10 用 frontswap |
| `__swap_writepage(folio, &wbc)` | `__swap_writepage(page, &wbc, end_swap_bio_write)` | 5.10 多一个回调参数 |
| `scoped_guard(spinlock, ...)` | `spin_lock_irqsave/unlock_irqrestore` | 5.10 无 scoped_guard |
| `mm/swap.h` | `mm/internal.h` | swap.h 是 6.12 新增 |
| `kthread_create_on_node` | `kthread_run` | 5.10 简化版 |
| `current_is_kswapd()` | 直接用 | 5.10 已有此函数 |

**修改文件**（7 个）：
| 文件 | 修改内容 |
|---|---|
| `include/linux/mmzone.h` | +7 行（kcompressd 字段：FIFO、task_struct、waitqueue） |
| `include/linux/swap.h` | +2 行（`extern int vm_kcompressd`） |
| `mm/internal.h` | +2 行（`int kcompressd(void *p)` 声明） |
| `kernel/sysctl.c` | +12 行（`/proc/sys/vm/kcompressd`） |
| `mm/page_io.c` | +101 行（`do_swapout` + `kcompressd_store` + `kcompressd` 线程） |
| `mm/mm_init.c` | +1 行（waitqueue 初始化） |
| `mm/vmscan.c` | +21 行（kswapd_run/stop 中启停 kcompressd） |

**运行时调优**：
```bash
# 查看/设置 FIFO 队列深度（0=禁用，最大256）
cat /proc/sys/vm/kcompressd    # 默认 24
echo 48 > /proc/sys/vm/kcompressd
```

## 四、编译与验证流程

每步优化都遵循：
1. **修改源码** → push 到 `opt/clean-236` 分支
2. **触发 CI 编译** → Action-Build (SukiSU-Ultra)
3. **验证编译通过** → 检查无 error
4. **进入下一步**

### 编译记录

| 轮次 | 内容 | 结果 | Run ID |
|---|---|---|---|
| 基线 | x5p 纯净源码 | ✅ | 39944526851 |
| 第1波 | BBG+Unicode+LZ4+DS+ReKer | ✅ | 39947205624 |
| 第2波 | + le9 | ✅ | 39953510596 |
| 第2波 | + le9 + pixie | ✅ | 39960088031 |
| 第2波 | + le9 + pixie + kcompressd | 🔄 | 39972938502 |

### 踩坑记录

| 问题 | 原因 | 解决 |
|---|---|---|
| HMBird 补丁打不上 | 需要 5.15 sched 代码 | 放弃（5.10 不适用） |
| pixie Kconfig 解析失败 | `---help---` 旧格式 | 改 `help` |
| le9 hunk 不匹配 | 简单行匹配不够精确 | 用 GNU `patch` 命令 |
| vmscan.c 插入点不匹配 | 5.10 的 kswapd_run 结构不同 | 精确匹配实际代码 |
| mm/swap.h 不存在 | 6.12 新增文件 | 移到 mm/internal.h |

## 五、组件源汇总

| 组件 | 仓库 | ★ | 许可 | 适用版本 |
|---|---|---|---|---|
| le9 | hakavlad/le9-patch | 228 | GPL-2.0 | 5.10 ✅ |
| Kcompressd | firelzrd/kcompressd-unofficial | 32 | GPL | 6.12→5.10 移植 ✅ |
| pixie | marywangran/pixie | 36 | GPL-3.0 | 通用 ✅ |
| BBG | vc-teahouse/Baseband-guard | 295 | GPL-2.0 | 通用 ✅ |
| SUSFS | ShirkNeko/susfs4ksu | — | GPL-2.0 | 5.10 ✅ |
| SUSFS OKI | cctv18/susfs4oki | 20 | GPL-2.0 | 仅 6.1+ ❌ |

## 六、参考项目

| 项目 | 作者 | 参考价值 |
|---|---|---|
| Bai 内核 | wswzgdg / Dr_UuU | 5.15 优化清单、打包经验 |
| 朱雀内核 | wuxin_begonia | Ace 2V 5.10 优化实践 |
| Kirara NemoCore | NetizenNemo | 调度/内存优化思路（未开源代码） |
| ztc1997 内核 | ztc1997 | 小米 5.10 优化参考 |
| VeryPond ace2v | VeryPond | LK 证书绕过 + AVB 打包 |
| GKID-Kernels | ahmed-alnassif | BBG 集成参考 |
| cctv18 系列 | cctv18 | 欧加构建器 + susfs4oki |

---

## 七、全自动推进日志（2026-10-23 23:32 起，授权至次日 7:00）

### 7.1 kcompressd 移植迭代记录

| 轮次 | 操作 | 结果 | 问题 | 修复 |
|---|---|---|---|---|
| 1 | 7 文件移植推送 | ❌ 编译失败 | mmzone.h 引 kfifo.h 破坏 include 链（xarray/NODE_DATA 未定义） | 回滚 mmzone.h，用 void* 前向声明 |
| 2 | include 链修复 | ❌ 编译失败 | KCOMPRESS_FIFO_SIZE 未声明 × 2 + kfifo_alloc 隐式声明 | swap.h 加 #define + vmscan.c 加 kfifo.h |
| 3 | 宏定义修复 | ❌ 编译失败 | KCOMPRESS_FIFO_SIZE 在 sysctl.c 仍未声明 + kfifo 类型转换错 | sysctl.c/vmscan.c 各加 #define fallback + kfifo_alloc 用局部变量 |
| 4 | 类型+宏修复 | 🔄 编译中 | — | — |

### 7.2 其他操作记录

| 时间 | 操作 | 结果 |
|---|---|---|
| 23:32 | 启动全自动推进 | — |
| 23:35 | 尝试 lazy RCU（仅 Kconfig） | ⚠️ 发现需要完整实现，已回滚无效 Kconfig |
| 23:36 | 调研 binder RT 优先级 | ✅ 找到 629 行补丁（Google 官方），确认 binder.c 无 RT 继承 |
| 23:38 | 调研 lazy RCU / TEO cpuidle | ⚠️ 无现成 5.10 补丁，需自行实现 |

### 7.3 已交付

| 交付物 | 说明 |
|---|---|
| AnyKernel3_opt236_le9pixie.zip | 8 项优化版（BBG+Unicode+LZ4+DS+ReKer+CCM+le9+pixie） |
| opt236-优化移植文档.md | 本文档 |
| 5.10可移植优化全景.md | 移植路线分析 |
| 优化方案-酷安内核圈经验.md | 社区经验汇总 |

| 4 | 类型+宏修复 | ❌ 编译失败 | kfifo_free 类型转换（void* → kfifo* 成员引用错误） | 用局部变量接收再 kfifo_free |
| 5 | kfifo_free 修复 | 🔄 编译中 | — | — |
| 5 | kfifo_free 局部变量 | ❌ 编译失败 | kfifo_alloc 签名：5.10 是 `*(非**)`，6.12 是 `**` | kzalloc struct kfifo + kfifo_alloc(ptr) |
| 6 | kfifo_alloc API 适配 | 🔄 编译中 | — | — |
| 6 | kfifo API 适配 | ❌ 编译失败 | page_io.c 函数顺序+缺include+swap API | 前向声明+补include+修swp_entry |
| 7 | page_io.c 全面修复 | 🔄 编译中 | — | — |
| 7 | page_io.c 多点修复 | ❌ 编译失败 | 字符串替换未匹配实际代码（累计污染） | **从原始文件完整重写** |
| 8 | 从头重写 page_io.c + 补include | 🔄 编译中 | — | — |

**教训**：多次字符串替换会累积污染，第 7 轮后应从原始文件重写而非继续修补。
| 8 | 从头重写（仍失败） | ❌ | include_anchor=None（`<linux/swap.h>` vs `"swap.h"` 不匹配）| 修正搜索条件为 `<linux/swap.h>` |
| 9 | 修正 include 搜索 + 完整重写 | 🔄 编译中 | 446→528 行，include_idx=17, swap_fp_idx=217 | — |
| 9 | include 搜索修正 | ❌ | `#include "swap.h"` 5.10 不存在 | 删除该行（已有 linux/swap.h） |
| 10 | 删多余 include | 🔄 编译中 | — | — |
| 10 | 删多余 include | ❌ | void* 解引用 + frontswap_store 未声明 | 局部变量 struct kfifo *fifo + 加 frontswap.h |
| 11 | kfifo 局部变量 + frontswap.h | 🔄 编译中 | — | — |

**关键教训**：`pgdat->kcompress_fifo` 是 `void*`，直接传给 `kfifo_len()` 等宏会解引用报错。必须先赋给 `struct kfifo *fifo` 局部变量。
| 11 | kfifo 局部变量 + frontswap.h | ✅ **成功** | 11 轮迭代，run 39992508037 | — |

### 7.4 kcompressd 移植总结

**11 轮迭代，核心问题**：
1. include 链破坏（kfifo.h → mmzone.h）→ void* 前向声明
2. KCOMPRESS_FIFO_SIZE 宏未定义 → 多处 #define fallback
3. kfifo_alloc 签名变化（5.10=`*` vs 6.12=`**`）→ kzalloc + 直接传参
4. void* 解引用错误 → 局部变量 `struct kfifo *fifo`
5. 函数定义顺序（在 swap_writepage 之前）
6. 多余 include（mm/swap.h 5.10 不存在）
7. frontswap.h 缺失

**最终方案**：从原始 page_io.c 重写，kcompressd 代码插在 include 后/swap_writepage 前，kfifo 全部通过局部变量访问。

### 7.5 后续优化队列

| 优化 | 状态 | 说明 |
|---|---|---|
| kcompressd | ✅ 完成 | 11 轮迭代，异步内存压缩 |
| binder RT 优先级 | ⏳ 下一个 | 629 行 Google 官方补丁 |
| lazy RCU | ⏳ | 需完整实现 |
| TEO cpuidle | ⏳ | 空闲调度优化 |
| PCP 页列表优化 | ⏳ | 分配延迟降低 |

### 7.6 现有优化盘点（01:35）

**已集成（9 项）**：BBG + Unicode + LZ4 + DroidSpaces + ReKernel + CCM + le9 + pixie + kcompressd

**已存在（无需移植）**：
- binder RT 优先级（binder_do_set_priority + SCHED_FIFO + desired_prio）
- TEO cpuidle（teo.c 494 行已存在）
- PCP 页分配优化（page_alloc.c 已有）

**待移植（大型）**：
- MGLRU 多代 LRU（mm/vmscan.c 无 lru_gen，需要较大移植）
- lazy RCU（需完整实现）

**当前产物**：
- AnyKernel3_opt236_le9pixie.zip（8 项版）✅
- AnyKernel3_opt236_full9.zip（9 项版含 kcompressd）🔄 下载中

### 7.7 SSG IO 调速器 v2（09:00）

**v1 失败原因**：`struct ssg_blkcg` 不完整——ssg-cgroup.h 里的 struct 只在 `CONFIG_MQ_IOSCHED_SSG_CGROUP=y` 时定义，但 Makefile 在 `CONFIG_MQ_IOSCHED_SSG=y` 时就编译 .c 文件。

**v2 修复**：defconfig 同时启用 `CONFIG_MQ_IOSCHED_SSG=y` + `CONFIG_MQ_IOSCHED_SSG_CGROUP=y` + `CONFIG_MQ_SSG_DEFAULT=y`。

**lazy RCU 失败原因**：ztc1997 的 tree.c 需要配套的 tree_plugin.h 更新（`call_rcu_flush`/`wake_nocb_gp` 等函数签名变化），单独替换 tree.c 不兼容。需要完整移植 RCU 模块。

**教训**：移植第三方代码前，先检查它的 config 依赖和关联文件。

### 7.8 SSG v2 成功（09:25）

**✅ SSG IO 调速器编译成功**（run 40047530348）
- 修复：defconfig 同时启用 `CONFIG_MQ_IOSCHED_SSG=y` + `CONFIG_MQ_IOSCHED_SSG_CGROUP=y` + `CONFIG_MQ_SSG_DEFAULT=y`
- 产物 37MB（含全部 12 项优化）

### 7.9 lazy RCU 全模块移植成功（10:00）

**✅ lazy RCU 编译成功**（run 40050954723）
- 9 文件整体移植（tree.c/tree.h/tree_plugin.h/tree_exp.h/rcu.h/update.c/Kconfig/rcupdate.h/rcutree.h）
- 关键：必须全套移植，不能只换 tree.c（v1 失败原因）
- defconfig: CONFIG_RCU_LAZY=y
- 产物 37MB（含全部 13 项优化）

**lazy RCU 功能**：RCU 回调延迟批量执行，减少 CPU 唤醒，待机省电显著

---

## 八、社区仓库更新参考（10:45）

### 8.1 LFRon/android_kernel_oneplus_sm8550-Enhanced ★2
- **路线**：从 Linux v7.3-rc6 + qcom-next backport 到 8Gen2
- **有价值**：util_est 衰减、BFQ 精度提升、readahead EOF 优化、VFS RCU、khugepaged 竞态修复
- **启示**：上游 backport 路线可行

### 8.2 Pzqqt/android_kernel_xiaomi_marble ★470
- **ADIOS IO 调度器 v3.2.0**（自适应截止）
- **per-memcg 回收接口**
- **触控增强**（touch boost + 充电模式抗干扰 + 阻止 LPM）
- ⚠️ **MGLRU 被移除**（导致难以修复的崩溃）

### 8.3 seriaTvT/kernel_mt6893（4.14）
- **clone3 + P_PIDFD**（进程管理增强）
- **BPF JMP32 JIT**
- **MDP throttle**（显示背压）

### 8.4 可移植优先级更新
| 优先级 | 优化 | 来源 | 风险 |
|---|---|---|---|
| ⭐⭐⭐ | BFQ 精度提升 | LFRon | 低 |
| ⭐⭐⭐ | util_est 衰减 | LFRon | 低 |
| ⭐⭐⭐ | ADIOS IO 调度器 | Pzqqt | 低 |
| ⭐⭐ | readahead EOF | LFRon | 低 |
| ⭐⭐ | per-memcg 回收 | Pzqqt | 中 |
| ⭐⭐ | 触控增强 | Pzqqt | 低 |
| ⭐ | clone3/P_PIDFD | seriaTvT | 中 |
| ⚠️ | MGLRU | seriaTvT/LFRon | **高（Pzqqt 崩溃）** |
