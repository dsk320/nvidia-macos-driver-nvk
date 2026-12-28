# 从源码构建 RC25 · Building the release

在 Intel macOS 下使用普通账号。所有输出放进新的工作目录。上游的负控测试需要完整 Git 历史，建议使用以下命令。源码压缩包可独立查看、校验和构建驱动，历史相关检查请使用 Git 克隆。

Use an ordinary account on Intel macOS and a new working directory. Obtain a full Git clone for historical negative controls. Work from the repository root. The staged builds and file simulation do not install or load kernel extensions. Use Python 3.12 or newer for the package builder.

```bash
git clone -b dsk-rc25 https://github.com/dsk320/nvidia-macos-driver-nvk.git rc25-src
cd rc25-src
git switch --detach v3.4.1-dsk-rc25
shasum -a 256 --strict -c rc25/RC25-SOURCE.sha256 --quiet
work=$(mktemp -d)
```

The first snapshot commit `19b4f0bcce58c91cdc62c7caffbe033aeee5f1dd` records the 1,111 original development inputs. Two test files with historical hashes are preserved in `rc25/original/tools`. The active copies under `tools` exercise the current code. See [history](HISTORY.md) for the upstream baseline and [tests](TESTS.md) for the validation scope.

## Metal 和翻译库 · Metal and translator

使用 Rust 1.98.1、macOS 26.2 SDK、Vulkan-Headers 1.4.321。编译目标为 x86_64 macOS 15。使用 Xcode 工具链，先获取锁定依赖，再离线编译。使用较短且不含空格的目录，避免在生成的二进制中嵌入个人路径。

Select Xcode with macOS SDK 26.2 and Rust 1.98.1 for x86_64-apple-darwin. Use paths without spaces. The deployment target for the plugin is macOS 15. The production translator is built through `wrapper/Cargo.lock`. Path remapping changes its UUID and digest relative to earlier private builds. The source manifest covers the original inputs.

```bash
git clone --depth 1 --branch v1.4.321 https://github.com/KhronosGroup/Vulkan-Headers.git "$work/vk"
test "$(git -C "$work/vk" rev-parse HEAD)" = 2cd90f9d20df57eac214c148f3aed885372ddcfe
cargo fetch --locked --target x86_64-apple-darwin --manifest-path translator/wrapper/Cargo.toml
bash rc25/build-metal.sh "$work/vk/include" "$work/metal"
```

## 内核与运行库 · Kernel and supporting libraries

- 按 [内核说明](KERNEL.md) 使用 15.5 SDK 和固定的 NVIDIA 内核模块版本。在下方打包命令中将 `kernel` 指向含 `15` 和 `26` 子目录的 `kexts` 目录。保留上游 NVRMAGDC。
- 按 [运行库说明](libs/README.md) 重建或核验 NVK、Zink 与视频库。两套 NVK 的补丁系列不同。原始版本标记为 3.4.1 的依赖和可选工具由上游包提供。请遵守各项独立许可。
- Follow [KERNEL.md](KERNEL.md) using the macOS 15.5 SDK for kernel work, then switch back to Xcode. Set `kernel` to the generated `kexts` directory. Keep the stock NVRMAGDC. Follow [libs/README.md](libs/README.md) for the two NVK stacks and the video runtime. The exact repack below takes these verified components from an extracted RC25 package. A custom library build requires its own validation and revised input manifest if any digest changes.

## 重新打包 · Repack the pinned distribution

在发布页下载并核验 RC25 的 Intel 安装包，再使用下列命令。`package.py` 使用固定摘要的上游压缩包提供未修改的第三方组件，不会解包其中的固件及 Wine 子目录。安装机无需 Rust、Python 或 Xcode 编译环境即可执行预检，实际安装须满足上游的系统要求。预检会检查 NVIDIA PCI 设备和 macOS 构建号。

First verify the RC25 Intel download in your Downloads directory. The example assumes the kernel recipe generated `$lab/kernel/kexts`. Upstream binaries and packaging tools come from the pinned 3.4.1-nvk archive. Firmware and Wine payloads are omitted at extraction. Packaging runs the same Intel OS and NVIDIA preflight as the distributed archive. Use a build host that meets those checks.

```bash
kernel="$lab/kernel/kexts"
base="$work/upstream.tar.gz"
curl --fail --location --proto '=https' -o "$base" \
  https://github.com/HighDelay/nvidia-macos-driver-nvk/releases/download/v3.4.1-nvk/nvidia-macos-driver-3.4.1-nvk.tar.gz
mkdir "$work/deps"
tar -xzf "$HOME/Downloads/DSK-RC25-v3.4.1-dsk-rc25-macOS15-Intel.tar.gz" -C "$work/deps"
runtime="$work/deps/pkgroot"
python3 -B rc25/package.py --base "$base" --commit "$(git rev-parse HEAD)" \
  --metal "$work/metal/bin" --kernel "$kernel" --runtime "$runtime" \
  --video "$runtime/Library/GPUBundles/NVMTLDriver.bundle/Contents/MacOS/libnvencvt.dylib" \
  --output "$work/dist"
```

`PACKAGE-IDENTITY.json` records the supplied source commit. Verify that the tree is clean and the commit is correct before distributing any derivative. The source contains the graphics changes, build recipes and dependency revision pins. NVIDIA firmware, Apple SDKs, Xcode, complete external toolchains and full external Mesa or NVIDIA dependency trees are obtained separately. See [distribution notes](DISTRIBUTION.md).
