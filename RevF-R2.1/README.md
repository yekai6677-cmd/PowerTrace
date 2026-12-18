# Rev F R2.1 · 主机固件与电脑验收工具

本版仅更新 U4 固件和配套电脑程序。使用 [R2 板卡、SWD 线序与接线](../RevF-R2/README.md)。保留 R2 原工程、U7 的 [FaultBoxC](../RevC/STM32/Images/FaultBoxC.bin) 和原始记录格式。无需更换元件。硬件尚未打样和烧录。

[万用表向导](METER.md) · [串口和存储协议](PROTOCOL.md) · [设计目标](DESIGN.md) · [主机源码](App/app.c) · [记录与回读](App/journal.h) · [独立复测任务](retest/TASK.txt)

## 运行与重新编译

在完整仓库根目录运行，使用 Python 3.10+、Tk、GCC。安装和离线案例见[中文首页](../README.md#rev-f-r21-复现)。连接实物才需 pyserial。上位机默认示例为合成数据。

```powershell
python -B RevF-R2.1/studio_f.py
python -B RevF-R2.1/prepare.py build/PowerTraceR21
```

第二条命令在不存在的目录中创建主机工程。用 Keil 5 打开输出的 `MDK-ARM/PowerTraceC.uvprojx`，选择 PowerTraceC 目标并 Rebuild。输出仍按原工程命名，请按版本与散列识别。CubeMX 配置沿用 R2 的生成流程，未进行交互式再生成。也可用本机工具执行下列命令，按安装位置调整路径。

```powershell
Set-Location build/PowerTraceR21/MDK-ARM
Start-Process -FilePath 'D:/keil/UV4/UV4.exe' -ArgumentList '-r PowerTraceC.uvprojx -t PowerTraceC -j0 -o r21.log' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -Wait
Get-Content r21.log -Tail 5
& 'D:/keil/ARM/ARMCLANG/bin/fromelf.exe' --bin --output PowerTraceC/PowerTraceC.bin PowerTraceC/PowerTraceC.axf
Get-FileHash PowerTraceC/PowerTraceC.bin,PowerTraceC/PowerTraceC.hex
```

| U4 版本 | BIN 字节 | Code | RO | RW | ZI | 链接 RAM 字节 |
|---|---:|---:|---:|---:|---:|---:|
| R2 | 31056 | 30572 | 456 | 24 | 6336 | 6360 |
| R2.1 | 35720 | 35208 | 480 | 28 | 6484 | 6512 |

[Keil 构建记录](Images/build.txt) 使用 Arm Compiler 6.24，0 错误、0 警告。按 8 KiB SRAM 计算，链接分配后剩余 1680 字节，已分配区含 1280 字节栈。运行时栈峰值待测。J2 只接 U4。不要将主机镜像写入 J8 对应的 U7。

- [PowerTrace-R2.1.bin](Images/PowerTrace-R2.1.bin) 的 SHA-256 为 `22752f0e59af222cd950522b9955f121d5a3cf7211742ff0569983d37aafe92c`。
- [PowerTrace-R2.1.hex](Images/PowerTrace-R2.1.hex) 的 SHA-256 为 `85bf39307bc9e7714b813e637ebf0c0d8f704d1550a7275ad3d48e3e1371473a`。

## 2026-12-18 开发记录

1. R2 工程、主机仿真、校准和 Tk 四例先复跑。以原 R2 输入清单固定基线，使用独立目录开发。新串口用例最初没有收到 R21 快照。改为主循环空闲时发送，保留每路检测历史。修正 R1 对照编译时测试替身变量的可见范围。
2. 主机实源在模拟 HAL 上验证布防、后窗、发送超时、摘要恢复采样后发送及部分预读。按字节核对两版存储镜像和 PT1 回读。模拟 47 ms 擦除只用于核对统计口径。
3. 独立审查发现启动扫描读错可能覆盖最新记录，且写头中断可能将 CH2 误认为旧格式 CH1。补充了启动瞬时与持续故障、元数据和有效标记写入中断场景。修正测试串中误写的转义换行。模拟重启后保留上一条，下一次写入才擦除残留槽。新流程每条增加 28 字节读回与一次编程，继续保留旧版的读取能力。
4. 联调把 C 模拟的三档 DC 读数交给 Python 向导算法，再把生成的串口指令送回 C。合成表值 3300、5000、4100 mV 分别配合 CH1 的 3261、4959、4072 和 CH2 的 3230、4931、4009 mV。目标 4500 mV 反算为 4460、4431 mV。同样的 4449 mV 样本只有 CH1 低于门限，回读保存的原始门限为 4460 mV。界面单测用另一组合成输入，详见[向导说明](METER.md)。

## 首板验收边界

先用手持表断电检查 SW1 静态通断和接线，再按向导核对三档稳态。保留 JSON、板号、仪表型号和量程、固件散列。查询时看 armed 位，不能把 SET 或 ARM 回执当作已布防。K2/K3 可演示采集与回读。需有独立时基、波形和注入计数后才能核对 5/20 ms 脉宽、真实停采与漏记。200 ms 周期空片、回卷各 50 次目标仍保留。回卷擦除、全帧上传与 RAM 回退都可能产生长盲区。
