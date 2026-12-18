# Rev F R2 固件与上位机

2026-12-18。U4 记录仪以 [Rev F R1](../RevF/App/app.c) 为基线。U7 五键测试源沿用 [FaultBoxC](../RevC/STM32/FaultBoxC)。R2 取消 J3、R4、R5 和外接 OLED，用 USB 串口查看数值，保留独立存储和 D1 事件灯。离线记录时看不到电压和编号，设置在复位后恢复默认。详见[成本与硬件取舍](DESIGN.md)。

## 复现

在仓库根目录安装 Python 3.10+、Tk 和 GCC。连接串口还需 `python -m pip install pyserial==3.5`。使用仓库内 Rev C 工程和 Studio，输出路径须尚不存在。

```powershell
python -B RevF-R2/tests/run.py
python -B RevF-R2/tests/ui.py
python -B RevF-R2/studio_f.py
python -B RevF-R2/prepare.py build/r2fw/PowerTraceR2
```

1. 前两条命令分别用桌面 HAL 模拟器和隐藏的 Tk 窗口测试。末行应分别以 `OK: zlib CRC32`、`OK: R2 controls` 开头。
2. 第三条打开 R2 Studio。默认示例为合成数据。连接实物后先选「任意路触发」和「连发模式」，等待回执后注入信号。结束后读状态和最近一条。收到完整、校验通过的帧才自动写入仓库的 `captures/`。
3. 第四条将 Rev C 主机工程复制到新目录，替换 App 文件，去掉 OLED、I²C 初始化、PB6/PB7 引脚配置及对应 Keil 文件项，同步调整副本的 CubeMX 配置。原文件不变。直接在 Keil 5 打开输出的 `MDK-ARM/PowerTraceC.uvprojx`，选择 PowerTraceC，执行 Rebuild。输出为 `MDK-ARM/PowerTraceC/PowerTraceC.hex`。本次用修改后的工程直接编译，未验证 CubeMX 再生成。R2 的 J2/J8 已换四针，接线见[设计记录](DESIGN.md)。

本机复现编译可在生成目录下的 MDK-ARM 中运行以下 PowerShell 命令。按本机安装位置调整工具路径。

```powershell
Start-Process -FilePath 'D:/keil/UV4/UV4.exe' -ArgumentList '-r PowerTraceC.uvprojx -t PowerTraceC -j0 -o r2_build.log' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -Wait
Get-Content r2_build.log -Tail 5
& D:/keil/ARM/ARMCLANG/bin/fromelf.exe --bin --output PowerTraceC/PowerTraceC.bin PowerTraceC/PowerTraceC.axf
```

| 版本 | Code | RO | RW | ZI | BIN 字节 | RAM 字节 |
|---|---:|---:|---:|---:|---:|---:|
| R1 | 31040 | 792 | 20 | 6524 | 31856 | 6544 |
| R2 | 30572 | 456 | 24 | 6336 | 31056 | 6360 |

两版均以 Arm Compiler 6.24 重编译，0 错误、0 警告。R1 用 `python -B RevF/prepare.py build/r2fw/R1` 生成，沿用上述编译步骤。RAM 数字含 1280 字节预留栈，运行时峰值未测。R2 本机 BIN SHA-256 为 `68d9f65c92ef30674099de3f8139506cc7f70bae20abcb4c41e8f0841bfc8505`。

可直接检查 [U4 主机 HEX](Images/PowerTrace-R2.hex) 和 [BIN](Images/PowerTrace-R2.bin)。U7 使用 [FaultBoxC](../RevC/STM32/Images/FaultBoxC.bin)。两颗主控的镜像不可混用。

## 触发与串口

上电为 115200、8N1、CH1、4500 mV、摘要模式。每条命令一个 ASCII 字符。所有有效命令都会重启采集、重建前窗，连发中请避免查询。两个 ADC 通道顺序扫描，目标各 10 kS/s。对选定通道分别累计至少 200 个有效样本、连续 10 点达到门限加 60 mV 后布防。连续 3 点低于门限才确认，前一两个低点后回弹则撤销该路候选。首个有效低点对齐 0 ms，先发生的有效事件获选，同次扫描并列取 CH1。共享一个窗口，前 200 对、触发起 800 对，窗内其余跌落只体现在波形里。最低值取后 800 点，时长取触发路从 0 ms 开始的连续欠压段，末尾 `+` 表示下限。

| 命令 | 行为或回执 |
|---|---|
| `1`、`2`、`a` | 仅 CH1、仅 CH2、任意路。返回 `ARM,1`、`ARM,2`、`ARM,3`。两路共用门限，始终同时保存两列 |
| `+`、`-`、`?` | ±100 mV、查询，范围 100–11900 mV。返回 `LIMIT,mV` |
| `d`、`b`、`l` | 摘要、连发、整帧。返回 `MODE,模式`。前两种写入成功后发 `SAVED,编号,CH1最低mV,CH2最低mV,欠压微秒,触发路`。小写 L 逐事件发整帧 |
| `r`、`<` | 读最新、向前读一条。无有效头返回 EMPTY，校验不符返回 CORRUPT，必须丢弃该帧 |
| `v` | 停采读取最近 100 对完整采样，返回 `DC,100,均值1,极差1,均值2,极差2`，单位 mV。样本不足返回 DCWAIT |
| `s` | `STAT,模式,最新编号,上次停采ms,最大停采ms,采集异常次数,Flash可用标记,触发掩码,串口发送异常次数`。掩码 1、2、3 与 ARM 一致 |

- 整帧在原 PT1 前单独加一行 `TRIG,编号,触发路`，例如 `TRIG,1,2`。PT1 头、1000 行和 END 求和保持不变。旧版 Decoder 能读取波形，旧版统计始终按 CH1，旧版摘要解析也不接受新增列。请用 R2 Studio 查看 CH2 事件。CSV 的 source 列保存 UART-CH1 或 UART-CH2。没有 TRIG 的旧 PT1 仍按 CH1 统计。串口求和不包含 TRIG，接收端另核对编号与前三个低点，无法识别所有传输错误。
- Flash 仍为 1024 个 4 KiB 循环槽。头 0–19 字节保留原字段，20–23 字节为标记，24–31 字节存 CRC32 及其反码。CH1 沿用 CRC2，覆盖前 20 字节和 4000 字节载荷。CH2 用 CRC3，覆盖前 24 字节和载荷。扩展区全 FF 的旧格式按 CH1 与求和读取。R1 固件会拒读 CRC3，降版前先导出。Flash 故障返回 `PT RAM ONLY` 并自动发整帧，断开串口时可能丢失。编号会递增，不能据此推断已持久保存。

## 连发性能与证据

- TIM3 停止后将 1000 对 ADC 码就地换算一次，复用于统计、存储、逐点读回比对和整帧输出。无第二个采集缓冲。数据核对通过后才提交头部。
- `b` 在 DMA 已处理完的轮询间隙每次预读下一槽 32 字节。仅确认全部 4096 字节为 FF 后才跳过停采时的空白检查。无空闲时间、发现脏字节或读取失败均回到完整检查路径。只在确有新事件并确认槽位非空时擦除。SPI 轮询本身占用 CPU，超时可能使采集积压并触发 OVERRUN。
- 主机模拟的空槽对照中，R1 连发及 R2 摘要均在停采期间读取 8128 字节 NOR 内容，R2 连发在完成预检后为 4032 字节，另 4096 字节在采样时读取。只统计读出的数据，未计命令和状态轮询。满片回卷仍要等擦除，无法按读量比例推算时间收益。
- 桌面程序对同一 HAL 模拟器分别编译两版实源。R1 漏掉的 CH2 单独跌落在 R2 任意路模式下形成 5 ms 合成记录。R2 可从 R1 模拟 Flash 冷启动回读，两版相同的 CH1 样本生成相同扇区。另通过毛刺、并列触发、截断、掉电残留、CRC 篡改、50 次交替合成输入、1025 条回卷和故障回退。CH2 样例含 TRIG 共 10049 字节，115200 8N1 纯传输约 0.872 s。Tk 测试覆盖分段串口、来源冲突、错误帧及 CSV 回放。
- 以上均为软件结果。上板后用逻辑分析仪对照 GA、GB 与 LED，另用示波器确认真实跌落。PA8 高电平包住事件停表至重启，含少量 GPIO 和计时开销，未含重建约 20 ms 前窗、命令停顿或后续等待正常电压。STAT 使用毫秒计时，异常次数无法替代漏记次数。200 ms 周期扣除后窗 80 ms 和前窗 20 ms 后仅余约 100 ms。空片和回卷分别独立注入 50 次，对照实际有效跌落、完整存档和 LED 脉宽，才能核定捕获率。尚未烧录、实测或验证无漏记。

## 用手持万用表核对稳态

1. 先断开 USB 和全部外接信号，确认 SW1 的 TEST 实物档位。用绝缘余线将 TP1 接到表的直流电压输入、TP2 接 COM。只短接 J9 的 DB 和 GND，松开所有按键，再接 USB。采集时打开 R2 Studio 的「两点校准」，按 mV 填入表值，点对应档位读取，保留 DC 行。
2. 拔 USB，取下 J9 跳帽后接回 USB 并重新连接串口。按 K1 回高档，等稳定后采高档。最后按住 K4 保持中档，再读一次。每次都要确认表与板读的是同一稳态。若断电使串口断开，重新连接。可以粘贴之前留存的原始 DC 行。
3. 默认用低档和高档为两路分别拟合直线，K4 只用于核对误差。极差超过 80 mV 或相邻档间距不足 100 mV 时拒绝拟合。核验误差为校正值减表值。导出 JSON，另存波形保留原始值和校正值。关机前保存记录。校准只在电脑端生效，板上触发门限仍用未校正数据。

不要把自测标称电压当作参考值。三档共用 USB 和同一表，表的不确定度和供电漂移会影响结果。三点只能核对所测电压附近的表现，不能证明全量程、温漂或毫秒脉宽。自测数据与真实外部跌落分开留存。离线测试可运行 `python -B RevF-R2/tests/calibration_test.py`，检查两路独立系数、第三点误差、拒绝不稳定读数及 JSON 和 CSV 输出。
