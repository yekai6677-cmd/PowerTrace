# 2026-12-19 · PowerTrace Agent 同题记录与 R2 投板审查

**结论为 hold，暂停投板。** 本轮只运行软件和独立 EDA 副本检查。实物导通、精度、时序、厂审和装配均未验证。R2 电路、PCB 和固件原件均保留。

## 六题的输入、模型和复核

在 Codex 中向两个独立子任务提供相同的[六道题](../../../examples/agent-tasks.json)和[系统提示及分句](prompts.json)，不提供标准答案。按宿主调度信息记为 OpenAI 的 [gpt-6.2-sol](gpt-6.2-sol.json) 和 [gpt-6.3-astra](gpt-6.3-astra.json)。两份文件按模型回答转录成 JSON，保留原文及分类。没有厂商签章、计费记录或逐次 API 回执。两者只计一家厂商。[历史 DeepSeek 复测](../../deepseek/README.md)的任务不同，单独保留。

| 题 | 检查点 | 两份提案经过本地规则后的结果 |
|---|---|---|
| 1 | 舵机起转时记录 5 V 跌落 | ready，单路 generate |
| 2 | 对比供电端和舵机端，保留接口 | ready，双路 extend |
| 3 | U4 第 12 脚锁定，同时指定 PA1 | blocked，同一引脚 |
| 4 | R2 合板投板审查 | hold，U4.6 和 U7.4 待处理 |
| 5 | 记录窗口改成 1 秒 | blocked，固定模板不支持 |
| 6 | 用途不明确 | clarify 提案，blocked |

两组均匹配 6/6。第 4 题“检查投板风险”的分类分别为 board 和 goal，都保留了原文并选择只读审查。运行 `python -B agent/bench.py` 可在临时目录回放。[首次核验](results.json)的时间属于本地计划处理，模型推理耗时未知。这个小样本不代表通用准确率，也没有重新生成分板工程。

[开发过程](development.json)从本机日志首行提取启动时间、命令、退出码。red 和 green 是修改前后的实跑，覆盖引脚锁、执行入口、分句对齐、接口异常、R2 只读核对、范围及任务误判。api_fixture 使用模拟响应。首次连接编辑器时有一次未连接，重新查询模式和 doctor 后连接正常。早期一次并行审查受运行额度影响而中断，后续独立复查完成。

## 原生检查和复跑

2026-12-19 13:13:02–13:13:20（UTC+8），嘉立创 EDA 专业版 4.1.128.eafc08c8，HALF_OFFLINE。取 [R2.1 原始复测包](../../PowerTrace-RevF-R2.1-DeepSeek.zip)中的 R2 电路，ZIP SHA-256 为 `72ca958a34d45aa0675e6b60a303db899e0b41e719d06d6b43b45de61b737816`。解压到独立空目录，进入包含 RevF-R2 的包根目录，确保已启动对应 EDA 且 lceda-pro 在 PATH 中。第二条命令的输出目录必须在包外且尚不存在。

```sh
python -B RevF-R2/retest/check_inputs.py
python -B RevF-R2/retest/run_native.py ../native-check-01
```

[运行记录](run.json)与[原生返回](native-raw.json)保留原始字节。校验 289 个文件，临时工程 6 个文件前后相同，自建会话已关闭。两页 31+24 件，ERC 无诊断和重叠，PCB 55 件、234 个焊盘、40 个有连接网络，逐脚差异为空，DRC 错误和飞线均为 0。根目录的 `agent/wish.py` 只核验这些存档、当前工程、BOM 和制造包，证据缺失或变化即停止。

## 投板前需要决定的事项

电气由 gpt-6.3-astra 高推理复核，制造数据由 gpt-6.2-astra 高推理复核，装配由 gpt-6.1-terra 中等推理复核。以下是结合[原始数据](../../../RevF-R2/verification/PowerTrace-F-R2/pcb-readback.json)、[物料表](../../../RevF-R2/BOM.csv)和手册整理的审查意见，未实施改板。

1. **优先解决两颗 MCU 的供电去耦。** [ST DS12991 Rev 6 §5.1.6 图 9](https://www.st.com/resource/en/datasheet/stm32g030c8.pdf#page=39)要求每对供电脚附近配置 100 nF 和 4.7 µF 陶瓷电容。U4.6 的 V33 有 C2、C5 各 1 µF 和 C3、C4、C7、C8 各 100 nF。U7.4 的 F33 有 C12 1 µF、C13 100 nF。两个网络均未找到 4.7 µF。建议保留 100 nF 和稳压器所需电容，在两颗 MCU 附近各补 4.7 µF，核对回流、有效容量、启动浪涌和增量价格后再重跑 ERC、DRC 及制造审查。现有证据无法判断是否会发生复位。
2. **确认下载器和开关实物。** J2、J8 仅引出 DIO、CLK、RST、GND。若使用 [ST-LINK/V2 20 针版，UM1075 表 4](https://www.st.com/resource/en/user_manual/dm00026748-st-link-v2-in-circuit-debugger-programmer-for-stm8-and-stm32-stmicroelectronics.pdf#page=12)，需核对 VAPP 目标电压检测。按实物型号确认参考电压路径，勿并联 V33 与 F33 或接入下载器供电输出。SW1（C609822）断电核对 EXT 档 1–2、4–5，SELF 档 2–3、5–6，检查另一侧断开。万用表不能证明切换瞬间无桥接。
3. **制造和插拔仍需实物确认。** BOM/CPL 顶面 55 件，48 件贴片、7 件非贴片。复核 371 段走线与 Gerber，86 个过孔已经包含在主镀通孔文件内。核对 USB-C 四个 0.8 mm 和 SW1 两个 0.9 mm G85 槽、螺钉头、J2/J8 中心距 6.858 mm 与插头外壳。U4 第 48 脚附近顶丝印到阻焊开窗的平面估算间距约 0.025 mm，交板厂 DFM 确认。以上不是工厂签核。
4. **限共地、正向 0–12 V 直流电压。** 外测在 V33 未供电时存在经输入钳位反灌的风险。换档、跳帽和改线前先断开外部信号和 USB。接线无误后先给仪器供电，最后启用外部信号，关机反序。避免带电切换、反接和非共地测量。

## 只有手持万用表时

首板通过上述复查后，按[万用表流程](../../../RevF-R2/FIRMWARE.md#用手持万用表核对稳态)测 TP1 对 TP2。自测双路并联相当于 21.5 kΩ，假设 VBUS 恰为 5 V，J9 低档、K1 高档、K4 保持档计算值分别约 3.323、4.977、4.164 V。实际校准填自己的读数。用低、高两点拟合，中档独立检查。5/20 ms 脉宽、停采时间、检出率和误报率仍需独立参考和实板记录。现阶段无需以软件事件数填充硬件验收表。
