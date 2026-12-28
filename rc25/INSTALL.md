# RC25 安装指南 · Installation

**dsk320 社区研究预览版，非官方支持版本。** 仅供非商业研究，安装可能导致黑屏、启动失败或数据丢失。安装目标限 Intel x86_64 macOS 15.8.4（24H326）。测试平台为 ThinkStation P360 和 RTX 3080。Zink 使用特定系统版本的 CGL 接口，安装器会拒绝其他构建。保留的 26 缓存目录只为兼容上游包结构。不要用于 Apple 芯片、macOS 26 或无法现场恢复的机器。

### 安装前

1. 先读 [恢复指南](RECOVERY.md)。保留旧版完整驱动包、系统和 EFI 的独立备份，确认可以从恢复介质启动。保存工作，正常关闭虚拟机和 GPU 应用。暂时不要做睡眠唤醒测试。
2. 从 [RC25 发布页](https://github.com/dsk320/nvidia-macos-driver-nvk/releases/tag/v3.4.1-dsk-rc25) 下载带 `macOS15-Intel` 的压缩包和 `SHA256SUMS`。先在下载目录按下列命令校验。SHA-256 需与发布页一致。源代码压缩包不含可运行的安装器。
3. 确认机器满足 [上游环境要求](https://github.com/HighDelay/nvidia-macos-driver-nvk/tree/v3.4.1-nvk) 并且显卡受支持。此包没有苹果公证，使用本地临时签名。遇到安全策略阻止、权限不足或校验错误请停止。自动 EFI 写入已关闭，OpenCore 与可选 WebKit 功能由使用者单独管理。

```bash
archive=DSK-RC25-v3.4.1-dsk-rc25-macOS15-Intel.tar.gz
grep -F "  $archive" SHA256SUMS | shasum -a 256 -c --strict - &&
mkdir RC25-unpacked && tar -xzf "$archive" -C RC25-unpacked &&
cd RC25-unpacked/pkgroot && /bin/bash ./Preflight.command
```

### 在目标电脑上

- `Preflight.command` 使用普通账号检查包、签名、系统版本与 NVIDIA PCI 设备。它无法预判启动是否成功。保持解包目录完整。出现额外文件提示时，重新解压到空目录，避免加入隐藏文件。
- 双击 `Install.command`，复查后输入 `INSTALL` 并在系统终端完成管理员授权。安装器会在专用目录校验内容，检查内核扩展链接，记录备份，部署驱动与启动保护并重建辅助内核集合。可能修改 NVRAM 启动参数。按系统提示批准扩展。记录备份路径，等待明确的成功提示，再手动正常重启。出错请先按恢复指南处理。
- 首次安装无需 RC24。使用已校验的 NVIDIA 620.70.06 固件。若缺失，将尝试从 NVIDIA 下载约 550 MB 的官方驱动归档并验证，只提取四个文件。也可提前将 [原始 .run 文件](https://download.nvidia.com/XFree86/Linux-x86_64/620.70.06/NVIDIA-Linux-x86_64-620.70.06.run) 放在“下载”目录，保留原名，无需运行。请遵守 NVIDIA 条款。
- 可选 Wine 组件不在压缩包中。升级时仅保留与上游 3.4.1-nvk 清单完全吻合的现有副本。无法识别时停止。上游 Wine 指南只适用于另有该组件的系统。建议首次测试跳过可选功能。
- 重启后先核对显示、分辨率、Metal 和正常退出应用。有黑屏、图形错误或反复崩溃请停止测试。微信大图打开仍可能卡顿。`Uninstall.command` 输入 `REMOVE` 会移除整套驱动。降级请使用已保存的旧版完整安装包。

## English

**Experimental noncommercial community build by dsk320.** Tested configuration is a ThinkStation P360 with RTX 3080. The installer requires Intel macOS 15.8.4 build 24H326 because the bundled Zink renderer uses build-specific CGL interfaces. The 26 cache is for package layout compatibility only. Boot failure, black screens and data loss are possible. Avoid remote-only machines, sleep testing and unsupported builds.

1. Read [RECOVERY.md](RECOVERY.md). Keep independent backups of your system, EFI and previous complete driver package. Confirm you have local recovery access. Save work and shut down VMs and graphics applications. Review [upstream prerequisites](https://github.com/HighDelay/nvidia-macos-driver-nvk/tree/v3.4.1-nvk). This package uses ad hoc signatures and has no Apple notarization. Stop on security policy or verification errors.
2. Download the Intel installer archive and `SHA256SUMS` from the [release](https://github.com/dsk320/nvidia-macos-driver-nvk/releases/tag/v3.4.1-dsk-rc25). Run the commands above in their download directory. Compare the digest with the release. Keep the extracted tree intact. `Preflight.command` checks file coverage, signatures, OS build and NVIDIA PCI presence as an ordinary user. A pass cannot guarantee boot compatibility.
3. Run `Install.command`, type `INSTALL` and authenticate locally. The installer checks a private copy and kernel linking, makes a driver backup, installs the driver and boot protection, and rebuilds the auxiliary kernel collection. NVRAM boot arguments may change. Automatic EFI editing is disabled. Manage OpenCore and optional WebKit setup separately. Note the backup path. Follow macOS extension approval prompts and restart manually only after a successful installation.
4. No previous RC release is required. Matching NVIDIA firmware is reused or extracted from the verified NVIDIA 620.70.06 driver archive, downloaded on demand (about 550 MB). You may put the unmodified file linked above in Downloads. Do not execute it. NVIDIA terms apply. An existing optional Wine runtime is preserved only on an exact upstream 3.4.1-nvk match. Unknown copies stop installation. The optional Wine runtime is excluded from the archive. Skip optional features on first use.
5. After boot check displays, scaling, Metal and application exit. Stop on instability. Large image previews can still stutter in WeChat. `Uninstall.command` with `REMOVE` removes the whole driver. For downgrades keep the previous complete installer.
