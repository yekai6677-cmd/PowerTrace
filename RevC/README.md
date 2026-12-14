# PowerTrace 与 FaultBox · 双通道 Rev C

用两个顺序采样的通道观察电源端和负载端在一次跌落中的差别。FaultBox 可重复产生测试信号，手持万用表可核对稳定档位。此版沿用原主机的 STM32G030C8T6、测试源的 STM32G030F6P6。主用固件已迁移至 [CubeMX、Keil 5 与 HAL](STM32/README.md)。两板使用独立 USB-C 5 V 供电。

| 文件 | 双通道记录仪 | 测试源 |
|---|---|---|
| 导入嘉立创 EDA 专业版 | [PowerTrace-C.epro](hardware/PowerTrace-C.epro) | [FaultBox-C.epro](hardware/FaultBox-C.epro) |
| 本地可编辑工程 | [PowerTrace.eprj3](hardware/PowerTrace-C/PowerTrace.eprj3) | [FaultBox.eprj3](hardware/FaultBox-C/FaultBox.eprj3) |
| 原理图预览 | [主机](docs/P-sch.png) | [测试源](docs/F-sch.png) |
| 顶层 / 底层布线 | [顶层](docs/PowerTrace-C-top-copper.png) · [底层](docs/PowerTrace-C-bottom-copper.png) | [顶层](docs/FaultBox-C-top-copper.png) · [底层](docs/FaultBox-C-bottom-copper.png) |
| 顶层 / 底层丝印 | [顶层](docs/PowerTrace-C-top-silk.png) · [底层](docs/PowerTrace-C-bottom-silk.png) | [顶层](docs/FaultBox-C-top-silk.png) · [底层](docs/FaultBox-C-bottom-silk.png) |
| Gerber、钻孔、BOM、CPL、检查报告 | [主机制造包](fabrication/PowerTrace-C/) | [测试源制造包](fabrication/FaultBox-C/) |
| HAL 工程 | [PowerTraceC](STM32/PowerTraceC/MDK-ARM/PowerTraceC.uvprojx) | [FaultBoxC](STM32/FaultBoxC/MDK-ARM/FaultBoxC.uvprojx) |
| HAL 烧录文件 | [PowerTraceC.hex](STM32/Images/PowerTraceC.hex) | [FaultBoxC.hex](STM32/Images/FaultBoxC.hex) |
| 旧版固件备份 | [PowerTrace-B.bin](../firmware/bin/PowerTrace-B.bin) | [FaultBox.bin](../firmware/bin/FaultBox.bin) |

导入时另建工程名，保留已有工程。打开本地 .eprj3 时须保留所在目录的完整结构。每块板独立使用本表的制造包，勿与根目录旧版混用。图像为制造层预览，底层已镜像便于从背面阅读。USB-C 的库轮廓伸到板边外，送厂时以 GKO 为准，核对外伸线裁切、壳体开口、槽孔、阻焊、装配方向和实际板厚。两板 J2 均为 SWD，从方焊盘起依次为 3V3 电压参考、DIO、CLK、RST、GND。

## 这次改了什么

- 保留外形、接口、按键和原针序。重新安排主机 28 个和测试源 18 个器件的位置或方向。主机两路 ADC 信号都在顶面直连，数字存储置于上方。按接线需要移动去耦、栅极电阻和标注，按键改用功能名。原有 A、B 版和原测试源留在 [hardware](../hardware/)。
- 七只同阻值 0603 换用 0.1% 薄膜。仅计电阻公差，分压增益最坏误差由约 1.54% 降至 0.154%。ADC、基准、漏电、温漂与万用表的不确定度另计。使用两点校准可在导出文件里分别修正两个通道。
- 按原自焊整套估算的 192 元上沿，另留精密料 25 元和附件、打样浮动 50 元，合计约 267 元。见[用量与型号](BOM.csv)。尚无工厂实时报价，含贴装、起订量、运费的结算可能不同。超出 300 元时保留当前方案并先确认。
- 嘉立创 EDA 专业版 4.1.128，使用 easyeda-cli 与 edaflow，在工程副本上完成。两板原生 ERC、DRC、未连接均为 0，250 个焊盘核对一致。查看[设计与变更记录](DESIGN.md)、[验收表](CHECKLIST.md)和[检查输出](verification/)。尚未交厂或实测。

## 只有万用表时怎样校准

先完成[装配及烧录检查](../docs/bench.md)。只测共地、正向 0–12 V 低压直流。主机先上电，先共地再接信号，拆接时先移除信号。USB 正极不要互连。测试源 OUT 只接高阻测量输入，避免短路或用它带负载。万用表用直流电压档。

1. 测试源 J3 的 GND 接主机地。校准时令 OUT 同时接 J4 的 IN1、J5 的 IN2。万用表并接 OUT 与 GND，保持接线与供电不变。
2. 打开 Studio 串口连接，按测试源 RESET 取消测试并读高档。长按 HOLD 并等万用表稳定，读低档。触发门限须位于两档之间，默认 4.50 V。若需要调整，先松开恢复常态，再重新触发。将这次 HOLD 对应的原始记录另存为 hold.csv。
3. 将另一条待校正事件另存为 event.csv。在仓库根目录执行以下命令。示例中的 4980 和 4160 分别替换成实测高、低档的毫伏数，不能用理论值代替。

```powershell
python RevC/tools/calibrate.py hold.csv 4980 4160 event.csv corrected.csv
```

4. 用 Studio 打开 corrected.csv，来源标成 UART_CAL。审计文件 corrected.json 保存输入输出哈希、系数、原始门限及外推点数。记录来自同一主机，换板或更换供电条件后应重新标定。工具只处理串口原始双通道文件，拒绝覆盖。高档取触发前 18 至 3 ms，低档取触发后 10 至 70 ms 的中位数。每路独立求斜率及偏置，回放门限随 CH1 同步换算，板上触发、OLED 和原始文件保持不变。
5. 做一次独立核对。保持 CH1 接 OUT，断开 CH2 与 OUT 的连接，改测主机 J3 的 3V3 和 GND，同时用万用表并测该点。重新触发 HOLD，校正新事件后比较 CH2 与表读数。该点在标定区间外，属于外推。两点拟合的区间较窄，不能据此宣称 0–12 V 全量程精度。万用表只能验证稳定电压，无法验证 5 ms 脉宽或瞬态最低值。

## 复核交付文件

```powershell
python RevC/tools/verify.py
python RevC/tools/test_calibrate.py -v
```

第一条只读核对哈希、CRC、BOM、坐标、工程焊盘及规约，读取存档的检查结果。原生 DRC 在 EDA 中执行，后续改板须重铺铜并重新检查。第二条运行 5 组模拟校准测试。placement.js 与 copper.py 保存本次选定的布局、层、线宽、过孔和逐条折点，copper.py 只在 build/revc 生成坐标清单，不调用自动布线。原有愿望生成命令仍针对原版，新版以本目录下的原生工程为准。
