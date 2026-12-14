# PowerTrace Rev C · CubeMX 和 Keil 5 固件

本目录适配两块已经定版的 Rev C 板。没有改动 PCB、原理图、引脚或器件。每个工程都有独立的 CubeMX 配置、Keil 工程、应用代码和编译所需的 ST 驱动。**只改应用时直接用 Keil 打开，不必先生成代码。**

| 目标 | CubeMX 配置 | Keil 5 工程 | 烧录文件 |
|---|---|---|---|
| 主机 STM32G030C8T6 | [PowerTraceC.ioc](PowerTraceC/PowerTraceC.ioc) | [PowerTraceC.uvprojx](PowerTraceC/MDK-ARM/PowerTraceC.uvprojx) | [HEX](Images/PowerTraceC.hex) · [BIN](Images/PowerTraceC.bin) |
| 测试源 STM32G030F6P6 | [FaultBoxC.ioc](FaultBoxC/FaultBoxC.ioc) | [FaultBoxC.uvprojx](FaultBoxC/MDK-ARM/FaultBoxC.uvprojx) | [HEX](Images/FaultBoxC.hex) · [BIN](Images/FaultBoxC.bin) |

## 打开与修改

1. 解压整个目录。用 µVision 5 打开对应的 .uvprojx，选同名 Target，执行 Rebuild。两个工程已选择 Arm Compiler 6、MicroLIB、ST-LINK 和各自的片内 Flash 算法。输出在各自 MDK-ARM 下的同名子目录里。Images 保存此次复编译的快照，后续本机重新编译不会自动覆盖它。
2. 需要改外设时，分别用 STM32CubeMX 打开对应的 .ioc。保持 Project Manager 的 MDK-ARM V5 目标和 Keep User Code 选项，Generate Code 后回到 Keil 重编译。CubeMX 生成的 main.c 仅在 USER CODE 段引入 App，初始化完调用 App_Init，循环调用 App_Run。主要代码在 Keil 工程的 RevC 组。
3. 主机逻辑在 [App/app.c](PowerTraceC/App/app.c)、[detector.h](PowerTraceC/App/detector.h)、[journal.h](PowerTraceC/App/journal.h) 和 [screen.h](PowerTraceC/App/screen.h)。测试源逻辑在 [App/app.c](FaultBoxC/App/app.c) 和 [pulse.h](FaultBoxC/App/pulse.h)。外设操作采用 STM32G0 HAL，CubeMX 自带的底层支持文件随工程保留。
4. 两板均用 J2。方焊盘起依次为 3V3 目标电压参考、SWDIO、SWCLK、NRST、GND。独立 USB 供电时不要再接下载器电源输出。先确认芯片与工程一致，单独连接目标板，使用 Keil 的 Download。BIN 的起始地址为 0x08000000，HEX 自带地址。此处只完成软件检查，没有连接下载器或写入硬件。

## 引脚和功能

| 接口 | PowerTraceC | FaultBoxC |
|---|---|---|
| PA0、PA1 | ADC1 通道 0、1，依次为 AN1 和 AN2 | K1 和 K2 |
| PA2、PA3 | 未使用 | K3 和 K4 |
| PA4 | NOR 片选，启动拉高 | K5 |
| PA5、PA6、PA7 | SPI1 时钟、MISO、MOSI | 状态灯、GA、GB |
| PA8 | 事件灯 | 未使用 |
| PA9、PA10 | USART1 发送、接收，115200 8N1 | 未使用 |
| PB6、PB7 | I2C1 时钟、数据，SSD1306 地址 0x3C | 未引出 |
| PA13、PA14 | SWDIO、SWCLK | SWDIO、SWCLK |

两板使用内部 HSI16。TIM3 的预分频寄存器设为 0，自动重载寄存器为 1599，目标更新周期为 100 µs。主机每次更新触发一轮 12 位 ADC 顺序转换，先 IN1 后 IN2。目标每通道每秒 10,000 点，两通道存在转换时差。DMA1 通道 1 以半字为单位循环写入 1024 对数据，占 4096 字节。启动前通过 HAL 执行 ADC 自校准。

CH1 默认以 4.50 V 为下跌门限，保留触发前 200 点和触发起 800 点。沿用 PT1 串口格式及 r、<、+、−、? 指令，减号使用 ASCII 字符。SPI NOR 以 4 KB 扇区存储，写入数据并读回核对后再提交头部。无可用 Flash 时继续串口传输，OLED 缺失也可独立记录。写 Flash、更新显示、发送整帧和读取历史时暂停采样，下一次触发前需恢复正常电压并重新积累前置点。实际最小连续事件间距待测。

测试源 K1 取消输出，K2 和 K3 目标为 5 ms、20 ms，K4 短按约 3 秒、长按延长，K5 执行 100 次混合序列。按键按 1 ms 节拍扫描并消抖，TIM3 中断控制脉冲边沿。稳态电压可用手持万用表核对，短脉冲宽度需另用合适仪器验证。万用表两点修正仍在导出 CSV 后进行，与 MCU 内部 ADC 自校准相互独立。

## 实际编译和复验

使用 STM32CubeMX 6.19.0、[STM32CubeG0 v1.6.3](https://github.com/STMicroelectronics/STM32CubeG0/tree/v1.6.3)、Keil µVision 5.43、Arm Compiler 6.24、ARM.CMSIS 5.8.0 和 [Keil.STM32G0xx_DFP 2.1.0](https://www.keil.arm.com/packs/stm32g0xx_dfp-keil/overview/)。第三方源码及其许可证位于两工程的 Drivers 目录。芯片封装和存储容量参见 [ST 数据手册](https://www.st.com/resource/en/datasheet/stm32g030c8.pdf)。

| 工程 | BIN 字节 / Flash 容量 | RW + ZI 字节 / RAM 容量 | Keil Rebuild |
|---|---:|---:|---|
| [主机日志](Images/PowerTraceC.txt) | 26232 / 65536 | 6528 / 8192 | 0 错误，0 警告 |
| [测试源日志](Images/FaultBoxC.txt) | 5184 / 32768 | 1416 / 8192 | 0 错误，0 警告 |

RAM 数字包含 1280 字节预留栈，堆为 0。此为链接结果，尚未测量运行时栈峰值。交付的 HEX 和 BIN 由 µVision 及其配套 FromELF 生成。已在独立目录用 CubeMX 重新生成并比较 .ioc、.uvprojx、主程序和应用入口，重新编译并比对交付镜像。CubeMX 命令行载入时记录过 RIF 虚拟引脚和主机 DMA 可选参数提示，在同一会话切换工程时还出现过界面下拉框异常。分别载入两个工程后生成成功，检查生成的 ADC 两个通道、DMA 请求、循环模式、位宽、定时器和中断入口均符合配置。CubeMX 的通用 CompilerLinker 字段为 GCC，实际编译器由 MDK 工程的 uAC6 和 Keil 日志确认。

可选的只读核验命令为 `python verify.py`。脚本对照工程文件、时钟、驱动设置、中断、固件向量、Intel HEX 校验和与 BIN 内容。在完整仓库中还对照两板 PCB 焊盘记录。编译和烧录无需 Python。
