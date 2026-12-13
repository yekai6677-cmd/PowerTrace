# 设计、构建与复验

## 设计依据与取舍

**记录板**　Type-C 的两个 CC 各用 5.1 kΩ 下拉，不请求高电压。ME6211C33M5G-N 提供 3.3 V。CH340N 在 3.3 V 供电方式下将 V3 与 VCC 相连，D+、D− 使用 USBLC6-2SC6。主机通过独立 USB 供电，即使被测设备暂时掉电，记录器也有机会把窗口保存下来。共地测量没有隔离能力。

- 每路 33 kΩ / 10 kΩ 分压，1 nF 滤波，BAT54S 接电源轨钳位。12 V 标称分到约 2.79 V。等效源阻约 7.67 kΩ，RC 时间常数约 7.67 µs。标称换算使用 3.3 V 参考和 4.3 倍比例。分压电阻公差、参考电压误差、钳位漏电、温度和源阻均会引入偏差。静态校准先测 V33，再用两个已知稳定电压核对增益。VREF_MV 可在 firmware/main.c 调整后重新构建。测量范围上限不是过压保证。
- STM32G030C8T6 采用复位后的 16 MHz HSI 时钟配置。TIM3 以 1600 个时钟周期产生更新事件，触发 ADC 扫描。ADC 使用同步分频与 39.5 周期采样设置，DMAMUX 请求 5，DMA 环形缓冲 1024 帧。双路版每帧先 PA0 后 PA1，有通道间采样时差。
- 采满前置数据且达到连续高电平条件后，CH1 低于门限连续 3 点才保留事件。保留首个低点之前 200 帧以及从该点开始 800 帧。宽度为第一次连续低于门限的点数乘 0.1 ms。最低电压取触发后整个窗口的最小值。后续跌落可能使最低值与第一段宽度属于不同波谷。
- 每帧一个或两个 16 位数值，RAM 中 DMA 环形区分别为 2048 或 4096 字节，链接脚本为栈预留至少 1792 字节，OLED 按页输出。W25Q32 采用每扇区一个事件的循环记录。1024 个 4 KiB 扇区，偏移 32 起存 1000 帧的毫伏值，最后写头，双路使用 4032 字节。掉电中的写入、老化和极端温度仍需实测。
- 保存、OLED 更新、串口发送和历史回读期间暂停采集，会漏掉间隔过短的连续事件。K5 特意保留约 2 秒的恢复间隔。存储失败时显示 RAM，串口仍发当前帧。上位机收到的帧数可能包含历史回放，统计检出率时按 ID 去重。

**故障源**　STM32G030F6P6 用 PA0–PA4 读按键、PA5 驱动 LED、PA6/PA7 控制两个 AO3400A。100 Ω 从 USB 接 OUT。分别接通 510 Ω 或 200 Ω 下拉。设实际供电为 U，接一只约 43 kΩ 输入时，令 R 为下拉电阻与 43 kΩ 并联，输出约为 U × R / (100 + R)。5.00 V 情况下，正常约 4.99 V，K2 与 K4 约 4.17 V，K3 约 3.33 V。数值随 USB 和负载变化。10 kHz SysTick 对应 50 和 200 个节拍。不能用软件节拍测试代替实际脉宽测量。

## 引脚和接口

| 主机 GPIO | 用途 | 故障源 GPIO | 用途 |
|---|---|---|---|
| PA0 / PA1 | CH1 / CH2，A 版 PA1 空置 | PA0–PA4 | K1–K5，低有效 |
| PA4 / PA5 / PA6 / PA7 | NOR CS / SCK / MISO / MOSI | PA5 | 输出状态灯 |
| PA8 | 事件指示 | PA6 / PA7 | 510 Ω / 200 Ω 开关 |
| PA9 / PA10 | USART1 TX / RX | PA13 / PA14 | SWDIO / SWCLK |
| PB6 / PB7 | OLED SCL / SDA | | |
| PA13 / PA14 | SWDIO / SWCLK | | |

## 构建和接口协议

使用 Python、Node.js 与 Zig 0.13.0 自带的 Clang/LLD。Python 获取的依赖和 ELF 都在被 Git 忽略的 build 目录。运行下列命令时需要联网下载依赖。Windows 示例从仓库根目录开始。

```powershell
python -m pip install --target build/zig ziglang==0.13.0
$env:ZIG = (Resolve-Path build/zig/ziglang/zig.exe).Path
python tools/build.py
node tests/logic.js
python tests/acceptance.py
```

[构建脚本](../tools/build.py) 校验 Arm CMSIS 5.9.0 和 ST 头文件的 SHA-256。已获取过的相同版本可以离线复用。若上游更新导致校验失败，需从原始仓库取得脚本记录的相同内容。依赖遵循各上游许可。启动、驱动和应用代码均在 firmware 内。三个固件都用 32 KiB Flash 和 8 KiB RAM 的保守链接上限，二进制按主控型号分开烧录。编译器还会检查静态内存与栈空间界限，实际最大调用栈待实测。

串口帧使用 ASCII。首行为 `PT1,事件号,通道数,门限毫伏,10000,200,1000`，随后 1000 行为单个毫伏值或两个逗号分隔的毫伏值。最后一行 `END,全部毫伏值之和`。校验和用于检错，无法排除所有错误。首行后的第 201 个样点标记 0 ms。CSV 的 source 字段区分 SYNTHETIC 和 UART，事件号不代表绝对时钟。单字符命令 r 读最新，< 读上一条，? 查门限，+ 与 - 调门限。

## 开发记录和可复验性

开发于 2026-12-13 启动。Codex（GPT-6）基于用户目标与手持万用表条件拆解产品，调用 easyeda-cli Skill，查询本机 doc api、器件库与封装后，在专业版半离线会话建立两个新工程。终端适配器是规则驱动，无法理解所有自然语言。用例中的型号、成本与 ADC 约束可在 [器件表](../hardware/parts.json)、[设计脚本](../agent/design.js)、[布局](../agent/layout.js) 和 [预算](../hardware/budget.json) 中审计。

1. 初稿原理图存在网格和 CH340N 属性警告，已调整坐标和名称显示。主机初次布线出现两处 USB 定位孔间距错误。封装将定位孔记作多层 FILL，路由器增加了对应的禁布区域，并在连接器附近将 VBUS 走线从 12 mil 收至 10 mil，复验通过。
2. 原生 DRC 无未连接飞线后才导出。pack.py 按首份稳定版本逐个比对原理图、PCB 焊盘、BOM、坐标、角度、层、钻孔和板框。编辑器有时省略画布及偏好默认项，交付副本按照本机格式检查器补入默认值并再次验证。跨文件引用提示另查工程清单。软件验证无法保证所有 DFM 条件，尚未做工厂工程审查、阻抗或实板 EMC 测试。
3. 在原工程解除 U4.12 的空脚标记，增加 J5、R9、R10、C10、D3，仅在空余空间布新线。旧板的 143 个焊盘网络只有该引脚由空闲变为 AN2。基线与 B 版均保存在 Git 中。锁定检查读取原生记录的 ID 和几何数据，比较原组件、板框、走线、过孔、既有丝印与焊盘网络。铜皮按新器件重算。实际 PCB 中软件可能合并或拆分共线段，路由器生成段数与编辑器持久化段数可能不同。
4. 记录了从命令行复跑到文件校验的 [摘要](replay.json)。每次新建会生成不同 UUID 和时间戳，不能要求跨次整包字节相同。制造包内的哈希用于核对本次交付文件。位于 [tests](../tests) 的测试覆盖锁定约束、五条愿望、C 状态机、协议、CSV 和界面。视频用 `python tools/video.py` 从这些输出和合成样例渲染，依赖 imageio-ffmpeg、微软雅黑字体。视频为软件流程回放。
5. 预算以自焊一套为口径，保留打样和起订余量。早期粗估上沿可能超过 200 元。未实时报价，不把估算当成交价。可调整预算文件中的板费和单价，运行愿望命令重新计算。

参考资料包括 [STM32G030C8](https://www.st.com/en/microcontrollers-microprocessors/stm32g030c8.html)、[STM32G030F6](https://www.st.com/en/microcontrollers-microprocessors/stm32g030f6.html)、[ST CMSIS Device G0](https://github.com/STMicroelectronics/cmsis-device-g0)、[ST 低层驱动](https://github.com/STMicroelectronics/stm32g0xx-hal-driver)、[Arm CMSIS 5](https://github.com/ARM-software/CMSIS_5) 与 [嘉立创 EDA CLI Skill](https://github.com/easyeda/easyeda-cli-skill)。元件库符号、封装、器件名称和上游工具归原权利人，未将它们作为自创成果。
