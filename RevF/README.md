# PowerTrace Duo · Rev F 复测候选版

2026-12-15 · 50 × 49 mm 双层板，58 个顶面器件。采用板载 SW1 选择外部测量或内置自测。供工程核对与复测，尚未打样或完成实物验收。

[导入工程](hardware/PowerTrace-F.epro) · [可编辑工程入口](hardware/PowerTrace-F/PowerTrace.eprj3) · [主机原理图](docs/P1.png) · [自测与切换原理图](docs/P2.png) · [顶层](docs/PowerTrace-F-top-copper.png) · [底层](docs/PowerTrace-F-bottom-copper.png) · [检查结果](fabrication/PowerTrace-F/verification.json)

![Rev F 顶层装配参考](docs/PowerTrace-F-top-silk.png)

## 使用前先确认

- 保留整个 PowerTrace-F 文件夹后打开其中的 PowerTrace.eprj3。内部工程名沿用 PowerTrace，打开时以绝对路径区分版本。需要导入时可用同版 .epro，另取独立名字，避免覆盖 E 版。复测请按包内 TASK.txt 操作。
- **切换前断开 USB 和全部外部信号。** 先对实物开关核对导通方向、机械槽和开关真值表。图纸未给出先断后通保证，丝印为设计预期。J9 正常断开。仅接共地、正向直流 0–12 V。没有隔离、负压保护或耐误接保证。
- J4 为 CH1 负载端，J5 为 CH2 电源端。1 脚为信号，2 脚为 GND。外测档 SW1 的 1–2 和 4–5 接通，3、6 端的 OUT 与两路分压输入断开。自测档 2–3 和 5–6 接通，两个外部端子与输入分离。仅在无外部信号时自测。
- 外露 J6、J7 已撤销。板内自测源仅用于触发及记录演示，无带载能力。测试焊盘 TP1 为 OUT，仅供高阻测量。TP2 为 GND，TP3 为 VBUS，底面 TP4 为 V33。禁止向测试焊盘馈电。J9 仅用于停掉测试序列后的低档校准。
- 下排 J2 是主机 SWD，上排 J8 是测试源 SWD。两组按 1–5 脚依次为目标电压参考、DIO、CLK、RST、GND。参考脚直接连接本板对应的 3.3 V 电源域，不得与下载器电源输出对接。J3 为 GND、3V3、SCL、SDA，使用前核对线束，无机械防反插。
- [设计记录](DESIGN.md)、[逐件成本](BOM.csv)、[投板前检查表](CHECKLIST.md)和[离线复核脚本](tools/verify.py)对应板载版。面板线束初稿已经停用，不能按旧 J6 接点表装配。重跑离线检查使用 `python -B RevF/tools/verify.py`。

## 固件及上位机

### 体验与复现

在仓库根目录运行，Python 3.10+。桌面程序使用 Tk，串口需要 pyserial 3.5，主机模拟需要 GCC。准备 Keil 工程时使用尚不存在的输出目录。

```sh
python RevF/studio_f.py
python RevF/tests/run.py
python RevF/tests/ui.py
python RevF/tools/verify.py
python RevF/prepare.py build/PowerTraceF
```

在生成目录内打开 `MDK-ARM/PowerTraceC.uvprojx`，选择 PowerTraceC 重新编译。沿用芯片配置、目标名、启动文件和 HAL。只将 [app.c](App/app.c) 和 [journal.h](App/journal.h) 放入副本的 App 目录。上电默认 115200、8N1，CH1 下降触发，门限 4500 mV。每路目标 10 kS/s，前 20 ms、后 80 ms。OLED 的 US+ 和摘要的 + 都表示下限。没有增加过压、纹波、长脉冲全程测量或自动识别注入档位。

| 命令 | 效果 |
|---|---|
| d | 默认摘要。成功保存后刷新 OLED，只发 SAVED、事件编号、两路最低 mV 和 CH1 欠压微秒数 |
| b | 连发。成功保存时跳过 OLED，仍发摘要。屏幕暂留旧值，切回 d 后下次事件更新 |
| l | 小写 L，恢复旧版逐事件 PT1 自动导出。旧上位机需要自动收波形时使用 |
| r、< | 读取最新、再往前一条。PT1 仍为 1000 对数据，完整读回后原上位机可解码 |
| s | STAT 后依次为模式、最新编号、上次和最大事件停采毫秒、采集异常计数、Flash 可用标志 |
| +、-、? | ±100 mV、查询门限。默认门限适合 5 V 示例，其他供电需另设 |

**摘要不等于电脑已保存波形。** 读取整帧后上位机才写入 captures。记录循环覆盖，旧数据需要提前导出。无可用 Flash 或写入失败时退回逐帧串口输出，串口断开时无持久化保证。所有指令均会重置采集窗口，连发期间不要查询。模式和统计在复位后清零或恢复默认值。

### 事件与校验

- 仍为单个 DMA 环。TIM3 停止后保存、显示和发送，再启动采集。统计采用 HAL 毫秒计时，包括这段停止与重启开销，未含后续重新积累 200 点的约 20 ms、命令停顿或 USB 端耗时。采集异常计数包含 DMA、ADC 与缓冲区落后，不能从它推算漏掉的物理事件数。
- 4 KiB 扇区先检查空白，全空时不擦。遇非空内容，包括中途掉电留下的无头数据，仍按原环形顺序擦除并等待。未提前销毁下一条旧记录。写后逐点比对，最后提交头。单片 [W25Q32JV 数据表第 64 页](https://media.digikey.com/pdf/Data%20Sheets/Winbond%20PDFs/W25Q32JV_RevI_5-4-21.pdf#page=64)给出扇区擦除最大 400 ms。即使改用 DMA 也需考虑芯片内部忙时，尚不能保证 200 ms 周期。
- PT1 头前 20 字节和串口求和保持不变。第 20–31 字节存扩展标记、CRC32 及反码，覆盖前 20 字节和 4000 字节载荷。旧头扩展区全 FF 时使用原求和。CRC 检查在历史读出时执行，结束标记为 CORRUPT 的帧不得入库。串口链路本身仍使用旧求和。未更改校准分区或占用事件槽。
- 目标周期 200 ms 扣除触发后的 80 ms 和重新积累的 20 ms，理论上剩约 100 ms 处理余量，需另留抖动裕量。前后间隔用独立参考源计时。连发前选 b，连发结束后再读 s 和历史。空片、用满后回卷、无屏、Flash 故障四种条件分别核对 50 次输入与记录内容，不能仅依据主机自增编号判定无漏记。原 K5 周期不能替代 200 ms 工况。

