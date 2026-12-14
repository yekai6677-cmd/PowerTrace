# PowerTrace · 低压电源跌落记录仪生成器

#嘉立创EDA AI生态热身赛

[DeepSeek-V4.1-Flash 开发记录与软件实测](docs/deepseek/README.md) · [调用时间线](docs/deepseek/2026-12-14/workbuddy/events.json) · [本地复核脚本](docs/deepseek/2026-12-14/verify.py)

> 舵机启动时开发板偶尔复位。能不能做个小盒子，把复位前后的 5 V 电压留下来？

PowerTrace 记录低压电源跌落，FaultBox 产生可重复的测试信号。主机与测试源各用一颗 STM32。用户追加“再看一下电源端”时，工具会在原工程副本上增加第二路。分板版本各自供电，合板版本共用一个 USB-C。

**Rev E 紧凑合板**　[工程与装配说明](RevE/README.md) · [同尺度打印对比](RevE/docs/Size-DE.pdf) · [可编辑工程](RevE/hardware/PowerTrace-E.epro) · [制造文件](RevE/fabrication/PowerTrace-E/)。重新布局 55 件，缩至 47 × 49 mm，板框面积减少 26.6%。原理图、BOM、针序和固件不变。

**Rev D 合板**　[接线、烧录与三档万用表核对](RevD/README.md) · [导入嘉立创 EDA](RevD/hardware/PowerTrace-D.epro) · [顶面布线](RevD/docs/PowerTrace-D-top-copper.png) · [单板制造包](RevD/fabrication/PowerTrace-D/)。56 × 56 mm，59 个器件全部从顶面装配。外测前拔掉 J6 的两只跳帽并断开 J9。

**Rev C 主用固件**　[STM32CubeMX + Keil 5 + HAL 两板工程](RevC/STM32/README.md) · [主机 HEX](RevC/STM32/Images/PowerTraceC.hex) · [测试源 HEX](RevC/STM32/Images/FaultBoxC.hex)。两份工程均已在 µVision 中复编译，原版固件、设计文件及生成用例仍保留。

**双通道 Rev C**　[打开主机和 FaultBox 新工程](RevC/README.md) · [主机布线](RevC/docs/PowerTrace-C-top-copper.png) · [测试源布线](RevC/docs/FaultBox-C-top-copper.png)。本次在 B 版与测试源副本上重新布局、手工布线并引入双通道离线校准。下方原始版本和复现用例仍可独立使用。

**当前进度**　原生可编辑工程、制造包、可编译固件、上位机和五个用例均已提交。嘉立创 EDA 专业版已完成三次生成复跑。尚未打样、烧录或做电气实测。软件回放中的合成数据带有明确标志。

[42 秒演示视频](docs/walkthrough.mp4) · [万用表现场演示与接线](docs/bench.md) · [复现记录](docs/replay.json) · [工程原理与边界](docs/design.md)

![双通道主机的嘉立创 EDA 二维预览](docs/PowerTrace-B-pcb.png)

## 先体验，再制板

从仓库根目录运行。离线回放不需要仪器、EDA 账号或模型密钥。

```sh
python studio/studio.py
python tests/acceptance.py
```

Studio 默认打开合成波形。切换 5 ms、20 ms 和长跌落，移动光标读电压，再把数据导出 CSV 并重新打开。样例文件为 [synthetic-5ms.csv](examples/synthetic-5ms.csv)。实时串口需额外安装 `python -m pip install -r studio/requirements.txt`。

## 选哪两块板

需要比较电源端和负载端时选 B 版主机。只做单点演示可选 A 版。**两版主机二选一，另配一块 FaultBox**。原生工程按目录保存，需要下载整个仓库并解压，打开对应的 `.eprj3`，保留同级的 sch、pcb、panel 目录。A 和 B 共享工程身份，建议先关闭一个版本再打开另一个。

| 版本 | 主控与外形 | 原理图预览 | 原生工程 | 制造文件 | 固件 |
|---|---|---|---|---|---|
| A 单通道 | STM32G030C8T6 · 56 × 40 mm | [查看](docs/PowerTrace-sch.png) | [PowerTrace](hardware/PowerTrace) | [A 版](fabrication/PowerTrace) | [BIN](firmware/bin/PowerTrace.bin) |
| B 双通道 | STM32G030C8T6 · 56 × 40 mm | [查看](docs/PowerTrace-B-sch.png) | [PowerTrace-B](hardware/PowerTrace-B) | [B 版](fabrication/PowerTrace-B) | [BIN](firmware/bin/PowerTrace-B.bin) |
| 故障源 | STM32G030F6P6 · 50 × 35 mm | [查看](docs/FaultBox-sch.png) | [FaultBox](hardware/FaultBox) | [测试源](fabrication/FaultBox) | [BIN](firmware/bin/FaultBox.bin) |

每份制造包有 Gerber.zip、BOM.csv、CPL.csv 和 verification.json。均为双层板，坐标单位 mm，顶面装配。PCB 预览是 EDA 渲染。OLED、线材和下载器在板外采购。工厂下单前请按 [装配检查](docs/bench.md) 复核实物接口、封装、钢网、板厚和装配方向。

## 许愿与复现

在 AI 编程助手中打开本仓库，按 [AGENTS.md](AGENTS.md) 把用户的一句话拆成可确认的约束。这里给出在普通终端也能运行的受限中文解释器。它通过关键词、数值检查和器件模板实现 PowerTrace 这一产品族的生成与改版。设计阶段使用 Codex（GPT-6）和 [嘉立创 EDA CLI Skill](https://github.com/easyeda/easyeda-cli-skill)。回归运行使用本地规则、原生 EDA 和确定性脚本，不调用云模型。

需要 Python 3.10+、Node.js 18+。本次环境为 Windows、Python 3.15、Node.js 24.24、嘉立创 EDA 专业版 4.1.128 半离线模式。下列命令默认只计算方案，输出包含引脚和料号的 `build/plan.json`。输入为案例名或原句。

```sh
python agent/wish.py "保留原接口，增加第二路电压对照电源端和负载端"
python agent/wish.py base
python agent/wish.py upgrade
python agent/wish.py source
python agent/wish.py conflict
python agent/wish.py range
```

| [输入案例](examples/cases.json) | 预期结果 | 已复跑的终态 |
|---|---|---|
| base · 供电复位 | 单通道，10 kS/s 目标，20 + 80 ms | 29 器件，143 焊盘 |
| upgrade · 保留原接口并加第二路 | PA1 接入 AN2 | 34 器件，154 焊盘，原板框、29 器件、226 段铜线与 34 个过孔保持 |
| source · 万用表演示 | 5 键 STM32 测试源 | 26 器件，96 焊盘 |
| conflict · 增加通道同时移动 USB-C | 拒绝改动锁定接口 | 退出码 2，未调用编辑器 |
| range · 24 V 输入 | 超出 0–12 V | 退出码 2，未调用编辑器 |

**生成真实工程**　打开专业版，确认半离线工作目录可用、已登录且可以访问器件库。将 LCEDA_CLI 设为本机可执行文件路径，也可将 lceda-pro 加入 PATH。以下为 PowerShell 示例。

```powershell
$env:LCEDA_CLI = "D:/eda/lceda-pro/lceda-pro.exe"
python agent/wish.py base --eda
python agent/wish.py upgrade --eda
python agent/wish.py source --eda
```

每次运行输出独立的 `build/run-*/` 目录。base 和 source 在专业版项目目录创建带随机后缀的新工程，upgrade 读取随仓库提供的 A 版并复制后局部修改。请逐条运行，同一版本的中间文件共用 build 子目录。发生 DRC 或一致性错误时脚本停止，保留中间数据。不要直接把未完成的中间文件送厂。当前改版适用于本仓库已验证的基线。更改器件库版本、引脚或布局后应重新评估布线和锁定范围。

## 预算和验证

一套自焊样机按 [预算表](hardware/budget.json) 估算，包含主机、故障源、两款 PCB、OLED、下载器、线材和辅料。A 版约 127–191 元，B 版约 128–192 元。差额是按器件用量计算的约 1.09 元，零售起订量可能放大差额。未计商业贴片、外壳、人工或返工。尚未获取实际订单报价，若总价超过 200 元，保留设计，待使用者确认后再决定。

- `python tests/acceptance.py` 运行五个愿望，对照实有 BOM、板框、原有铜线、过孔、文件哈希、CSV 和串口解析。没有图形环境时会跳过 Tk 绘图测试。
- `node tests/logic.js` 用 Zig 0.13 编译实际固件的脉冲与触发状态机，执行理想输入回归。[构建说明](docs/design.md) 含依赖获取方法。
- 设计文件通过原生原理图检查、PCB DRC 和飞线检查。软件逻辑测试和串口模拟各有 100 次事件，均未接实物。采样误差、供电稳定性、插拔、实际事件捕获率和装配良率待验证。

[赛事页面](https://oshwhub.com/activities/ai-hardware-tool-ecosystem) · [试验记录空表](docs/bench-results.csv) · [GitHub 开发历史](https://github.com/yekai6677-cmd/PowerTrace/commits/main/)
