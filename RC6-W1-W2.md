# RC6 + W1 + W2

此包基于 RC6 + W1，保留已有内核和用户态补丁。活动文件为 `kexts/NVRMFB/fb/nvrm-fb.cpp`。使用同版打过补丁的 OGKM 620.70.06 头文件，从此文件夹运行 `OGKM=/配套源码目录 bash build-rc6-w1-w2.sh`，两项实验功能均会编入。脚本只编译独立模块，不处理发行元数据、签名及系统安装。请勿将未经处理的输出直接覆盖系统。

离线验证可运行 `python3 -B tools/test_display_power_retry.py`、`python3 -B tools/rotation/wake_modes_test.py`、`python3 -B tools/test_fb_dpms_head_off.py` 和 `python3 -B test_p360_2176.py "$PWD"`。本机实测的完整记录保存在安装回执旁的验证目录。模拟硬件和时钟不能验证实际显示器与固件。
