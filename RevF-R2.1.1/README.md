# Rev F R2.1.1 · 布防检查和 Flash 读错处理

2026-12-19，依据 [DeepSeek 对 R2.1 的复测报告与接收核验](../docs/deepseek/2026-12-18-revf-r21/README.md)修订。**DeepSeek 复测的对象为 R2.1。以下修正版由开发侧验证。** [原版](../RevF-R2.1/README.md)、输入 ZIP、回传 ZIP 与旧版镜像分别保留。

本版继续使用 R2 的 50 × 49 mm 双层板、55 件顶面元件、原 SWD 引脚和 U7 测试源。硬件和材料用量不变。保留两通道各 10 kS/s 设计目标、20 ms 前窗和 80 ms 后窗。无实板测量。

## 用手持万用表验收

从完整仓库根目录启动。离线测试只需带 Tk 的 Python 3.10+ 和 GCC。实物串口需要 pyserial。首次启动显示合成波形。

```powershell
python -m pip install -r studio/requirements.txt
python -B RevF-R2.1.1/studio_f.py
```

1. 对照 [R2 接线说明](../RevF-R2/FIRMWARE.md) 和 [J9、K1、K4 三档操作](../RevF-R2.1/METER.md)。断开 USB、调试器和外部输入后操作 SW1、J9 或更改接线。只测 TP1 相对 TP2 的稳态直流电压。用本目录的向导，保留低档读数，移除 J9 后重连再读 K1 和 K4。
2. J9 与 K1 拟合。K4 单独核验，两路残差均须在 ±100 mV 以内。按每路的校准系数将目标换算为原始门限。**两路都须满足原始门限加 60 mV 不超过该路 K1 原始均值。** 任一路不满足，向导指出通道、均值和门限，拒绝下发。这个条件只是预检查，不能保证未来电压稳定。
3. 明确确认同一块板后临时设置。收到相符的 SET 仅确认写入。保持 K1 高档，点击「状态快照」核对所选通道及实际布防。每个启用通道需至少 200 帧有效历史，并满足连续 10 帧达到原始门限加 60 mV。默认仅选 CH1。需要两路时先选择「任意路」，等到实际布防显示双路再试验。不要在注入期间改设置或读整帧。
4. 记录三档表值、DC 原始行、K4 残差，保存核验 JSON。若看到重启或仅 RAM 提示，重新采集 K1、K4 并确认。复位后门限恢复 4500 mV。回执超时只补查一次快照，回读相符时仍保留「未确认」，不会重发写命令。
5. 只有手持表时可以核对三个稳态点及软件记录流程。无法据此测定采样时基、毫秒脉宽、真实停采、200 ms 连发的漏记率、全温精度或掉电可靠性。保留未测项，勿把合成读数填入实测表。

### 两组合成数据

表值按 J9、K1、K4 顺序均为 3300、5000、4100 mV。下表各电压均为 mV。

| 入口 | CH1 原始均值 | CH2 原始均值 | K4 校正残差 | 目标 4500 对应原始门限 |
|---|---|---|---|---|
| tests/run.py 固件联调 | 3261 / 4959 / 4072 | 3230 / 4931 / 4009 | +11.96 / −21.46 | 4460 / 4431 |
| tests/meter_test.py 和 tests/ui.py | 3260 / 4960 / 4070 | 3230 / 4930 / 4010 | +10 / −20 | 4460 / 4430 |

固件联调用同一 K1 输入绕过电脑端预检查，直接发两组合法指令。目标 4990 对应 4949 / 4921，目标 4940 对应 4899 / 4871。两次均收到 SET。第 199 帧布防位均为 0，第 200 帧分别为 0 和 3。4940 仅为这组数据的边界。

## 采纳建议及保留限制

| 报告项 | 处置和验证 |
|---|---|
| P0-3、P1-3 | 逐路检查 60 mV 余量，区分两组样例，拒绝矛盾位图。检查发生在电脑端，直接发合法帧仍可设置过高门限 |
| P1-1、P1-2 | 预读出错后废弃空白前缀，全槽重新检查。事件内空槽读取失败每次事件最多补读一次。再次失败则降级到 RAM。擦除和编程均不自动重试。新增预读失败、载荷半写、头写完但未写标记、标记写完后确认读取失败及一种擦除中断模拟 |
| P1-4、P1-5 | 普通命令等待匹配应答、BUSY 或超时。编辑取消时先处理遗留回执。启动或运行中出现 PT RAM ONLY 统一撤销可能过期的读数与回执。超时后不推测 SET 成功。保留原 8 位 XOR 与串口格式，无法消除所有传输错误或区分所有迟到应答 |
| P1-7 | 使用本版上位机和对应的 U4 固件。沿用 [R21 协议](../RevF-R2.1/PROTOCOL.md) 的 19 字段。R2.1.1 的 scanErr 统计后台预读与事件空槽检查的失败读操作，含失败的重试。R2.1 仅统计后台预读。旧版 s 仍无擦除时长。协议不能识别两个补丁版本，请按镜像核对 |
| P0-1、P0-2、P1-6 | 仍需实物验证。额外读重试只在异常发生时执行，有可能延长停采。4060、7356、8156 是特定空槽仿真下停采期读取的数据字节数。完整帧传输和回卷擦除仍会停采。拟分别记录空片与回卷状态下的 q 快照和外部参考事件，不能只用板端计数推算漏记率 |

启动扫描仍校验头部的基本字段，完整波形校验在读取记录时执行。未做启动全片 CRC、修改存储布局、协议升级或追加硬件。软件仅模拟指定故障，未穷举芯片内部擦写超时或任意掉电状态。

## 编译与复现

[首页四个案例](../README.md#rev-f-r211-复现) · [开发侧复跑记录](../docs/retest/2026-12-19-revf-r211/README.md) · [Keil 编译日志](Images/build.txt) · [BIN](Images/PowerTrace-R2.1.1.bin) · [HEX](Images/PowerTrace-R2.1.1.hex)

在仓库根目录使用尚不存在的输出目录。运行 `python -B RevF-R2.1.1/prepare.py build/PowerTraceR211`，用 Keil 5 和 Arm Compiler 6.24 重编译输出中的 `MDK-ARM/PowerTraceC.uvprojx`。沿用原目标名 PowerTraceC，U7 继续使用原 [FaultBoxC](../RevC/STM32/Images/FaultBoxC.bin)。也可根据安装位置在 PowerShell 中运行以下命令。

```powershell
Set-Location build/PowerTraceR211/MDK-ARM
Start-Process -FilePath 'D:/keil/UV4/UV4.exe' -ArgumentList '-r PowerTraceC.uvprojx -t PowerTraceC -j0 -o r211.log' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -Wait
& 'D:/keil/ARM/ARMCLANG/bin/fromelf.exe' --bin --output PowerTraceC/PowerTraceC.bin PowerTraceC/PowerTraceC.axf
Get-FileHash PowerTraceC/PowerTraceC.bin,PowerTraceC/PowerTraceC.hex -Algorithm SHA256
```

BIN 共 35,912 字节，较 R2.1 增加 192 字节。链接器 RW 28、ZI 6484，合计 6512 字节，包含 1280 字节栈预留。余量 1680 字节，待测实际栈峰值。运行 `python -B RevF-R2.1.1/verify.py` 可在仓库根目录核对发布版两份镜像及 Intel HEX 地址。
