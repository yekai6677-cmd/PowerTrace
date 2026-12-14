# PowerTrace Duo · Rev D 合板

**外测前，拔掉 J6 的两只跳帽并断开 J9。** J7 只接高阻测量输入或万用表电压档。J6 若还接通，外部电源会经 OUT 和 R13 回灌 USB，可能损坏设备。整板共地，无隔离，仅适用于共地、正向 0–12 V 低压直流。不要接市电、负压或未知共模电压。

一块 56 × 56 mm 的双层板集成双通道记录仪和 FaultBox。用一个 USB-C 供电并传输记录。装上两只跳帽就能让两路输入观察同一次跌落，拆下后可比较被测设备的供电端和负载端。相比 Rev C 两块裸板的 56 × 40 mm 与 50 × 35 mm，合计占板面积从 3990 降到 3136 mm²，减少 21.4%。不含外接 OLED、线缆或外壳。

| 交付物 | 文件 |
|---|---|
| 嘉立创 EDA 专业版 | [导入文件 .epro](hardware/PowerTrace-D.epro) · [本地工程入口](hardware/PowerTrace-D/PowerTrace.eprj3) |
| 原理图 | [P1 双通道主机](docs/P1.png) · [P2 测试源及回送](docs/P2.png) |
| PCB 布线 | [顶层](docs/PowerTrace-D-top-copper.png) · [底层](docs/PowerTrace-D-bottom-copper.png) |
| 丝印和装配 | [顶层](docs/PowerTrace-D-top-silk.png) · [底层](docs/PowerTrace-D-bottom-silk.png) · [位号、料号及估价](BOM.csv) |
| 制造文件 | [Gerber 和钻孔](fabrication/PowerTrace-D/Gerber.zip) · [BOM](fabrication/PowerTrace-D/BOM.csv) · [CPL](fabrication/PowerTrace-D/CPL.csv) |
| 设计证据 | [设计说明](DESIGN.md) · [检查表](CHECKLIST.md) · [验证结果与哈希](fabrication/PowerTrace-D/verification.json) · [逐脚对照](verification/PowerTrace-D/pad-diff.json) |

导入 .epro 时另取新名，例如 PowerTrace-D。直接打开本地 .eprj3 时保留同级所有子目录。仅使用本目录的单板制造包。**以下接线说明适用于 D 版**，旧文档中的两只 USB、两板间连接线和第二个 J2 只适用于分板设计。

![Rev D 顶层布线与器件位置](docs/PowerTrace-D-top-copper.png)

## 布局与预算

- 59 个器件全部从顶面装配。18 只电阻、14 只电容均为 0603。两只指示灯沿用 0805，排针从顶面插装，背面仍要焊通孔。两组 SWD 各自保留 5 针。J1 接 5 V，U1 供主机，U6 供测试源，V33 与 F33 不并接。
- 主机 P1 与 Rev C 原页相同。右移 J4、J5，给 J6 和输入走线留空间。将测试源的按键排在上沿，调开 U6、C11、C13 和 R12，缩短去耦路径并避开调试口。IN1、IN2 走顶层，测试源的供电和回送线沿外围，底层铺地。保留 32 个主机器件的位置及方向、198 段走线、40 个过孔和全部 16 条原规则。
- 板上器件按实际用量估算 45.45 元。按自焊一套计入打样、运费、OLED、下载器、线材、起订量、备件及 3 只跳帽后约 **121–193 元**。沿用前版预算，未取得工厂报价，不含代贴服务。若实际报价超出 200 元，先确认再决定，不自行减配。

## 接线及下载

| 位号 / 顶层丝印 | 从方焊盘 1 脚起 | 用途 |
|---|---|---|
| J2 / SWD A | 3V3、DIO、CLK、RST、GND | U4 记录仪，STM32G030C8T6 |
| J8 / SWD B | 3V3、DIO、CLK、RST、GND | U7 测试源，STM32G030F6P6 |
| J3 / OLED | GND、3V3、SCL、SDA | 主机 I²C 时钟、数据，建议排线外接，先核对模块针序 |
| J4、J5 | IN1 或 IN2、GND | 外测输入。默认由 CH1 触发，CH2 随帧记录 |
| J6 | IN1、OUT、OUT、IN2 | 1–2 回送 CH1，3–4 回送 CH2，两个跳帽独立。2–3 同网 |
| J7 | OUT、GND | 测试源输出，供电压表并测，禁止带负载 |
| J9 / CAL | DB、GND | DB 为 Q2 漏极。闭合经 R15 保持低档，日常测试断开 |

3V3 为对应芯片的目标电压参考，DIO、CLK、RST 分别为 SWDIO、SWCLK、NRST，GND 为公共地。用 USB 供电时不要从调试器再次供电。通过 J2、J8 分别烧录，不能把两套时钟或数据线并联。K1 的 RESET 用于停止测试序列，与两个 SWD 复位脚分开。

两颗芯片的所有焊盘已与原固件对应的 Rev C 网络核对，沿用 [CubeMX、Keil 5 与 HAL 工程](../RevC/STM32/README.md)。无需替代开发环境。完整仓库内的工程和镜像如下。

| 目标 | CubeMX | Keil 5 | 固件 |
|---|---|---|---|
| U4 / J2 | [PowerTraceC.ioc](../RevC/STM32/PowerTraceC/PowerTraceC.ioc) | [PowerTraceC.uvprojx](../RevC/STM32/PowerTraceC/MDK-ARM/PowerTraceC.uvprojx) | [主机 HEX](../RevC/STM32/Images/PowerTraceC.hex) |
| U7 / J8 | [FaultBoxC.ioc](../RevC/STM32/FaultBoxC/FaultBoxC.ioc) | [FaultBoxC.uvprojx](../RevC/STM32/FaultBoxC/MDK-ARM/FaultBoxC.uvprojx) | [测试源 HEX](../RevC/STM32/Images/FaultBoxC.hex) |

## 只有手持万用表时如何演示

1. 焊好后断电检查极性、焊桥和供电短路。先不装跳帽，不接外部信号。确认 USB 5 V 和两路 3.3 V 正常，再分别下载两份程序。断电后在 J6 装好 1–2、3–4 两只跳帽，J9 保持断开。万用表用直流电压档，红笔接 J7 的 OUT，黑笔接 GND。
2. J1 连接电脑，打开 [Studio](../studio/studio.py) 的实际串口，115200 8N1，退出模拟模式。按 RESET，记录表上高档。按 HOLD 可看两路同时跌落和事件编号，长按至表读数稳定。松开恢复高档。重复触发前要等上一帧完成传输并恢复高电平。
3. 按 5 ms、20 ms 或 x100 可演示单次事件和混合序列。主机默认门限为 4.50 V，高档须高于门限至少 60 mV，目标低档应低于门限。必要时用串口 + 或 - 调整。USB 供电不同会改变档位。采样目标为每通道 10 kS/s，两路顺序转换，未做实机计时。万用表可核对稳态值，无法独立证明短脉宽或瞬态最低值。

### 用第三档检查校准结果

J6 双路接通时，两组 43 kΩ 分压器并联约为 21.5 kΩ。5.000 V 供电，忽略开关导通电阻、表内阻和漏电时，OUT 约等于 5 / (1 + 100 / 21500 + 100 / R) V。R 为接地支路阻值。下表是计算示例，**实际标定必须使用表读数**。

| 档位 | 操作 | R | 理论 OUT | 作用 |
|---|---|---|---|---|
| 常态 | RESET，J9 断开 | 开路 | 4.977 V | 标定上端 |
| CAL | 停止序列，仅闭合 J9 | 200 Ω | 3.323 V | 标定下端 |
| HOLD | J9 断开，长按 HOLD | 510 Ω | 4.164 V | 独立核对点 |

1. 在同一次上电、同一供电和接线下，按 RESET 取消序列，记高档。保持两路回送，无外接信号。接通 J9 并等表稳定，记录低档，保存这次跌落的原始 UART 双通道文件为 cal.csv。可预先在 J9 上接绝缘开关进行切换。闭合时不要再按其他测试键。接触抖动导致平台不稳时须断开、恢复常态并重录。
2. 断开 J9，恢复高档。长按 HOLD，等表稳定后记中档，将新事件另存为 hold.csv。HOLD 的表读数不参与拟合，可检验修正前后与万用表的偏差。两次记录都必须含触发前高档与触发后完整低档。
3. 在完整仓库根目录运行下列示例。将 4977、3323、4164 换成实测的高、低、中档毫伏数。第二个 hold.csv 是待修正文件，也可换成同一次测试的其他原始 UART 事件。

```powershell
python RevD/tools/three_levels.py cal.csv 4977 3323 hold.csv 4164 hold.csv corrected.csv
```

程序仅在电脑上运行，复用 Rev C 的 CSV 校准代码。它分别拟合两路，输出 corrected.csv 和 corrected.json，列出独立 HOLD 点的有符号偏差、超出校准区间的点数及文件哈希。板上触发值、显示和原始记录保持不变。若某一路误差变大，先核对接线、供电、万用表量程及重复性。换板或更改供电后重新标定。

保留 7 只 0.1% 电阻。两路分压电阻公差对应的最坏比例误差约 0.154%，未计 ADC 参考、噪声、温度、漏电和仪表误差。增加 J9 后理论校准跨度从约 0.81 V 扩至 1.65 V。局部拟合和一个核对点不能证明 0–12 V 全量程精度。

## 复验与限制

使用嘉立创 EDA 专业版 4.1.128、easyeda-cli 与 edaflow 完成原生工程和制造导出。两页 ERC、器件重叠、PCB DRC、飞线和 242 个焊盘的网络差异均为 0。CLI 格式校验为 0 错误、0 警告，每份文档各有一条跨文档引用提示，已在工程索引逐项核对。顶底预览来自生产层，背面按从板背观察的方向镜像。手工布局和走线坐标见 [placement.js](tools/placement.js) 与 [copper.py](tools/copper.py)，以可编辑工程和制造文件为准。

```powershell
python RevD/tools/verify.py
python RevD/tools/test_three_levels.py -v
python RevC/STM32/verify.py
```

第一条离线核对归档工程、制造文件、两页位号、焊盘、走线、过孔、SHA-256 和已保存的原生检查结果。第二条只跑合成数据，第三条检查原有固件工程和镜像。改板后需在 EDA 重建铺铜并复跑原生检查。

送厂前还需板厂 DFM、复核 Type-C 外伸轮廓及槽孔、板厚和壳体开口，核对顶面贴装方向、通孔排针及跳帽的实际插拔空间。尚未下单、烧录、通电或实测。共用 USB 导致的串扰与热漂、动态响应和连续事件记录能力仍待样板验证。
