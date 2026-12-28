# RC25 内核构建 / Kernel build

适用于 Intel macOS 15 研究预览版。以下步骤只在新目录编译和校验，不安装、不加载，也不修改现有驱动。请使用普通账号。请保留 [NOTICE](../NOTICE)、[NVIDIA 内核源码许可](../licenses/NVIDIA-open-gpu-kernel-modules-COPYING.txt) 和 [固件许可](../licenses/NVIDIA-firmware-LICENCE.txt)。

The preview targets Intel macOS 15. Run the following commands as a regular user from the root of the RC25 checkout. They create a new build directory without loading or installing drivers. Use a short path without spaces for the build and source trees. Keep the notices and licenses linked above.

## 工具链与输入 / Toolchain and inputs

复现环境为 Intel macOS 15.8.4、Command Line Tools、macOS 15.5 SDK、Apple clang 17.0.0 (clang-1700.0.13.5)、系统 Python 3 和 Git。脚本默认同时编译三个任务，可调整 `JOBS`。上游 NVIDIA 源码使用独立的 [620.70.06](https://github.com/NVIDIA/open-gpu-kernel-modules/tree/620.70.06) 干净检出，构建脚本核对固定提交并在工作副本中应用 12 个补丁。不要把旧构建产物复制到新目录。

The script checks the NVIDIA checkout against the pinned commit for 620.70.06. It uses a Git archive, applies the fork’s 12 patches and Darwin adaptations, and checks the patched manifest. Downloading a ZIP of the NVIDIA sources will omit the Git metadata it needs. Use a complete clone of the driver repository for host tests that compare earlier revisions.

```sh
lab=$(mktemp -d)
git clone --depth 1 --branch 620.70.06 https://github.com/NVIDIA/open-gpu-kernel-modules.git "$lab/nvidia"
JOBS=3 bash rc25/build-kernel.sh "$lab/nvidia" "$lab/kernel"
(cd "$lab/kernel/kexts" && shasum -a 256 -c ../kernel.sha256)
```

`kernel.sha256` 记录的是本次构建产物。请另行核对发行包清单。本脚本仅重建内核模块，不会下载或打包固件。

The checksum file records this build. Verify release assets separately. Firmware and the installer are outside the scope of this script.

## 发布文件选择 / Selecting the kernel files

| `kernel/kexts/` | 选择依据 / Selection |
| --- | --- |
| `15/NVRM.kext` | 自 RC11 沿用的内存与设备管理模块。Rebuilds the resource manager and display libraries from 1,121 RM and 225 KMS objects. |
| `15/NVAccel.kext` | 自 RC15 沿用的加速器。The macOS 15 accelerator shares VRAM ABI 2 with the framebuffer. |
| `15/NVRMFB.kext` | 自 RC18 沿用的显示模块。Framebuffer with `NVRMFB_DPMS_AUDIO_DEFAULT=1`, `NVRMFB_WAKE_MODE_REMAP=1` and `NVRMFB_VBL_REQUESTS=0`. |
| `comparison/NVRMAGDC.kext` | 仅供对照。Use the unchanged NVRMAGDC bundle from [HighDelay 3.4.1-nvk](https://github.com/HighDelay/nvidia-macos-driver-nvk/releases/tag/v3.4.1-nvk) for RC25. Its executable differs from this local rebuild. |
| `26/NVAccel.kext` | 同源编译以满足上游包结构，未在 macOS 26 启动验证。Built from the same source for the upstream package layout. The preview supports installation on Intel macOS 15 only. |

所有模块的包版本为 `3.4.1`。RC25 是补丁集合的编号，不用于替代包版本。上游 HighDelay 分支已移除 NMTrustList，详见 [合并记录](../docs/FORK-MERGE-NOTES.md)。发布前对比了两次构建产物。前三个模块加上原版 NVRMAGDC 的 12 个文件与 RC25 的历史校验记录一致。重建的 NVRMAGDC 不能代替已校验的原版。

The four selected bundles match the archived RC25 integrity manifest, including Info plists and ad hoc signatures. The script checks x86_64 architecture, local signatures and IOKit library declarations. These checks cannot establish Apple notarization, kernel collection compatibility on another machine, successful boot or wake from sleep.

## 构建细节 / Build details

- 内核管理模块沿用 15.0 目标，15.5 SDK 的 `libkmod` 和 `libkmodc++` 会产生四条链接器警告。对照用 NVRMAGDC 仅在临时构建脚本中选择 15.5 目标，避免该警告。NVAccel 和 NVRMFB 也使用 15.5 目标。
- NVRM retains its original 15.0 deployment target. Four linker warnings refer to 15.5 SDK start and stop objects. The AGDC comparison build, NVAccel and NVRMFB use a 15.5 target. Earlier macOS 15 releases have not been tested here.
- 上游脚本直接搜索主机短名称，可能误匹配符号名。临时副本会核对中性构建标记，并检查账户、主机标识及路径。源码树中的脚本保持原状。
- The temporary RM and KMS recipes replace a short-hostname substring check that can match ordinary symbols. Both archives must have a neutral build banner and pass checks for local paths and identity markers. The original recipes remain intact.
