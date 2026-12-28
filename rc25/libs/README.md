# RC25 · NVK、Zink 和视频运行库

RC25 沿用已经配套验证的多个构建。下文的 RC 编号表示该组件最后一次变化的阶段。所有命令都从源码仓库根目录执行，使用普通用户和空的工作目录。这里的构建工具没有安装步骤。

| 组件 | 最后变更 | 在 RC25 内的用途 |
| --- | --- | --- |
| 主 NVK | RC15 | Metal 驱动使用的 Vulkan 渲染器，含 RC12 NIR 和 RC15 二进制栅栏等待改动 |
| 私有 NVK、Zink、CGL、GLD | RC11 | OpenGL 路径，共用 Mesa 26.3.2 源码版本，拥有独立渲染器 |
| libnvencvt | RC15 | 位于 NVMTLDriver.bundle 内，使用带作用域的编解码器注册接口 v2 |
| nvrm610.conf | RC16 | 在发布基础配置上增加逐进程统计和三项仅应用于 WindowServer 的设置 |

## 校验发行包

将 `PKGROOT` 指向已解包、包含 `Library/GPUBundles` 的目录。下列检查只读取文件和验证签名，不需要连接显卡或启动安装程序。

```sh
python3 -B rc25/libs/verify_runtime.py "$PKGROOT"
```

检查覆盖 [60 项文件清单](libraries.sha256)、插件内的视频库、19 个 x86_64 Mach-O 文件的签名、主 NVK 的符号表、两套 NVK 补丁和辅助源码、Zink 组件编译记录、视频依赖及补丁。签名为本地 ad hoc 签名。请另行核验完整压缩包摘要。运行中的系统可能有自定义配置，建议对原始发行包使用这份固定校验表。

## 从源码构建 NVK

使用 [Mesa 26.3.2 发布源码](https://archive.mesa3d.org/mesa-26.3.2.tar.xz) 和 [NVIDIA 610.57.04 源码](https://github.com/NVIDIA/open-gpu-kernel-modules/tree/e4a5faa2567f28c8eabe0ebb6422b6d0abcf37eb)。NVK 的编译头文件以 610.57.04 为基础并打入 620 的 nvos 变更。内核扩展有独立的构建说明。

| 输入 | 标识 |
| --- | --- |
| Mesa 提交 | `959338a325b2ef29977b68cd67fd34df39a97093` |
| mesa-26.3.2.tar.xz 的 SHA-256 | `a517285df253e605b5f5cb3ed600c2b2d44540e32ce46aa118d244bec89b103d` |
| OGKM 头文件提交 | `e4a5faa2567f28c8eabe0ebb6422b6d0abcf37eb` |
| 主 NVK 构建输入 | [51 个 Mesa 补丁及辅助文件](nvk-main.inputs) |
| 私有 NVK 构建输入 | [49 个 Mesa 补丁及辅助文件](nvk-zink.inputs) |

两套构建都调用 [build_nvk.sh](../../build/build_nvk.sh) 的 3.1 补丁序列。封装脚本校验源码包并使用归档解包输入，按目标选择附加补丁，拒绝覆盖现有目录。两个目标分别从头构建配套的 mesa_clc 和 vtn_bindgen2。不要在不同补丁集之间交换已编译的主机工具。

将 `MESA_ARCHIVE` 设为源码包路径，`OGKM` 设为未经改动的 NVIDIA 源码目录，`WORK` 设为独立可写目录的绝对路径。以下命令只解包及应用补丁。

```sh
python3 -B rc25/libs/build_nvk_tar.py main "$MESA_ARCHIVE" "$OGKM" "$WORK/check-main" --prepare-only
python3 -B rc25/libs/build_nvk_tar.py zink "$MESA_ARCHIVE" "$OGKM" "$WORK/check-private" --prepare-only
cmp rc25/libs/nvk-main.inputs "$WORK/check-main/source-inputs.txt"
cmp rc25/libs/nvk-zink.inputs "$WORK/check-private/source-inputs.txt"
```

完整构建还需要 Intel macOS、Xcode 工具链、Meson、Ninja、Python 的 Mako 和 PyYAML、Rust 及 x86_64-apple-darwin 目标、bindgen、cbindgen、LLVM 和匹配的 SPIRV-LLVM-Translator、glslang、SPIRV-Tools。发布构建使用 Apple Clang 17、macOS SDK 26.2、Rust 1.100.1、LLVM 22.1.8、Meson 1.11.2、Ninja 1.13.2。按上游构建脚本说明配置 `NVK_PATH`、`NVK_SYSROOT` 和 `PKG_CONFIG_PATH`，确保目标 zlib 和本机 LLVMSPIRVLib 可用。完整构建可能联网获取 Mesa 的 Rust 依赖。

```sh
export SDKROOT="$(xcrun --show-sdk-path)"
export NVK_JOBS=6
python3 -B rc25/libs/build_nvk_tar.py main "$MESA_ARCHIVE" "$OGKM" "$WORK/main"
python3 -B rc25/libs/build_nvk_tar.py zink "$MESA_ARCHIVE" "$OGKM" "$WORK/private"
shasum -a 256 "$WORK/main/libvulkan_nouveau.dylib" "$WORK/private/libvulkan_nouveau.dylib"
```

主库取 `main/libvulkan_nouveau.dylib` 及其 `.syms`。私有渲染器输入的 SHA-256 为 `4014e3dbdab0a7fb43ebc19caa589039eebe56ec5e993b3dfb1ce77842b18a36`。RC15 最后一次增量构建移除了等待路径的调试输出，主库输入清单据此记录最终版 `nvk-binary-fence-sleep.patch`。编译器及依赖变化可能造成二进制摘要差异。

## OpenGL 运行库

RC25 的 GLD 和 CGL 分发表对应 macOS 构建号 **24H326**。最低部署版本 15.5 无法证明不同系统构建的分发表相同。请在目标系统上生成相匹配的 CGL 和 GLD。给 `VULKAN_HEADERS` 指定含 `vulkan/vulkan_core.h` 的目录，归档构建使用 Vulkan-Headers 1.4.321，同时确保 PATH 中可以找到新版 Bison 和 M4。

```sh
mkdir "$WORK/mesa-gl"
tar -xJf "$MESA_ARCHIVE" -C "$WORK/mesa-gl" --strip-components 1
ZINK_MESA_ARCHIVE="$MESA_ARCHIVE" bash build/build_zink.sh "$WORK/mesa-gl" "$WORK/gl-build" "$WORK/zink"
python3 -B build/build_zink_vulkan.py "$WORK/zink" --renderer "$WORK/private/libvulkan_nouveau.dylib" --headers "$VULKAN_HEADERS"
bash build/build_cgl_zink.sh "$WORK/zink" "$WORK/cgl"
bash build/build_gld_bridge.sh "$WORK/zink" "$WORK/gld"
python3 -B rc25/libs/stage_zink.py "$WORK/zink" "$WORK/private/libvulkan_nouveau.dylib" "$WORK/gl-stage"
```

最后一步只写入新的 `gl-stage`。它验证原始输入和各组件源码摘要，替换构建机的动态库搜索路径，重新签名四个动态库和 GLD，并更新文件摘要。新构建使用可移植的路径占位符。需要复现原始发布记录时可给最后一条命令附加 `--reference-native "$PKGROOT/Library/GPUBundles/nvmtl/zink/NATIVE-BUILD.json"`。脚本仅在参考记录的摘要及生成产物完全匹配时接受该记录。

原始 `NATIVE-BUILD.json` 的 `renderer_source` 记载 RC11 构建时的相对路径。此处的 `renderer_original_sha256` 用于校验 RC11 的原始输入。安装包内私有库经过重定位和重新签名，其摘要见 `files`。升级主库至 RC15 后仍须按两条独立路径校验，旧版打包工具中用主库代替私有输入的检查仅适合两者相同的版本。

## 视频库

```sh
python3 -B build/build_nvenc.py "$WORK/nvenc-source" "$WORK/nvenc-runtime" --fetch
shasum -a 256 "$WORK/nvenc-runtime/libnvencvt.dylib"
```

[版本清单](../../video/nvenc-source.json) 固定 mickys/nvenc 提交、NVIDIA 的两个依赖和 WebKit SPI 头文件。[Turing 补丁](../../video/nvenc-turing.patch) 的摘要及 50 个源文件的记录位于发行包的 `nvmtl/video/NVENC-BUILD.json`。发布库摘要为 `17c384a77d19c53af1fb423675eea9ad8b5ac507c18fecd81b2701b654af9993`。库文件进入 `NVMTLDriver.bundle/Contents/MacOS` 后再签名外层插件。保留配套的 `nvmtl/video` 文档、补丁及许可文件。

## 默认值和可选组件

`nvmtl/nvrm610.conf` 的发布默认区包含下列四行。

```ini
NVMTL_GPU_ACCOUNTING=1
NVMTL_WS_COMPACT_RESOURCES=WindowServer
NVMTL_WS_FIRST_USE=WindowServer
NVMTL_WS_SINGLE_SURFACE=WindowServer
```

逐进程 GPU 统计会增加少量记账工作。若要关闭，可在文件末尾已有的个人设置区中设置 `NVMTL_GPU_ACCOUNTING=0`。若没有该区，可在末尾添加以下三行。每个键由后出现的值覆盖前面的值，已运行的应用需重开后读取，WindowServer 通常在下次登录时读取。

```ini
# --- my settings, kept on update ---
NVMTL_GPU_ACCOUNTING=0
# --- end my settings ---
```

Wine/NVK 属于独立的可选组件。[保留工具](preserve-wine.sh) 只接受原版 3.4.1-nvk 的 29 个匹配文件、预期目录和一个固定相对链接。源目录缺失时跳过，若存在无法识别的内容则中止。源码及独立构建说明位于 [nvk/wine-macos](../../nvk/wine-macos)。

## 范围与许可

本轮发布使用历史生产归档中的主 NVK、Zink 和视频组件。重新解包并按顺序应用两条补丁序列后，两套 Mesa 树各 12,960 个普通文件均与原构建输入逐一吻合，包括各自的 463 个 `src/nouveau` 文件。对原始 Zink 产物重新执行重定位、签名和记录核验，结果与发布版本一致。本轮没有从零重编完整 Mesa。视频库离线重编后逐字节一致，链接器仍报告既有的 `_gDBase` 指针对齐警告。静态核验无法替代设备上的视频解码或 OpenGL 测试。

项目代码适用仓库 [LICENSE](../../LICENSE) 和各目录的独立声明。Mesa 与相关 Rust 依赖详见 [Mesa 许可](../../licenses/Mesa-license.rst) 与 [NAK 依赖许可](../../licenses/nvk-rust-crates.txt)。保留 [NVIDIA 头文件许可](../../licenses/NVIDIA-open-gpu-kernel-modules-COPYING.txt)、[OpenGL Registry 许可](../../licenses/Khronos-OpenGL-Registry-Apache-2.0.txt) 和 [Vulkan Loader 许可](../../licenses/Vulkan-Loader-LICENSE.txt)。视频组件随包提供 nvenc MIT、NVIDIA MIT 和 WebKit BSD 声明。完整归属请参阅 [NOTICE](../../NOTICE)。
