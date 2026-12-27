# PowerTrace Rev F R3 双 MCU 同步固件

#嘉立创EDA AI生态热身赛

**进度**　两颗 MCU 的 C / HAL 程序已通过桌面联调和 Keil 离线构建。[R3.3 首板 U4 烧录与回读](../docs/bench-r33/u4-01/)通过。[U7 也已完成实板烧录与回读](../docs/bench-r33/u7-01/)。COM7 收发通过，枚举稳定性、外置存储和双机联动仍待验证。R3 原理图和 PCB 仍是提交 0a1a8af 中的送审版本。R2、R2.1、R2.1.1 继续独立保留。硬件送审目录中的“仅完成同步硬件”描述送审时状态。

[U7 测试源](U7/app.c) · [U4 记录仪](U4/app.c) · [Flash 记录](U4/journal.h) · [串口协议](PROTOCOL.md) · [测试和编译记录](runs/README.md) · [目标验收表](../docs/competition-acceptance.md)

## 能回答什么问题

自测时一条线标记板载测试源何时加负载。记录仪既数标记，也按电压阈值独立检测跌落。标记与电压条件都满足时，波形附带本次启动内的边沿编号和采样帧差。即使本次没有波形，串口仍可查看观察到的边沿总数和其中发生在停采阶段的数量。

板上 SW1 没有档位反馈。外测时不要同时操作注入按键。时间相近的无关事件也可能配对。该线不传递命令、注入档位或跨重启序号。未观察到的脉冲、IRQ 合并或干扰均无法仅凭板端计数推断。

## 在电脑上复现

安装 Git、Python 3.10+、支持 C11 的 GCC 并加入 PATH，Windows 可使用 MinGW-w64。验证 `python --version`、`gcc --version`。使用完整仓库，保留 Rev C 的 HAL、启动文件和 R2.1.1 的旧格式写入程序。无需额外 Python 依赖。

```sh
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
```

| 案例 | 命令 | 预期结果 |
|---|---|---|
| U7 负载与标记 | `python -B RevF-R3-Sync/tests/run.py source` | `PASS U7`。K2、K3 分别为 50、200 个定时器节拍，长按、复位和 100 段连发均与标记一致 |
| U4 同步状态 | `python -B RevF-R3-Sync/tests/run.py receiver` | `PASS U4`。查询保持布防，停采期注入的 1 个下降沿计入单独计数，不生成波形 |
| 两端联动与回读 | `python -B RevF-R3-Sync/tests/run.py pair` | 100 个合成边沿中故意省略第 43 次电压跌落。事件 99 配到边沿 100。重启回读、损坏拒收、旧记录和 zlib 校验通过 |
| 镜像检查 | `python -B RevF-R3-Sync/verify.py` | U4 40,120 B，U7 5,312 B。两组 HEX 与 BIN 一致，中断向量与链接记录一致 |
| 独立工程 | `python -B RevF-R3-Sync/prepare.py build/R3Sync` | 在尚不存在的目录内生成 U4 和 U7 两个 `.uvprojx`，打印两条工程路径 |

均应退出 0。也可执行 `python -B RevF-R3-Sync/tests/run.py` 一次跑前三项。仿真直接编译 U4、U7 应用源文件，通过模拟 GPIO、DMA、外部 Flash 和串口驱动程序。测试不模拟真实板的晶振偏差、模拟响应、ISR 延迟和 Flash 擦写耗时。

## Keil 5 工程与镜像

使用上表最后一条命令，输出目录已存在时请改用新名称。在 Keil 中打开对应工程，选择 Rebuild。开发侧使用 Arm Compiler 6.24 和 Keil.STM32G0xx_DFP 2.1.0。保留基础工程目标名，核对芯片和工位后再操作。文件不可互换。

| 工位 | 新工程相对 build/R3Sync 的路径 | 归档 | 链接分配 RAM |
|---|---|---|---:|
| U4 主机，STM32G030C8T6，J2 | `U4/MDK-ARM/PowerTraceC.uvprojx` | [HEX](Images/U4-R3.hex) · [BIN](Images/U4-R3.bin) | 6,560 B |
| U7 测试源，STM32G030F6P6，J8 | `U7/MDK-ARM/FaultBoxC.uvprojx` | [HEX](Images/U7-R3.hex) · [BIN](Images/U7-R3.bin) | 1,416 B |

同步引脚由两个工程的 `App/app.c` 初始化。沿用基础工程的 CubeMX 配置，`.ioc` 未单独声明这些新引脚。U4 的 EXTI4_15 处理函数由应用提供，不要在 CubeMX 再生成同名中断函数。不要让其他外设复用 PB12 或共脚 PB7/PB8。修改 CubeMX 后需再次核对生成的工程。构建输出及二次复核方法见[构建记录](runs/README.md)。

## 只有手持万用表时

以下为将来的实板步骤。先按 [R3 原板检查](../RevF-R3/BENCH.md)核对焊接、下载器引脚、供电和 SW1 实物触点。未核对前勿通电。换线、切档、改跳帽前拔掉 USB、下载器和外部信号。电压档红线插 V/Ω，黑线插 COM。不可用电流档跨接测试点。

1. 断电，拔掉外部输入，J9 保持断开，SW1 切到已确认的 TEST。固定黑表笔到 TP2 地，红表笔到 TP9，同步线测量全程不移动探针。使用已核准的板上供电，下载器不送 3.3 V 或 5 V。
2. 确认两颗芯片装入对应程序后，用串口终端连接 CH340N，设为 115200、8N1。关闭其他占用串口的软件。发送单个小写 `y`，不加回车换行。K1（RESET）恢复高档后，TP9 应接近实测 V33，`SYNC` 第一个数应为 1。
3. 等待 `q` 返回 `R21,1,1,0,...`，表示 CH1 已布防。按住 K4（HOLD），等表稳定再读。若 V33 为 3.3 V，R19 和 R20 的理想分压约为 0.30 V。再发 `y`，预期第一个数为 0，边沿总数比按键前增加 1。持续按住不应重复累计。松开后等保持时间结束，电平恢复高。
4. K4 只用于看直流状态。K2 或 K3 试验前再次确认布防，逐次保存 `SAVED`、`PAIR`、`y`、`q` 原文。发 `r` 读最近记录，完整波形结束后再看配对行。读历史会暂时停采，期间不要按键。
5. 用表测 OUT 时先断电，把红线改夹 TP1，按硬件说明分次记录三档。原 R2.1.1 上位机没有专用同步统计界面，检查新字段用串口终端。记录板号、两颗固件哈希、表型号、实测 V33 与 TP9 高低电平。表无法验证边沿先后、5/20 ms 脉宽和漏记率。后续借到示波器后同时记录 TP1、TP9，另用独立参考计数。

[数据手册引脚图](https://www.st.com/resource/en/datasheet/stm32g030f6.pdf#page=29)与 [R3 设计记录](../RevF-R3/DESIGN.md)给出 U7 共脚和板上连接依据。不要把额外信号源接到 TP9，也不要手动短接 GPIO。
