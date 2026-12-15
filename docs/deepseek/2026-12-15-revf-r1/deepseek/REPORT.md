> WorkBuddy 原报告的公开副本。隐去本机路径和会话编号，原文的时间范围、模型自述、走线数和目录说法均保留。请结合[归档复核](../README.md)阅读。

# PowerTrace Rev F R1 独立工程复测报告（只读）

- **执行环境**：WorkBuddy / Windows；Python 3.13.14；嘉立创EDA专业版 4.1.128（桥接版本 `4.1.128.eafc08c8`，`versionMatch:true`，`HALF_OFFLINE`）。
- **模型标识**：运行环境未暴露可核验的模型 ID，**无法确认**。
- **执行时间**：2026-12-15 18:10–18:21（+08:00）。原生检查 `run.json` 记录 18:10:12.076819 → 18:10:30.370703。
- **唯一输入**：`PowerTrace-RevF-DeepSeek-R1.zip`，SHA-256 `935f85fa2ea3609bb3b334426de7ae024a807872fb50d1f38350f31c515c0706`，匹配。
- **解压**：全新目录 `rf-retest-20261215/`；解压前做了路径安全检查（无绝对路径/盘符/`..`/符号链接）。根 `SHA256SUMS` 为 `6b34f0bffd59b27be5fe4146c4f591c493506b555f1fb2c7d0ab0a5a43555869`，匹配；共 255 个文件，内置工程 `PowerTrace.epro` 为 `c2761d9d92f27e09c58303ce5c87d5be0bab793fa9f161b064b454b2082f4bf5`。
- **只读边界**：未改动解压的原工程、用户会话或制造/代码文件；测试在独立副本与新建目录中完成。测试前后 `check_inputs.py` 均输出 `SHA256 OK: 255 files`。

## 1. 本轮实际执行结果

| 步骤 | 性质 | 结果 |
|---|---|---|
| ZIP/清单/工程哈希校验 | 本轮实际执行 | ZIP、`SHA256SUMS`、epro 全部匹配 |
| `python -B RevF/retest/check_inputs.py` | 本轮实际执行 | PASS；测试前、测试后各一次一致 |
| `python -B RevF/tools/verify.py` | 本轮实际执行 | PASS：`PowerTrace-F 58 components, 244 pads, hashes and saved PCB OK` |
| `python -B RevF/retest/run_native.py ../RevF-DeepSeek-run01` | 本轮实际执行（独立副本 + 原生 CLI） | PASS：`native check, independent copy unchanged, session closed` |
| `python -B RevF/prepare.py` | 本轮实际执行 | 退出 0；生成 `PowerTraceF-check/MDK-ARM/PowerTraceC.uvprojx`（Rev C 工程覆盖 Rev F 的 `app.c`/`journal.h`） |
| `python -B RevF/tests/run.py` | 本轮实际执行，软件仿真 | 退出 0；合成事件/CRC/旧记录/擦除/越界/溢出/RAM 回退测试通过，Studio 解码 1000 对采样 |
| `python -B RevF/tests/ui.py` | 本轮实际执行 | **失败**：`ModuleNotFoundError: No module named 'tkinter'`，退出 1；未重试，GUI 未验证 |
| 独立静态解析与间距计算 | 本轮实际计算（基于包内/原生 PCB 数据） | 结果见下；不等同于板厂 DFM 或实测 |
| `RevF/verification/*.json`、包内截图、README 中的声明 | 包内存档 | 只作对照，未当作本轮执行结果 |

**本轮实际命令（工作目录均为解压后的包根目录，除分析脚本外）：**

```bash
sha256sum "PowerTrace-RevF-DeepSeek-R1.zip"
cd rf-retest-20261215
python -B RevF/retest/check_inputs.py
python -B RevF/tools/verify.py
python -B RevF/retest/run_native.py ../RevF-DeepSeek-run01
python -B RevF/prepare.py
python -B RevF/tests/run.py
python -B RevF/tests/ui.py
python -B RevF/retest/check_inputs.py
```

证据目录 `rf-evidence-20261215/` 内还执行了 `parse_native.py`、`geometry_check.py`、`clearance3.py`、`tpf_clear.py`、`diff_native.py` 等分析脚本（见第 6 节）。

**测试输出摘录（实跑）：**

```text
check_inputs: SHA256 OK: 255 files; epro c2761d9d92f27e09c58303ce5c87d5be0bab793fa9f161b064b454b2082f4bf5
verify.py:    PowerTrace-F 58 components, 244 pads, hashes and saved PCB OK
run_native:   PASS: native check, independent copy unchanged, session closed
run.py:       50 synthetic events; final summary bytes=25
              last PT1 bytes=10041
              200 ms model, 50 inputs: assumed stop 60 ms -> 50; 130 ms -> 25
              OK: trigger, modes, reread, legacy, CRC, erase, clipping, overrun, RAM fallback
              Studio decoded 1000 pairs, ID 51, synthetic 20 ms
ui.py:        ModuleNotFoundError: No module named 'tkinter'   （退出 1）
```

## 2. 原生 CLI 检查证据（本轮实跑）

- `run.json`：`passed:true`、`closed:true`、`copyUnchanged:true`、`manifest` 为 `6b34f0…43555869`。`PowerTrace.eprj3`、`pcb/PCB1.epcb2`、`sch/Schematic1/P1.esch2`、`P2.esch2`、`Schematic1.ecfg`、`panel/Panel1.epan2` 六个文件测试前后 SHA-256 分别一致（`3805e9e7…`、`55ab5fe5…`、`c1652bc4…`、`4439450d…`、`12144e72…`、`de3c7262…`）。
- 会话隔离（已隐去本机路径和会话编号）… 仅在临时目录打开独立副本，关闭后会话列表中已无该会话，原有用户窗口仍然存活。
- `native-raw.json`（SHA-256 `e65138a28ce88ba08195f88cb423049118690808994126b50d5fd4f09262c0b4`，`ok:true`，`durationMs:9355`）：
  - 两页原理图：P1 `checkedCount:34`、P2 `checkedCount:24`；`consistent:true`，`diagnostics:[]`、`overlaps:[]`、`uncheckedComponents:[]`。
  - 原理图 58 个器件、PCB 58 个器件；`pinMap` 共 244 行，原理图与 PCB 网络逐行一致，`diff:[]`；网络数 42。
  - 原生 PCB DRC：`passed`，`totalCount:0`，`failedItems:0`，8 个分组（Clearance Error、same footprint、Physical、Differential Pair、Connection、Netlist、Panel Interference、Creepage）均 0。
  - 飞线：`total:0`、`hasMore:false`。
- 工具诊断：`doctor.json` 为 connected/versionMatch；`HALF_OFFLINE`。各命令 `*.stderr.txt` 仅出现 Electron 的 `Most NODE_OPTIONs are not supported in packaged apps` 通用告警（约 158 字节），不是 EDA 业务报错。

## 3. 逐项核查

### 3.1 两页原理图

- 原生工具对 P1、P2 的 ERC、重叠和文档一致性检查均无报错；244 个器件引脚在原理图与 PCB 间无网络差异。由此确认两页图的网络表、连接关系与元件标识在本轮工具中自洽。
- 包内 `docs/P1.png`、`docs/P2.png` 与提取的局部截图只作为辅助查看；由于缩略图清晰度有限、未逐器件人工读图，模拟前端参数、电源去耦等**未做人工原理设计正确性签核**。
- `tests/run.py` 中的 Studio 解码属于 Python 软件仿真，不是硬件采样数据。

### 3.2 SW1 两档网络与封装

- 网络（原生网表 + PCB `pinMap`）：`SW1.1=EXT1`、`SW1.4=EXT2`、`SW1.2=IN1`、`SW1.5=IN2`、`SW1.3=OUT`、`SW1.6=OUT`，7、8 脚无网络。即双刀双掷的两组公共脚接 IN1/IN2，外测掷脚接 EXT1/EXT2，自测掷脚 3、6 并接至 OUT。
- 因此原理图/PCB 的连接**拓扑**支持：外测档 1–2、4–5 导通，自测档 2–3、5–6 导通，OUT 从外部端子隔离。这是静态连接结论，**开关内部触点是否按该方向导通、是否存在先接后断/桥接，只能靠实物通断测量确认**。
- 封装：SW1 坐落于 `(44.552, 17.272)` mm，封装为本地修改版 `93a5c7687c142912`（原库槽距 8.60 mm 被改为 8.20 mm，不能用原库封装直接覆盖）。两槽孔 0.90×1.50 mm、相对角 90°、槽中心 x=40.452/48.652 mm（间距 8.20 mm）、y=17.272 mm；6 个圆形脚孔 Ø1.00 mm、焊盘 Ø1.60 mm。`verify.py` 实跑与独立原生解析、Gerber 钻孔三者一致（Gerber PTH `T03 C0.900 G85` 两条槽，坐标与设计吻合）。
- **未验证**：XKB SS22D03L4（立创 C609822）实物样品的引脚编号/底视图方向、拨动方向、行程、接触电阻、绝缘、先接后断。下载的规格书 PDF 已渲染查看，但部分小字不清，不能代替样品万用表通断与插拔检查。

### 3.3 PCB 与 Gerber / 可制造性

- `verify.py` 实跑通过：包内 Gerber 与 PCB 的板框 50×49 mm、封装焊盘、槽孔、NPTH、坐标等比对 `mismatches:0`、无 error/warning。
- 独立核对：58 个器件、244 个电气焊盘；4 个测试点 TP1/TP2/TP3 在顶层、TP4 在底层，均有阻焊开窗，锡膏层无开窗（避免被钢网盖住）；H1/H2 为非金属化孔 Ø2.700 mm；SW1、J1 的槽孔/圆孔钻孔定义与 Gerber 钻孔文件一致。
- **未验证**：未做板厂 DFM/DFA 签核，未用真实封装/3D 模型检查高度和装配干涉。

### 3.4 安装、插拔与机械间距（本轮静态计算值，单位 mm；非板厂保证值）

- 板框 50×49 mm；安装孔 H1=(35.052, 3.5814)、H2=(46.482, 36.83)，Ø2.70 NPTH：孔边到板边分别 2.23、2.17；H1 到最近铜（GND 过孔）2.96；H2 到最近铜（底层 VBUS 线）2.00。
- **SW1 焊盘 8** 铜中心 x≈48.652，焊盘宽 1.40（半宽 0.70），铜边到右板边仅 **0.648 mm**（中心线距板边 1.348 mm），是右侧最贴边的铜；需确认铣边公差、阻焊和机械应力是否可接受，并建议首板重点目检该角。
- 测试点 Ø1.067 mm 铜盘：TP1(OUT) 边距 2.22，TP2(GND) 边距 2.22，TP3(VBUS) 边距 6.29，TP4(V33) 边距 6.32；异网最近间距：TP1–TP2 1.47，TP3 到最近异网 OUT 线 1.47，TP4 到最近 GND 过孔 1.42。
- J2–J8 中心距 6.858 mm（Rev E 4.699 mm），J4–J5 中心距 18.364 mm；SW1 中心到 J4/J5 约 10.49/7.87 mm。
- **未验证**：J4/J5 接线端子、J9 跳线帽、J3 OLED 排针、J2/J8 调试排针的实物插拔与针序；USB-C（J1）插头/母座配合、4 个外壳槽孔与连接器外壳固定脚配合、HDMI/线缆插拔时对 SW1/右侧铜的影响。装配高度（SW1 本体约 6.8×8.6 mm 占位、J1 伸出、OLED 模块、螺钉头）未在 3D 中检查；H1/H2 为非金属化且无接地环，机壳/螺钉不会自动获得 ESD 接地。

### 3.5 固件触发、存储与串口/显示盲区

以下来自本轮实际运行的 `RevF/tests/run.py`（软件仿真）以及对源码的静态核对，**不是目标板实测时间**。

- 采样：ADC1+DMA 单环 1024 帧，TIM3 产生 100 µs 节拍；单通道 CH1 报警检测，**CH2 不触发**。预触发 200 点 + 后触发 800 点（共 1 s）；后 800 点中低于门限的样本数 `low` 上限 800，超过 800 的持续低值只能显示满 800（以 `+` 标识），实际更长异常被窗口截断。
- 触发/武装：`Detector` 要求连续 10 个样本高于门限+60、且有效采样数≥200 后才重新武装；触发是首个低于门限的样本，触发后前 3 个样本内只要有一个 `>= limit` 就取消。该逻辑对纹波、单点毛刺和边沿抖动敏感，可能漏触发或误触发，仿真覆盖了基本触发/限幅，但未覆盖真实噪声分布。
- 模式（实读源码、仿真输出）：
  - 默认 `d`：保存后仅在 OLED 显示摘要，并向串口发摘要（仿真 25 字节）；**PC 端若要自动拿到完整波形，需要 `l` 模式**，否则必须发 `r/<` 读记录。
  - `b`：保存但不经 OLED 显示摘要，仍会写摘要；`l`：保存后主动把整条 PT1（仿真 10041 字节）发到串口。串口命令 `r/<` 会先停采再发送记录，读完后恢复采集。
- 盲区来源（均为单调采样环、停采后处理，无并行缓存）：
  1. 每个事件都先停采，执行 Flash 写入、可选 OLED 刷新、串口摘要，然后重启采集；重启后检测器重新武装还需 200 个有效采样（约 20 ms）。
  2. `l` 模式或 `r/<` 命令在发送 10041 字节期间不采集；按 115200 8N1 纯理论最低约 **0.87 s**，加上 Flash 读、格式化和阻塞超时只会更长。`d` 模式摘要很短，但 Flash 编程/OLED I²C 刷新仍是盲区。
  3. Flash 擦除最坏约 400 ms：`prepare_slot` 在槽位非全 0xFF 时会擦除一个 4 KB 扇区再做写入；环缓冲区用满后尤其容易命中。`event()` 在保存失败时回退为仅 RAM 发送，本身仍停采。
  4. `tests/run.py` 的 200 ms 主机模型只证明“若停采 60 ms，50 个输入可全收；若停采 130 ms，只能收 25 个”，说明连续 200 ms 事件不具保证；它不是硬件实测，不能当作板端实际停采时间。
- 统计量：`pause_ms/max_pause_ms/overruns` 只能反映软件记录到的停采与 DMA/ADC 溢出，**不会统计停采期间完全未采到的外部事件**。
- 本轮实际仿真核验通过的项目：触发、模式、重读、旧记录兼容（全 0xFF 旧头使用旧校验和）、CRC32 标记、擦除判定、限幅、溢出、RAM 回退、Studio 解码。以下均**未在真实目标板验证**：真实 ADC 噪声/阈值、12 V 输入下停采时间、W25Q32 实测擦写/掉电、OLED 实际刷新耗时、长时连续事件丢失率、串口阻塞/断线行为、校准精度与温漂（源码中阈值/换算为固定公式与参数，无逐板增益/偏置校准数据的验证）。

### 3.6 Rev E → Rev F 差异（以包内 Rev E 基准 vs Rev F 实读/原生数据）

| 项目 | Rev E | Rev F | 说明 |
|---|---|---|---|
| 板框 | 47×49 mm | 50×49 mm | 右侧加宽 3 mm，为开关/测试区留位 |
| 器件数（BOM/原理图/PCB） | 59 | 58 | 移除 J6、J7；新增 SW1；其余 57 个身份保留，54 件位置不变 |
| 位置变动 | — | J2、J5、J8 | J2–J8 中心距 4.699→6.858 mm；旋转角度无变化 |
| 焊盘/网络记录 | 242 行 | 244 行 | 保留器件中仅 J4.1 `IN1→EXT1`、J5.1 `IN2→EXT2`；新增 8 个 SW1 脚焊盘 |
| 网络数 | 40 | 42 | 新增 EXT1、EXT2 |
| 走线段数 | 389 | 388 | 新增 41、移除 42、**完全相同 347**（见下方归档差异） |
| 过孔 | 69 | 86 | 完全相同 68、新增 18、移除 1；GND 过孔 38→55（新增 17 个缝合孔） |
| 走线总长 | 约 920.79 mm（顶层 578.85 + 底层 341.94） | 约 938.36 mm（顶层 592.29 + 底层 346.07） | 底层仍有较长信号线，未测量回流/EMI 改善 |
| 新增测试/安装结构 | — | TP1–TP4、H1/H2 | TP1=OUT、TP2=GND、TP3=VBUS（顶层）、TP4=V33（底层）；H1/H2 为 Ø2.70 NPTH |
| J9 校准链 | 保留 | 保留 | DB/GND 常开；仅在停采后低电平校准使用，误短接/高电平风险仍需靠操作纪律规避 |
| 设计规则 | 16 条 | 16 条 | 归档 `lock.json` 记录 16 条规则、54 个锁定件 |

**归档记录差异（不影响 EDA 检查通过，但开发记录不完全可复现）**：包内 `RevF/verification/PowerTrace-F/lock.json`、`DESIGN.md`、`README.md` 写“保留 330 段原铜线”，`verify.py` 只断言 `lock.json` 中的存档值 `commonLines==330`，没有从两版重新比对。本轮用包内 `reference/RevE/real.json` 与直接解析的 Rev F 原生 PCB 逐条精确比对：**389 条中实际 347 条完全相同**（移除 42、新增 41）；过孔 68 条保留与存档一致。建议修正归档证据，避免把 330 当作真实保留数。

## 4. 首板故障风险优先级

**P0（首板通电/功能最可能出问题，建议先验证）**

1. **SW1 实物导通与方向未验证，且是外测/自测的唯一通道**：若引脚编号/底视图方向理解反了，或先接后断，会出现外测无信号、自测不连通、EXT 与 OUT 瞬间短接等情况；封装槽距为本地修改的 8.20 mm，需实际装件确认槽孔/引脚无应力。首板先用限流源、不焊或断开通道路，逐档测 1–2/4–5 与 2–3/5–6 通断、异档绝缘与切换过程桥接。
2. **外部接口没有电气隔离/保护，热切换会直接形成短路路径**：J4/J5 经 SW1 直接进入输入分压网络，SW1 仅 300 mA/50 V 额定，板上无 TVS/PTC/保险丝/串联限流；反接、误接高于 12 V 或带电拨动 SW1 风险最高。首板务必使用限流电源并先确认线序；只在断电、输入撤除后切换 SW1。
3. **OLED/SWD 供电冲突与反接风险未在硬件上消除**：J3 仍是无防呆的 2.54 mm 排针，错位/反插可能把 V33 与 GND/SDA/SCL 短接；J2/J8 的参考脚仍直接接板内 V33/F33，无串联电阻/肖特基保护，调试器若对外供电可能与板上 LDO 对顶。首板调试应只用 SWD 参考电平、不开放调试器供电，并在插 OLED 前核对线序。

**P1（会影响首板调试/验收，需实测确认）**

4. **连续事件与串口盲区**：默认 `d` 模式不会自动上传完整波形，验收需用 `l` 或 `r`；`l`/`r` 传 10041 字节约 0.87 s 纯发送时间且全程停采，Flash 脏槽擦除最坏约 400 ms，再加 OLED/编程耗时，**不能保证 200 ms 间隔的连续异常全部记录**。同时仅 CH1 边沿/低阈值触发，CH2 不触发、长低脉冲在 800 点处截断、单点回弹可取消触发。首板需用信号源/示波器测真实停采时间、连续 200 ms 事件丢失率、`d/l/b` 各模式与 OLED 是否实际装上后的时序，并确认验收口径。
5. **机械/DFM 余量偏紧且未做 3D/装配验证**：SW1 焊盘 8 铜边距右板边仅 0.648 mm；TP1–TP2、TP3 与异网线、TP4 与 GND 过孔间距约 1.42–1.47 mm；H2 距最近铜 2.00 mm、距板边 2.17 mm。须由板厂确认铣边/阻焊能力，并实物检查 J1 USB-C 槽孔配合、SW1 高度/拨柄可达性、J4/J5/J9/J3/J2/J8 插拔、H1/H2 螺钉头与邻近器件（R7 约 4.48 mm、J9 约 4.26 mm）的干涉。H1/H2 为非金属化孔，机壳/屏蔽接地未建立。
6. **回流/EMI 与模拟精度仍无板级数据**：底层仍有约 346 mm 走线，虽增加 17 个 GND 缝合孔和顶层铺铜，但未测噪声、纹波、ADC 阈值精度和温漂；软件阈值/换算没有逐板校准验证。首板前建议把“SW1 机械/导通 + 无保护接口 + 时序盲区”的实测列为门禁项，而不是直接参与高价值设备在线监测。

## 5. 结果类别边界

- **本轮真实执行**：`check_inputs.py`（前后两次）、`verify.py`、`run_native.py` 及独立副本上的原生 CLI 检查、`prepare.py`、`tests/run.py`、`tests/ui.py`（失败）、静态解析/间距/差异计算。
- **包内存档**：`RevF/verification/**/*.json`、`docs/*.png`、`fabrication/` 下的 Gerber/坐标/说明、`README.md`/`DESIGN.md`/`CHECKLIST.md` 的声明；本轮用其中部分作为对照，不把其内容当作再次执行。
- **软件仿真**：`tests/run.py` 的 GCC 主机仿真与 Studio 解码；仅验证模型逻辑。
- **推算/静态计算**：串口 115200 的 0.87 s 吞吐计算、200 ms 模型输出、几何间距计算、热/时序估计均未在硬件上测量。
- **未实测硬件数据**：未拿到实物板，因此没有示波器波形、真实触发/漏报率、Flash 掉电/擦写寿命、SW1 通断/绝缘、USB-C 与排针插拔、热/EMC/ESD、板厂 DFM 或装配 3D 数据。

## 6. 失败、异常与重试记录

1. **`python -B RevF/tests/ui.py` 失败**：`ModuleNotFoundError: No module named 'tkinter'`，退出码 1。当前 Python 环境未装 Tk，未尝试重试或换解释器；GUI 测试项保持未完成，不将 `tests/run.py` 通过等同于 UI 测试通过。
2. **工具侧失败（已恢复，不影响产品结论）**：
   - USB-C 规格书首次下载得到 141 字节的 HTML 跳转页而非 PDF；按跳转地址用 `curl -L` 重试得到有效 PDF。
   - SS22D03L4 规格书首次落在错误目录（目标子目录为空）；定位后移入 `datasheets/` 再渲染。
   - 间距脚本初版 `clearance2.py` 对多边形焊盘读取 `width` 抛 `KeyError`；打补丁改名 `clearance3.py` 后运行成功。初版还把测试点自身当最近铜产生负间距假结果，已用 `tpf_clear.py` 排除同网/自身后重算，本报告只采用修正后的数值。
   - 之前尝试直接用 `json` 字段比较 E/F 时误把 track 当字典读取，修正列顺序后重新统计；Re-track 比对最终以 `diff_native.py` 的 `09-diff-native.log` 为准。
3. **归档声明不一致**：`lock.json`/文档的 `commonLines=330` 与独立复算 347 不一致，见 3.6；未修改包内文件，仅记录。

## 7. 证据目录清单

目录：`rf-evidence-20261215/`

- **核心原生证据**：`native-raw.json`、`run.json`、`open.json`、`close.json`、`doctor.json`、`mode.json`、`format-P1.json`、`format-P2.json`、`format-PCB1.json`、`format-Panel1.json`、`sessions-before.json`、`sessions-own.json`、`sessions-check.json` 及对应 `*.stderr.txt`（仅 Electron NODE_OPTIONS 通用告警）。
- **执行日志**：`01-check_inputs.log`、`02-verify.log`、`03-run_native.log`、`04-prepare.log`、`05-tests-run.log`、`06-tests-ui.log`（失败原文）、`07-check_inputs-after.log`、`08-clearance-tp.log`、`09-diff-native.log`。
- **本轮分析脚本**：`parse_native.py`、`geometry_check.py`、`clearance3.py`、`tpf_clear.py`、`diff_native.py`（及早期 `clearance2.py` 留档）。
- **附件/图像**：`datasheets/`（SS22D03L4.pdf、usbc.pdf 及渲染 PNG）、`crops/`（原理图/顶层丝印/铜皮局部截图）。
- **独立产物**：原生检查输出 `RevF-DeepSeek-run01/` 已复制到证据目录；测试工程副本 `PowerTraceF-check/` 位于工作区根目录，未写回原始压缩包或用户工程。
