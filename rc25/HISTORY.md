# RC25 · 版本演进与来源 / History and attribution

**研究范围**　2026 年 12 月 16–25 日，ThinkStation P360、RTX 3080、Intel macOS 15.8.4。RC 是本机实验编号。RC2 是第一份有独立报告的候选，RC4、RC10 的源码随后进入其他候选。各阶段记录涵盖离屏测试、主机模拟与实机观察，不能把每一版都算作完成了全新安装或实机唤醒验证。

**Scope**　December 16–25, 2026 on a ThinkStation P360, RTX 3080 and Intel macOS 15.8.4. RC numbers identify local experiments. RC2 is the earliest candidate with a separate report. Later builds incorporated the RC4 and RC10 experiments. Evidence includes isolated GPU tests, simulations and direct observations. Fresh installation and physical wake tests were outside many of these runs.

[逐版实验记录 / Lab notes](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/macOS-NVIDIA-GPU-Lab/history.md) · [兼容性清单](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/COMPATIBILITY.md) · [Compatibility checklist](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/COMPATIBILITY.en.md) · [投稿与归属 / PR index](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/nvidia-macos-driver-nvk/README.md)

## 基线 / Baselines

- HighDelay [v3.4.1-nvk](https://github.com/HighDelay/nvidia-macos-driver-nvk/releases/tag/v3.4.1-nvk) → [c483aa8b](https://github.com/HighDelay/nvidia-macos-driver-nvk/commit/c483aa8b1da76cfccf0a820aac95c3efb3847768) 基于 [NullMoth](https://github.com/nullmoth/nvidia-macos-driver)。本分支从 HighDelay 的 [945ebefc](https://github.com/HighDelay/nvidia-macos-driver-nvk/commit/945ebefcd1e80b82db438202e732953eb9eeeb49) 整理，含 raphaelcborges 的 [#82](https://github.com/HighDelay/nvidia-macos-driver-nvk/pull/82) 读取范围修复及配套测试。
- HighDelay built on NullMoth. The integration baseline includes [#82](https://github.com/HighDelay/nvidia-macos-driver-nvk/pull/82) and its tests after the 3.4.1-nvk tag. Later changes were selected individually. Bringing in the latest upstream branch wholesale could overwrite earlier local adaptations.
- RC25 原始开发快照共 1,111 个文件。与 `945ebefc` 逐文件比较，996 个内容相同、75 个修改、40 个新增。其他上游文件不在开发快照的范围内，整理时保留上游的文档、打包框架和其他依赖。此统计不包含本次发布新增的文件。
- The original 1,111-file development snapshot contained 996 unchanged files, 75 changed files and 40 additions against `945ebefc`. Upstream packaging, supporting files and release-specific edits sit outside this comparison.

## 各版的边界 / What changed

| 阶段 / Stage | 修改范围 | Evidence and limits |
| --- | --- | --- |
| 指针 / Cursor | 移植 mellodjpt / Tiago Melo 的 [#760](https://github.com/nullmoth/nvidia-macos-driver/pull/760)，随后修正 HiDPI 视口坐标 | Pointer size and hit position required separate fixes. Placement was checked away from the origin. |
| RC2–3 | UE 方向光、纹理反射、Java2D 遮罩及缓冲区生命周期。NoCopy 释放需保留地址、长度并等待在途使用结束 | Separate submissions to HighDelay cover [#84](https://github.com/HighDelay/nvidia-macos-driver-nvk/pull/84), [#85](https://github.com/HighDelay/nvidia-macos-driver-nvk/pull/85), [#86](https://github.com/HighDelay/nvidia-macos-driver-nvk/pull/86), [#87](https://github.com/HighDelay/nvidia-macos-driver-nvk/pull/87), [#88](https://github.com/HighDelay/nvidia-macos-driver-nvk/pull/88). The local tree includes adaptations beyond those reviews. |
| RC4–5 | ASTC、可选颜色附件、纹理索引表与缓冲槽失效。保留不同参数布局 | ASTC floating-point checks and 8-bit comparisons have different tolerances. [Simulator results](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/macOS-NVIDIA-GPU-Lab/simulator/README.md) include one-level differences and the unresolved black background. |
| RC6 | 合成等待、遮罩、预热与内核快照。相关问题报告 [#604](https://github.com/nullmoth/nvidia-macos-driver/issues/604), [#754](https://github.com/nullmoth/nvidia-macos-driver/issues/754), [#513](https://github.com/nullmoth/nvidia-macos-driver/issues/513), [#787](https://github.com/nullmoth/nvidia-macos-driver/issues/787) | These are issue references. Local checks cover specific workloads. Long-term memory growth still needs observation. |
| W1 / W2 | 核对显示音频连接。唤醒成功后，在时序唯一匹配等条件满足时复核模式编号 | Offline tests cover mode selection and retry logic. Subsequent black screens leave full sleep recovery unresolved. |
| RC7 | NVK 提前读取的宽度和对齐、内联控制流、整数立方体纹理、视频缓冲池 | Valid function constants matter. Separate AV1 concurrency and partial-initialization failures were reproduced in the video library. |
| RC8–9 | 限制分配、保护只读映射、修正步长和缓存路径。移植有界指针、别名与局部数组处理 | The RC8 nullable-index test compared 704 values. RC9 restricted stack array selection to proven bounds. Some cross-function inputs still fail translation. |
| RC10–11 | 收窄异步快照和表面复用条件，调整提交队列优先级、NoCopy 清理、Java2D 控制、Mesa 与 BAR 报告 | Broad snapshot reuse regressed some workloads. The narrower path checks content changes. BAR reporting does not program firmware settings. |
| RC12 | 优化长写入序列编译，单独处理 sRGB 存储视图 | For one shader and its variant, the median combined cold compile time fell from 31.49 to 3.71 s over three trials. [NIR timings](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/macOS-NVIDIA-GPU-Lab/compiler.md) include short inputs that slowed down. |
| RC13–14 | 改进表面与绑定路径，排查下一帧缓冲的等待和复用 | A matched Simulator run kept a 17.33 ms P99. A controlled queue suspension tests reuse without proving that all real stalls disappeared. |
| RC15–16 | 第一轮纳入 27 项，再补 3 项和前置代码。详见下表 | Some paths are conditional. RC16 kept two queue experiments off and counted vertical blank requests with filtering disabled. |
| RC17–18 | 优化半浮点读回、裁剪和带行填充的传输。熄屏时保存指针状态，恢复后再提交 | Median readback time at 4352 × 2448 with 256 padding bytes per row fell from 312.20 to 5.07 ms over five samples per build. A separate shared-surface CPU lock still stalled. |
| RC19–20 | 清理间接采样后不再读取的局部指针写入，优化窗口拉伸 | Targeted shader combinations improved from 12/20 to 20/20. Continuous resize P95 still exceeded the 10 ms frame budget at 100 Hz. |
| RC21 | 纹理层级、共享写回、分配等待、采样器变体、纹理池、快照与 NoCopy | Seven adapted changes are listed below. In a sampler replay, 154 inputs passed and 110 were rejected by both builds. |
| RC22 | 小批队列去重、显存块选择、完整覆盖时减少旧内容导入 | Preview stutter also occurred with one display connected. |
| RC23 | 部分页面上传只中转末行，另试合批与池化 | The [isolated last-row experiment](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/macOS-NVIDIA-GPU-Lab/upload/README.md) measures synthetic uploads and copies. The timings do not measure a complete preview animation. |
| RC24 | 复用主机页映射和设备格式判断，限制每次提交的中转量 | New surfaces still allocate. One forced shutdown had no confirmed cause. |
| RC25 | 相比 RC24，只改 `plugin/nvmtl_vk.c` 和 `plugin/NVMTLEventSync.m`。在受限的单表面条件下，围栏完成后先通知，再做无关回收 | Notification still requires GPU completion. [Six observed previews](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/macOS-NVIDIA-GPU-Lab/presentation.md) each recorded a global wait of at least 10 ms. The responsible process cannot be determined from the counter alone. |

## 代码来源 / Selected source changes

以下链接指向原始提案或提交。部分逻辑按现有实现重写或缩小适用范围，不能用 PR 标题推断全部功能已经启用。中文和英文表述共享同一组出处。

The links identify source proposals and commits. Several adaptations narrowed the original scope or used a different implementation to preserve the existing driver behavior. The original projects retain their own notices and terms.

| 阶段 / Stage | 上游作者与出处 / Upstream authors and references | 适配范围 / Adaptation |
| --- | --- | --- |
| RC5 | steve12311 [#662](https://github.com/nullmoth/nvidia-macos-driver/pull/662), XiaoweiTSN [#778](https://github.com/nullmoth/nvidia-macos-driver/pull/778), [#779](https://github.com/nullmoth/nvidia-macos-driver/pull/779), [#780](https://github.com/nullmoth/nvidia-macos-driver/pull/780), [#784](https://github.com/nullmoth/nvidia-macos-driver/pull/784), vfishv [#785](https://github.com/nullmoth/nvidia-macos-driver/pull/785) | 描述符失效、数组与原子操作、地址表 / Descriptor invalidation, array and atomic operations, address tables |
| RC7 | XiaoweiTSN [#745](https://github.com/nullmoth/nvidia-macos-driver/pull/745), [#783](https://github.com/nullmoth/nvidia-macos-driver/pull/783), Brucelaw0327 [#773](https://github.com/nullmoth/nvidia-macos-driver/pull/773) | NVK、内联、AV1/VP9 分配 / NVK, inlining and decoder allocation |
| RC8 | steve12311 [#659](https://github.com/nullmoth/nvidia-macos-driver/pull/659), [#663](https://github.com/nullmoth/nvidia-macos-driver/pull/663), [#665](https://github.com/nullmoth/nvidia-macos-driver/pull/665), Nishimiya404 [#764](https://github.com/nullmoth/nvidia-macos-driver/pull/764) | 指针步长、分配边界、缓存 / Pointer stride, allocation limits and shader cache |
| RC9 | steve12311 [#651](https://github.com/nullmoth/nvidia-macos-driver/pull/651), [#652](https://github.com/nullmoth/nvidia-macos-driver/pull/652), [#653](https://github.com/nullmoth/nvidia-macos-driver/pull/653), [#654](https://github.com/nullmoth/nvidia-macos-driver/pull/654), [#655](https://github.com/nullmoth/nvidia-macos-driver/pull/655), [#656](https://github.com/nullmoth/nvidia-macos-driver/pull/656), [#657](https://github.com/nullmoth/nvidia-macos-driver/pull/657), [#658](https://github.com/nullmoth/nvidia-macos-driver/pull/658), [#660](https://github.com/nullmoth/nvidia-macos-driver/pull/660), [#661](https://github.com/nullmoth/nvidia-macos-driver/pull/661), [#664](https://github.com/nullmoth/nvidia-macos-driver/pull/664) | 指针、访问链、偏移与别名 / Pointers, access chains, offsets and aliasing |
| RC10 | Brucelaw0327 [#795](https://github.com/nullmoth/nvidia-macos-driver/pull/795), [#796](https://github.com/nullmoth/nvidia-macos-driver/pull/796) | 有条件快照、表面复用 / Conditional snapshots and surface reuse |
| RC11 | [HighDelay a1f82607](https://github.com/HighDelay/nvidia-macos-driver-nvk/commit/a1f82607cead4d2aac8af949a9e9289c84863106), [HighDelay 33176f68](https://github.com/HighDelay/nvidia-macos-driver-nvk/commit/33176f6825bbb4098283f038e9c98836ae2f1037), [HighDelay ace7f586](https://github.com/HighDelay/nvidia-macos-driver-nvk/commit/ace7f586459430a38101f94785514ace53924d13), [HighDelay 69107f1e](https://github.com/HighDelay/nvidia-macos-driver-nvk/commit/69107f1efad14ded11ce4980f75ccec2c0e5dcf8), [HighDelay f0ae3c69](https://github.com/HighDelay/nvidia-macos-driver-nvk/commit/f0ae3c692a533f4812f0de17064794f46ef5528b), GeekAudio [NullMoth #739](https://github.com/nullmoth/nvidia-macos-driver/pull/739) | NoCopy、Java2D、Mesa 26.3.2、BAR、共享缓冲与优先级 / Shared buffers and queue priority alongside NoCopy, Java2D, Mesa and BAR reporting |

### RC15–16 · 30 项 / Thirty inputs

| 序号 / IDs | 范围 / Scope | 来源 / Source |
| --- | --- | --- |
| 1–3 | 共享图写回、缩小层级与自采样 / Writeback, mip levels and read-after-write | [GeekAudio 5b75cd73](https://github.com/GeekAudio/nvidia-macos-driver/commit/5b75cd73faeb3fb452ab1c95c82ac12f84d282ef), Lamaaar [#756](https://github.com/nullmoth/nvidia-macos-driver/pull/756), [GeekAudio 3deca2d5](https://github.com/GeekAudio/nvidia-macos-driver/commit/3deca2d58e2d1a8b021ba622ede39955e74cae10) · Lamaaar [#757](https://github.com/nullmoth/nvidia-macos-driver/pull/757) |
| 4–6 | 采样器、跟踪表与过期帧 / Samplers, tracking and expired frames | [GeekAudio 656d2a17](https://github.com/GeekAudio/nvidia-macos-driver/commit/656d2a17f2f73d40988faa42b307ef35fb840c12), [GeekAudio 2bb64736](https://github.com/GeekAudio/nvidia-macos-driver/commit/2bb647369a24bc29601758c48a93562184b318dd), [GeekAudio dea6dc15](https://github.com/GeekAudio/nvidia-macos-driver/commit/dea6dc1533a340666904685947f1140cdf50eb54) |
| 7–9 | 绘制参数、固定采样器与附件 / Draw state, static samplers and attachments | [GeekAudio 45d6d5d5](https://github.com/GeekAudio/nvidia-macos-driver/commit/45d6d5d5c0e25bc57593977ed9c7587e1913935c), [GeekAudio 38edafb6](https://github.com/GeekAudio/nvidia-macos-driver/commit/38edafb6dcda710ba4c0f008eaed747859762042), [GeekAudio c361e758](https://github.com/GeekAudio/nvidia-macos-driver/commit/c361e758ccd0a34de7ed2f28703bda5508521767) |
| 10–12 | 资源集合、封存与首次使用 / Resource storage, sealing and first use | [GeekAudio 5fe1159d](https://github.com/GeekAudio/nvidia-macos-driver/commit/5fe1159dde7b6bc8f1e87225e9ae5e1df68a4171), [GeekAudio e41c3035](https://github.com/GeekAudio/nvidia-macos-driver/commit/e41c3035272ffc91035923ed173cd0b13751c6c8), [GeekAudio eb805e29](https://github.com/GeekAudio/nvidia-macos-driver/commit/eb805e29bf805d010c522e2af5e99b9bee418897) |
| 13–15 | 平面查询、单层登记与发布 / Plane queries, registration and publication | [GeekAudio 5991edf8](https://github.com/GeekAudio/nvidia-macos-driver/commit/5991edf84245e35ffc31fd0ebd8ffd0dfa352bff), [GeekAudio 13e6f0e5](https://github.com/GeekAudio/nvidia-macos-driver/commit/13e6f0e5550bd4924b4ee5cb841ca9a1b06fd33a), [GeekAudio 438d8017](https://github.com/GeekAudio/nvidia-macos-driver/commit/438d8017a3d0f3804fabcf6f104151cb3cbb6ee5) |
| 16–18 | P010 映射复用与完成信号 / P010 reuse and completion signals | [GeekAudio 6026eeec](https://github.com/GeekAudio/nvidia-macos-driver/commit/6026eeec12c7bb526e3c8a28aa9dc2b897621393), [GeekAudio 3118f079](https://github.com/GeekAudio/nvidia-macos-driver/commit/3118f079f7c01a5fed77d525f8976e64c267accf), [GeekAudio 8431dcea](https://github.com/GeekAudio/nvidia-macos-driver/commit/8431dcea68163ff0e9cb490ce5ce9072a6956154) |
| 19–21 | H.264、Gecko 与有限的指针空值传播 / H.264, Gecko and bounded null propagation | Brucelaw0327 [#806](https://github.com/nullmoth/nvidia-macos-driver/pull/806), Nishimiya404 [#762](https://github.com/nullmoth/nvidia-macos-driver/pull/762), steve12311 [#658](https://github.com/nullmoth/nvidia-macos-driver/pull/658) |
| 22–24 | 队列交接、唤醒与协助 / Queue handoff, wake requests and helping | [GeekAudio a6157cdd](https://github.com/GeekAudio/nvidia-macos-driver/commit/a6157cdd4df70338b15ed5a8abd03a0841f7be4d), [GeekAudio 24a05207](https://github.com/GeekAudio/nvidia-macos-driver/commit/24a052076e1bc46ac16c01c9b2586744c3a9279a), [GeekAudio 2bd37bde](https://github.com/GeekAudio/nvidia-macos-driver/commit/2bd37bde60c341781e268ddee5a395aef549c795) |
| 25–27 | 显存块预备与清零 / Allocation reserve and pre-zero work | [GeekAudio 6501084b](https://github.com/GeekAudio/nvidia-macos-driver/commit/6501084b1f00fc7859685c06877b1d45fdd4e261), [GeekAudio 326e856b](https://github.com/GeekAudio/nvidia-macos-driver/commit/326e856b94d1436472c46ed0e7b0221eb24fb51d), [GeekAudio 6a8771f4](https://github.com/GeekAudio/nvidia-macos-driver/commit/6a8771f4f0e8cc0d63ff09daa5230095fe3245f4) |
| 28–30 | 显存温度、像素格式和垂直消隐请求 / Memory temperature, pixel formats and vertical blank requests | [GeekAudio feb47574](https://github.com/GeekAudio/nvidia-macos-driver/commit/feb475749487cf1b1f702ff57ee7b6611dd49112), [GeekAudio 462653d1](https://github.com/GeekAudio/nvidia-macos-driver/commit/462653d16d80a9e7152118e6ceda923954e3ebe4), [GeekAudio 2a3899d1](https://github.com/GeekAudio/nvidia-macos-driver/commit/2a3899d12779167cea29bd72175f1b6b190bc807) |

第 22、24、30 项在 RC16 补齐。第 10–12、14–15 项曾限定 WindowServer。第 28 项只读特定 GA102 设备的温度。第 30 项在本机只验证了统计。

RC16 added the prerequisites for 22, 24 and 30. The tested policy limited 10–12 and 14–15 to WindowServer. Item 28 reads a temperature register on a specific GA102 device. For 30, only accounting was tested.

### RC21 · 七项 / Seven inputs

| 来源 / Source | 移植范围 / Adaptation |
| --- | --- |
| [januory 8172ad2](https://github.com/januory/nvidia-macos-driver/commit/8172ad2f2fdb01970697def9f948d9c0f08821c5) | 多级、多切片复制 / Multi-level and multi-slice copies |
| [BlueMonkey262 9123515](https://github.com/BlueMonkey262/nvidia-macos-driver/commit/9123515be951394f95baa9cbc2d773753c4f6168) | 确认可读写范围后决定是否写回 / Conservative writeback selection |
| [januory 5572231](https://github.com/januory/nvidia-macos-driver/commit/557223128d5355f079b72c018eb6fd5244f18f69) | 只在可回收空间可能补足缺口时等待 / Bound waits by reclaimable memory |
| [BlueMonkey262 95ee1be](https://github.com/BlueMonkey262/nvidia-macos-driver/commit/95ee1be98676eae80149a838451dffea19ae999f) | 采样器特化、反射与翻译 / Sampler specialization, reflection and translation |
| [januory 16c4290](https://github.com/januory/nvidia-macos-driver/commit/16c42904cf5d9b0e75aa1c2d330d0e72d89225d0) | 区分活动与闲置的池记录 / Separate live and idle pool records |
| [KSLengYu 97d0839](https://github.com/KSLengYu/LY-NullMoth/commit/97d0839a66aef6a41e391f44f20a3248a211fb9c) | 有大小限制的只读图像快照 / Size-limited snapshots of read-only images |
| [BlueMonkey262 98129e8](https://github.com/BlueMonkey262/nvidia-macos-driver/commit/98129e8e0a3859b4a1d7c1f44c40479361f1bbd7) | 直接导入失败时保留合格页映射 / Preserve eligible mappings after a failed direct import |

## 后续独立提交 / Later standalone submissions

[HighDelay #90–93 与 mickys/nvenc #5–6 的组合验证](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/nvidia-macos-driver-nvk/integration-20261228.md)使用其他基线。这些提案从研究中提取，但各自的代码、启用条件和测试范围与 RC25 有差异。

The [separate reproduction guide](https://github.com/dsk320/Hackintosh-Research/blob/7a37edc17c5b4a2b8cad4cc4185a529a724eb942/nvidia-macos-driver-nvk/REPRODUCE.en.md) covers the later PR experiments. Use the release instructions in this fork to build RC25. In particular, a default build of the later NIR proposal leaves its optimization disabled.

感谢 [NullMoth](https://github.com/nullmoth/nvidia-macos-driver)、[HighDelay](https://github.com/HighDelay/nvidia-macos-driver-nvk)、[mickys/nvenc](https://github.com/mickys/nvenc)、[metal2vulkan](https://github.com/steelbrain/metal2vulkan) 和所有贡献者。项目各部分的许可条款见随附的 `LICENSE`、`NOTICE`、`licenses/`、`translator/LICENSE` 与 `translator/COPYING`。

Credit belongs to the original projects and their contributors. See the included notices and component licenses. Codex assisted with integration, testing and documentation.
