# R3.3 U4 独立 Flash 读写与断电复核

2026-12-28。离线验证后完成[首板实测与恢复](../../docs/bench-r33/u5-03/)。首板最后一个扇区已含测试数据，不可直接重复写入。[构建记录](build.txt) · [专项镜像](U4-U5-RW.hex) · [正常固件](../Images/U4-R3.hex)

## 复现主机模拟

在仓库根目录使用 PowerShell 和 GCC（Windows 可用 MinGW-w64），无需连接设备。

```powershell
$d = 'RevF-R3-Sync/U5-RW'
New-Item -ItemType Directory -Force build | Out-Null
gcc -std=c11 -Wall -Wextra -Werror -I "$d/tests" "$d/app.c" "$d/tests/test.c" -o build/u5rw.exe
if ($LASTEXITCODE -eq 0) { ./build/u5rw.exe }
```

| 期望输出 | 断言 |
|---|---|
| PASS guard | 允许识别空白区。错误 ID、末字节非空、末块读取失败均不写入 |
| PASS write | 无效口令无操作。100 次各写 32 字节，逐块比较，CRC-32 为 E4E64859。拒绝重复写入 |
| PASS restart | 保留模拟 Flash 并重新调用 App_Init。完整内容通过，首位翻转和最后一块缺失分别报第 1、100 块不符 |

测试调用实际应用入口，以 SPI、UART 模型替代硬件。模拟器检查地址、写使能、数据长度及写入次数。没有模拟电源跌落、物理时序和实际寿命。

## 离线生成

安装 Python 3.10+、Keil MDK、STM32G0 支持包、Arm Compiler 6.24。运行下列命令，目标目录必须尚不存在。

```powershell
python -B RevF-R3-Sync/U5-RW/prepare.py D:/codex/U5RW-new
python -B RevF-R3-Sync/verify.py
python -B -c "import zlib; print(hex(zlib.crc32(bytes((37*n+13*(n//32)+91)%256 for n in range(3200)))))"
```

用 Keil 打开生成的 MDK-ARM/PowerTraceC.uvprojx，选择 Rebuild。输出在 MDK-ARM/PowerTraceC/U4-U5-RW.hex。verify.py 只核对正常固件。最后一条命令独立计算数据 CRC，期望 0xe4e64859。

本次编译 0 错误、0 警告。通过 verify.py 的 read_hex 逐行校验 HEX 并与 fromelf 导出的 15920 字节 BIN 比较一致。初始 SP 0x20000750，复位向量 0x080000D5。

- HEX SHA-256 `aa066a6f978b5727720e89fc432105779e6b17541092b44df4a065b48f379b46`
- BIN SHA-256 `b1182229ee7a455c88bef421f919d3ec5dc5d8c85c1d26cad25bffb9d5798c06`

## 上板验收步骤（仅适用于目标扇区空白的板子）

仅适用于 J2 的 U4。运行前先备份并核对正常 U4，确保供电与 SPI 连接可靠。替换后暂停记录仪功能。串口 115200 8N1，上电不自动写入。

1. 单字节 ? 读取实际 ID 和第 1023 扇区空白状态。只有 EF4016,BLANK 才继续。该扇区 0x3FF000 至 0x3FFFFF 属于正常环形存储，非永久保留区。
2. 获准写入后一次发送 ASCII WRITE100 加 LF（不带 CR）。固件重新核对 ID、状态与整扇区空白。仅对前 3200 字节执行 100 次独立编程，不跨页，不发擦除命令。等待 EF4016,WRITE,100,E4E64859 后才允许断电。若出错，停止并留存日志，不主动擦除。
3. 完全断开下载器与板端电源，重新只接板子，单发大写 V。应收到 EF4016,VERIFY,100,E4E64859。V 重新生成期望内容，逐字节比对并计算 CRC。该结果只能证明完成写入后的保持能力。
4. 恢复正常 U4 并与备份整片比较。测试数据留在 U5，正常程序无有效记录头可识别，轮用到该槽时可以擦除。若中途掉电，部分内容会使再次写入被拒。不要用此镜像对已有数据做恢复。

## 开发记录

最初空实现未返回响应，随后发现模拟器把片选枚举当作布尔值，修正后保护测试通过。第二轮写入口返回 STOP，补齐编程与校验后通过。第三轮 V 无响应，加入只读复核后通过。干净副本实跑三组均 PASS。另复跑 base、upgrade、source 分别 ready/generate、ready/extend、ready/generate，运行 acceptance.py、logic.js 和旧版 tools/build.py。上述均为软件验证。
