# PowerTrace Duo · Rev E 紧凑合板

双通道主机和 FaultBox 共用一块 **47 × 49 mm** 的双层板。相较 [Rev D](../RevD/README.md)，宽度少 9 mm，高度少 7 mm，板框面积减少 833 mm²。原有两页原理图、59 个器件、全部网络、针序和功能保持不变。

**外测前拔掉 J6 的两只跳帽，断开 J9。** 板上没有自动隔离，回送未断开时，外部电压可能经 R13 回灌 USB。仅接 0–12 V 共地正向直流。J7 供万用表电压档或高阻输入测量。

[同尺度对比及 1:1 打印图](docs/Size-DE.pdf) · [导入嘉立创 EDA 的 .epro 工程](hardware/PowerTrace-E.epro) · [可编辑本地工程](hardware/PowerTrace-E/PowerTrace.eprj3) · [制造文件](fabrication/PowerTrace-E/)

![紧凑版顶层手工布线和器件位置](docs/PowerTrace-E-top-copper.png)

| 项目 | Rev D | Rev E |
|---|---:|---:|
| 板框 | 56 × 56 mm | 47 × 49 mm |
| 矩形占板面积 | 3,136 mm² | 2,303 mm² |
| 顶面安装器件 / 0603 阻容 | 59 / 32 | 59 / 32 |
| 按键中心距 | 10.92 mm | 9.27 mm |
| 铜线中心线长度合计 | 984.97 mm | 920.80 mm |
| SPI 时钟走线长度 | 5.56 mm | 3.52 mm |
| 过孔数 | 67 | 69 |

用嘉立创 EDA 专业版 4.1.128、easyeda-cli 和 edaflow 在 Rev D 副本上调整。保留 J1、U2、R1、R2 的位置，重新安排其余 55 件，保持原有方向。主机与 NOR 移向中心，双路模拟采样线留在顶层。调整去耦、复位、调试和回送区后重新逐网布线。保留 16 条 PCB 规则、41 段原走线及 7 个原过孔。完整对照见 [设计记录](DESIGN.md) 与 [对象差异](verification/PowerTrace-E/lock.json)。

## 打开和装配

- 导入 .epro 时另取新名，如 PowerTrace-E。使用 .eprj3 须保留所在目录和所有子目录，内部工程名仍为 PowerTrace。制造仅使用 E 版文件。打样上传 [Gerber.zip](fabrication/PowerTrace-E/Gerber.zip)，其中含外形与钻孔。另附 [贴装 BOM](fabrication/PowerTrace-E/BOM.csv)、[坐标 CPL](fabrication/PowerTrace-E/CPL.csv)、[逐件成本和立创料号](BOM.csv)。
- [原理图 P1 主机](docs/P1.png) · [P2 测试源](docs/P2.png) · [顶层丝印](docs/PowerTrace-E-top-silk.png) · [底层布线](docs/PowerTrace-E-bottom-copper.png) · [底层丝印](docs/PowerTrace-E-bottom-silk.png)。底面按从板背观察显示。
- 先按 A4 实际大小打印对照 PDF，量取 50 mm 校验线。核对 Type-C 外伸、板厚、槽孔、外壳和接线空间。全部器件从顶面装，18 个电阻、14 个电容为 0603，两只 LED 沿用 0805。U5 建议早于 R17 焊接。排针最后插装，从背面焊接。OLED 建议用排线引出。
- 两组 SWD 排针中心线相距 4.70 mm。J4 与 J6、J6 与 J5 最邻近针脚的中心间距分别为 3.30 和 3.38 mm，仍需核实实际插头和跳帽外壳。未下单，按原用量估算板上器件 45.45 元，自焊含附件一套约 121–193 元。尚无工厂实时报价，若超 200 元先确认。

## 接线和烧录

从方焊盘 1 脚开始读，板上文字和朝向以本版图为准。J1 接 USB-C 5 V 和串口，主机和测试源各有稳压器。下载器仅以相应的 3V3 为电压参考，USB 供电时不从下载器再供电。

| 位置 | 1 脚起 | 用法 |
|---|---|---|
| J2 下排 SWD A | 3V3、DIO、CLK、RST、GND | 连接 U4 主机，烧录 [PowerTraceC.hex](../RevC/STM32/Images/PowerTraceC.hex) |
| J8 上排 SWD B | 3V3、DIO、CLK、RST、GND | 连接 U7 测试源，烧录 [FaultBoxC.hex](../RevC/STM32/Images/FaultBoxC.hex) |
| J3 OLED | GND、3V3、SCL、SDA | 对照显示模块的 I²C 时钟和数据针序 |
| J4、J5 | IN1 或 IN2、GND | 共地双输入，默认 CH1 跌破 4.50 V 触发 |
| J6 | IN1、OUT、OUT、IN2 | 跳帽 1–2 接通 CH1，3–4 接通 CH2 |
| J7 | OUT、GND | 万用表直流电压档并接 |
| J9 CAL | DB、GND | DB 为 Q2 漏极，闭合低档，日常测试断开 |

DIO、CLK、RST 为 SWDIO、SWCLK、NRST，GND 是公共地。两套 [CubeMX / Keil 5 / HAL 工程](../RevC/STM32/README.md) 和烧录镜像均沿用原版。测试时不要接外部信号，J6 两只跳帽接好，J9 断开，使用 RESET、5 ms、20 ms、HOLD、x100。J9 仅在 RESET 停止序列后用来保持校准低档。详见 [三档万用表操作说明](../RevD/README.md#只有手持万用表时如何演示) 和 [校准工具](../RevD/tools/three_levels.py)。双通道目标采样率每路 10 kS/s。手持万用表只能核对稳态，短脉冲、噪声和动态精度仍需实测。

## 复验

原生两页 ERC、组件重叠、完整 PCB DRC、未连接和逐脚差异均为 0。CLI 格式校验无错误和警告，每份设计文档的跨文件引用信息已与工程索引核对。[检查结果](fabrication/PowerTrace-E/verification.json) · [逐脚网络](verification/PowerTrace-E/pad-diff.json) · [检查表](CHECKLIST.md)。尚未做板厂 DFM、样板烧录、通电或实物精度验证。

在完整仓库根目录用以下命令复查归档工程、制造文件、原有两份 HAL 镜像和模拟校准用例。第一条读取归档原生检查结果，改板后需在 EDA 中重新铺铜及检查。

```powershell
python RevE/tools/verify.py
python RevC/STM32/verify.py
python RevD/tools/test_three_levels.py
```

