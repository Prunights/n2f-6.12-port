# N2F / MT6983：模块价值、当前状态与 Android 启动路线

## 2026-12-17 当前优先：先验证链接修复核心，旧v5整合验收不得直接外推

- 旧v5构建覆盖ARM64链接参数，KASLR/重定位软件缺陷已在QEMU复现；保持原配置只恢复链接参数后，实际ARM64进入PID1并写ramoops，单变量同DT对照通过。详情、完整哈希和新06/07候选见[当前入口](00-项目入口与接续.md)顶部，权威收据为F盘`offline-reset-audit-20261217/linkfix-candidate-01/final-acceptance.json`。
- 当前仅新最小诊断包完成独立结构/配对WDT 26 CRC/实际ARM64运行验收。完整core/vendor模块群未随新核心重新验收；旧305 KO/23,153 CRC只属于旧核心，不冒充新整合包通过。
- 本轮不操作手机；手机WDT、日志重启保留、USB、屏幕、UFS、Android仍各自待实机验收。新06没有Android init和显示刷新，不承诺进桌面或出字。先验证真实日志/WDT，再恢复已有供应者、UFS及Android主线，不从零重做。

## 2026-12-10 21:07 历史整合批次

整树严格编译和配对 ABI 已通过，冻结了**首个整合早期供应者板测**。入口见 [00-项目入口与接续.md](00-项目入口与接续.md) 顶部。不是安卓开机包，不以305个vendor模块或23,153条CRC替代板级验收；试验只到继承WDT、时钟、pinctrl/EINT、SPMI/PMIC和reset。UFS链、显示、OPLUS充电、Android与现有数据兼容仍待分别验证。未执行设备操作。

## 2026-12-10 00:07 历史主线状态

- 实际源码/完整配置已就绪，转WSL原生独立工作区，保持-j2。00:12已停止误自动续起的构建以遵守之前取消，保留对象、不再自动重启；尚未完成本轮Image、完整vendor及严格ABI验收，无Android测试包。权威活动入口`F:/n2f-612-integration-20261209/active-core-build.json`，不沿用已中断任务的running收据。
- 用户允许ADB＋su只读补采，已取得运行FDT439581B、DRM双DSI和真实UFS/SCPSYS绑定等；原boot在线完整SHA和新读回均匹配旧备份。未重启/刷写/挂载。采集细节和局限见00顶部、12-10日志。
- 首个整合候选以匹配核心/vendor、基本加载依赖、N2F启动布局、日志和回退条件为门槛，不要求所有外设先实测通过；编译成功与Android开机分验，不能保证第一次进桌面。

## 2026-12-09 22:08 主线接续：整套核心实际编译已运行，尚未完成

- 配置v4修复bindgen/pahole/libclang环境，保留Rust/BTF/CFI，显式TEE=m。4项核心变化有源码原因，未满足厂商请求由15降至3；编译许可与boot许可分开，未取消板级/ABI门禁。
- `F:/n2f-612-integration-20261209/n2f-build-core.sh`正在j2构建ACK Image和核心模块，修好宿主dwarf.h接线后已越过gendwarfksyms、Rust/bindgen，进入C编译。尚无完成结论；不是完整vendor已构建，仍需MT6983/N2F平台接回和严格链接。
- 397旧请求全源检索：137在欧加现成源找到声明，139旧核心/定制待语义核，20其他平台名称待筛，12 root后置，89厂商板级声明未命中；详见`legacy-request-source-audit.json`。137仅源码声明证据，不是可用驱动数。
- 原始源码/冻结包/手机不动。源码、脚本、收据位置和下一步见00顶部。

## 2026-12-09 21:10 前一主线接续：完整vendor配置解析，不再逐小模块推进

- 详见00顶部；用户三份源码已在`D:/6.12/`就位，逐文件版本校验及工作输出在`F:/n2f-612-integration-20261209/`。欧加vendor和QEMU受控blob匹配既有固定版本；xaga为带新增改动的本地完整快照，manifest固定，不误标旧499570b。原始下载目录未改。
- 新`n2f-configure.sh`已实跑ACK参考配置和完整vendor olddefconfig。原厂mgk_64_k510_defconfig＋oplus6983.config提取551厂商请求；手机保存kernel-config.gz仅GKI不够，已纠正。DRM/SMI/IOMMU/CMDQ/SCPSYS/UFS均解析开启，xaga专用USB不启用。
- `out/n2f-device-config-v3/resolved-config-audit.json`仍ready_for_build=false：3核心变化（MEMORY、IIO两buffer），15请求不满足；另397旧enabled未映射、原厂多平台选择需筛选。配置存在不等于MT6983实现/构建接线齐全。下一步闭合这些配置与平台/板级实现，继承完整构建流程实编，而不是继续孤立小模块作为主线。
- 本轮未构建新Image或KO，未打新boot、未操作手机。旧显示/诊断/UFS验收原样保留；硬件与Android状态无新增成功证据。

## 2026-12-09 17:44 显示时钟子阶段（覆盖下方相应旧状态）

- 入口`bringup/p0/reuse-integration-20261209-v1/display-clock-acceptance.txt`。新MM三bank100门表及新TOP 3mux/12factor/MMPLL投票bit3已实编，20+36CRC；配三基础provider成组99CRC通过。模块完整哈希、测试源及独立收据见入口，所有新显示模块仍未入boot。
- MM实际C主机普通/ASan+UBSan各3484断言，TOP投票各40断言、错误bit1负对照通过。100表项/150静态DT clock引用及新增父名称闭合已核；不等于所有DT时钟/真实CCF/PM/硬件闭合。新TOP只能替换旧TOP子集，旧UFS包未改。
- 下一离线缺口：真实显示电源域与时钟依赖、SCPSYS单一provider替换合同，然后成组SMI/IOMMU/CMDQ/MMQoS和DRM/panel/旧OPLUS ABI。诊断首测仍WDT-only，未新增手机操作、未完成Android。

## 2026-12-09 15:50 前一阶段执行结果

- 复用清单已完成：`bringup/p0/reuse-integration-20261209-v1/reuse-matrix.json`，10类组件，固定311文件/20,775,825B逐Git blob/SHA核验。MT6983 DRM/SMI/IOMMU/MIPI已有实现，MT6895与MT6983 GCE共用v5平台数据；时钟/域/事件表/面板/旧用户态ABI按N2F补差异。
- 首批显示基础provider实际构建成功：`display-foundation-{mtk_sync,mtk_panel_ext,mtk_disp_notify}-attempt-2`共43CRC/BTF通过，C/H原样继承，panel_ext以CMDQ-enabled头布局构建。它们不是完整显示驱动，未入诊断镜像；本项整合任务保留进行中。
- 下一离线显示依赖顺序：MT6983 display/MMINFRA clocks与真实域 → SMI/IOMMU/CMDQ事件表 → MMQoS/旧固件契约 → DRM/MIPI/选定N2F面板与OPLUS UAPI。既有UFS域2/USB时钟子集不冒充完整显示供应者，不混载占同一provider的两个实现。
- 新单变量USB诊断镜像18,567,457B/SHA`9edd3b58952ca0a2847a0f282cfd7624d11a64a2707043347950f8ffff621e89`，路径`reuse-integration-20261209-v1/usb-readback-candidate-01/n2f-6.12-diag-usb-readback-v1-boot.img`。相比旧USB CPIO仅PHY模块不同，增加device-mode-after只读快照，core/PID1不变；7模块316CRC、独立结构解析/冻结源重编通过。
- 独立验收`independent-acceptance.json`、人读`offline-acceptance.txt`。达到的是诊断测试离线门槛，仍先原WDT-only ≥90秒心跳后回退，再按证据选新USB；稳定性、USB实际往返、显示、UFS、Android没有新增实机验收。原核心和旧冻结包不改，没有手机命令。

## 2026-12-09 路线重评补充（优先于历史工作量判断）

**不从零重做；以成熟6.12实现为主基座，补MT6983/N2 Flip差异。** 同KMI的5.10跨SoC GKI通用性成立，但不等于5.10 ko可直接随6.12运行，也不等于其他机型的整套boot/DT/vendor镜像通用。

- 我们与xaga选用同一ACK6.12.58提交`67fe3c9d…`，现有构建/引导/PID1和MT6983模块成果保留。先核已有驱动源码、兼容项、构建入口与真实板级接口，不默认所有模块重写，不按96/215同名文件统计估覆盖率。
- 固定xaga`499570b…`实际显示源`kernel/kernel_device_modules-6.12/drivers/gpu/drm/mediatek/mediatek_v2/mtk_drm_drv.c`已有`mt6983_mtk_ddp_main`(3365)、`mt6983_mmsys_driver_data`(7636)、`mediatek,mt6983-disp`绑定(13928–13929)及DSI/OVL/RDMA/DSC组件匹配。优先审查这一现成MT6983路径与n2f旧DT/命令面板；没有新增构建或上机证明，不能称刷新已可用。
- 同固定文件索引缺少MT6983命名的clock/pinctrl/scpsys/gpufreq平台实现；clock Makefile124–134行MT6983规则被注释。现有MT6983平台表仍必要，不能替换成MT6895表。已有公共Mali框架可复用与GPU完整工作是两种结论。
- 诊断只做到稳定运行及真实通道，不将完整屏幕终端/recovery当Android所有离线整合的前置条件。下一设备试验仍先WDT-only，按原合同≥90秒心跳，再判USB/UFS；本轮不触设备、不动冻结包。
- 旧纯主线评估中“无Binder/fscrypt”等绝对断言已纠正；纯Linux和ACK两类来源仍需区分，官方兼容性认证范围不等于工程可移植性的上限。完整重评证据入口见00顶部和12-09日志。

## 当前路线覆盖说明（2026-12-09，优先于下方历史阶段建议）

**当前优先建立最小启动/日志与真实输出通道，不继续把UFS作为唯一下一步。** 用户已批准离线连续推进并断开手机；本轮不查询、不重启、不刷写。

- v8已经两次试验，但没有取得对应日志；最后有可归因日志的对照是stage0 v6，不是v7。旧v11 USB只见软件绑定，从未主机枚举，历史过程是停第一屏后重启再回原系统读日志。下方“v8未上机／可以准备首测”和更早“先测v13”均已过时。
- 新诊断基座`bringup/p0/diag-base-20261209-v1/candidate-01/`18,417,817 B/SHA `bd767cc2153df0f86ca1985eb156348a34a52038e52ef23c746dcf4186085f5b` **已于本轮实测**：保存`live-diag-base-20261209-0643/console-ramoops-0`70240B/SHA23e1b5c2..，6.12进入新PID1、phase0..50 rc0、心跳0/5/10/15/20/25，末25.085117s。未覆盖90秒，停止/复位原因未知。本包不加载USB/UFS或显示，不是recovery完成。新见bootconfig prjname22021/dtbo_idx2；ATAG LE base0xfd5ff000/found3/fps5987/vram44MiB，不等于活动buffer/可写许可。原boot已回写成功，用户转述在线5.10.245-Corona/A/boot_completed1，su不可用、恢复后在线boot SHA未核。
- 实际C桩测试普通/ASan各105项和静态ARM64链接通过；独立电脑PTY验证了命令解析、背压/分段读写/断开与32KiB逐字节收发，不是手机USB或ARM64程序执行。最终`diag-independent-20261209-v1/candidate-01/image-receipt.json`独立解析29项CPIO/5个静态ARM64可执行文件通过；init/guard重编逐字节相同，最终源ed2f..的PTY也已重跑通过。
- 新PID1自动只挂伪文件系统、不加载模块、不启动Android、不自动重启；清空kernel.modprobe并用generic中的静态拒绝guard覆盖原vendor helper。只有输入shell才执行BusyBox，shell不是只读沙箱。原vendor_boot分区不改。
- 屏幕审计`diag-fb-20261209-v1/contract.json`：44MiB LK reservation不能代替活动buffer；原厂videolfb是LE native结构，物理地址不等于IOVA；命令模式刷新涉及DRM/CMDQ/DSI，直接写DRAM不保证出字。真实geometry/stride/format/ownership/刷新未知，所以不做猜地址写入。
- 独立USB设备模式补丁留在`diag-usb-20261209-v1/`，03:01已实际DDK编译exit0，模块157168B/SHA `3b106b06cb3005fc241c8b6715350d7b4b357c44cbc6ed0a62eb602644361d4f`、107导入CRC通过，真实枚举常量及资源链测试v2普通/ASan各49场景过。入口`batch-receipt.json`；未装入基座，尚无枚举证据。旧PID1 ARM64 open flags缺陷已单列证据：0x90000含O_DIRECT，0xa0000不含NOFOLLOW；新程序由ARM64 UAPI生成常量，旧UFS包冻结不改，不把该缺陷直接归因为v8无pstore。
- 最新离线工作：`diag-reset-20261209-v2`做早期WDT-only接管对照，`diag-transport-20261209-v2`做双向ACM helper，`diag-display-20261209-v2`做严格fbdev renderer和修正版元数据，`diag-observability-20261209-v2`汇总三轮归因/集成。旧v11两MAC末26.092539/26.047780s与零模块25秒相近，优先验证继承WDT但不提前定因；日志“Hard watchdog disabled”不等于MTK硬件WDT禁用。先独立复位对照，再通道，后存储/Android；不自动执行新手机实验。

### 2026-12-09 09:06更新：诊断候选离线验收完毕

- WDT-only boot `bringup/p0/diag-observability-20261209-v2/wdt-candidate-01/n2f-6.12-diag-v2-wdt-boot.img`：18,431,167 B，SHA `fa625f428d82a4c690583a99541ed17a928cb1887c76812928b927830b209c9f`。USB候选`usb-candidate-01/n2f-6.12-diag-v2-usb-boot.img`：18,567,421 B，SHA `bcf20df3e3ee5a3b401c18371df7f76d213dbab842b425d3d9642ab16ea7f5f6`。两者使用同一参考Image/空cmdline；WDT-only只有WDT模块，USB版附加六个USB链模块。
- 构建、ABI与CPIO验收通过，独立boot/newc/ELF解析和PID1静态重编均逐字节匹配；WDT 36、监督器26、原PID1 111项测试普通/ASan+UBSan通过。USB helper 21例两模式通过；屏幕renderer 1002检查/6场景、metadata 2063检查/13场景两模式通过。详细版本和限制见`p0/diag-observability-20261209-v2/offline-acceptance-20261209-v2.txt`、两个`acceptance.json`与`diag-independent-20261209-v2/*-image-receipt.json`。
- 新包仍未上机：短时停止根因未知；WDT接管只是可区分假设。USB枚举/真实主机nonce/shell未验证。screen工具不能替代未移植的MT6983命令模式显示驱动；当前kernel无fb设备。UFS、Android均未在本阶段测试。
- 下一硬件阶段仅在用户明确开始后，先按`future-test-contract.json`测试WDT-only，记录状态及至少90秒心跳、恢复boot_a并收日志，再据结果决定是否测USB集成版。手机当前未连接/未查询/未刷写。

以下保留12-07/08的**历史技术成果和当时计划**，用于源码/证据索引；若与本节冲突，以本节及00当前入口为准。

**12-08最终收口：现在已达到受控UFS/GPT实机试验的离线门槛，不等于Android可启动。** 新选定`bringup/p0/n2f-ufs-gpt-v8-offline-final/`，core v4/host v5实际成对构建退出0，11模块421CRC全部按真实symvers通过；power/quirks655＋真实link209（普通/ASan均0失败，旧行为负对照268/86失败），策略各20521025/管理各1171、PID1457及GPT95重验全过。GPT旧v2报告输入哈希错配未放行，另生成`n2f-gpt-readonly-acceptance-v4-recheck.json`；源码与冻结v7一致。boot16971338B/SHA `00f044431a7e3a15afcb0c209b68e9020cb6119292dd1720bc69dfdbad20378f`。完整ZIP51316092B/189成员/SHA `a33cb1e8f1c880c826d1ffcd952df4895b5c4c64a125fce145b1820d301cd3d9`；独立重开/CPIO/成员SHA/配对ABI/原boot回退通过。接续`bringup/p0/n2f-ufs-v8-batch-receipt.json`、`n2f-v8-independent-recheck-with-archive-v1.json`。原v7镜像/回退/ZIP不改；本轮没有查询/连接/刷写手机。新boot加已有`regulator_ignore_unused`，实效待板测，不宣称解释26秒旧日志。下一步仅在用户明确开始后做在线原boot/身份/A槽/大小预检，再受控UFS枚举与GPT日志，完成后恢复原boot和pstore；不挂data、不动其他分区、不先扩展新的外设。用户给的三帖/四仓库参考见`post-reference-review-20261208-v1/review.json`：ACK Android兼容参考最直接，Evergo/Pad3的原生Linux与rec路线不等于原Android完成。

**12-08 15:56独立host v4补充：** `bringup/p0/ufs-host-v4-batch-receipt.json`记录本批132断言普通/ASan各过、旧v3负对照78失败及实编88400B/96CRC模块（输出目录`ufs-host-offline-v8`，不是v8 boot）。host已检查17次FASTAUTO DME/协商/UIC/AH8错误，但实际core PRE_CHANGE fallback仍可能继续模式切换、POST错误未传播，quirks→void tune_unipro调用链也未闭环。下一项核心/host成对错误处理与故障回归；仅host测试和ABI通过不能宣称可以Android启动。冻结v7未覆盖，未生成新Image/boot，未操作手机。

**最新状态（12-08 v7离线整合）：** observer v2/run3已真实成功构建；最终Image SHA `554c5959122b5fd0b7b3aa23c5bd60012859d2193c1172f12e3565d1f17ae0f0`。11个明确模块按实际Module.symvers重验，合计422导入CRC；v7实验boot SHA `7ca3aa4e3caadbc007a8d5470853e5488193184a00627275bfb42bf00bb58e52`，AOSP独立解包/回环校验通过；归档SHA `619a2a941ff9e22bde5103b58cc6cd0c1f80f6d202fdd162b0920fb37cca0415`。这只完成离线可回退候选，不等于UFS枚举、GPT读取、Android init或桌面实机成功；手机未连接、未查询、未刷写。

更新：2026-12-07。入口：[00-项目入口与接续.md](00-项目入口与接续.md)。  
本页是基于本地固定源码、配置和保存证据的工程判断，不是外网“主线支持率”调查。没有新增手机测试。

**12-07 11:33用户更新：v12保留但暂停首测，本轮选已验收v13（WDT＋PHY只读观察）；离线总复核已过，等用户明确开始才上机。暂停堆新模块与extcon/PD manager生命周期支线。** 最新执行依据见`bringup/p0/v13-preflight-20261207.json`；下文v12模块基线与旧快照仍有参考价值，但不再决定首测顺序。

## 0. 12-07 回到参考项目的路线复盘（覆盖先等v13上机的默认顺序）

### 最新：HCE新Image及十模块ABI实编验收通过（23:38）

- 独立树`/home/administrator/wb-n2f-6.12-hce-20261207-v1`仅改ACK `drivers/ufs/core/ufshcd.c`四处HCE PRE/POST返回值传播；实际core两函数＋ACK wrapper＋host reset/latch/HCE回调1546断言/ASan/UBSan通过，未补丁源码负对照如期失败。最终测试`p0/ufs-hce-core-tests-v3.json`。
- 实际Kleaf构建成功616 actions；新`p0/ufs-hce-core-offline-v1/Image`41232896B，SHA `7f3fee5e73613599b792198c4e1409eb3eb1547da4435cc742cae1398c14a2d9`。配置与原基线逐字相同、9938导出记录及CRC未变；十模块396导入CRC按新真实symvers重验通过。未做完整STG ABI比较，不能当作Android/vendor HAL验收。
- 独立验收`p0/ufs-hce-core-acceptance-v1.json` SHA `69d3900a383ae9b545c95c830ff3c3ac0f95c6e7a17281152468f2ca42f6fa25`；人可读接续`p0/HCE核心离线验收-20261207.md`。vmlinux AArch64/BTF通过，实际HCE反汇编保存；原common和参考产物未改，所有结果未上机。
- HCE核心门槛已完成，不再沿用下方“尚未入Image”的历史说法；**host仍enable_probe=0，review ramdisk仍禁打包刷入、未生成v7**。26个实际函数/8类初始化管理状态变更盘点`ufs-init-command-audit-v1.json`只完成有界静态审计；还须管理写入/SCSI扫描闭环和只读GPT observer，不能只因配置/ABI相同就开host。

### 上批：v6后的MT6319绑定与实际init修复

- 原vendor_boot base DT直接确认`mt6319@6`→`mt6319_6_regulator`（compatible=`mediatek,mt6315_6-regulator`）→`6_vbuck3`（ph112）。通用PMIC已占SPMI父设备并通过OF populate创建platform子设备；旧spmi_driver/通用alias/错误regulators容器均不匹配。先前“base DT无MT6319”和“6_vbuck3 always-on”不是事实，已纠正；不修改原DT。
- 新模块`p0/mt6319-regulator-offline-v2`21832B/24CRC/BTF337B，SHA `486c7b8dc3fbe6f8c0de25e806d4327ba2fbb5248977e6055fd8fc9e9c3a12da`；父regmap复用、精确rail/约束/引用清理、probe/ready日志、物理VBUCK3 bit2与模式退出修正。1660实际回调模拟断言、ASan/UBSan通过；不是实机bind或电压证明。
- **v6只有9次模块加载成功，不是10次。** 原pstore和已打包init反汇编（cmp x14,#9）相符：host在包里但没有被加载。原nanosleep把5当指针也已由打包ELF反汇编核实。修正版用数组真实长度、逐模块首错停止、正确timespec/EINTR剩余等待、心跳，1712实际C模拟断言及sanitizer通过。
- 审核ramdisk`p0/ufs-stage0-platform-review-v2`逐字重验10模块/396CRC/18 CPIO entries，较v6仅init和MT6319模块改变；不是可刷boot，不是v7。host明确`enable_probe=0`，当前Image没有`ufs-host-core-contract-v1/ufs-hce-errors.patch`的配对核心错误传播，打包器会拒绝这个review-only输入。
- 独立入口`p0/mt6319-platform-batch-receipt-v2.json`；MT6319验收`mt6319-platform-child-acceptance-v2.json`，阶段0验收`ufs-stage0-platform-review-acceptance-v2.json`。**下一项：独立Image应用/测试HCE补丁并重编→新Image/全部模块ABI复核→管理命令和受控GPT observer→满足门槛才生成v7；不操作手机、不直接解除probe门槛。**

### 最新：UFS域2枚举期provider离线验收完成

- `p0/ufs-domain-offline-v1/mt6983-ufs-domain.ko`：22072B/20CRC，SHA `26753a4757759f1de37ea9bfa8792e7dcb80c20e1ef54dcc09965dd7bbd4bd07`。1853项实际回调模拟断言及ASan/UBSan通过，验收`p0/ufs-domain-acceptance-v1.json`。
- 原厂BYPASS_INIT_ON直接将软件状态记为off；新provider读取并检查继承的电源/SRAM/保护状态，probe不写寄存器。真实上电按原厂顺序，清除保护逆序3→2→1，不等clear ACK但检查enable latch；任一失败锁存首错，停止访问，禁止盲重试，不宣称硬件回滚。
- 仅注册域2；`power_off=-EBUSY`保持枚举期供电，**不是完整Android运行时省电驱动**。无module_exit/sysfs unbind，不能热卸载/动态删DT，也不能与全量SCPSYS并装。
- 新发现整合门槛：原节点54时钟即使驱动不取，ACK默认fw_devlink=RPM仍解析固件依赖，可能在probe前等待其他provider。需核对实际合并DT/cmdline并设计最小DT副本，不全局关闭依赖检查、不靠虚假时钟绕过。
- 下一项host required-reset/旧TF-A/refclk及初始化管理命令，随后实际DT依赖闭合与受控枚举读取。仍未上机、未入boot，UFS硬件和Android未验收。

### 上批：MT6363 VEMC及PMIC父驱动离线批次完成

- `mt6363-vemc-offline-v2`：只注册UFS VCC引用的VEMC，44CRC/29496B；修复失败重锁、非法trap误成功、共享TMA事务、过流IRQ清理和ACK DT错误回退。`mt6363-mfd-offline-v1`：35CRC/45968B，父驱动不再吞IRQ初始化失败，补有序回收，掩码写失败不伪记成功缓存。
- 实际回调故障注入1022断言、400并发事务及ASan/UBSan通过；这是离线验证，不是实际电压、IRQ或UFS功能证明。两模块共79CRC。父驱动是旧MFD替换，不能并装；VEMC-only占用原regulator cell，不能同时加载全量MT6363 regulator。
- 下一项域2→host旧固件/required-reset→受控枚举读取，未新增Android/DSU运行证据。详细限制、测试与接续入口：[本批交接](bringup/p0/mt6363-batch-receipt-20261207.md)。

### Codex接续最新：UFS时钟和reset实编通过

- `p0/top-clock-ufs-offline-v1/clk-mt6983-p0.ko` 63816B/36CRC，在旧I²C/USB/PMIF/PERI基础上新增5MUX/12分频/MSDCPLL/TVDPLL；五路父链和34有效编码与原厂表交叉核验。此为旧provider替换，不能并装。
- `p0/ufs-reset-offline-v1/reset-ti-syscon.ko` 17400B/11CRC，采用固定ACK源码，三路本机DT回调与旧5.10相同。9 PLL＋24 reset假接口断言及ASan/UBSan通过；均非硬件测试。
- 审计v4修正按字节猜字符串；clk32k=32000，未知厂商属性仍只保留u32/hex。供应者合同`p0/ufs-supply-contract-v2/contract.json`固定15份源码和下一步错误路径：VEMC失败重锁/TMA共享/IRQ，域2真实供电时序，host吞reset-defer及旧refclk调用差异。v1头文件判断被v2纠正。
- 后续仍是VEMC→域2→host。新模块未入boot，UFS枚举、Android init、DSU无新增运行证据。完整进展/经验/命令入口见`p0/ufs-progress-20261207.md`。

用户目标：参照此前MT6895开源项目，让n2f的6.12内核实际运行Android，保留现有数据；不是以串口、模块数量或诊断心跳为终点。当前先做Android启动配套的离线核查，不自动安排v13刷写。

### 12-07 12:39接续：DSU已有5.10成功对照，存储启动链盘点完成

用户确认同一份DSU镜像可在5.10下启动。记为用户实测，尚无镜像路径/SHA，不冒充本轮独立复现。后续固定该镜像与空白测试userdata，不自动进行手机操作。

本轮证据：`android-storage-audit-20261207-v3.json`，SHA256 `854f1f4bdbe27c5f581cff0ce9f6ec9955bb6f06c9d540b5f6ff3643f25623a6`。复验脚本`audit-android-storage.py --output <新的JSON路径>`只读取备份/固定Git源码，不执行提取程序、不操作设备、拒绝覆盖历史结果；v1/v2是解析器修正前的历史，不作最终入口。v3校验原boot/vendor_boot/dtbo SHA，解析generic 16条、vendor 4035条、base DT 1402节点及6个overlay，保存10份固定源码和4份本地供应者输入；内置一致性自检通过。

**启动链新证据：**
- 当前备份来自5.10.245-Corona，并非纯原厂boot。generic `/init` 466288B/SHA `0c8c56b2e7c603ed40ea3aaf3ea8f15496cc6f2b94f14886e6078626a62fc7a7`，`/init.real` 3143552B/SHA `b88e6c94d0165e825f00dccf85d07f122c695290d2a6801b6b236ab3ef39d776`，还有`kernelsu.ko`。前者字符串引用init.real，后者含Android first-stage及`/metadata/gsi/dsu/`、`/data/gsi/`等字符串：高度支持包装层/实际Android init分工，但未反汇编证明全部控制流、未执行。不把旧KSU模块搬入6.12。
- 实际vendor ramdisk中的`first_stage_ramdisk/fstab.mt6983`与此前独立保存的fstab不是逐字相同：后者多7条oplusreserve/protect/nvdata/nvcfg/persist挂载记录。两者都含metadata的check/formattable与data的check/formattable/resize/inlinecrypt；不可把独立快照当作唯一first-stage输入，也不能直接exec原init声称只读。
- 实际normal 220条/215唯一、recovery 233条。恢复模式额外含disable-unused类模块等，不能拿recovery清单当最小正常启动集合。vendor_boot双fragment及特殊连续LZ4布局仍需保持；本轮仅静态清点，不认定LK实际拼接选择。

**UFS最小直接依赖（base DT证据，不是已验证运行树）：**

| 消费者/供应者 | 本轮确证 | 下一动作 |
|---|---|---|
| `/ufshci@112b0000` | compatible=`mediatek,mt8183-ufshci`；原厂和ACK host都匹配这个字符串 | 不能凭mt8183字样认定DT选错；以ACK接口为底核对MT6983旧固件契约 |
| TOPCKGEN五路 | ID 247/174/175/176/192，名ufs_hd_haxi/ufs_fde/ufs/ufs_mbist/ufs_hf_fmem | 原clk-mt6983表可追溯；当前诊断时钟子集缺这些项，先闭合真实PLL/分频/mux父链，不用固定频率假时钟 |
| 电源域 | `/power-controller@1c001000`域2 | 核对MT6983 SCPSYS的UFS域、电源时序与bus-protect；不得忽略defer假成功 |
| VCC | ph225 → `/spmi@1c015000/pmic@4/regulators/VEMC`，PMIC compatible=mt6363 | 需要MT6363供电链，现USB使用的MT6373驱动不能替代 |
| 复位 | unipro_rst→AO reset0；crypto_rst/hci_rst→PDN reset0/1，均ti,syscon-reset | 核对reset驱动与原寄存器定义，再做顺序/错误处理测试 |
| PHY/IOMMU | 本base UFS节点没有phys/iommus；两代host都允许无独立PHY的-ENODEV路径 | 不盲目增加phy-mtk-ufs或IOMMU；仍待实际合并DT与DMA路径验证 |
| 固件调用 | 旧/新SiP均0x276；bit5名称由HOST_PWR变SRAM_PWR，新版有bit8/9和refclk额外stage参数 | 逐调用检查旧TF-A语义，编号相同不等于契约全兼容 |

六个overlay按UFS名称/属性及相关target phandle筛查未匹配到相关节点；这不是实际overlay选择或完整合并验证。基础DT供电域含54时钟/16 provider，当前只确定直接UFS边，传递闭包未全部完成。

**下一个实现批次：存储供应者闭包，不生成可刷Android包。** 依次完成UFS五时钟父链及MT6363 VEMC/PMIF依赖、域2及reset、6.12 host对旧固件调用适配；沿用固定ACK/DDK并分别验ABI和错误路径。首个硬件验收目标仅为稳定运行、UFS枚举、块设备/GPT身份及受控读取，不挂载文件系统、不fsck、不访问RPMB写入；驱动初始化本身仍会写硬件寄存器/可能下发设备管理命令，不能称整条链零写入，须另审并在上机前说明。暂不接入原厂HPB/厂商日志/性能策略和root功能，不代表最终Android不需要RPMB/安全服务。

通过存储门槛后，才设计Android init→DSU早期挂载的独立测试；DSU仍要访问宿主存储，空白访客data不是宿主零访问或内核自动回退。约26秒复位/PMU异常仍未解释，v13冻结为必要诊断，不作为本轮自动刷机目标。

### 直接核验的参考

- 仓库：`https://github.com/BkaNeko/xaga-6.12-kernel`，本轮API返回main固定为`499570b05bedcdfa3156cc90801ed96e4a7a91c2`。
- README、`kernel/xaga/docs/17-gki-rebuild.md`、构建/打包/模块清单共13份固定提交文本保存于`reference-route-20261207-v1/`，每份URL/字节数/SHA见`source-manifest.json`；只读下载，没有执行外来脚本。
- 作者明确记录当前6.12.58正常Android启动、`sys.boot_completed=1`、SurfaceFlinger/zygote运行、SELinux Enforcing，且“未清除用户数据”；最新音频提交报告双扬声器恢复。实际固定清单正常219/recovery162；模块数不是n2f的移植目标。
- 证据级别：仓库源码与作者一手运行记录；没有独立复现对方手机，也没有取得作者本机`logs/...`原始日志。Furruka三篇原帖URL本轮未找回；不据此否认成功记录。
- 不能把另一份`mali-r54-port`的5.10 GPU backport说明拿来否定这个独立6.12仓库，也不能用旧Lineage设备树的未开机状态覆盖新成果。

### 关键差距，不用模块数衡量

| 项目 | xaga固定源码/作者记录 | n2f目前证据 | 决策 |
|---|---|---|---|
| 核心基线 | ACK `67fe3c9d…`，6.12.58 | 同一提交，已实机执行 | 不因名称争论推倒重来 |
| 驱动适配 | 6.12设备模块框架＋MT6895/板级和旧固件接口适配；不只是原5.10模块重编 | 有限DDK诊断子集＋独立扩展，完整MT6983供应者链未闭环 | 成组核对真实依赖，不直接移植所有xaga模块 |
| 构建环境 | make/Clang22.1.8，作者报告18283核心导出和完整官方STG对比 | Kleaf/Clang19.0.1，trim参考9938导出，现模块315CRC匹配；未做完整官方STG | 构建差异不等于环境错；导出范围、STG是明确未完成项，不能声称与xaga二进制等同 |
| 设备树 | 适配的MT6895基座＋xaga覆盖层，保留LK/固件所需契约 | 仍沿用本机5.10 DT；base/overlay清单不等于实际合并树 | 核对本机实际节点和依赖，不能直接换芯片名套DT |
| 启动程序 | 保留Android/recovery非模块记录，分别管理模块加载集合 | 自写静态PID1只挂proc/sys/tmpfs/configfs、加载诊断模块并循环留日志，无Android exec交接 | v13即使成功也不会进入Android；单列真实first-stage任务 |
| 镜像布局 | packer强制vendor_boot单platform fragment | 原机v4表有2个fragment，LZ4连续流边界也需本机处理 | 不能直接运行xaga打包器；建立本机解包/回包合同，不删除检查硬套 |
| 存储/数据 | 作者已进入Android，并报告未清数据 | 本机UFS驱动供应链未运行；fstab含metadata挂载及F2FS密钥、check/formattable/resize | 先存储身份与数据兼容审查；原Android init不属于只读诊断，不直接替换试跑 |
| 早期异常 | 参考也曾用WDT、pstore逐项诊断 | 约26秒窗口、CPU feature variation、PMU注册告警未解释 | v13仅保留为必要诊断，不把WDT当已定根因 |

### 环境检查的实际结论

`reference-route-review-20261207.json`记录本轮可复验结果：当前common/build/Clang/Rust/NDK五个checkout与03版固定manifest一致；参考产物SHA全部重算通过；common干净。历史01版确因缺Rust失败，02版因缺NDK失败，03版616构建动作成功并通过KMI列表检查。没有证据显示现在用了01/02失败产物，但本轮没有重编整个内核或逐字审计全部工具二进制，不能宣称排除所有环境问题。内核banner的`maybe-dirty`不能脱离固定HEAD和干净状态直接解释为源码污染。

### 接下来只推进这条主任务

1. **本机Android启动链盘点（下一执行项）：** 离线解析已有boot/vendor_boot备份，列出真正的/init、fstab、正常/recovery模块选择、片段拼接和DT覆盖选择证据。保留原非模块文件；不执行提取出的程序、不生成可刷整合版。
2. **存储最小供应者链：** 以n2f实际UFS节点为起点，核对5.10与6.12的host/PHY/时钟/电源/reset/必要DMA或IOMMU路径，标注来源、已有/缺失及验收方式；不照抄xaga162项加载列表，也不把原220条全部当必需。
3. **形成真实Android first-stage方案：** 先受控验证存储与分区身份，不自动mount/fsck/data/RPMB写入；数据保护和可回退条件明确后再另行安排Android启动实验。

v13继续冻结，不废弃已验证工作；只在解释短时重启确有必要且用户明确开始时上机。停止扩展extcon/PD manager支线，USB枚举不再是所有离线Android配套工作的前置条件。

## 1. 现在到底完成了哪一层

| 层次 | 状态 | 证据边界 |
|---|---|---|
| 固定 ACK 6.12 ARM64/4K 编译 | 已验收 | Image、config、symvers 和来源固定 |
| 本机引导器把控制权交给 6.12 | 已实测 | 已有 6.12 日志、自定义 PID1、SPMI 读取 MT6373 ID |
| 最小 ramdisk 留下 pstore console | 已实测 | 后续恢复原内核后取得日志，不依赖 USB 枚举 |
| 持续稳定诊断运行 | 未完成 | 既有日志约 26 秒结束；重启来源未知；早期 CPU/PMU 警告未解决 |
| USB 可用日志/交互通道 | 未完成 | 两个 MAC 各自 UDC 绑定，但都未 attach / 枚举 |
| v12 WDT 接管诊断 | 仅离线通过 | 新候选未上机，不能说已解决重启 |
| Android 原生 init / framework / 桌面 | 未验证 | 当前 PID1 是我们自己写的静态 C 程序，不是 Android init |

**定位：已经跨过“这个内核能不能在这块板子上执行”的门槛，处于早期板级硬件 bring-up。不是从零，但也不是 Android 开机只差最后几步。**

## 2. 前面多编的模块是不是白编

**不是白编。它们解决的是“下一层依赖与可验证候选准备”，不是直接兑换成“开机百分比”。**

已经获得的可复用价值：

1. 固定 6.12 DDK 构建和 BTF / modversions / CRC 验收路径，后续模块不再从工具链问题开始。
2. 保留 MT6983 的真实表项、时钟父链和寄存器偏移，发现并修掉过 I²C `MULTI_DMA` 偏移错配；不是靠 stub 把链接凑过去。
3. pinctrl/EINT、I²C/APDMA、MT6375/ADC/TCPC 本来就是后续 PMIC IRQ、VBUS/attach 与 Type-C 数据角色排查的依赖，能接着用。
4. 同名的时钟/PMIF 修版与旧版形成“基线 / 替换”的可比较版本；旧版保留复现价值，不应混装。

但投入确有尚未兑现的部分：

- 离线 ABI 成功不能保证 probe、IRQ、ADC 数值、PD 协商或真实 attach。
- 后续如果发现硬件表或框架接口错配，对应模块仍可能重做。
- MTU3 当前前端没有完整的 Type-C role-switch 接入；仅把 TCPC/extcon 模块编出来，数据角色不会自动闭环。
- clock 当前实现是子集，不是整颗 SoC 时钟控制器已全部移植。SCPSYS / GPU / 显示 / UFS 也不会因这些子集编过而自动可用。

**应纠正的是后续推进顺序，而不是把这些模块扔掉：先围绕一个假设形成证据闭环，再接下一组依赖，不继续堆数量。**

## 3. 当前模块清单怎么数

选定清单详见 [project-status-20261207.json](project-status-20261207.json)。本轮按既存 ABI 证明重核文件 SHA，不把每个历史 `.ko` 都算“新增能力”。

- v11 原六模块：6 个版本，均留在 v12 中。
- v12 WDT：1 个新诊断版本。
- 早期 pinctrl/EINT＋I²C wrap：3 个模块，未入 v11/v12。
- I²C/MT6375/IIO/Type-C＋PMIF 批次：14 个版本，其中 **12 个新增文件名＋2 个替换版**。
- 合计：**24 个选定模块版本、22 个不同文件名**。这不是 24 个都能同时加载的集合，也不是整个 Android 所需模块总数。

原机 normal 列表的 220 条 / 215 个唯一名字只是 5.10 加载清单，包含调试、统计、厂商扩展和重复项。既不能说“还差 215−22 个”，也不能说“完成了 22/215”。

## 4. 各组模块的用途、位置和运行状态

下面所有路径相对项目根目录；未实测一律不算功能完成。

| 组 | 文件与位置 | 后续价值 | 当前状态 |
|---|---|---|---|
| 日志基线时钟 | `bringup/p0/top-clock-spmi-offline/clk-mt6983-p0.ko` | USB/SPMI 所需有限时钟链 | v11 载入；不是完整时钟树 |
| 日志基线 PMIF | `bringup/p0/pmif-controller-offline/spmi-mtk-pmif.ko` | SPMI 传输，保留对照 | v11 有 PMIC 传输，但 RCS IRQ=-517；不代表 IRQ 完整可用 |
| MT6373 电源两项 | `bringup/p0/mt6373-power-offline/`：`mtk-spmi-pmic.ko`、`mt6373-regulator.ko` | PMIC 子设备和 VUSB regulator | v11 路径运行；没有独立电压测量证明 |
| PHY | `bringup/p0/usb-phy-offline/phy-mtk-xsphy.ko` | USB2 电气层基础 | v11 使用，但无 attach；厂商上电差异待查 |
| MTU3 | `bringup/p0/mtu3-diag-offline-v11/mtu3-n2f-device-log.ko` | 固定单 MAC peripheral、ACM、总线计数 | 两路分别绑定 UDC；没有枚举或主机接收证据 |
| WDT 诊断 | `bringup/wdt/offline-takeover-v12/mtk_wdt.ko` | 验证未接管 watchdog 是否参与短时重启 | 26 CRC、模拟通过；未上机 |
| pinctrl/EINT 两项 | `bringup/p0/offline-candidates/`：`pinctrl-mtk-v2.ko`、`pinctrl-mt6983.ko` | 提供 GPIO/EINT，是 PMIF RCS、MT6375 GPIO IRQ 等的上游依赖 | 64 / 8 CRC；未在 v11/v12 载入 |
| I²C wrap 时钟 | 同目录 `clk-mt6983-imp_iic_wrap.ko` | I²C main clock 的 wrapper gate | 12 CRC；未上机 |
| APDMA 扩展时钟 | `bringup/p0/top-clock-peri-offline-v1/clk-mt6983-p0.ko` | 补 APDMA 所需父链与 gate | 36 CRC；替换基线时钟，不能并装 |
| PMIF IRQ 修版 | `bringup/p0/pmif-irq-offline-v2/spmi-mtk-pmif.ko` | 不再默认吞掉缺失 IRQ；恢复正常依赖门槛 | 56 CRC；需 pinctrl/EINT；替换基线，未上机 |
| I²C / MT6375 两项 | `bringup/p0/i2c-mt6375-offline-v2/`：`i2c-mt65xx.ko`、`mt6375.ko` | 与 MT6375 通信并提供 MFD / 子 IRQ 域 | 62 / 41 CRC；保留 30 原寄存器偏移，未上机 |
| IIO / ADC 三项 | `bringup/p0/mt6375-adc-offline-v1/`：`kfifo_buf.ko`、`industrialio-triggered-buffer.ko`、`mt6375-adc.ko` | 真实缓冲和 ADC，供 SBU / 水检测等使用 | 23 / 8 / 28 CRC；不是空实现；未上机 |
| PD / TCPC 五项 | `bringup/p0/typec-pd-offline-v1/`：`pd_dbg_info.ko`、`tcpc_class.ko`、`tcpc_mt6375.ko`、`tcpci_late_sync.ko`、`rt_pd_manager.ko` | TCPC 事件、PD 引擎、管理桥接；保留配置的水检测链 | 21 / 105 / 66 / 4 / 42 CRC；未上机 |
| mux / extcon 两项 | 同目录：`mux_switch.ko`、`extcon-mtk-usb.ko` | 角色/路由桥接的组成部分 | 36 / 58 CRC；不能据此认定 MTU3 role-switch 已接通 |

### 硬依赖与“模块顺序”的区别

- `abi-check.json` 的 `module_depends` 是 ELF 导出符号依赖。
- 时钟、供电、DT phandle、IRQ domain 的供应关系往往不会全部写进 `depends=`。
- `depends=[]` 不等于可以在所有硬件供应者之前成功 probe。
- GPIO/EINT provider、I²C gate、APDMA、MT6375 父子 IRQ 都需结合 DT/provider 逐个验收；下面是工作依赖图，不是可以照抄加载的批处理脚本。

```text
pinctrl 公共层 + MT6983 表项
  ├─ EINT → PMIF RCS → PMIC IRQ 链
  └─ EINT → MT6375 父 IRQ

APDMA 扩展时钟 + I²C wrapper
  → I²C 控制器 → MT6375 MFD/IRQ
      ├─ IIO buffer → ADC / SBU 测量
      └─ TCPC / PD → extcon / mux / 管理桥接
                       → 仍需实际接通 PHY / MAC 的数据角色路径
```

## 5. 哪些是旧版本，不要误拿

| 历史项 | 如何处置 |
|---|---|
| `bringup/wdt/offline-candidate/` | 旧 WDT 25 CRC 基础候选；保留历史，不等同 v12 接管诊断版 |
| `bringup/p0/i2c-mt6375-offline-v1/` | 旧 I²C 表不作最终候选；用 v2。无需删除，留作错误来源对照 |
| `top-clock-offline/`、`top-clock-usb-offline/` 等 | 时钟演进历史；日志基线认 `top-clock-spmi-offline`，APDMA扩展认 peri-v1；不要按修改时间挑选 |
| `pmif-controller-offline-v1/` 等 | PMIF 演进历史；区分冻结日志基线与正常 IRQ-v2，禁止混装 |
| `mtu3-device-offline-v1/v2/`、`mtu3-device-offline/` | 早期 MTU3 历史；v11 的诊断模块在 `mtu3-diag-offline-v11/` |
| `ramdisk-acm-offline-v*`、`iso-boot-offline-v*` | 镜像历史，不是多个可累加补丁。v11 是实测对照，v12 是未测 WDT 单变量候选 |

此轮只做导航分类，不搬目录、不删文件。旧文件有追溯用途；是否以后归档另议，不能把“整理”变成破坏构建路径。

## 6. 距离真正启动 Android，还差哪些门槛

### M0：可复现构建——已完成本阶段验收

固定 ACK、工具链、Image、Module.symvers、模块 CRC 与输入来源。后续仍需维护，不能因当前编过就永远省略来源检查。

### M1：内核＋自定义 PID1＋留日志——已有本机实证

这是我们已经跨过的门槛。已有引导器足以启动本实验内核，不应因为泛泛的主线支持建议就强制改引导器或从零重写 DTS。

### M2：持续、可观测的硬件诊断——当前正在这里

- 判定短时复位/WDT 是否相关；v12 等待将来的单独运行证据。
- 留下连续可判读日志；恢复 USB/另一实际可用的交互通道有利于之后调试，但 USB 不是 Android 的逻辑必需条件，也不是唯一日志途径。
- CPU feature / PMU 等已记录的警告、时钟与电源状态不能跳过。

完成标志：不再只在短窗口内碰运气，能把退出、panic、复位、IRQ/供电异常区别开。90 秒只是当前 WDT 诊断判据，不等于稳定性验收。

### M3：本机存储链——尚未取得 6.12 本机可用证据

- MT6983 UFS host＋PHY、时钟、供电域、reset 和 DMA 路径。
- 先以受控只读目标确认 UFS 枚举、块设备和分区身份；不在这个阶段自动 mount/fsck `/data`，也不自动访问 RPMB 写路径。
- 后续根据实际平台核对控制器加密、secure firmware / key 路径。

当前 ACK **通用 UFS 核心已编入**，但不等于本机 UFS 驱动/PHY供应链已适配。项目尚无 MT6983 UFS 运行验收记录，不能拿源码中识别某个版本号代替。

### M4：Android first-stage / second-stage init 与早期服务——未验证

- 匹配 boot / vendor_boot / ramdisk 的组合与实际 DT；不能假定把我们的静态 PID1 换成 Android `/init` 就能继续。
- 对照实际 fstab、logical partitions、device-mapper、AVB/verity 与 Virtual A/B snapshot 状态；按真实数据判断，不猜配置。
- 处理节点权限、ueventd、SELinux policy、模块加载表、服务和 vendor 接口。
- 先证明真实 Android init 和最小早期服务在工作，再讨论 framework。

当前 config 已有 Binder/binderfs、SELinux、ext4/f2fs/erofs、device-mapper/verity/snapshot/user/default-key 等基础；这些框架不必从零写。**配置存在不是系统启动证据。**

### M5：不清数据地进入 framework——未知难点较大

- 原有 `/data` 的 fscrypt / metadata encryption、设备安全密钥、TEE / KeyMint / gatekeeper 等实际依赖需要单独验证；有通用加密选项不等于旧数据可解密。
- 先证明可以保持已有数据并可回退，再授权真正的数据挂载/Android 测试。禁止以“格式化再说”绕过。
- 验收 zygote / system_server、关键服务、VINTF/SELinux及用户空间与内核设备接口契约。

这里不是以“编几个驱动”就能准确估算的工作量。内核导入 ABI 与 Android 用户空间 ioctl/设备节点 ABI 是两回事。

### M6：出现可交互桌面——尚未推进到验收

显示/面板/背光、触摸/输入、显示控制器和 IOMMU/内存分配、图形/HWC/gralloc 等需要闭环。原机有 `mali_kbase_mt6983` 等模块，但原 5.10 二进制不能直接当成 6.12 驱动使用。

“显示亮一张图”“boot animation 出来”“framework 活着”“桌面可操作”分别是不同标志，不能混称开机成功。

### M7：可日用手机——明显更远

温控/DVFS、充电/电池、安全电源策略、休眠唤醒、Wi-Fi/蓝牙、音频、通信/基带协作、传感器、摄像头，以及折叠机内外屏/开合切换等。部分可延后，不要求全部完成才验证 Android init；但离流畅省电的主力机仍有很大距离。

## 7. “启动一个安卓”要分目标，不混算距离

| 目标 | 与当前相比 | 限制 |
|---|---|---|
| 只验证 Android init / 少量服务 | 比完整桌面近，允许先少驱动推进 | 仍需真实 ramdisk/early-init 条件；不等于系统可用 |
| 最小 Android framework，先无显示 | 需要存储/分区/数据/服务与 vendor接口的实际闭环 | 无显示不代表绕开所有 vendor 依赖 |
| 原机 ColorOS 桌面且保留现有数据 | 难度明显更高 | 要兼容原 vendor HAL/固件/安全密钥/图形设备接口，5.10→6.12不是单改版本号 |
| 可日用、流畅省电 | 最远 | 在上面基础上完成关键外设、电源、热与长稳验收 |

换 GSI 或换 Android 用户空间也不会自动补齐 MT6983 驱动、图形和安全密钥链，不把它当作解决内核硬件缺口的捷径。本轮没有擅自选择或部署新的 Android 系统。

## 8. 当前最划算的推进顺序

1. **主线直接推进 Android 启动链与 UFS 供应者闭环。** 不再等待 v13 诊断上机，也不再围绕 USB 串口滚动版本。
2. **v13/v12 仅保留历史和必要故障对照。** 不废弃冻结产物，但不安排其单独实机测试；它们不计入 Android 启动进度。
3. **先完成 UFS 只读枚举候选。** 五路时钟、VEMC、域2、reset、host 和必要核心错误路径组成一套候选，目标是块设备/GPT/受控读取。
4. **UFS 通过后立即转 Android first-stage/DSU。** 复用真实 boot/vendor_boot/fstab/module contract，先做不挂载宿主 data 的早期验证，再推进 metadata/data 和 framework。
5. **所有上机仍保持可回退和不清 data。** 设备操作只在候选、回退备份、分区身份和启动链验收齐全后进行。

结论：**不是白干；当前积累是真实可复用的早期移植基础。但与“安卓桌面能启动”之间仍隔着几组重量级子系统，现有证据不足以给出可信的天数或完成百分比。**
