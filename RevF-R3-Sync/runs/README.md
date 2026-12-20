# R3 双 MCU 固件开发记录

2026-12-20，开发侧，Windows，时间为 UTC+8。[提交历史](https://github.com/yekai6677-cmd/PowerTrace/commits/main/RevF-R3-Sync) · [验收表](../../docs/competition-acceptance.md)

## 开发顺序与失败

- `466e5c2` 独立复制 U7 FaultBoxC 与 U4 R2.1.1 应用，保留旧工程。验收范围为 U7 输出、U4 输入及串口、两端联动与记录回读。
- `64a0f58` 初次运行发现旧代码没有配置 PB7 开漏和 PB8 高阻。补入后检查 K2、K3、长按、复位和 K5。
- `0942bfe` 首次链接缺少 `EXTI4_15_IRQHandler`。补入中断和状态快照后，联动案例仍缺少配对行。按通道保存首个低样点的边沿信息，保留胜出通道。补测跨环形边界、毛刺和后窗新边沿。
- `0ba6e48` 重启后原记录无法恢复配对。新增受 CRC 保护的 8 字节信息并验证。连续测试损坏历史和 RAM 回退时，桌面串口夹具累计了两整帧，触发 18,000 字节上限断言。读取前一帧后清空模拟接收缓存，保留原有上限，复跑通过。
- `5f0e5eb` 加入连发缺失场景、工程生成、镜像和链接检查。第 43 个标记故意不产生低样点，观察事件编号与边沿编号能否各自推进。

[开发过程记录](cycles.json)保留时间、命令、进程退出码、当次本目录代码哈希和测试输出或关键错误摘录。失败项为诊断摘要，省略本机绝对路径。中间失败状态未全部单独提交。时间由执行机提供。未将历史 DeepSeek 结果计作 R3 固件测试。

## 干净副本复现

[20 条命令](regression.json)在 `5f0e5eb` 的独立克隆运行，包含 5 项同步固件检查、6 项 R3 硬件存档检查、6 项仓库及旧镜像回归、3 项 R2.1.1 软件测试。18 条退出 0，两条 R3 已知反例退出 2，全部符合预期。历史构建沿用 10 个校验过的厂商头文件缓存，Agent 案例为历史回答回放。没有已跟踪文件变化。

[模拟与镜像检查输出](simulation.txt)来自上述前 4 条命令。模拟中 U7 与 U4 使用同一桌面程序分步推进，边沿输入和 ADC 样点由夹具提供。未模拟真实两颗 MCU 的相位、模拟噪声、掉电、写入和传输耗时。100 个合成边沿与 99 条对应波形只用于验证缺失处理。

## Keil 交叉编译

[U4 编译日志](../Images/U4-build.txt) · [U7 编译日志](../Images/U7-build.txt) · [链接符号和镜像摘要](../Images/build.json) · [干净副本二次构建](rebuild.json)

原生目标由 Keil µVision 和 Arm Compiler 6.24 离线重建。两次各两项均为 0 错误、0 警告。首次构建取自开发目录，复查从干净克隆生成工程，复制到另一独立目录编译。两个目标的 HEX 和 BIN 分别逐字节一致。链接时间取 AXF 文件修改时间。编译日志略去工具绝对路径，链接表只摘录本功能相关符号。RAM 数量为链接时分配，运行时栈峰值未测。

按[工程生成步骤](../README.md)分别打开两个项目，选择 Rebuild。HEX 位于各工程的 MDK-ARM 目录下与目标同名的子目录。在对应的 MDK-ARM 目录使用工具链的 fromelf 生成 BIN。U4 与 U7 分别执行对应的一条命令。

```powershell
fromelf.exe --bin --output PowerTraceC/PowerTraceC.bin PowerTraceC/PowerTraceC.axf
fromelf.exe --bin --output FaultBoxC/FaultBoxC.bin FaultBoxC/FaultBoxC.axf
```

用 PowerShell 的 Get-FileHash 对输出的 HEX、BIN 计算 SHA-256，与 build.json 的相应项比较。所有原理图与 PCB 沿用既有 R3 文件。本轮软件复查不包含重新布线、原生 DRC、烧录、实物或第三方复测。
