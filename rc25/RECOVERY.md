# RC25 恢复指南 · Recovery

适用于独立版的 `pkgroot`。以下依据安装和卸载脚本、内核启动保护代码及 macOS 的 `nvram(8)` 编写。文件模拟只验证临时目录内的文件操作。此发行包没有实测黑屏救援、NVRAM 写入或真实启动回退。

For the standalone `pkgroot`. This guide follows the installer, uninstaller, kernel boot guard and macOS `nvram(8)`. The file simulation exercises a temporary directory only. Black-screen recovery, firmware variable writes and boot fallback have not been tested with this release.

## 安装前 · Before installation

- 另存可用的**完整旧版驱动包**、系统及 EFI 备份。确认有可用的恢复入口和现场操作条件。备份安装器显示的记录，记下本次 `/Library/NullMoth/backup-*` 的确切目录。它只包含部分驱动文件和当时的系统信息，无法替代整机备份。
- Keep the previous **complete working package**, a system backup and an EFI backup off the target disk. Confirm local access and a working recovery route. Save the installer output with the exact `/Library/NullMoth/backup-*` path for this run. It contains selected driver state. Keep a separate full backup.

## 还能进入桌面 · If the desktop works

| 目标 · Goal | 操作 · Action |
| --- | --- |
| 回到旧版 · Downgrade | 用之前验证过且适配当前 macOS 的完整旧版包，按该版说明安装，成功后再正常重启。Use the previous complete package compatible with the current OS. Follow its instructions and restart normally after success. |
| 完整卸载 · Remove the driver | 在目标 macOS 中运行本包 `Uninstall.command`，看完提示后输入 `REMOVE`。它会移除整套驱动并处理辅助内核集合。成功后再重启。Run this package’s `Uninstall.command` on the target macOS and type `REMOVE` after reviewing the prompt. It removes the driver suite and updates the auxiliary kernel collection. Restart only on success. |

卸载会保留安装前的备份目录，选装在 EFI 的组件（如 NVWebKitFixup）须单独管理。请勿混用不同版本的插件、内核扩展、固件或内核集合，也不要手动运行生成的 `lastgood.sh`。

Removal keeps the pre-install backup directories. Manage optional EFI components such as NVWebKitFixup separately. Avoid mixing individual plug-ins, extensions, firmware or kernel collections across versions. Never launch the generated `lastgood.sh` manually.

## 中途报错或中断 · Interrupted operations

1. 出现 `STOP` 时保存输出。改写期间的部分错误会触发自动还原。若报告还原不完整，保留提示中的备份、`install.lock` 及其标记，停止操作并先寻求协助。不要强行删除锁、跳过预检或盲目重启。
2. 下次正式安装可能先根据残留锁和有效备份处理上次中断，再继续安装。运行 `Install.command` 会先预检，输入 `INSTALL` 表示同意安装。只想恢复时不要借此重试。

1. Save the output on `STOP`. Some failures during file replacement trigger an automatic restore. If rollback reports an incomplete restore, preserve the reported backup, `install.lock` and its markers and seek help. Avoid deleting locks, bypassing checks or rebooting blindly.
2. A later install can recover an interrupted transaction using a stale lock and a valid backup, then proceed with installation. `Install.command` runs preflight first. Typing `INSTALL` approves an installation. Avoid retrying solely to restore files.

## 无法进入桌面 · If macOS cannot reach the desktop

启动保护依赖可用的 NVRAM。连续两次未记录显示成功后，受保护的驱动在下一次启动时可停用。若升级时备份里有 `NVRM.kext`，一次性任务还可能恢复旧版并自动重启一次。全新安装没有这个旧版可恢复。不要反复强制关机来触发保护。

The boot guard relies on working NVRAM. After two starts without a success marker it can disable protected components on the next start. An upgrade with a backed-up `NVRM.kext` may also restore the previous driver and restart automatically once. A fresh install has no previous driver to restore. Never force repeated power cuts to trigger this behavior.

**仅限应急 · Emergency only** — 以下为上游记录的恢复路径。仅在确认当前启动方案支持该变量时使用。This is the upstream recovery route for systems known to support this variable.

1. 在 macOS 恢复环境的终端设置下方标记，成功后正常重启进入目标 macOS。该标记请求驱动停用，会跨启动保留。In macOS Recovery Terminal, set the flag below. On success, restart normally into the target macOS. This requests driver deactivation and persists across boots.

    ```sh
    nvram "7C436110-AB2A-4BBB-A880-FE41995C9F82:nullmoth-remove=1"
    ```

2. 若仍无法进入桌面或命令报错，请停止并使用预先验证的救援方案。若已进入目标系统，在桌面按上文完整卸载。请勿在恢复环境中直接运行安装或卸载脚本，它们操作当前启动系统。If the command fails or the desktop remains unavailable, stop and use the recovery plan you verified earlier. Once in the target desktop, follow the full removal step above. The scripts operate on the running system. Keep them out of Recovery.

3. **卸载成功后、再次重启前**，若该标记仍在且由你设置，只删除该变量。删除命令仅接受变量名，不含 `=1`。**After successful removal, before restarting**, clear only the flag you set if still present. The delete command takes the name alone, without `=1`.

    ```sh
    sudo nvram -d "7C436110-AB2A-4BBB-A880-FE41995C9F82:nullmoth-remove"
    ```

4. 正常重启，确认桌面可用，再按需安装完整旧版。Restart normally, check desktop access and reinstall the previous complete package if needed.

可供排查的文件包括 `/Library/NullMoth/bootguard.log`、`lastgood.log` 和 `driver-restored`。成功卸载会清理这些文件。求助前请隐去个人信息。

Before removal, check `bootguard.log`, `lastgood.log` and `driver-restored` under `/Library/NullMoth/` if present. Successful removal clears them. Redact personal information before sharing diagnostics.
