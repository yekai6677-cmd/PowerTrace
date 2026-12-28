# R3.3 外置 Flash 只读诊断 · 仅供 U4

2026-12-28。已通过三项主机模拟和 Keil 离线构建，随后完成[实板诊断和恢复](../../docs/bench-r33/u5-01/)，读 ID 超时。原程序两轮报告 storage=0，[断电导通记录](../../docs/bench-r33/sync-01/)显示四条 SPI 线均约 0.1 Ω。实际 U5 ID 尚未知。

**U4-U5-DIAG.hex 会替换 U4 的记录仪程序。** 不适用于 U7。诊断期间无 ADC 采集、事件记录或 SYNC 统计。应用只向 U5 发 0x9F 和 0x03，不擦写外置存储。结束后需恢复[原 U4 镜像](../Images/U4-R3.hex)并校验。下列复现命令均不连接实板。

## 三个模拟案例

安装 GCC（Windows 可用 MinGW-w64）。在仓库根目录运行，构建目录使用未占用的路径。以下以 PowerShell 为例。

```powershell
$d = 'RevF-R3-Sync/U5-Diag'
New-Item -ItemType Directory -Force build | Out-Null
gcc -std=c11 -Wall -Wextra -Werror -I "$d/tests" "$d/tests/test.c" -o build/u5diag-test.exe
./build/u5diag-test.exe
```

| 模拟输入 | 预期输出 |
|---|---|
| 读 ID 接收超时 | PASS U5,ID_RX,TIMEOUT |
| ID 为 EF7016 | PASS U5,ID_MISMATCH,EF7016 |
| 第 17 号扇区两次读取均报错 | PASS U5,HEADER_RX,EF4016,17,ERROR |

三行均已在主机得到。模拟使用替身 HAL，不能证明板上 SPI 波形或料号。EF7016 仅为测试输入。首次测试时应用源码尚未创建，后一次 PowerShell 的头文件路径传参失败，按上面分开传 -I 和目录后通过。

## 生成独立工程

安装 Python 3.10+、Keil µVision 和 STM32G0 设备包。仓库根目录执行，输出目录必须尚不存在且位于仓库之外。

```powershell
python -B RevF-R3-Sync/U5-Diag/prepare.py D:/codex/U5diag-new
```

打开生成的 MDK-ARM/PowerTraceC.uvprojx，选 Rebuild。沿用 R3 主机的 HAL 基础工程，替换应用入口。输出 MDK-ARM/PowerTraceC/U4-U5-DIAG.hex。[Arm Compiler 6.24 编译记录](build.txt)已略去工具路径。随附 HEX 的 SHA-256 为 `0892e1fb7e59843ab779ad041c9a78c0555690d85df647ec0d6446ccee18b8fd`。用上级 verify.py 的 read_hex 与 fromelf 导出的 14,328 字节 BIN 比对一致，BIN SHA-256 为 `ab9a1110438e3b3c530b920d2bb2ab3761bd62e7d582afeaff7b997399527d24`。

## 实板回执定义（待测）

仅在 U4 已装入诊断程序后，使用实际 CH340 端口，115200、8N1，发送单个 ASCII 问号（0x3F），不加换行，等待一行回执。每次命令从 ID 开始，没有自动轮询。无回复时先检查串口与 U4 启动情况。

- ID_TX 或 ID_RX 表示读取 ID 的发送或接收阶段失败。状态为 TIMEOUT、BUSY 或 ERROR。
- ID_MISMATCH 附原始三字节 ID。即使读到全 00 或全 FF 也不能仅凭此认定器件型号错误。
- 仅 EF4016 进入扇区头读取。HEADER_TX 或 HEADER_RX 报告重试仍失败的扇区号（从 0 开始）和第二次状态。
- READ_OK,EF4016,1024 后跟重试次数。表示 1024 个扇区各 32 字节的读取调用成功，不验证内容、写入或掉电保存。手动查询晚于上电初始化，不能排除启动时序问题。
