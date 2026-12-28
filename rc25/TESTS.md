# RC25 发布验证 · Release validation

实验平台为 ThinkStation P360、RTX 3080、Intel macOS 15.8.4（24H326）。本轮以普通账号在独立目录重建和测试。测试程序加载发行包中的用户态插件，并使用主机已经运行的内核模块。没有在另一台干净机器上实装、开机或测试睡眠唤醒。

This is a research build. GPU checks load the staged plugin alongside the kernel driver already running on the test machine. These results cover individual paths and file operations. They cannot establish fresh-install, boot, wake or application compatibility on a different machine.

| 范围 / Scope | 结果 / Observations |
| --- | --- |
| 原始输入 · Source | 1,111 historical files matched. The active test harness was adapted for the current APIs. |
| 编译 · Build | Rebuilt the Metal bundle, Rust translator, core kernel modules and video library. Reused the unchanged AGDC module and matched NVK/Zink artifacts. See [components](libs/README.md). |
| 内核 · Kernel | 12 files across four macOS 15 extensions match the historical RC25 manifest. The original RC25 check linked the four extensions and the host's full set of eight. This release checked identities and dependencies without rebuilding the system kernel collection. |
| 主机测试 · Host | 69/69 selected upstream cases, two rotation suites and 20 provider packaging tests passed. The extra top-level names are listed explicitly. The stray-directory rejection test remains active. |
| 翻译库 · Translation | Wrapper 68 passed, four fixture-dependent cases ignored by the harness. Core 2,541 default-path passes and 54 fixed-layout compatibility passes, including the separate default descriptor check in the former count. |
| 画面提交 · Fence | 5,888 cases passed in each of normal and ASan/UBSan runs. Includes competing writers, deferrals, grouping and failures. |
| 离屏 · GPU | Two Metal shaders, eight renders per shader, 8,192 channel comparisons each. Zero differences. The probe checked the loaded plugin path and the translator digest. |
| 补充实测 · Additional lab checks | 2,048 concurrent buffer releases with no premature callbacks. 11 mip levels, 99 reads. Rider masks matched the lab reference. Device-address probes checked 544 scalar results and 3,040 guard words across 14 launches. These used independent lab fixtures. |
| 安装 · Packaging | 211 individually covered files plus the manifest and two relative library links. 61 runtime files and 19 Mach-O signatures checked by the library audit. Eight modeled file transactions passed, including removal failure after moving licenses. |
| 负控 · Negative controls | An extra payload file and a modified firmware helper were rejected. Cancellation was checked on isolated prompt code before escalation. No privileged entry point was executed. |
| 依赖 · Firmware | Reused four matching files in a temporary directory. The acquisition helper passed 14 offline and synthetic checks with the system test fixture adapted to use the Zstandard CLI. A real first-install download was not performed. |

## 已知限制 · Limits

- 微信打开某些大图仍会卡顿。登录、切换分辨率和休眠唤醒都存在黑屏风险。不要据此判断所有主屏动画已修复。驱动为本地临时签名，未获苹果公证。
- WeChat preview delays persist for some pictures. Boot, mode switches and sleep transitions can result in a black screen. No new claims about frame rate or support for other GPUs. The package has ad hoc signatures.
- 两套 Mesa 输入树各 12,960 个普通文件已核验。沿用原构建库。Zink 的 CGL 接口限定构建号。内核与视频库链接仍有既有的 SDK 目标版本和指针对齐警告。详见 [内核](KERNEL.md) 与 [运行库](libs/README.md)。
- Two 12,960-file Mesa input trees matched their respective build trees. The full Mesa stack was not recompiled. Existing SDK deployment and video alignment warnings remain. The distribution excludes personal EFI, firmware payloads, optional Wine binaries and diagnostic dumps.

## 翻译器测试模式 · Translator test modes

第一次直接运行独立翻译器的全套测试，共 2,569 项通过，25 项失败。17 项要求比 HighDelay 仓库自带的 5 个输入更大的样本集。另 8 项假设使用固定描述符，RC25 的默认实现会把一部分纹理绑定到驱动单独管理的集合 2。旧测试对默认路径的这 8 个预期仍有分歧。没有降低断言阈值或更改已发布驱动的默认值。

The initial standalone run had 2,569 passes and 25 failures. Seventeen failed coverage floors on the five bundled inputs. Eight expect fixed descriptors where the default runtime uses the heap at descriptor set 2. An unconfigured standalone run will still exhibit these differences. The supported test matrix separates the two contracts.

1. 保留原样本。测试时从 [metal2vulkan 的固定版本](https://github.com/steelbrain/metal2vulkan/tree/3d63d4d99e683f4c6f14a600fe942272b578659c/crates/metal2vulkan-validation/fixtures/public) 取缺少的顶层 `.ll` 文件，组成 340 个输入。脚本核验组合摘要。测试数据不随发行包再分发。
2. 旧布局的 11 组套件共 54 项，在独立测试进程内使用 `NVMTL_NO_BINDLESS_ALL=1` 和 `NVMTL_NO_TIER2_FIXED=1`。其余测试及显卡实测不使用这两个选项。不要把测试选项写入驱动配置。
3. 默认路径新增 [九种着色器输入检查](rc25_default.rs)，逐一运行外部 `spirv-val`，检查动态堆的绑定、其他反射资源，以及数组索引到读取的连接。默认驱动还通过了上面的离屏像素校验。

The runner adds missing public inputs from the pinned upstream checkout into a disposable copy and verifies the 340-file digest. Eleven fixed-layout compatibility suites (54 cases) run with the two process-local flags shown above. The remaining suites, including the new default-path test with nine shader inputs, use the default heap path. The latter checks individual modules with an external validator, set 2 bindings, reflection coverage for other bindings and dynamic indexing. No compatibility flags are installed. Four explicitly ignored wrapper cases require external compositor or diagnostic shader corpora.

## 复测 · Repeat the checks

Follow [BUILD.md](BUILD.md) first. Use a complete clone. Install the SPIR-V Tools validator in your build environment. The standalone translator test crate uses a separate lockfile copied into a disposable tree, based on the production wrapper lock because the historical standalone lock predates its SPIR-V validation dependency. Production lockfiles stay intact.

```bash
git clone https://github.com/KhronosGroup/Vulkan-Headers.git "$work/host-headers"
git -C "$work/host-headers" checkout --detach c46850864f4661461b0f6cb9922c058ffea4915e
python3 -B rc25/host-tests.py "$work/host-headers"
python3 -B rc25/test-fences.py
git init "$work/validation"
git -C "$work/validation" remote add origin https://github.com/steelbrain/metal2vulkan.git
git -C "$work/validation" fetch --depth=1 origin 3d63d4d99e683f4c6f14a600fe942272b578659c
git -C "$work/validation" checkout --detach FETCH_HEAD
python3 -B rc25/test-translator.py "$work/validation" "$work/rust-suite"
python3 -B rc25/test-distribution.py "$work/dist/DSK-RC25-v3.4.1-dsk-rc25-macOS15-Intel.tar.gz" "$(git rev-parse HEAD)"
```

仅在已有兼容内核模块且能现场恢复的测试机上运行 GPU 测试。The GPU probe needs active compatible kernel modules and the Metal compiler. It runs locally without installing the candidate.

```bash
bash rc25/test-gpu.sh "$work/dist/pkgroot"
```
