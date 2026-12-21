# N2F / MT6983 ACK 6.12 移植：固定项目入口

更新：2026-12-17。本页是当前导航，不是刷写授权。顶部最新记录优先于下方历史阶段，不能再按“v数字最大”选镜像。

## 2026-12-17 14:10 接续：屏幕修正版链接与独立结构校验完成，刷新仍未实现

- 已按用户确认清理五项n2f残留，F:/n2f-cleanup-backup-20261217-132840保留完整逐文件校验备份；约12.27GiB WSL块释放，E盘仍约6.32GiB可用，未压缩VHD。其他项目/旧observer与hce不动。
- 复用原屏幕实验OUT增量编译，避免重复整树；关键旧产物保存在F盘early-screen-20261216-v1/pre-linkfix-screen-artifacts，旧candidate-01镜像和原v5冻结不改。screen-linkfix-build-v2.json为新核心收据，Image41228800B/SHA a908b538a1a282069529708ebdbadc6df5f929d98a875d3efc37acc90e44c65e；ET_DYN/ARM64链接参数门禁通过，整帧清背景/WC屏障/阶段日志已真正链接。
- 新F:/n2f-612-integration-20261209/early-screen-20261216-v1/candidate-02-linkfix/n2f-6.12-early-screen-linkfix-v2-boot.img，16567417B/SHA256 0b04e677861ddcbb2589da043d76d2669b9ae8f7f84d5f89569067f8d95e556f。同目录acceptance.json、independent-recheck.json均通过；13CPIO项/仅WDT、实际26CRC与完整manifest通过。
- 仅编译与离线结构/host测试；本批尚无新QEMU执行或手机证据。DSI/CMDQ刷新接管未实现，活动buffer/format/IOVA仍未闭环，不能称可见日志已完成，不能保证此包出字。不自动上机；下一步仍真实绘制执行证据与本机显示刷新链。

## 2026-12-17 用户纠偏：当前任务是第一屏Logo替换为可见日志，不是无屏诊断首测

- 用户明确：之前要求修复“第一屏不出字、Logo没有被log替换”。早间06/07关闭screen的诊断包没有完成该需求；退回内部链接/日志对照，不再默认安排06上机，也不以v5配置名称或QEMU心跳替代首屏输出验收。
- 源码已核实两个独立显示缺口：旧earlycon仅清当前字体行，不是整屏清Logo；没有DSI/CMDQ刷新实现。链接参数错误是前置阻塞，不是可视日志已完成的证明。手机是否曾执行绘字未知，不能把缺刷新直接写成已实机确证的唯一根因。
- 本次工作源`early-screen-20261216-v1/earlycon-n2fscreen.c`已补推定可见帧整屏清背景（4352×2520字节、其余帧不动）、WC写屏障、准入/映射/绘制统计阶段日志；两屏幕构建脚本去掉覆盖LDFLAGS并加ET_DYN/架构参数检查。真实ARM64对象实编exit0；实际C普通与ASan/UBSan各5,433,911检查通过，包含整帧/边界/其他帧不写。证据F盘该目录`lk-handoff-audit.json`的working_source_correction。
- 这只是工作源修正，尚未链接进新Image或生成新屏幕boot，未实现面板刷新。旧失败screen镜像和已修复核心逐SHA不变。活动buffer/格式/IOVA及交接后时钟/供电与命令模式刷新仍须闭环；不以RAM写入或host测试宣称手机屏幕出字。
- 后续主线：正确链接的屏幕版 → 真实绘制执行证据 → 活动扫描链/本机DSI刷新接管 → 首屏实显日志。当前无手机操作；未得到新的开始指令前不刷写。下方“首选06/下一硬件阶段06”是早间已被本节纠正的建议。

## 2026-12-17 早间离线收口（内部对照）：ARM64链接参数缺陷已修复

- 当前入口：`F:/n2f-612-integration-20261209/offline-reset-audit-20261217/linkfix-candidate-01/final-acceptance.json`；配套`independent-recheck.json`和`FINAL-SHA256SUMS`。活动核心入口`F:/n2f-612-integration-20261209/active-core-build.json`已指向独立linkfix输出，旧v5收据嵌入保留，不再作为可刷核心。
- 已确认软件缺陷：旧构建以`LDFLAGS_vmlinux=--threads=1`覆盖ARM64必需链接参数，得到ET_EXEC并缺正确KASLR重定位。修复为`LD=ld.lld --threads=1`，保留原v5配置逐字不变；实际vmlinux为ET_DYN，独立解码114545个RELR目标。原v5/屏幕/整合失败包保留，不原样重测；手机失败PC未取得，不称手机根因已实证。
- 首选最小板测候选：`n2f-6.12-reset-isolate-06-v5-linkfix-wdt-boot.img`，16,510,039 B，SHA256 `45cb9bde48ad0e7b0a8ee63999ecbed05eaf305fa69f2b3daff4326c829c0fbc`。零模块单变量对照07：16,385,412 B，SHA256 `504ac3edd3b18dab9002683e019500a85efda7afee3444eb423e017b140a5082`，两包均在上述目录。07不承诺手机上绕过固件WDT短窗口，不作为优先长时测试。
- 从最终boot提取Image/ramdisk实际执行ARM64，06/07均在QEMU virt明确KASLR enabled、进入PID1、写有效物理ramoops，末心跳98/97秒；再用旧失败v5完全同DT/ramdisk/命令行运行07至98秒，形成单变量对照。06在模拟环境phase52=-2，因为没有真实MT6983 WDT节点；不是WDT接管成功、手机稳定性或Android证据。
- 独立Android v4/newc/ELF/嵌入config/真实保存FDT/源重编逐字/完整manifest通过，06配对WDT实际模块与vmlinux 26 CRC逐项一致。未来核心构建新增ET_DYN/RELR/链接参数门禁，实际脚本正负回归：旧核exit65拒绝、修复核exit0放行。
- 本轮完全离线，无ADB/fastboot/重启/刷写。最近实机仍是12-17 00:29已恢复5.10.245-Corona/A槽并核原boot全SHA。新的06仅最小诊断包，无屏幕写入/USB/UFS/shell/Android/data挂载/自动重启；不是Android开机包，也不是保证出字包。完整vendor/核心模块群尚未随新链接核心重新验收，不能直接沿用旧23,153 CRC收据。
- 下一硬件阶段仅在用户明确开始后，按final-acceptance内future_phone_test_contract预检同设备/A槽/64MiB/候选及回退SHA，仅boot_a；核新日志、真实WDT绑定/继承状态/ping增长与至少90秒连续心跳，再恢复原boot采原始pstore。不换槽、不动其他分区/data。回退仍原67,108,864 B/SHA `1c51bc0387775c09fdb21c08d5e831ecb871af96dd2a2b2db949c760f35990e7`。

## 2026-12-10 21:43 复测批次：同一整合 v1 二次一屏重启，已回退并实核在线 SHA

- 用户报告第二次同包仍一屏重启后进FB，明确授权回刷原镜像及启动取日志。只恢复原 `boot_a`（发送/写入OKAY、exit0、1.740s），实核系统 `5.10.245-Corona`、A槽、`sys.boot_completed=1`、`su` uid0。在线原 `boot_a` 67,108,864B、SHA `1c51bc0387775c09fdb21c08d5e831ecb871af96dd2a2b2db949c760f35990e7` 与原备份一致。不换槽、不写其他分区、不清数据/日志。
- `bringup/p0/live-integrated-early-v1-repeat-20261210-2143/`：首次ADB连上、系统还没报开机完成时，已挂载pstore在shell/root下均为0条；DropBox `SYSTEM_LAST_KMSG` 无记录，`/proc/last_kmsg`不存在。保存的 dmesg 只对应恢复后5.10。两次同包均没有v1可归因启动日志，未证实LK交接、PID1、WDT、供应者及复位根因。保留两批证据，不原样第三测；后续从已有pstore实证基座做单变量留痕对照，不自动操作手机。

## 2026-12-10 21:41 前次操作：同一整合 v1 复测写入并发起启动

- 用户要求在FB直接刷然后开机。实核相同设备、A槽、bootloader fastboot、`boot_a` 64MiB及候选/回退全SHA；只刷下述整合v1的同一镜像，发送及写入OKAY、exit0、0.690s，随后的reboot请求OKAY。未确认是否执行到6.12/PID1，未收本轮日志，未自动回退；不换槽、不动其他分区/data。21:36的原系统及在线回退SHA是此次写入前的状态，不当作当前在线状态。

## 2026-12-10 21:36 前次实机停点：整合 v1 一屏重启，原 boot_a 回退并在线复核

- 用户21:28报告整合 v1 一屏重启后入FB，授权回退、启动和读日志。只恢复原 `boot_a`（发送/写入OKAY、exit0、2.049s），实核在线 `5.10.245-Corona`、A 槽、`sys.boot_completed=1`。21:36用户授予shell su后已验证uid0、在线原 `boot_a` 67,108,864B，全SHA `1c51bc0387775c09fdb21c08d5e831ecb871af96dd2a2b2db949c760f35990e7` 与完整备份一致。未换槽、未写其他分区、未清数据或日志。
- 证据 `bringup/p0/live-integrated-early-v1-20261210-2128/`：实际挂载的 pstore 普通shell和root均空，`/proc/last_kmsg` 不存在，DropBox `SYSTEM_LAST_KMSG` 无条目。保存的当前dmesg只来自已回退5.10。**无v1可归因日志，未知是否进入6.12/PID1、是否接管WDT；没有供应者或Android启动证据。** 新旧核心均含RAMOOPS/CONSOLE，不是已确认留存根因。保留该候选，不原样重刷；下轮用有实机日志的基座做单变量对照。

## 2026-12-10 21:23 历史操作：整合 v1 写入 `boot_a` 时未启动

- 用户要求在FB直接写入、不做开机校验。已核已知设备、A槽、bootloader fastboot、`boot_a` 64MiB、本地候选和回退的全SHA；未启动原安卓复核在线SHA。只写下述整合v1的 `boot_a`，发送与写入均 `OKAY`、exit0，总0.587s。未回读、未发重启、未换槽、未动其他分区或数据，仍停 fastboot；不能报新内核已运行。恢复用 `E:/新建文件夹/reference/n2f-usb-20261206/boot_a.img`。详细证据见12-10工作日志21:23。

## 2026-12-10 21:07 离线批次：首个整合板测候选已验收

- 新首测候选 `F:/n2f-612-integration-20261209/integrated-early-20261210-v1-b/n2f-6.12-integrated-early-v1-boot.img`，18,272,221 B，SHA256 `21a833bde6cbe42ab0d2b4223eaa9c564219b50d542d5fc6e3ea55f400e01fc3`。同目录 `acceptance.json`＋`independent-recheck.json` 均通过；boot v4/AOSP独立解包/8模块309 CRC/20 CPIO项。当前这是真实v5整合核心与早期供应者试验，**不是Android开机包**。
- `active-vendor-build.json` 最终严格整树 exit0 / 305最终KO、0缺符号；`n2f-integrated-abi-attempt-03.json` 复核109核心KO＋305 vendor KO共23,153 CRC，无重导出；旧三个互斥KO留磁盘但不在最终清单。旧5.10 normal 215名中109个直接文件名相同，不等于硬件覆盖。无OPLUS完整充电、实际MT6983 MDP及全板级Android验收。
- 候选先观测连续90秒验证过的继承WDT状态；若原WDT已启用要看到ping增长。运行DT核34项、再放行成组时钟/pinctrl/SPMI/PMIC/TI reset、检查5个绑定。无UFS host/充电栈/Android init/块访问/挂data，不起shell、不自动重启。AEE/MRDUMP不是这个候选的依赖，日志仍走pstore。未操作手机。
- 真机仅在用户明确开始后核设备、A槽及原boot_a全SHA与容量；不支持fastboot boot，实验仅boot_a后立即恢复取pstore。两份备份均67,108,864 B/SHA `1c51bc0387775c09fdb21c08d5e831ecb871af96dd2a2b2db949c760f35990e7`。不动其他分区，不换槽。后续再走UFS观测与真实Android启动，旧WDT-only仍保留为独立复位对照。

## 2026-12-10 21:00 历史接续

- N2F v5 配置 `acaba02356789329d0086c4244d8afa9c9b552443ca349c99e8c819bdd9da02d`、已验 Image `c6adc5d0a4eae5ea00f6e2256533967cabcb6ed364994a1e82c89dcc53a247b9`。宿主在新配置核心BTF阶段重启后，恢复既有成功配置及生成头、逐SHA核4产物，未冒称重链接。
- 20:58 严格整树 vendor exit0，308 项/308个最终KO，0未解析强引用。随后独立ABI审出9个同名导出（触摸TUI、GPU QoS、MDP两个API）；三组N2F选单一真实提供者后再复编。权威入口仍是 F:/n2f-612-integration-20261209/active-vendor-build.json；不能只凭严格构建成功就称模块可并载。
- 电量计硬件事实：真实N2F两路为 `oplus,bq27541-battery`，内部还有MT6375；已门控小米BMS/JEITA，缺真实后端不允许小米充电 policy probe，不假造电池属性。原厂OPLUS充电/Android配套尚未验收。MDP保留的MT6895对象不是本机MT6983驱动，不准入首测。
- 首个配对整合测试暂限定 WDT + 真实MT6983时钟、pinctrl、SPMI/PMIC、TI syscon reset；运行DT初核34属性/5绑定目标，90秒连续WDT验证后才加载供应者，不是Android包。须等实际 `n2f-integrated-abi-attempt-02.json` 和最终 `acceptance.json`，没有触手机、刷写、重启或访问/data。

## 2026-12-10 14:14 历史停点

- 主线继续原生完整6.12 core＋vendor＋N2F Android整合。v5核心已实编成功，Image 41228800B/SHA `8dc04f9a00e5775a7dfb86db655d41452830a4116bff3a7fdd8451f8ddab18c5`；配置SHA `07fd47dfe263f012f65d8b2d5424cfb6b0bde82d2898dbd88fe2aafc81a020e9`，本轮配置/Image/核心symvers均复核未变。
- 整树vendor已消除当前C编译诊断并推进到严格modpost，最新实际exit2：293项modules.order、0最终ko，剩60独立未解析符号/67引用。293不是可用模块数，不是vendor成功、ABI通过或Android可测。14:10接回perf_ioctl并编译核对V3消费者声明，消除23符号；14:13恢复已配置m的CQHCI core/crypto，消除3符号；核心配置未变。可选OTHER2回调尚无V3实现、MAGT仍未接回，不称完整性能接口可用。
- 已修条件后端/SMI头/MT6983端口绑定/相机平台变量及宏，并按原生BUILD.bazel恢复IOMMU真实provider，消除3个缺符号。不关闭类型/格式/modpost检查，不编空实现。剩余主要为N2F与xaga电池接口差异、FPSGO/perf/scheduler、TEE后端与固件匹配、IMG CMDQ/VCP及其他provider配置闭合。
- 权威收据 `F:/n2f-612-integration-20261209/active-vendor-build.json`；完整符号审计 `/home/administrator/n2f-612-native-20261209/out/n2f-device-config-v5/vendor-symbol-closure.json`（活动文件随每轮复编更新；13:41旧版本SHA仅见当日日志，不作为当前哈希）。构建已结束，无后台编译遗留；后续逐真实提供者与板级需求处理，不能仅为消符号启用错硬件。
- 无新boot/Android候选，未调用ADB/fastboot，无手机重启/刷写/数据修改。原D盘来源和冻结boot保持不动；详细单文件与构建接续见12-10当日日志。

## 2026-12-10 00:07 当前接续：原生Linux整套构建＋ADB只读补采

- 主线仍完整6.12核心＋vendor＋N2F Android适配，不回到孤立诊断滚动版本。F:/n2f-612-integration-20261209保存脚本/收据；原生构建在`/home/administrator/n2f-612-native-20261209/`，权威活动路径见F盘`active-core-build.json`。原始D盘来源/原common/旧冻结包保留。
- vendor65726条目/1301415547B及90软链已原生逐SHA核；v4保留Rust/BTF/CFI/TEE。原构建被用户取消；误自动续起F7lvNg已于00:12停止，保留对象，活动收据明确stopped，不再自动重启。**当前Image尚未最终编成、完整vendor尚未验收、MT6983平台未接齐，无Android刷机候选。** 不把启动任务或配置解析称编译通过。
- 用户已授权ADB＋su只读采集；不等于刷写/重启授权。F盘`live-readonly-20261210-000354/`保存运行FDT、配置、模块、DRM、启动链。新读boot_a67108864B完整SHA仍1c51bc…5990e7，在线和文件同时匹配旧回退；当前5.10.245-Corona/A/boot_completed1。pstore当时为空，无清理。
- 已有日志流程：诊断核一屏自动重启→用户手动fastboot→回刷原boot→原系统读console-ramoops-0。logo_a/logo_b/splash_odm真实存在，不代表实时渲染已可用。采集provider绑定部分超时、分区头混dd诊断待补，详见当日日志；没有新的6.12硬件成功证据。

## 2026-12-09 22:48 增量构建接续

- 前次核心构建已结束exit2：日志首错为生成kheaders_data.tar.xz找不到宿主cpio，不是MT6983驱动C错误。已验证ACK自带toybox cpio并加入fallback PATH，保持原配置和已编对象，任务`9YqdcU`正在增量续编`Image modules -j2`。
- `n2f-build-core.sh`已增加逐次日志归档`out/n2f-device-config-v4/core-build-attempts/`和preflight/running收据，当前状态以活动任务及新`core-build-result.json`为准。尚未编译完成、无新boot、无手机操作。

## 2026-12-09 22:08 前一接续：配置v4通过离线编译门禁，核心实编进行中

- 工作目录仍为`F:/n2f-612-integration-20261209/`；`n2f-configure.sh`输出改为`out/n2f-device-config-v4/`。补齐ACK bindgen/pahole/libclang环境，纠正v3中Rust/BTF因工具缺失被关闭；v4保留RUST/BTF/CFI/GENDWARFKSYMS。
- TEE按原厂配置显式设m；排除仅明确绑定外SoC的LPM/SWPM。v4实际解析exit0：4项已解释核心变化、3项已解释未满足请求（MUSB两项、NXP_P73一项）。`ready_for_core_compile=true`仅允许试编，不是ABI/设备就绪；boot打包仍阻断。
- `legacy-request-source-audit.json`归类397项：137在欧加完整源码找到声明，139旧核心/定制项待语义核，20外平台名称，12 root后置，89厂商板级未找到声明。声明匹配不是可编或可用；137项优先接现成OPLUS，不从零重写。
- `n2f-build-core.sh`已实际启动`Image modules -j2`，单构建锁。修复宿主elfutils头文件/库后，日志已越过gendwarfksyms和Rust/bindgen进入核心C编译；22:08仍运行，未确认Image完成。查看`core-build.log`和当前任务，勿把前一次失败的`core-build-result.json`当当前重试最终结果。未编完整vendor、未接齐MT6983平台、未打boot、无手机操作。

## 2026-12-09 21:10 前一接续：完整参考源码已就位，整套vendor配置已实际解析

- 用户提供原始源码目录`D:/6.12/xaga-6.12-kernel-main`、`D:/6.12/android_vendor_mediatek_kernel_modules_mt6895-oneplus-mt6895_b_16.0_ace_race`、`D:/6.12/xaga-qemu-xaga`。只读保留，工作脚本/输出在`F:/n2f-612-integration-20261209/`，原ACK/common和冻结boot未改、无手机操作。
- `local-source-verification.json`：欧加vendor37236文件逐blob完全匹配22c13a90e9b255cb01683f7535a9c67c646ae9a0；QEMU11344受控blob匹配44555b758834330f386543f785499f369355cf43，15子模块未展开，未编译运行。xaga66359已索引路径无缺失；相对f23cb5e5a57332f4610332e99ea36a634826676a有7变更/3额外文件，相对旧499570b有58变更且增加路径，按本地manifest固定，不冒称原提交。未运行参考刷写/分区脚本。
- `n2f-vendor-config.py`/`n2f-configure.sh`真实执行ACK gki_defconfig及完整vendor olddefconfig，输出`out/n2f-device-config-v3/`。修复错误要求vendor根Kconfig（真实入口Kconfig.ext）及AOSP bison数据/M4环境；手机保存config仅GKI、不能单独代表vendor。补固定原厂7ed9d584的mgk_64_k510_defconfig与oplus6983.config，生成551厂商请求、51别名映射、397旧enabled未映射。原厂多平台请求不是本机最终模块白名单。
- `resolved-config-audit.json`：配置解析完成但门禁不通过，核心MEMORY n→y、IIO_KFIFO_BUF/IIO_TRIGGERED_BUFFER n→m共3变化；15请求落空包含旧TEE与外平台LPM/SWPM。DRM/SMI/IOMMU/CMDQ/SCPSYS/UFS解析为m，但MT6983配置开启不等于平台文件/Makefile构建完整。xaga专用USB/PHY未启用，原vendor USB目录的构建入口仍须处理。
- **当前不是整核/vendor编译通过，更没有新Android测试包。下一项是整套配置/构建差异闭合：审核3核心变化和397未映射项，筛除外平台并接已有MT6983表与N2F板级差异，再匹配核心+vendor实编和ABI/供应者验收。** 不再以逐个小模块试编为主线；旧诊断首测顺序保持不变。

## 2026-12-09 17:44 前一离线结果：显示门时钟与TOP父时钟子阶段

- 新接续入口：`bringup/p0/reuse-integration-20261209-v1/display-clock-acceptance.txt`；构建/独立收据在`display-clocks-attempt-2/`及`display-top-attempt-1/`。本阶段未改变下面诊断镜像和首测顺序，没有手机操作。
- 新MM模块44784B/SHA`9da59f5762d2d821f2558dfeb5df45647e048a871df3dc5939cd027ac5bbd86a`：100原厂门表/三静态DT节点/150clock引用核对；20CRC；实际C普通和ASan/UBSan各3484断言通过。
- 新TOP模块71240B/SHA`aecfbfdb29dcdd64f26db99c8afcd634717a7730d585e169601f141188a3ecb8`：3mux/12factor/MMPLL硬件投票bit3；36CRC；实际C普通和ASan/UBSan各40断言及bit1负对照通过。新TOP替换旧同名子集，不并载，旧UFS包未改。
- 两新模块加三基础provider成组99CRC通过；全程单job/common干净。测试为host桩，不是硬件；均未入boot，**显示域/runtime-PM、SMI/IOMMU/CMDQ/MMQoS、N2F panel/OPLUS ABI仍未完成**。下一离线先接电源域与时钟依赖，再成组供应者，不能称Android启动包就绪。

## 2026-12-09 15:50 前一阶段：复用清单、三个显示基础模块、单变量USB候选

- 新入口：`bringup/p0/reuse-integration-20261209-v1/offline-acceptance.txt`，机器收据`reuse-matrix.json`、`independent-acceptance.json`。源码审计完成；完整显示/Android整合**仍未完成**，不可把下一项诊断测试当作Android测试。
- 固定xaga499570b：311文件/20,775,825B经Git blob/SHA验证。已确认MT6983 DRM、SMI、display/MDP IOMMU、MIPI实现；GCE中MT6895与MT6983共用`gce_plat_v5`。10类复用差异清单按真实源码/compatible/构建/旧固件接口，不按文件名统计覆盖率。
- 保存base+dtbo index2（22021、与保存的bootconfig相符）静态合并1866节点；宽依赖图196节点/712边，修正厂商互连cells后0已声明属性解析缺口。这不是live DT，也不是最小显示闭包或所有驱动已就绪。
- `display-foundation-*-attempt-2`的`mtk_sync`、`mtk_panel_ext`、`mtk_disp_notify`实编/ABI/BTF通过，共43导入CRC。C/H原样继承；panel_ext补CMDQ-enabled类型布局，后续消费者须同配。三者**未打入诊断包**；完整display clocks/domains、SMI/IOMMU/CMDQ/MMQoS、N2F panel/OPLUS UAPI仍待整合。
- 新USB候选：`usb-readback-candidate-01/n2f-6.12-diag-usb-readback-v1-boot.img` **18,567,457B / SHA256 `9edd3b58952ca0a2847a0f282cfd7624d11a64a2707043347950f8ffff621e89`**。独立CPIO比较确认相对旧bcf20df3仅`modules/phy-mtk-xsphy.ko`改变；core/PID1/其余模块工具不变。新PHY加device-mode-after四寄存器只读快照，不增加MMIO写；普通/ASan各38场景和旧负对照通过，实编26CRC。
- 新包7模块316CRC、独立boot/newc/ELF、WDT/USB PID1冻结源重编逐字通过；WDT36/监督26/PID1111普通/ASan+UBSan重跑通过。完整回退boot仍67,108,864B/SHA1c51bc…5990e7。原common干净、旧冻结包不改、无新增手机操作。
- **当前仅到诊断受控测试的离线门槛。首测仍下方WDT-only fa625f…09c9f，用户明确开始后做实时设备/槽/原boot校验，收≥90秒心跳和ping增长、回退，再决定是否测新USB。** 新USB不是默认首测，不是显示/Android启动包。

## 2026-12-09 路线重评：优先继承成熟6.12实现，不从零重做

- 用户以跨高通/MTK的5.10通用内核质疑重复移植，方向成立：同一兼容KMI范围内可共享GKI核心，由各机自己的DT和vendor模块承担硬件差异；不能仅凭SoC名称不同否定Image或源码复用。bai酷安原帖/原包未取得，不能把多机型支持描述升级为已独立证明同一Image哈希。
- 我们与xaga成功方案同用ACK `67fe3c9df146f5752b3cd5c69c8e0460221a8018` / 6.12.58。源码基线相同不等于二进制相同：工具链、配置、trim及模块集合不同。5.10→6.12没有跨分支KMI保证，现有5.10 ko不能靠改vermagic/关闭CRC当作6.12驱动；需要目标6.12的配套适配与重编。
- 新核固定xaga提交`499570b05bedcdfa3156cc90801ed96e4a7a91c2`的实际`kernel/kernel_device_modules-6.12/drivers/gpu/drm/mediatek/mediatek_v2/mtk_drm_drv.c`：3365行有`mt6983_mtk_ddp_main`，7636行有`mt6983_mmsys_driver_data`，13928–13929行有`mediatek,mt6983-disp`→该data；同时包含MT6983 DSI/OVL/RDMA/DSC等组件匹配。**现成6.12树已有MT6983显示代码，当前诊断Image没有显示栈不等于必须从零写显示驱动。** 这尚不是本机完整构建、依赖闭包、probe或刷新成功。
- 本地完整Git文件索引同固定提交仅有6条路径名含mt6983，均为camera文件；实际显示支持位于通用文件，说明此前文件名盘点不能当覆盖率。`clk-mt6983.c`、`pinctrl-mt6983.c`、`mtk-scpsys-mt6983.c`、`gpufreq_mt6983.c`未在该索引找到；clock Makefile124–134行MT6983规则为注释，pinctrl76–77行仅条件接线，不能改成使用MT6895硬件表。GPU公共Mali框架可评估继承，平台供电/频表/固件和用户态ABI仍须单独核对。
- 工程主线调整为：**成熟6.12厂商模块框架/已修补实现＋已有MT6983平台表和离线成果＋N2 Flip板级/旧固件适配**。先按实际compatible、硬件表、固件ABI和构建规则做差异清单，再补缺；不全量改芯片名、不无依据另起纯主线树，不以模块数量给完成率或承诺只改几行。
- 诊断支线只承担稳定运行与真实日志/输入输出；离线Android/显示源码整合不必等待USB或完整可视recovery完成。下一硬件试验仍是用户明确开始后WDT-only、至少90秒心跳，再据结果安排USB/UFS；显示完整UI不是所有后续工作的硬门槛。本次未操作手机、未重编内核、未修改冻结产物。
- 参考：[固定显示源码](https://github.com/BkaNeko/xaga-6.12-kernel/blob/499570b05bedcdfa3156cc90801ed96e4a7a91c2/kernel/kernel_device_modules-6.12/drivers/gpu/drm/mediatek/mediatek_v2/mtk_drm_drv.c#L7636)、[固定作者运行记录](https://github.com/BkaNeko/xaga-6.12-kernel/blob/499570b05bedcdfa3156cc90801ed96e4a7a91c2/kernel/xaga/docs/17-gki-rebuild.md)、[官方KMI范围](https://source.android.com/docs/core/architecture/kernel/stable-kmi)。纯上游6.12已有Binder/fscrypt，旧评估“天然没有这些所以绝不可能Android”的论证作废；纯主线仍不自动提供原厂vendor/固件兼容。

**09:06最新阶段结论（覆盖下方冻结离线表述）：上一轮diag-base bd767cc2..已实测，保存原始日志`bringup/p0/live-diag-base-20261209-0643/console-ramoops-0`70240B/SHA`23e1b5c2b096a1febcbe62faf441d8f981744d6a96bbc27111356ab64378b521`，6.12进入新PID1、phase0..50 rc0，心跳至25.085117s，未覆盖90秒，停止/复位原因未知。原boot已回写boot_a成功；用户转述在线5.10.245-Corona/A槽/boot_completed=1，su不可用、恢复后完整在线boot SHA未核。新见prjname22021、dtbo_idx2与ATAG found=3。随后离线完成WDT-only和WDT+USB两个候选的真实构建、C/ASan/UBSan测试、ABI与独立镜像/源码重编复核；**没有新增手机操作**。首选下一轮仅测WDT-only，之后按结果决定USB，不直接测大包。USB真实枚举/收发/shell、屏幕刷新、UFS与Android仍未验收。完整收口见`bringup/p0/diag-observability-20261209-v2/offline-acceptance-20261209-v2.txt`，未来设备门槛仍以同目录`future-test-contract.json`为准。**

## 09:06 最新离线验收：WDT-only与USB候选已冻结

- WDT-only：`bringup/p0/diag-observability-20261209-v2/wdt-candidate-01/n2f-6.12-diag-v2-wdt-boot.img`，18,431,167 B，SHA-256 `fa625f428d82a4c690583a99541ed17a928cb1887c76812928b927830b209c9f`。同参考 Image、空 cmdline、只含1个`mtk_wdt.ko`；看门狗仅接管固件遗留的已启用实例，不打开`/dev/watchdog`，未宣称是复位根因。
- USB后续候选：`usb-candidate-01/n2f-6.12-diag-v2-usb-boot.img`，18,567,421 B，SHA-256 `bcf20df3e3ee5a3b401c18371df7f76d213dbab842b425d3d9642ab16ea7f5f6`。与WDT-only使用同内核，包含6个USB链模块；USB子进程只在WDT状态门槛后异步运行，父PID1保持心跳。独立收据不等于硬件USB枚举/终端成功。
- 两个镜像验收均`passed=true`，独立解析boot/ramdisk并独立重编PID1逐字节匹配CPIO init；WDT 36例、监督器26例、原PID1 111项普通/ASan+UBSan回归通过。USB helper另21例普通/ASan+UBSan过；屏幕renderer 1002检查/6场景、元数据2063检查/13场景均普通/ASan+UBSan通过。旧USB probe复用成功状态缺陷已修复且独立复验。
- 屏幕工具只有严格fbdev用户态渲染接口及原值metadata；当前Image无FB/DRM fbdev与MT6983活动显示/命令模式刷新驱动，不能出字承诺。USB电脑端脚本尚只做模拟测试，需显式指定真实端口；不得把模拟nonce当实机证据。
- **下次设备测试顺序：仅在用户明确开始后先测WDT-only；预检设备/槽/boot容量/原boot哈希，限定boot_a并保留回退；采原始WDT、绑定、ping增长和至少90秒心跳，然后恢复原boot收pstore。根据结果再决定USB候选。**不改data/其他分区，不换槽、不自动重启。屏幕/UFS/Android单独排验。
- 完整哈希/边界/下一次记录字段见`bringup/p0/diag-observability-20261209-v2/offline-acceptance-20261209-v2.txt`；步骤合同见`future-test-contract.json`。本轮手机未连接、未查询、未刷写。

## 30 秒结论

- **已证实**：本机曾启动 ACK 6.12.58 并进入自定义 PID1，重启回原系统后取得留存日志。
- **从未证实**：USB 主机枚举、USB 实时日志或 shell。用户明确纠正：之前都是停第一屏后重启，再进系统读报错与日志；软件绑定不算 USB 跑通。
- **v8 已测两次，但没有取得对应运行日志。** 不能再沿用“v8 未上机／准备首测”的旧口径，也不能把旧 stage0 转存当 v8 结果。
- 当前推进顺序：**最小启动对照 → 可归因的日志 → 一条真实输出／输入通道 → 再接回 UFS → Android**。保留 ACK 和全部 UFS 成果，不另起纯上游重做，不原样刷第三次 v8。
- 手机已断开，本轮只离线。未查询、连接、重启、刷写或更改手机数据。

## 最新离线产物：独立诊断基座

目录：`bringup/p0/diag-base-20261209-v1/`。总收口入口为`batch-receipt.json`，人读验收为`离线验收-20261209.txt`，完整归档为`bringup/p0/n2f-diag-offline-20261209-v1.zip`（大小/SHA/成员验收见`archive-receipt.json`）。

| 项目 | 当前结果 |
|---|---|
| 实验 boot | `candidate-01/n2f-6.12-diag-base-v1-boot.img`，18,417,817 B |
| SHA256 | `bd767cc2153df0f86ca1985eb156348a34a52038e52ef23c746dcf4186085f5b` |
| 内核 | 与有日志的 stage0 v6 裸 Image、gzip kernel 逐字相同；不是 v7/v8 新 core |
| 布局 | boot v4 / 1584 B header / 4096页 / 空cmdline / legacy LZ4 ramdisk / 无签名 |
| 模块 | 新 generic ramdisk **0 个 .ko**，PID1 不启动 UFS、USB 或其他模块加载 |
| 用户态 | 新静态 PID1、捕获的静态 BusyBox、本地源码实编静态 Toybox、只读显示元数据工具 |
| 输出 | 阶段码、单调时钟心跳、kmsg、可用时的pmsg、限额/run内存日志；都不等于实机已留存 |
| 交互 | 内置只读诊断命令；只有明确输入`shell`才启动BusyBox子进程，PID1继续心跳并回收子进程 |
| 验证 | `candidate-01/acceptance.json`：105项实际C桩测试普通/ASan+UBSan各过，静态ARM64链接与AOSP独立解包通过 |
| 独立最终复验 | `diag-independent-20261209-v1/candidate-01/image-receipt.json`：独立解析boot/29项CPIO/5个静态ELF、重编init/guard逐字节相同 |
| 真实电脑端终端 | `diag-independent-20261209-v1/candidate-01/pty-result.json`：最终源ed2f..真实PTY输入、背压、32KiB完整收发、断开均过；不是手机USB或ARM64运行 |

**这个包不是能操作的 recovery，也不承诺屏幕、USB或稳定90秒已可用。** 它不含USB驱动/配置，所以不能期待刷入后自行出现USB端口；不含显示写入，所以保留第一屏不能判定PID1死活。新基座未加入WDT接管或regulator参数，旧短时复位原因仍未知。

自动流程只挂proc/sysfs/tmpfs/pstore，不创建或读取块设备，不挂data，不exec原Android init，不自动重启。原vendor ramdisk包含modprobe helper，因此新generic覆盖`/system/bin/modprobe`为静态exit126 guard，并在proc可用后清空/复核kernel.modprobe。最后实际合并结果仍需实机证据。BusyBox显式shell是root工具，**不是只读沙箱**；本轮未实际执行ARM64工具。

## 先读这些证据

| 优先级 | 入口 | 用途 |
|---|---|---|
| 1 | 本页＋`01-模块状态与安卓启动路线.md`顶部 | 当前顺序与边界 |
| 2 | `bringup/p0/diag-base-20261209-v1/candidate-01/acceptance.json` | 新boot/静态PID1/工具SHA、真实编译、测试、CPIO、回退备份 |
| 2a | `bringup/p0/diag-independent-20261209-v1/candidate-01/image-receipt.json` | 最终boot/CPIO/静态ELF独立复验与最终源PTY |
| 3 | `bringup/p0/diag-base-20261209-v1/future-test-contract.json` | 未来受控实验门槛、阶段码、要收的日志、无USB/屏幕预期；不自动执行 |
| 3a | `bringup/p0/diag-base-20261209-v1/analyze-log.py` | 只读已保存日志，判新旧协议/第一失败阶段/心跳跨度；不取设备日志、不猜复位时间 |
| 4 | `bringup/p0/diag-baseline-20261209-v1/baseline.json` | v6的真实镜像/内核/ramdisk/pstore对应关系；DT选择仍未唯一确定 |
| 5 | `bringup/p0/diag-fb-20261209-v1/contract.json` | LK framebuffer继承的已知/未知、只读提取器、原厂源码 |
| 6 | `bringup/p0/diag-fb-20261209-v1/open-flags-audit.json` | 旧v7/v8 PID1的ARM64文件打开标志缺陷，非无日志根因结论 |
| 7 | `bringup/p0/diag-usb-20261209-v1/usb-minimal-contract.json` | 从未枚举的USB现状、最小链、独立PHY设备模式补丁 |
| 8 | `../.workbuddy/memory/2026-12-09.md`；12-08末段 | 当日进展，以及v8两次实测/回退/无日志的历史 |

路径相对`E:/新建文件夹/n2f-6.12-lab/`；p0是`bringup/p0/`，不要误拼到工作区根目录。

## 屏幕结论：有保留区，不等于能直接画字

- v6日志有`mblock-14-framebuffer`，范围`0xfd5ff000..0xffffefff`，44,040,192 B。**不是活动framebuffer起点的证明**。
- 原厂`/chosen/atag,videolfb`按native小端结构读取：fb_base u64@0、islcmfound u32@8、fps u32@12、vram u32@16、lcmname@20。与标准DT的big-endian cells不同。
- fb_base在原厂是物理RAM输入；后续dma_map_sg可能得到另一IOVA。活动地址、尺寸、stride、像素格式、偏移、IOMMU所有权仍未取得本机运行快照。
- 内屏源码是命令模式；原厂刷新还经DRM/CMDQ/DSI_START。保留logo可能是面板GRAM，**不能承诺改DRAM就会实时刷新**。
- 当前参考config未开FB/VT/simpledrm/DEVMEM。不猜地址，不用devmem写保留区。已产出只读元数据提取器，不等于显示驱动完成。

## USB与旧PID1的新发现

- 旧ACM init只O_WRONLY打开ttyGS并转发kmsg，没有读命令或shell；两个MAC的保存日志都没有attach/主机枚举。
- PHY内RG_VBUSVALID/AVALID有软件设置路径，位为1也不是物理VBUS测量；不要将不同层次的状态混用。
- 独立USB前端修版在真实资源上电后、MAC reset前调用`phy_set_mode(..., PHY_MODE_USB_DEVICE)`，失败走清理。**03:01已完成实际DDK编译exit0**：`diag-usb-20261209-v1/candidate-abi/mtu3-n2f-device-log.ko`157,168 B，SHA `3b106b06cb3005fc241c8b6715350d7b4b357c44cbc6ed0a62eb602644361d4f`，107导入CRC通过；真实enum/六资源helper/probe/PHY回调49场景普通和ASan通过，旧前端负对照失败。权威`diag-usb-20261209-v1/batch-receipt.json`。它仍是未上机的单变量候选，不混入本基座，不宣称修好枚举。
- 旧v7/v8 PID1的`0x90000`在ARM64实际是CLOEXEC|DIRECT而非DIRECTORY；`0xa0000`是CLOEXEC|LARGEFILE而非NOFOLLOW。目录打开可能先返回EINVAL。新PID1直接从固定ARM64 UAPI生成常量；旧冻结源码/镜像不改。此问题发生在PID1内部，不能解释为已定位无pstore根因。

## 手机状态与不变边界

- 设备为OPPO Find N2 Flip / OP5605 / MT6983。历史在线`prjname=22021`；22823不能代替实际DTBO选择。
- 12-08第二次v8之后，原boot已回写，在线原5.10.245-Corona/A槽/boot_completed=1有记录；第二次su不可用，未再次在线核boot_a SHA。此前第一次回退已在线匹配。**这是最后保存记录，不是本轮实时查询。**
- 原boot备份：`../reference/n2f-usb-20261206/boot_a.img`，67,108,864 B；SHA256 `1c51bc0387775c09fdb21c08d5e831ecb871af96dd2a2b2db949c760f35990e7`。
- bootloader已解锁；locked/green是历史伪装属性。不要重新解锁/回锁。
- 已实测`fastboot boot`不支持；DSU不是内核加载/回退机制。未来设备操作须用户明确开始，当前离线授权不等于刷写授权。
- 不换槽，不动vendor_boot/dtbo/vbmeta/init_boot/userdata/metadata，不自动mount/fsck/format/resize data。

## 构建基座与历史成果

- WSL Ubuntu-24.04：`/home/administrator/wb-n2f-6.12-20261206`；ACK `android16-6.12-2025-12_r1`，commit `67fe3c9df146f5752b3cd5c69c8e0460221a8018`。
- 参考Image：`ack-r1-local-build-03/reference-only/Image`，41,167,360 B，SHA `f7042d5f7898b3222d84a69e168897ffd0f47d25d206ca2eecdf1da53e5e69cb`。
- v6：`p0/iso-boot-offline-ufs-stage0-v6/`及`p0/live-ufs-stage0-20261207-2123/pstore.txt`。原init有9/10加载与nanosleep错误，不复用；新基座不是原v6逐字复制。
- UFS v8冻结：`p0/n2f-ufs-v8-batch-receipt.json`、`p0/n2f-v8-independent-recheck-with-archive-v1.json`，boot SHA `00f044431a7e3a15afcb0c209b68e9020cb6119292dd1720bc69dfdbad20378f`。离线通过不等于硬件成功；后续已实测无对应日志。
- UFS v7/HCE/MT6319/MT6363/域2/时钟reset等成果保留，详见01路线文档及12-07/08日志，不重复开发或覆盖冻结包。
- USB旧v11两组实机日志、v12/v13单变量候选、Type-C扩展及extcon修版均为历史排障材料。**不再默认首测v13**；旧目录中的候选建议不能覆盖本页。
- xaga、hzy、Pad3、Evergo参考固定证据仍在`reference-route-review-20261207.json`与`p0/post-reference-review-20261208-v1/review.json`，不照搬覆盖userdata/双槽/vbmeta/扩容流程。

## 下一轮接续

先核本轮最终离线收口记录和独立验收，不能只看boot文件存在。无手机时可继续针对源码与日志缺口工作；有手机并获用户明确开始后，才按future-test-contract建立可归因的启动日志对照。运行后必须区分：内核执行、PID1存活、日志保留、USB枚举、实际收发、屏幕刷新、UFS、Android——每项各自验收，不用模块数量或测试数量给整机百分比。
