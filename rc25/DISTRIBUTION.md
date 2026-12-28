# DSK RC25 · Distribution notes

Required Notice: Copyright (c) 2026 NullMoth Systems (https://nullmothsystems.com)

本社区研究版基于 NullMoth 和 HighDelay 的工作。原始许可和声明随包提供，项目主体采用 PolyForm Noncommercial 1.0.0。其他组件按各自许可提供。禁止将本研究版宣传为 NVIDIA、Apple 或上游维护者的官方版本。请先查看 [源码与历史](https://github.com/dsk320/nvidia-macos-driver-nvk/tree/v3.4.1-dsk-rc25/rc25)。使用 Codex 协助整理、修改和测试。

This experimental community build by dsk320 incorporates work from [NullMoth](https://github.com/nullmoth/nvidia-macos-driver) and [HighDelay](https://github.com/HighDelay/nvidia-macos-driver-nvk/tree/v3.4.1-nvk) with assistance from OpenAI Codex. See the [release branch](https://github.com/dsk320/nvidia-macos-driver-nvk/tree/v3.4.1-dsk-rc25) for source and notices. The main project is licensed under PolyForm Noncommercial 1.0.0. Separate components retain their respective terms. No upstream endorsement is implied.

The [release assets](https://github.com/dsk320/nvidia-macos-driver-nvk/releases/tag/v3.4.1-dsk-rc25) include the corresponding modified source, history, patch sets and build instructions. See `rc25/HISTORY.md` for attribution. Modified areas include GPU memory lifetime, scheduling, framebuffer and presentation, texture paths, shader translation, Mesa integration, video, packaging and tests. Source dependencies with their own repositories are pinned in the build notes.

The dynamically linked translator includes LGPLv3 code. See `translator/LICENSE`, `translator/COPYING` and the accompanying translator notices. You may rebuild and replace the library for debugging modifications as provided by its terms. `rc25/build-metal.sh` builds the separate library. `rc25/package.py` puts matching copies in the bundle and in the runtime directory and signs the staged bundle locally.

Upstream notices cover options absent here. The installer archive excludes NVIDIA GSP firmware and the prebuilt Wine add-on. The NVIDIA firmware license applies to files obtained separately from NVIDIA. The archive retains the upstream Vulkan loader and other unchanged runtime components. Refer to `PACKAGE-IDENTITY.json` and `SHA256SUMS` for exact provenance and contents. The unmodified upstream launcher instructions do not supersede the RC25 installation guide.
