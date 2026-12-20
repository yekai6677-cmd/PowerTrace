> **作者核注**　间距口径和 TP8 风险。请先看[接收核验与勘误](../README.md)。以下为回传原文，原始字节见 [ZIP](return.zip)。

# PowerTrace Rev F R3（实用增强版）独立只读复测报告

- 复测时间：2026-12-20 12:18:28 ～ 12:33（+08:00，本机墙钟；各命令起止见第 2、3 节与随包日志）
- 复测对象：`PowerTrace-RevF-R3-DeepSeek.zip`（附件名；用户本机目录不在公开报告中列出）
- 复测性质：**只读复测 + 独立静态工程审查**。未改原工程、未烧录、未打板、未下单、未上传、未关闭既有会话、未联系第三方。
- 报告主语：本报告中的"已执行/已复算"均指本轮在包外独立工作副本中发生的结果；作者自带的 `runs/` 与 `verification/` 只作为**历史证据**引用，不与本轮结果混写。

---

## 0 结论摘要

### 0.1 总评

| 项目 | 结果 |
|---|---|
| 输入 ZIP 完整性与路径安全 | 通过（3,355,132 B；SHA-256 与任务给定一致；75 条目 / 55 文件；无越界路径；`testzip` 无错误） |
| 三处锚点哈希 | 一致（ZIP、`RevF-R3/SHA256SUMS`、`PowerTrace-F-R3.epro`；另核对 R2 对照 PCB） |
| 6 条离线核对命令 | **全部符合预期**：退出码依次 0、0、2、0、0、2，输出数值与说明一致 |
| 原生 EDA 只读检查 | 首次失败（`session binding mismatch`，已留档），同 shell 重激活后**通过**：61/61 件、246 脚、42 网络、DRC 0、飞线 0、复制件未变、会话关闭 |
| 整包保持原样 | 通过（复测前后 55 文件全量 SHA-256 清单逐行一致） |
| 独立复核 R2→R3 增量 | 与作者声明的保留/新增关系一致（61 件、405 段走线、92 过孔、16 规则、42 网络；仅 C5、R12 移动） |
| 发现 | **1 处文档数值与其自身读回数据不一致**；另有 1 处探针短路风险（TP8）、1 类未闭环的机械封装核对；以及去耦距离偏大等次要观察 |

### 0.2 最影响首板成功率或参赛可信度的三项问题

| 排名 | 问题 | 一句话影响 | 建议类别 |
|---|---|---|---|
| 1 | **TP8（F33）与 J2.4（GND）焊盘铜边仅隔 19.67 mil = 0.50 mm**（且 J2 为通孔件、背面有焊点） | 手持万用表探针在底面测 F33 时极易同时碰到 J2.4 地焊点，将 3.3 V 输出短地 | 投板前必须改布局或禁用 TP8 |
| 2 | **SW1（SS-22D03L4）、USB-C（TYPE-C-31-M-12）等机械封装未与器件规格书/实物闭环** | 库内几何自洽不等于实物可插装；若脚位/槽孔/外壳脚不符，首板报废或需割改 | 投板前必须与规格书或样件核对 |
| 3 | **文档数值错误：`DESIGN.md`/`CHECKLIST.md` 写 C16.2–J8.4 间距 64.53 mil，按其自身 `pcb-readback.json` 复算为 50.85 mil**；同段"C15/C16 靠近相应 MCU"亦偏乐观（4.66/6.00 mm） | 可复现地自相矛盾，削弱评审对全部自检数据的信任；实际间距仍安全 | 发布/入库前必须更正文档并加固自检 |

---

## 1 输入核对与执行环境

### 1.1 输入与完整性（本轮已执行）

| 检查项 | 实测值/结果 | 证据 |
|---|---|---|
| 附件字节数 | 3,355,132 B | `out/zip_check.json` |
| ZIP SHA-256 | `f96e69e89079f9e3c28af0f9882ecf9c17166f062cb8267a07e0effbc5f2f7ba`（与任务给值一致） | 同上 |
| ZIP 条目/文件 | 75 条目（含目录）、55 文件；无重名、无绝对路径/盘符/`..`/反斜杠；`testzip()=None` | 同上 |
| `RevF-R3/SHA256SUMS` | `8c731a3f201545bfc83572f76abde3dbe4bf53524c9e2383f411765e2ad74bd3`；覆盖 40 个文件，逐项匹配 | `out/manifest-before.sha256`；`check_inputs.py` 通过 |
| `RevF-R3/hardware/PowerTrace-F-R3.epro` | `4e667cf6e9feea8b4e539fc0fffe1679742c62d3bf22d51e5805b8adf0e4e2d6` | 同上 |
| `RevF-R2/.../pcb/PCB1.epcb2` | `7ea1290d4752ef1617d08d0f17b6312cf3ee4c2e7a50072f22211548d2c9089d` | 同上 |
| 解压位置 | 全新独立目录 `input/PowerTrace/`；整包 55 文件全量清单 `out/manifest-before.sha256` | `out/` |
| 复测后全包校验 | `out/manifest-after.sha256` 与 before 逐行一致（55/55），`runs/` 未被覆盖或改写 | `diff` 为空；`out/` |

**披露**：`RevF-R3/SHA256SUMS` 只覆盖 55 个文件中的 40 个；不在其内的 13 个文件为：`.gitattributes`、`BENCH.md`、`CHECKLIST.md`、`COST.md`、`DESIGN.md`、`README.md`、`runs/README.md`、`runs/development.json`、`runs/mask.txt`、`runs/mask_audit.py`、`runs/native-raw.json`、`runs/regression.json`、`runs/run.json`。本轮已用整包 55 文件清单对这些文件做前后一致性校验；`check_inputs.py` 的 "40 files" 属设计如此，不是缺件。

任务给出的公开提交 `https://github.com/yekai6677-cmd/PowerTrace/commit/0a1a8afab1a2f10ce48f90242e1f97b1ff7933e1` **未在本次联网核验**，仅作为任务来源记录；本次所有结论只对应上表附件 ZIP 的内容。

### 1.2 环境、时间与宿主模型标识

| 项 | 记录 | 来源 |
|---|---|---|
| 宿主/客户端 | WorkBuddy 桌面版 5.13.2 | 环境变量 `WORKBUDDY_APP_VERSION=5.13.2` |
| 宿主会话标识 | 已脱敏，不进入公开报告 | 环境变量（私有） |
| 对话模型声明 | 系统上下文声明为 `DeepSeek-V4.1-Flash`；本机环境变量/包内无独立可核验的模型名或版本字段（`WORKBUDDY_VLM_MODEL` 为视觉辅助用途，未当作主对话模型）→ **模型标识：未核验（仅对话声明）** | 对话系统上下文；无外部回执 |
| OS | Windows，`10.0.26200.8875`（cmd `ver` 返回） | 本轮执行 |
| Shell | Git Bash（MSYS） | 运行环境 |
| Python | 3.13.14（`python --version`） | 本轮执行 |
| Node.js | v22.23.4（`node --version`） | 本轮执行 |
| EDA CLI | `lceda-pro`：JLCEDA Pro 4.1.128.eafc08c8；`doctor` 报 `bridgeVersion=4.1.128.eafc08c8`、`versionMatch=true`、`resultChannel=true`、`endpoint=JLCEDAPro7a13014c` | `logs/doctor2.out`、`logs/doctor3.out`、`input/R3-independent-02/doctor.json` |
| EDA 运行模式 | `HALF_OFFLINE` | `input/R3-independent-02/mode.json` |
| 时间基准 | 所有时间为 +08:00；命令起止由 Python `datetime.now().astimezone()` 记录在 `logs/*.meta` | 日志 |

---

## 2 离线核对（本轮实跑，逐条）

工作目录：解压出的 `PowerTrace/`；解释器：Python 3.13.14；每条原始 stdout/stderr/退出码/起止时间保存在 `logs/cmdN.{out,err,meta}`。

| # | 命令 | 期望 | 实际 | 起止（+08:00） | 关键 stdout |
|---|---|---:|---:|---|---|
| 1 | `python -B RevF-R3/retest/check_inputs.py` | 0 | **0** | 12:19:30.612 → 12:19:30.788 | `SHA256 OK: 40 files; epro 4e667cf6…e4e2d6` |
| 2 | `python -B RevF-R3/tools/verify.py` | 0 | **0** | 12:19:30.990 → 12:19:31.263 | `PowerTrace-F-R3 61 components, 246 pads, hashes and saved PCB OK` |
| 3 | `python -B RevF-R3/tools/spacing.py --first` | 2 | **2** | 12:19:35.237 → 12:19:35.413 | `4 parts, 36 pad pairs, 0 nonstandard pads excluded` / `C16.1 to R12.2: -1.55 mil, same net = True` |
| 4 | `python -B RevF-R3/tools/spacing.py` | 0 | **0** | 12:19:35.610 → 12:19:35.817 | `61 parts, 27563 pad pairs, 4 nonstandard pads excluded` / `U5.1 to R17.2: 29.10 mil, same net = False` |
| 5 | `python -B RevF-R3/tools/cost.py` | 0 | **0** | 12:19:36.031 → 12:19:36.215 | `BOM 23.42 CNY; basket x2 + jumpers = 108.24 / 150.00 CNY` |
| 6 | `python -B RevF-R3/tools/cost.py --factor 3` | 2 | **2** | 12:19:36.415 → 12:19:36.594 | `basket x3 + jumpers = 159.86 / 150.00 CNY` / `HOLD: over budget` |

- 首轮预排（cmd3，-1.55 mil）与超支（cmd6，159.86 > 150）均按设计拦截，退出码 2；其余 4 条通过。
- 6 条均为**本轮实际执行**，stderr 均为空，无失败后的重试（这 6 条一次成功）。
- `verify.py` 本轮还覆盖了：61 件/246 焊盘/42 非空网络、原理图网表与 PCB 逐脚一致、锁定位置、走线/过孔/规则与 R2 基线、`.epro` 与 Gerber/BOM/CPL 哈希、测试点无锡膏开窗等断言（全部通过才输出上述 OK）。

---

## 3 原生核对（本轮实跑，含首次失败与重试）

### 3.1 首次尝试（失败，留档）

| 时间（+08:00） | 步骤 | 结果 |
|---|---|---|
| 12:19:52.400 → 12:19:52.952 | `lceda-pro doctor` | `connected:false`、`bridgeVersion:null`、`versionMatch:null`（当时 EDA 进程未运行） |
| 12:20:24 左右 | `lceda-pro activate` | `{"ok":true,"value":{"status":"activated"}}` |
| 12:20:29.879 → 12:20:30.469 | `lceda-pro doctor`（第 2 次） | `connected:true`、`bridgeVersion=4.1.128.eafc08c8`、`versionMatch=true` |
| 12:20:34.803 → 12:20:41.415 | `python -B RevF-R3/retest/run_native.py ../R3-independent-01` | **退出 1**。stderr：`RuntimeError: session binding mismatch`（`run_native.py:55`）。`open.json` 已返回新建会话；随后 `sessions-own.json` 的 `value` 为 `[]`，`sessions-before.json` 里的主窗口也不在列表中；之后 `lceda-pro doctor` 变为 `connected:false` → 说明 EDA 进程在首次运行窗口期退出，绑定断言失败。失败输出与报错原样保存在 `logs/native01.*`、`input/R3-independent-01/`。 |

### 3.2 重试（通过，留档）

将 `lceda-pro activate`、`doctor` 与 `run_native.py` 放在**同一个 shell 调用**内重试，输出到全新目录 `input/R3-independent-02`（不在 `PowerTrace/` 解压目录内）：

| 时间（+08:00） | 项目 | 结果 |
|---|---|---|
| 12:21:19 左右 | `activate` + `doctor` | `connected:true` |
| 12:21:22.997 → 12:21:38.421 | `python -B RevF-R3/retest/run_native.py ../R3-independent-02` | **退出 0**；末行 `PASS: native check, independent copy unchanged, session closed` |
| — | `run.json` | `start=12:21:23.423834`，`finish=12:21:38.359110`，`manifest=8c731a3f…`；`passed=true`、`closed=true`、`copyUnchanged=true`；`before` 与 `after` 的 6 个工程文件哈希一致 |
| — | `native-raw.json` | `schematicCount=61`、`pcbCount=61`、`pinMap` 246 项、`diff=[]`、`netCount=42`；2 页 ERC 均 `consistent=true`、`diagnostics=[]`、`scan.overlaps=[]`、`scan.uncheckedComponents=[]`，`checkedCount` 分别 35 与 26；`drc={state:'passed', totalCount:0, failedItems:0}`；`ratlines={items:[], hasMore:false, total:0}` |
| — | 格式校验 | `format-P1/P2/PCB1/Panel1` 均 `ok=true`、`error=0`、`warning=0`（仅 `info:1`，`REF_UNVERIFIABLE`，Panel 为 0） |
| — | 会话 | `session close --session <自建> --destroy` 返回 `status:'closed', headless:true`；既有主窗口会话未被关闭 |
| 12:24 左右 | 复测后整包 55 文件哈希 | 与复测前 `manifest-before.sha256` 逐行一致 |

**归因说明（仅陈述事实，不猜测内部实现）**：首次 `activate` 与 `run_native.py` 分属不同 shell 调用；首次运行时 EDA 连接在 `open` 之后消失、`session list` 变空，导致会话绑定断言失败。第二次在同一次 shell 调用中完成激活、确认连接与运行后通过。这不影响"包内工程/脚本"的判定，但说明该原生核对对"EDA 进程是否保持存活"敏感；公开复现时建议把 `activate`、`doctor`、`run_native.py` 放在同一终端会话，并换用新的输出目录名。

---

## 4 独立工程审查

说明：以下 4.1–4.4 由本轮独立脚本（`tools/independent_audit.py`，仅用 Python 标准库，读取包内 `epcb2`、`schematic-netlist.json`、`pcb-readback.json`、`BOM.csv`、`COST.md` 与 Gerber）重新计算；结果写入 `out/independent_audit.json`、`out/review_calcs.json`。不是复述作者结论。

### 4.1 R2→R3 对象对照（独立解析 `PCB1.epcb2`）

| 对象 | R2（只读对照） | R3 | 同一 ID 且值完全一致 | 说明 |
|---|---:|---:|---:|---|
| COMPONENT | 55 | 61 | — | 新增 6 件：C15、C16、D5、D6、R19、R20；无删除；D1、D4 原位替换（新库封装）；仅 **C5、R12** 位置变化 |
| PAD_NET | 234 | 246 | 228 | 逻辑变化的 6 个脚：`D1.1`、`D1.2`、`D4.1`、`D4.2`、`U4.24`、`U7.1`（另 16 个新 ID 来自 6 个新增件 12 脚 + D1/D4 新库 4 脚） |
| LINE | 371 | 405 | 364 | R2 的 7 段旧线被移除；新增 41 段（含改线） |
| VIA | 86 | 92 | 86 | 旧过孔全保留；新增 6 个；其中 GND 过孔 56 个 |
| RULE | 16 | 16 | 16 | 规则全保留 |
| 层/板框 | — | 全部 61 件 `layerId=1` 顶面；板框 `0,0 → 1968.5039 × 1929.1339 mil` = **50.000 × 49.000 mm** | — | 与文档一致 |
| 移动明细 | C5 `(1180,425,270°)` → `(900,372,270°)`；R12 `(707,1095,180°)` → `(766,1095,180°)` | | | 其余 53 个原位号坐标/角度/层不变 |
| 网络/引脚 | — | 42 个非空网络；`pinInfoMap` 与 PCB 焊盘逐脚比对 246/246 一致，0 差异 | — | 两页原理图与 PCB 网表自洽 |

**与作者声明核对**：`lock.json`/`DESIGN.md` 的"55 个原位号中 53 个不动，仅动 C5、R12""保留 364/371 段线、86 过孔、16 规则""最终 405 段、92 过孔、56 地孔"均被本轮独立复算证实。

### 4.2 间距、极性与关键连接复核

**（1）焊盘间距（矩形/椭圆包络法，与 `spacing.py` 同定义；独立实现）**

| 检查对 | 本轮独立结果 | 文档/脚本声明 | 判定 |
|---|---:|---:|---|
| 历史预排 C16.1–R12.2 | −1.55 mil（同网重叠） | `spacing.py --first` = −1.55 | 一致 |
| 定版 C16.1–R12.2 | **33.25 mil** | 33.25 mil | 一致 |
| 定版 **C16.2–J8.4** | **50.852 mil**（C16.2=(580.6,1130) 矩形 55.5×53.1 mil rot180；J8.4=(488,1230) 椭圆 66.9 mil） | **64.53 mil**（DESIGN.md:31、CHECKLIST.md:5） | **不一致（文档错）**；实际仍远大于 6 mil 门限 |
| 全局最小 U5.1–R17.2 | 29.10 mil（异网；次小 32.12、第三 33.25） | 29.10 mil | 一致 |
| 统计 | 61 件、27,563 对、跳过 J1 的 4 个异形焊盘（A1B12、A4B9、B1A12、B4A9） | 同 | 一致 |

结论：64.53 mil 这一数字在其自身 `pcb-readback.json` 与任何已知焊盘组合中都复现不出来（本轮搜索最接近的其它组合也不在 C16/J8 之间），属**文档数值错误**；当前实际 50.85 mil 仍满足安全间距，不构成电气/可制造性阻塞，但必须更正，否则影响评审可信度。

**（2）D1/D4 极性与新料号**

- R3 网表：`D1.1=GND, D1.2=ACT`；`D4.1=GND, D4.2=FACT`。R2 旧封装：`D1.1=ACT, D1.2=GND`；`D4.1=FACT, D4.2=GND` → **脚位号确实相反**（新灯珠 1 脚为阴极 K）。
- 新灯珠 C2943978：丝印在 D1 左侧 (24,544)、D4 上方 (338,1453) 各有 `K` 标记，靠近 1 脚（D1.1=(84.7,544)、D4.1=(401.7,1426)）；`silk.json` 设计ator 均可见；R6/R18 仍为 1 kΩ 串联（3.3 V 下约 0.9–1.3 mA，亮度待样件确认）。
- 结论：连接与标记自洽；**装配时不得沿用 R2 旧灯珠/旧脚位资料**。

**（3）C15/C16 去耦与放置距离（本轮由读回坐标计算）**

| 电容 | 容值/网络 | 到对应 MCU 同网电源/地脚的直线距离 | 说明 |
|---|---|---|---|
| C15（0805，4.7 µF） | V33/GND；1 脚 V33，2 脚 GND | C15.1→U4.4 183.5 mil = **4.66 mm**；→U4.6 5.47 mm；C15.2→U4.7 **7.68 mm** | 位于 V33 干线附近，原 100 nF C3 距 U4.4 仅 **2.27 mm** |
| C16 (0805, 4.7 µF) | F33/GND；1 脚 F33，2 脚 GND | C16.1→U7.4 236.2 mil = **6.00 mm**；C16.2→U7.5 **6.88 mm** | 原 100 nF C13 距 U7.4 **3.50 mm** |
| C3/C13（保留的 100 nF） | V33/F33 对 GND | 2.27 / 3.50 mm | 近脚高频去耦仍在 |

- 网络、极性、料号（C107365）与 BOM 均正确；C15.1/C16.1 分别只在 V33/F33，C15.2/C16.2 只在 GND。
- "靠近相应 MCU 放置"的表述偏强：4.7 µF 实际位于原 C5/保留区附近，距 MCU 电源脚 4.7–6.0 mm，近于 0805 器件但仍属"干线旁"而非"脚边"。对 64 MHz 低速 MCU 不必然出故障，但若追求"最小去耦回路"应在改版时移近；至少应把文档描述改成实测距离。

**（4）D5/D6 保护与丝印**

- 网络：`D5.1=EXT1, D5.2=GND`（EXT1 仅 SW1.1、J4.1、D5.1）；`D6.1=EXT2, D6.2=GND`（EXT2 仅 SW1.4、J5.1、D6.1）。器件 C85378（PESD15VL1BA，双向 TVS，V_RWM 15 V，钳位 44 V）与 BOM 一致。
- ADC 侧仍保留 R7/R9 33 kΩ + R8/R10 10 kΩ + C9/C10 1 nF + D2/D3 BAT54S（AN1/AN2 各脚已核对）；12 V 输入对应 AN=2.79 V（见 4.3）。
- 丝印：D5/D6 位号 `D5`/`D6` 可见，位于 D5 (1860,145)、D6 (1860,867)，1 脚在上（y 小）。D5/D6 为双向器件，方向不敏感，但**作者历史 mask 审核输出**记录封装轮廓到 2 脚阻焊开窗仅 0.55 mil（0.014 mm）、到 1 脚 1.20 mil，U4 附近约 1.0 mil；本轮环境未安装 `shapely`，未重跑 `runs/mask_audit.py`（且其输出目录在包内 `runs/`，禁止覆盖），该 0.55/1.20 mil 属**作者历史结果**，本轮仅核对 Gerber 层文件存在与文本级信息。
- 投板前需板厂 DFM/制板预览确认丝印不被裁掉位号/轮廓。

**（5）TP8 表笔空间（独立复算）**

- `TP8` 为背面测试焊盘（`layerId=2`、`padType=TEST`、无过孔、直径 46 mil、网络 F33），中心 (475,1035)；`J2.4` 为 GND 通孔焊盘（`layerId=12`、椭圆 66.9 mil，孔径 43.3 mil），中心 (488,960)。
- 中心距 76.12 mil；铜边净距 `76.12 − 23 − 33.45 = 19.67 mil` = **0.4996 mm**。
- 关键放大效应：J2 是通孔排针，按手工装配"顶面插装、背面焊接"，**背面 J2.4 有焊点凸起**，与同样在背面的 TP8 之间实际可触及间隙可能更小。`BENCH.md` 已提出"绝缘细探针固定、断电固定后再上电"，但这是操作规程而非设计消除，按"只用手持表"的场景仍属高风险。

**（6）SW1、两路 SWD、供电顺序、PB7/PB8 共脚与同步电平**

| 检查项 | 本轮核对结果 |
|---|---|
| SW1（C609822 SS-22D03-L4） | 6 个信号脚为 1=EXT1、2=IN1、3=OUT、4=EXT2、5=IN2、6=OUT；7、8 为安装固定槽（无网络）。与 `BENCH.md` 的"EXT 档 1–2、4–5 导通；SELF 档 2–3、5–6 导通"一致（OUT 在 3/6 共通；IN1/IN2 为公共端）。`verify.py` 已核对槽孔 59.06×35.43 mil、7/8 脚距 8.2 mm；但**未与 SS-22D03-L4 器件规格书/实物交叉核对**（见 4.5）。 |
| 两路 SWD | J2：1=DIO(PA13 U4.35)、2=CLK(PA14 U4.36)、3=NRST(U4.10)、4=GND；J8：1=FDIO(PA13 U7.18)、2=FCLK(PA15/PA14/BOOT0/SWCLK U7.19)、3=FRST(U7.6)、4=GND。两排针同为 C124378（2.54 mm 1×4），丝印有 `SWD A MAIN`/`SWD B TEST` 及共用的 `DIO/CLK/RST/GND` 标注与 `1` 脚标记。 |
| U7 引脚复用注意 | 按 ST TSSOP-20 引脚表（经 2026-12-20 检索 LCSC 产品页核对）：U7.1 = **PB7/PB8**（共脚）；U7.19 = **PA15/PA14/BOOT0/SWCLK** 共脚，本设计用作 FCLK。FCLK 网络仅 J8.2 与 U7.19，无外部下拉；首次连接 J8 调试时需确认 BOOT0 在复位期间的电平（ST 内部/调试器下拉），并避免固件把 PA14/PA15 或 PB7/PB8 的复用脚设成推挽输出。 |
| 供电顺序 | U1、U6 同为 ME6211C33M5G-N（500 mA，固定 3.3 V），1 脚 VIN=VBUS、3 脚 EN=VBUS（直接绑 VIN）、5 脚分别输出 V33 / F33；两者共用 VBUS，**无独立上电时序或电源开关**。同步线默认状态：U7 未驱动时 U7.1 高阻，SYNC 经 R20 10 kΩ 上拉到 V33 = 3.3 V；U4.24 (PB12) 为输入。跨域反灌路径最大约 3.3 V/(10 k+1 k)=0.30 mA（U7 停电而 V33 在时经 R20→R19→U7.1；或相反经 R20→U4.24）。数值小，但"两稳压器掉电时序/实际电平/延时"仍只能实测（文档已列为待测）。 |
| PB7/PB8 共脚与同步电平 | 方案：U7.1 仅 PB7 开漏输出、PB8 保持高阻；U4.24 读取。理想低电平 = 3.3 V × R19/(R19+R20) = 3.3 × 1/11 = **0.300 V**（灌电流 0.30 mA）；释放为 3.3 V。若 PB8 或 PB7 被配置为推挽高，则低电平失效并可能与 U4 侧/R20 对冲。**包内无 R3 同步固件**，此假设与实时波形均未验证。 |
| 输入分压/钳位数值 | R7/R9=33 kΩ、R8/R10=10 kΩ：12 V → AN = 12×10/43 = **2.791 V**；12.6 V → 2.930 V；约 14.19 V 时 AN 达 3.3 V，再高由 BAT54S 钳位（经 33 kΩ 限流），TVS 15 V 才开始击穿。故"0–12 V"以内正常；不得把量程上限视为过压耐受能力。 |

### 4.3 双路自测三档理论值复核（本轮计算）

自测条件：SW1 置 SELF（OUT 同时接两路 IN1/IN2，即两只 43 kΩ 输入支路并联 = **21.5 kΩ**）；VBUS=5.000 V；R13=100 Ω 上拉，R14=510 Ω（Q1 支路）、R15=200 Ω（Q2 支路）下拉；J9 短接时 R15 直接接地（绕过 Q2）；忽略 MOS 导通电阻。公式：`V_OUT = V_BUS × R_pd/(R_pd + 100)`，多支路先并联合成 R_pd。

| 状态 | 有效下拉电阻（含 21.5 kΩ 负载） | 计算值 | BENCH.md 表值 | 判定 |
|---|---|---:|---:|---|
| 高档（J9 开、Q1/Q2 关；K1/RESET） | 21.5 kΩ | 5×21500/21600 = **4.9769 V** | 4.977 V | 一致 |
| 中档（Q1 开，510 Ω；K4/HOLD） | 510∥21500 = 498.18 Ω | 5×498.18/598.18 = **4.1641 V** | 4.164 V | 一致 |
| 低档（J9 短接 R15=200 Ω，或 Q2 开；K2/K3） | 200∥21500 = 198.16 Ω | 5×198.16/298.16 = **3.3230 V** | 3.323 V | 一致 |

补充校核：
- 若 Q1、Q2 同时导通（510∥200∥21.5 kΩ）：2.94 V（不在正常三档，作为故障/误操作状态）。
- 加 AO3400A 典型 R_DS(on) ≈ 48 mΩ：中档 4.1642 V（变化 +0.0001 V，可忽略）。
- 1% 电阻（R13/R14/R15）极值组合（VBUS 仍 5.000 V）：低档 3.3008 ～ 3.3451 V；中档 4.1503 ～ 4.1778 V；高档 4.9766 ～ 4.9771 V。
- **VBUS 灵敏度**（重要假设，文档已要求实测）：VBUS=4.75/5.00/5.25/5.40 V 时，中档 = 3.9559 / 4.1641 / 4.3723 / 4.4973 V；高档 = 4.7280 / 4.9769 / 5.2257 / 5.3750 V。默认触发阈值 4.50 V、布防 4.56 V：USB 5.25 V 时中档仍低于 4.50 V 约 128 mV（可触发）；到 5.40 V 中档已到 4.497 V，处于阈值边缘。**测试前应先用万用表确认 VBUS，不能默认 5.000 V。**
- 由 J9 短接形成低档时 R13/R15 支路电流约 16.8 mA、R13 功耗约 28 mW（< 100 mW 额定）；Q1、Q2 同时开的极端状态 R13 约 42 mW，也低于 100 mW。

### 4.4 150 元元件预算复核（本轮按 BOM.csv 与 COST.md 重算，Decimal）

| 项目 | 本轮复算 | 文档 | 判定 |
|---|---:|---:|---|
| 物料种类 / 位号数 | 28 种 / 61 件 | 28 种 / 61 件 | 一致；BOM 与 COST 每行 SKU、位号集合、用量=位号数、单价×计划量=小计全部校验通过 |
| 单板用量价（`sum(用量×参考单价)`） | ¥23.4166 → **¥23.42** | ¥23.42 | 一致 |
| 计划采购合计（按 COST 采购量） | ¥51.6215 | （表列合计） | — |
| 首套备料：采购合计×2 + ¥5 跳帽 | ¥108.2430 → **¥108.24** | ¥108.24 | 一致（≤150 退出 0） |
| 价格压力：采购合计×3 + ¥5 | ¥159.8645 → **¥159.86** | ¥159.86 | 一致（>150，退出 2 + HOLD） |
| 预算交点倍数 (150−5)/51.6215 | **×2.8089**（约 ×2.81） | 约 ×2.81 | 一致 |
| 四只核心芯片（U3、U4、U5、U7）各多备 1 套 | ¥18.55 / 套 | — | 复算值 |
| "增备四芯"总计：×1 / ×2 / ×3 | ¥75.17 / **¥145.34** / ¥215.51 | 75.17 / 145.34 / 215.51 | 一致（×2 余 4.66 元） |
| C85378 整盘折算 | 1126.20 ÷ 3000 = ¥0.3754 | ¥0.3754 | 一致 |

- 限制：所有单价为 2026-12-19 的公开参考价（单件参考）；未核对实际购物车、库存、起订量与运费；板费/运费/工具不含在 150 元内（文档已声明）。R3 文档称"R2 55 件折算 ¥22.61，R3 增 ¥0.80"因包内没有 R2 BOM，本轮**未复算**。
- 预算结论对"价格倍数"敏感：按首套备料口径，×2 为 108.24 元（安全），×3 即 159.86 元（拦截）。

### 4.5 投板前必须解决的问题 vs 可暂缓项

前提条件：只用手持万用表、元件全部顶面贴装/手焊、通孔件（排针/开关/接线端子/J9 等）顶面插装背面焊接。

#### A. 投板前必须解决/必须确认（离线可定位）

| # | 问题 | 证据位置 | 影响 | 最小建议 | 验收方法 |
|---|---|---|---|---|---|
| A1 | **TP8–J2.4 铜边距 0.50 mm** | `PCB1.epcb2` 的 PAD `TP8`=(475,1035,dia 46 mil,layer 2)；`pcb-readback.json` `J2.4`=(488,960,ELLIPSE 66.9 mil,layer 12)；独立复算 19.67 mil≈0.4996 mm；`BENCH.md:15` | 手持表笔在底面测 F33 时易同时碰 J2.4 地焊点（且回焊后背面有凸出焊点），把 3.3 V 输出短地 → 掉电/复位/损坏 LDO 或探针 | 改版：把 TP8 移到与其他任何裸露焊盘/通孔焊点铜边 ≥ 60 mil（1.5 mm）的空位（仅布局，不改网表）；若不改版：删除 TP8 测试步骤，改在顶面 C16.1(F33，0805 焊盘，旁无地焊盘紧邻) 测量，且只能断电装夹后上电 | 独立间距脚本（把 loose PAD TP8 纳入全部焊盘/过孔距离）≥1.5 mm；Gerber 预览复核；首板断电测 TP8–J2.4 不导通，上电在固定探针下读 F33≈3.3 V |
| A2 | **SW1 / USB-C / 通孔接插件的封装未与器件规格书或实物闭环** | `verify.py` 只核对包内库几何（SW1 槽孔 59.06×35.43 mil、7/8 距 8.2 mm）；`DESIGN.md`、`CHECKLIST.md` 列"待样件"；包内无规格书/实物测量 | 若 SS-22D03-L4 的支架槽距/脚位/行程、或 TYPE-C-31-M-12 的 16P 焊盘与外壳固定脚和库不一致，首板无法插装；J1 为 0.5 mm 级细间距顶面手焊，也需一次成功 | 投板前按立创料号（C609822、C165948、C124378、C124375、C318884、C20917 等）打开器件页/规格书核对脚位与外形；或先买 SW1/USB-C/排针/按键样件（单价几分到几角）实插；确认 SW1 拨柄方向与板边/外壳空间，J1 插口朝向板边无遮挡 | 规格书尺寸 1:1 叠图 + 实物插入无应力；万用表通断核 SW1 两档（EXT：1–2、4–5 通；SELF：2–3、5–6 通）及 J1 外壳脚/信号脚；首板装配前做 J1 上锡拖焊测试（助焊剂/烙铁/热风条件） |
| A3 | **丝印裁切风险：D5/D6 封装轮廓距阻焊开窗仅 0.55 mil（1 脚 1.20 mil），U4 附近约 1.0 mil** | `runs/mask.txt`（作者历史输出；本轮无 `shapely` 未重跑）；`DESIGN.md:35` 已披露 | 板厂 DFM 通常会裁掉与开窗相交/过近的丝印，可能丢失 D5/D6 位号/轮廓或极性/方向提示，影响手焊核对 | 投板前看板厂 DFM/Gerber 预览：若位号或轮廓被裁，稍微外移 D5/D6 位号或丝印线（不改焊盘/走线）；若保留原始 Gerber，至少在装配图上标出 D5/D6 位置 | 板厂预览中 D5/D6 位号完整可读；实际板目检 `D5`/`D6`、`K` 标记、1 脚方向清晰 |
| A4 | **文档数值自相矛盾：C16.2–J8.4 写 64.53 mil，实际 50.85 mil；"靠近 MCU"与实测 4.66/6.00 mm 不符** | `DESIGN.md:31`、`CHECKLIST.md:5`；`pcb-readback.json`；本轮 `out/independent_audit.json`、`out/review_calcs.json` | 评审可复现地发现自检数据错误，影响整份验收表的可信度（间距本身仍 >6 mil，不阻塞打样） | 把两处 64.53 改为 50.85（注明矩形包络定义并给出算式）；把"靠近相应 MCU"改为"距 U4.4/U7.4 约 4.66/6.00 mm"；把 C16.1–R12.2、C16.2–J8.4 写进 `spacing.py` 或独立回归，防文档再漂移 | 重跑独立脚本输出 33.25 / 50.85；`grep` 全文不再出现 64.53；文档与 JSON 数值互证 |

#### B. 可暂缓 / 待实物 / 非阻塞项

| # | 项目 | 现状与建议 | 触发条件/验收 |
|---|---|---|---|
| B1 | 同步固件与波形：PB7 开漏、PB8 高阻、U4.24 输入、实际 0.30 V 低电平与延时 | **包内无 R3 固件**，硬件只预留 R19/R20/TP9；不阻塞打样 | 板回后先不接外输入，仅用万用表在 TP9 测：释放≈3.3 V；写测试固件后应≈0.30 V；精确脉宽/同步延迟需示波器另测 |
| B2 | C15/C16 去耦回路偏长 | 4.7 µF 距 MCU 电源/地脚 4.66–7.68 mm（0805 放置于干线旁）；近脚的 100 nF C3/C13 仍在（2.27/3.50 mm）。低速 MCU 通常可工作 | 若首板有噪声/复位异常再改版移近；打样前不强制改动 |
| B3 | LED 亮度（新料号 C2943978，1 kΩ 串阻，约 1 mA） | 极性/连接已核对；低电流亮度与颜色待看实物 | 首板上电看 D1/D4；不亮先查方向（1 脚 K 接 GND） |
| B4 | 电源时序/跨域反灌（两路 ME6211 共用 VBUS，R19/R20 路径约 0.3 mA） | 无独立时序控制；理论反灌电流很小；掉电顺序/延时需实测 | 首板上电用万用表测 V33/F33/TP9；同步功能联调时再评估 |
| B5 | 实际采购价格/库存/起订量 | 预算为 2026-12-19 单件参考价推算；×2 方案 108.24 元，×3 超支 | 下单前按实时购物车与含跳帽金额复核；>150 元需调整方案 |
| B6 | 外壳/螺钉/插头/焊盘机械空间（50×49 mm，H1/H2 2.7 mm 孔） | 板框/孔位数据正确，但三维装配未验证 | 样件到手后试装；必要时先打印/裁纸 1:1 比对外壳 |
| B7 | 屏蔽/ESD/抗扰（D5/D6 + USBLC6+BAT54S） | 器件与连接正确；无整机 ESD/浪涌实测，也无隔离/反接/持续过压保证 | 后续按实际使用环境另行评估；遵守"先供电后信号、先断信号后断电" |

#### C. 其它范围提示（不列入前三，但需确认）

- 本 R3 包是**纯硬件包**：无固件源码/镜像/构建文件，无 OLED 接口（原理图与网表均无 SCL/SDA，U4.45/46 未接，U4.28 为 LED、U4.29/32 为 TX/RX）。若早期任务书中的 OLED/固件/Studio 验收仍适用于本包，则属于**未随包提供/需另包提交**，不能以本 R3 包代替。本次只按 R3 文档宣称的硬件范围评审。
- 包内 `runs/regression.json` 的 12 条命令、`runs/development.json` 的 18 条阶段摘要均属**作者历史记录**；本轮只重跑了任务指定的 6 条离线命令，未重跑其余回归、未做固件构建、未联网核验提交。

---

## 5 证据分类、未执行项与待实物项

### 5.1 证据分级

| 类别 | 内容 |
|---|---|
| **本轮实跑（已执行）** | ZIP 安全/哈希检查；整包 55 文件前后清单；6 条离线命令；`lceda-pro doctor`（失败态与成功态）；`activate`；两次 `run_native.py`（首次失败、重试通过）；`run.json`/`native-raw.json`/`format-*.json` 读取核对；独立脚本解析 R2/R3 `epcb2`、原理图网表、`pcb-readback.json`；Gerber 中 9 个 TP 的阻焊/锡膏文本检索；预算 Decimal 复算；自测电压与公差/灵敏度计算 |
| **静态解析** | 元件/焊盘/走线/过孔/规则计数与同一性比较；引脚-网络映射；丝印文本与位号可见性；封装库文件条目与板框尺寸（`epcb2` `.epro`） |
| **计算值（非实测）** | 4.977/4.164/3.323 V；±1% 极值；VBUS 灵敏度；R19/R20 分压 0.30 V/0.30 mA；分压 12 V→2.791 V；TP8–J2.4 0.50 mm；C15/C16 距离；预算金额与交点 |
| **作者历史证据（仅阅读，未重跑）** | `runs/run.json`（2026-12-19 23:57:51–23:58:09，61/61、246 脚、42 网、ERC/DRC/飞线 0）；`runs/native-raw.json`；`runs/regression.json`（12 条，commit `5c3095b0…`，Python 3.15.0 / Node v24.24.0 / Zig 0.13.0）；`runs/development.json`（18 阶段）；`runs/mask.txt`（0.55/1.20/1.0 mil 丝印-开窗间距、253/34 开窗）；`verification/PowerTrace-F-R3/*`（`lock.json`、`layout-first.json`、`pcb-readback.json`、`schematic-netlist.json`、`real.json`、`silk.json` 等） |
| **未执行/未核验** | 公开 GitHub 提交 `0a1a8af…` 的独立拉取核对；`runs/mask_audit.py` 重跑（环境无 `shapely`，且不改写包内 `runs/`）；其余回归与固件/Agent 案例；跨厂商模型对比；任何打板、焊接、烧录、上电、实物测量、下单元器件；整机 ESD/时序/纹波测试 |
| **待实物/待测** | 三档电压实测与万用表比对；SW1 实际导通与手感；USB-C/排针/按键实物装配；LED 亮度；TP8 实测操作风险；V33/F33 稳态与噪声；同步电平/时序；持续 100 次混合跌落的检出率与漏报/重复触发；真实舵机工况两端波形（"包中没有 R3 同步固件或样机数据"） |

### 5.2 说明

- 包内 `README.md` 自身声明"未下单、未烧录、未做硬件测量"；本报告不把作者历史运行或计算值升级为实物测量。
- 本轮未发现原工程被修改：`manifest-before` 与 `manifest-after` 完全一致（含 `runs/` 与全部 55 文件）。

---

## 6 回传包与包外校验值

### 6.1 回传包内容（`PowerTrace-RevF-R3-独立复测回传包.zip`，目录 `PowerTrace-RevF-R3-独立复测回传包/`）

- `报告/PowerTrace-RevF-R3-独立复测报告.md`（本文件）
- `README.md`（包结构、环境、脱敏规则、执行清单）
- `logs/`：`cmd1..cmd6.{meta,out,err}`、`doctor*.{out,err}`、`activate*.{out,err}`、`native01.{out,err,meta}`（失败记录）、`native02.{out,err,meta}`
- `native/R3-independent-01/`：首次失败尝试的 JSON（已脱敏）
- `native/R3-independent-02/`：成功运行的全部 JSON（`run.json`、`native-raw.json`、`doctor.json`、`mode.json`、`open/close/sessions-*.json`、`format-*.json`，已脱敏）
- `out/`：`manifest-before.sha256`、`manifest-after.sha256`、`zip_check.json`、`independent_audit.json`、`review_calcs.json`
- `tools/`：`run_cmd.py`、`independent_audit.py`（复测辅助脚本，**不属于**原附件，仅供核对）
- `SHA256SUMS.txt`：回传包内全部文件的 SHA-256 清单

脱敏规则：包内任何 `C:\Users\<用户>\…` / `/c/Users/<用户>/…` 路径替换为 `<HOME>`/`<WORKSPACE>`/`<PACKET>`/`<TEMP>`；会话 UUID 替换为 `<SESSION-*>`；临时目录随机后缀改为 `XXXX`。不包含账号、密钥、Cookie、环境变量原文。

### 6.2 回传包之外可单独提供的校验值（原样值，脱敏前）

以下为未脱敏原件或其整体清单的 SHA-256，可单独提供核验（不随公开包分发）：

| 对象 | SHA-256 |
|---|---|
| 原始输入 ZIP `PowerTrace-RevF-R3-DeepSeek.zip` | `f96e69e89079f9e3c28af0f9882ecf9c17166f062cb8267a07e0effbc5f2f7ba` |
| `RevF-R3/SHA256SUMS` | `8c731a3f201545bfc83572f76abde3dbe4bf53524c9e2383f411765e2ad74bd3` |
| `RevF-R3/hardware/PowerTrace-F-R3.epro` | `4e667cf6e9feea8b4e539fc0fffe1679742c62d3bf22d51e5805b8adf0e4e2d6` |
| `RevF-R2/hardware/PowerTrace-F-R2/pcb/PCB1.epcb2` | `7ea1290d4752ef1617d08d0f17b6312cf3ee4c2e7a50072f22211548d2c9089d` |
| 原始 `logs/` 目录（36 文件）清单校验值 | `a897912e3ca9dc96573212672e25e0d5ce06b0bd4b32f5fdf5b1e07f02830324` |
| 原始 `input/R3-independent-01/`（17 文件）清单校验值 | `4cca6fad2aaf96f213e760c6b6996232b5e794df19eec655443c1ff431ac08d8` |
| 原始 `input/R3-independent-02/`（25 文件）清单校验值 | `947bbeec701bd6f6a960377d9afcb6c11ce89e26d9c02468effcab84270ec25a` |
| 原始失败日志 `logs/native01.err` | `158d99b5896ff359f53145cdb83d3f906b9de943ae7013cdde71b9179d8dbb43` |
| 原始成功输出 `logs/native02.out` | `1c9220d615dfc48f7d5dc3c2b74c90aa6ac432877fff2fee969632cd69d286eb` |
| 原始 `R3-independent-02/run.json` | `bd61871dcefa80ea6a8c5d061c0dbeee6c9d26aab3a6bc15ccdbb8bf828a95d6` |
| 原始 `R3-independent-02/native-raw.json` | `f7cb246f7f87fcec1dfb2019eacdf96ecc6e4bc8633e6d1161125ee1eada184f` |
| 原始 `R3-independent-02/sessions-check.json` | `592a1ac1959cac2117aa2422f3ef7816b68b3ecb6c6aba8bc9643cf065d69bf3` |
| `out/independent_audit.json` | `baedc0859220049198145682680dd452391eff1ea9c8cc145b402d308356bf67` |
| `out/review_calcs.json` | `4020a43cd9dd58f0c7acdd4a29d28373cac4d394a5dadf7b35cd1298dbe73d70` |
| `out/zip_check.json` | `e159aae37bc83d4a937b4980a3f7a7df0e4e06ffcd7227544cbe40b71a9622df` |
| `out/manifest-before.sha256`（=after） | `5c5f086fdffd1ac4e9b998f1f08ba526bb343cd39a1b7115f1399ee03d937d91` |

> 清单校验值定义：对目录内所有文件按 `相对路径` 字典序排列，每行 `"<sha256>  <相对路径>"`，以 `\n` 连接并追加末尾 `\n` 后，对整个文本取 SHA-256。
