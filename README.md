# PowerTrace · 低压电源跌落记录仪生成器

#嘉立创EDA AI生态热身赛

[DeepSeek-V4.1-Flash 开发记录与软件实测](docs/deepseek/README.md) · [R2.1 调用时间线](docs/deepseek/2026-12-18-revf-r21/events.json) · [同题复核脚本](docs/deepseek/2026-12-18-revf-r21/verify.py)

> 舵机启动时开发板偶尔复位。能不能做个小盒子，把复位前后的 5 V 电压留下来？

PowerTrace 记录低压电源跌落，FaultBox 产生可重复的测试信号。主机与测试源各用一颗 STM32。用户追加“再看一下电源端”时，工具会在原工程副本上增加第二路。分板版本各自供电，合板版本共用一个 USB-C。

[目标验收表](docs/competition-acceptance.md) · [R2.1.1 修正版四个案例](#rev-f-r211-复现) · [R2.1 四个案例](#rev-f-r21-复现) · [R2 四个复现案例](#rev-f-r2-复现) · [R1 三个复现案例](#rev-f-r1-复现) · [开发历史](https://github.com/yekai6677-cmd/PowerTrace/commits/main/) · [演示视频与简介](docs/walkthrough.md)

**R3.3 首板 USB-C 复测（2026-12-30）**　[虚焊处理后实测与日志](docs/bench-r33/usb-06/README.md) · [软件回归](docs/bench-r33/usb-06/checks.txt)

操作者反馈 USB 接口虚焊已处理。首板直连按 A、B、A、B 插接，4/4 次识别为 COM7，两个方向各收到 330/330 条有效回复。B2 期间操作者确认误碰按键，已保留 SYNC 计数变化。结论只覆盖本轮双向插接和只读通信。使用 Python 3.10+ 在仓库根目录运行 `python -B -S docs/bench-r33/usb-06/replay.py`，无需接板，预期依次显示 30/30、30/30、300/300、300/300 和 B2 的 SYNC 变化。

**此前 USB-C 翻面实测（2026-12-29）**　[插接记录、失败快照与复测命令](docs/bench-r33/usb-03/) · [软件回归](docs/bench-r33/usb-03/checks.txt) · [断电测量记录](docs/bench-r33/usb-04/README.md)

首板断电检查中，J1 的两个 D− 尾脚对 U2.4 分别测得 A7 为 0.1 Ω、B7 为 OL。[交替复测](docs/bench-r33/usb-04/README.md#2026-12-29-交替复测)中 A7 前后均为 0.1 Ω，B7 连续三次 OL。[当晚未补焊时重新测量](docs/bench-r33/usb-05/README.md)，B7 显示 0.1 Ω，但 A 面第二次插入仍报代码 43。未确认具体断点。USB-A 插头触点未取得可靠读数。

最初两根线经扩展坞枚举成功 4/8，第二根线直连成功 2/4。每组都只有一个方向能识别，双向插接未通过。已识别的六段连接共收到 990/990 条有效状态回复。请按系统实际识别的 CH340 选端口，勿固定使用 COM7。Python 3.10+ 在仓库根目录运行 `python -B docs/bench-r33/usb-03/verify.py`，无需接板，预期六次描述符失败、三次 30/30、三次 300/300 和一次拔线对照。

## R3.3 上位机 · 波形、历史与导出

[操作说明与界面预览](studio/R3.md) · [Windows 双击入口](studio/PowerTrace.cmd) · [测试源码](studio/test_r3.py)

下载完整仓库，安装 Python 3.10+（含 Tk）。在仓库根目录运行下列命令。第一条只供串口通信，离线不需要 pyserial。第二条打开界面，关闭后再运行第三条。完整测试还需 GCC 支持 C11 并加入 PATH。

```sh
python -m pip install -r studio/requirements.txt
python -B studio/r3.py
python -B studio/test_r3.py -v
```

| 可复现案例 | 操作 | 预期 |
|---|---|---|
| 波形 | 选择 20 ms 合成示例，点击 2×，用鼠标查看 0 ms | CH1 最低 3.324 V，连续跌落 20.0 ms，触发位置不变 |
| 历史 | 分别把 5 ms、20 ms 示例存入历史，重启后选择两条同编号记录 | 两个本地文件独立，分别显示 5.0 ms 和 20.0 ms |
| 导出 | 导出当前 CSV 再打开，选中两条本地历史导出 ZIP | CSV 含 1000 行采样，ZIP 保留两个原文件。同名输出拒绝覆盖 |
| 滚轮定位 | `python -B studio/test_r3.py -v Cases.test_wheel_keeps_sample_under_cursor` | 输出 OK，连续缩放后仍指向触发后 0.2 ms |
| 历史编号 | `python -B studio/test_r3.py -v Cases.test_history_by_id` | 输出 OK，搜 `#7` 保留两条 7，排除 17、70 |
| 批量归档 | `python -B studio/test_r3.py -v Cases.test_batch_100 Cases.test_bad_record_in_batch` | 两项 OK。100 个合成 CSV 打包后逐字节一致。遇到截断文件提示文件名，不留下半个 ZIP |

[12 项离线测试通过](studio/R3.md#offline-20261229)，涵盖滚轮定位、同号历史筛选和 100 条合成记录导出。[原始输出](docs/bench-r33/studio-offline-02.txt)含双 MCU 主机模拟与固件镜像检查。[R3.3 首板联调](docs/bench-r33/studio-01/)已验证串口状态查询、空记录处理、拔线提示和手动重连。EXT 档单按 K3，板端与界面同步计数均从 0 增至 1。实板电压波形和文件导出待验。

## Rev F R3.3　安装孔与 USB-C 定位孔

**[U4 Flash 专项测试](RevF-R3-Sync/U5-RW/)** [首板验收记录](docs/bench-r33/u5-03/)显示 100 组写入回读通过，断电后两次复核 CRC-32 均为 E4E64859，U4 已恢复并核对全部 64 KiB。安装 GCC 后在仓库根目录执行下列 PowerShell 命令。预期依次输出 PASS guard（拒绝误写）、PASS write（100 次模拟写入和 CRC）、PASS restart（模拟重启、损坏与缺块）。

```powershell
$d = 'RevF-R3-Sync/U5-RW'
New-Item -ItemType Directory -Force build | Out-Null
gcc -std=c11 -Wall -Wextra -Werror -I "$d/tests" "$d/app.c" "$d/tests/test.c" -o build/u5rw.exe
if ($LASTEXITCODE -eq 0) { ./build/u5rw.exe }
```

**首板已焊接。** [USB-C 连锡排查与返修实测](docs/r33-first-board.md)记录了故障和复测。返修后操作者反馈异常发热消失，VBUS、V33、F33 实测分别为 5.04、3.31、3.30 V。[U4 实板烧录和回读](docs/bench-r33/u4-01/)通过，40,120 字节一致。[COM7 串口收发](docs/bench-r33/usb-02/)连续 18/18 条通过，[U7 烧录与回读](docs/bench-r33/u7-01/)通过，5,312 字节一致。USB 枚举仍有间歇异常。[返修后复测](docs/bench-r33/u5-01/repair-status.txt)连续 6 条回复均为 storage=1，[串口查询 100/100 与重启前后 4 KiB 预读](docs/bench-r33/u5-02/)通过，重接时曾出现设备描述符错误。正常记录仪的真实电压事件写入及断电回读待测。[U4 专项诊断版与三个模拟案例](RevF-R3-Sync/U5-Diag/)已离线验证。[U5 实板诊断](docs/bench-r33/u5-01/)在读取 ID 时超时，U4 已恢复并完成 64 KiB 校验。[首次双机联调](docs/bench-r33/sync-01/)收到两个同步边沿，未生成电压事件。[EXT 档数字同步实测](docs/bench-r33/sync-02/)中，K2 两次、K3 一次、K5 自动序列分别新增 2、1、100 个下降沿。电压事件配对及精度仍待验。 [中文设计说明](RevF-R3.3/) · [原生工程](RevF-R3.3/hardware/PowerTrace-F-R3.3/) · [导入包](RevF-R3.3/hardware/PowerTrace-F-R3.3.epro) · [顶面](RevF-R3.3/docs/PowerTrace-F-R3.3-top-silk.png) · [底面](RevF-R3.3/docs/PowerTrace-F-R3.3-bottom-silk.png) · [目标验收表](RevF-R3.3/CHECKLIST.md) · [开发记录](RevF-R3.3/runs/)

R3.2 原工程保留。R3.3 把 H1/H2 改成纯机械孔，计入圆弧描边后两面孔边到铜约 0.40 mm。USB-C 定位孔距改为 5.78 mm。沿用 R3.2 两页原理图及图签、61 件顶装物料、407 段走线和 92 个过孔。两路测量前端和 [R3 同步固件](RevF-R3-Sync/)保持不变。元件按原配单约 97.81 元，板费、运费另计。手持万用表可核对稳态，≤0.10 V 目标待实测。

[原生检查](RevF-R3.3/runs/native-raw.json)的 ERC、DRC、飞线及引脚差异均为 0。[官方 DFM 报告](RevF-R3.3/preflight/DFM.pdf)仍列 100 条孔环和 23 条插件间距危险，孔环客户端明细为 0 危险、176 警告。[钻带、孔环与手焊风险](RevF-R3.3/preflight/)和[试装表](RevF-R3.3/preflight/fit.md)列出待核对项。未获 CAM 签核。

### R3.3 从干净目录复现

安装 Git 和 Python 3.10 或以上版本，前三例无需安装第三方库。若已克隆，直接在仓库根目录运行 python 命令。第 4 例需安装嘉立创 EDA 专业版并将 lceda-pro 加入 PATH，输出目录须为新目录。

```sh
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
python -B RevF-R3.3/tools/verify.py
python -B RevF-R3.3/preflight/rings.py
python -B RevF-R3.3/preflight/check_fit.py RevF-R3.3
python -B RevF-R3.3/retest/run_native.py build/r33-native-01
```

| 案例 | 预期结果 |
|---|---|
| 1 原工程和机械改版对比 | 20 项摘要一致，61 件、246 脚、407 线、92 过孔 |
| 2 钻孔与焊环 | 120 唯一镀孔，4 非镀孔，双面最小插件环宽 0.2600 mm |
| 3 插座、开关及表笔 | JSON 输出 J1 孔距 5.78、SW1 两槽 1 × 2、TP8 铜径 1.8288 mm |
| 4 原生副本验证 | native check 通过，copyUnchanged 和 closed 均为 true |

[DeepSeek 独立复测包](docs/PowerTrace-RevF-R3.3-DeepSeek.zip) · [完整任务书](docs/PowerTrace-RevF-R3.3-DeepSeek-TASK.txt) · [开发侧 11 步验包](docs/deepseek/r33/developer-smoke.json)。[独立复测报告与首板判断](docs/deepseek/2026-12-22-revf-r33/)已核对。建议冻结 R3.3，待确认少量手焊试制。

## Rev F R3.2　USB-C、SYNC、SW1 与丝印优化

**暂缓投板，等待板厂工艺与样件确认。** [中文说明](RevF-R3.2/README.md) · [原生工程](RevF-R3.2/hardware/PowerTrace-F-R3.2/) · [原理图 P1](RevF-R3.2/docs/P1.png) · [P2](RevF-R3.2/docs/P2.png) · [PCB 顶面](RevF-R3.2/docs/PowerTrace-F-R3.2-top-silk.png) · [验收表](RevF-R3.2/CHECKLIST.md) · [失败记录与复查](RevF-R3.2/runs/README.md)

保留 R3.1 原工程和双 MCU 同步固件。50 × 49.622 mm 双层板，61 件顶装，通孔背焊。对齐 J1 的十二个焊盘和钢网开口，移动 DN 过孔与两条引线，重画 U4.24 的 SYNC 分支，SW1 固定槽加宽至 1.00 × 2.00 mm。两页 246 脚、42 个有连接网络，原生 ERC 诊断、DRC 错误、飞线均为 0。

[官方 PCB DFM](RevF-R3.2/preflight/DFM.pdf)中开窗露线、丝印距焊盘和距孔的危险项归零。孔环仍有 100 项危险，插件与贴片间距仍有 23 项危险。[逐项处置与复算](RevF-R3.2/preflight/README.md) · [A4 试装纸样](RevF-R3.2/fit-A4.pdf) · [万用表向导](RevF-R3.2/meter.html)。[12 月 20 日配单](RevF-R3.2/preflight/purchase.md)按起订量含跳帽 97.81 元，未实购。校准精度、动态检出和实物适配待测。

**R3.2 历史评审，后续改动见上方 R3.3。** [专员回复摘要与改版依据](RevF-R3.2/preflight/CAM.md)。专员表示不代查资料，尚无 CAM 工程结论。 [官方 DFM 复跑、三个对照与逐对间距表](RevF-R3.2/preflight/dfm-review/)显示，PDF 孔环计数受过孔钻带影响，客户端 4 条零环明细与 H1、H2 双面吻合。23 条间距危险匹配到 19 对位置。待板厂确认钻带选择及非金属化安装孔处理，再结合 J1、SW1、TP8 适配决定。未投板。

[DeepSeek 独立复测与采纳记录](docs/deepseek/2026-12-21-revf-r32/)已核对。原生副本检查和主机仿真通过。自测档两路并联，按 5 V 输入计算，K1、K4、J9 分别约 4.977、4.164、3.323 V，校准请使用表测值。原输入快照中的待复测说明仅代表打包时状态。

### R3.2 从干净目录复现

安装 Git、Python 3.10+，将命令加入 PATH。第五例另装 Node.js 18+。在新目录运行 `git clone https://github.com/yekai6677-cmd/PowerTrace.git` 后执行 `cd PowerTrace`。除第五例外仅用 Python 标准库，无需硬件或 EDA。保持 Python 断言开启。

| 案例 | 仓库根目录命令 | 预期结果 |
|---|---|---|
| 工程及封装一致性 | `python -B RevF-R3.2/tools/verify.py` | 61 件、246 脚，J1 铜盘和钢网 8 窄 4 宽，校验通过 |
| 改线与孔环 | `python -B RevF-R3.2/preflight/rings.py` | SYNC 分支间隔 0.23624 mm，插件环宽最小 0.2600 mm |
| 装配公差 | `python -B RevF-R3.2/preflight/check_fit.py RevF-R3.2` | J1 接触区间 0.50～1.64 mm，SW1 居中模型余量约 0.139 mm |
| 备料预算 | `python -B RevF-R3.2/preflight/basket.py` | 29 项，97.8095 元，低于 150 元 |
| 校准向导 | `node RevF-R3.2/tools/check_meter.js` | 合成标定、误差区间与不合格输入拒绝 PASS |
| DFM 余项复核 | `python -B RevF-R3.2/preflight/dfm-review/review.py` | 124 个孔位，顶层 15/24、底层 8/6（危险/警告），23 条配对一致 |
| 核验回传 | `python -B docs/deepseek/2026-12-21-revf-r32/verify.py` | 159 项输入、64 项证据、19 组命令，61 件、246 脚、42 网 |

[19 条干净副本记录](RevF-R3.2/runs/clean.json)包含主机仿真和超预算拒绝。实际运行 ERC、DRC 请按[原生复测步骤](RevF-R3.2/README.md)操作。本轮使用[完整任务书](docs/PowerTrace-RevF-R3.2-DeepSeek-TASK.txt)和[唯一 ZIP](docs/PowerTrace-RevF-R3.2-DeepSeek.zip)，[复测包生成器](docs/deepseek/r32/)可独立重建。

## Rev F R3.1　投板前机械核查候选

**暂缓投板。嘉立创 PCB DFM 已执行，仍有风险待处理。** [两份官方报告及孔数对照](RevF-R3.1/preflight/README.md) · [适配偏差和试装表](RevF-R3.1/preflight/fit.md) · [商城配单](RevF-R3.1/preflight/order.csv)

[中文工程与试装说明](RevF-R3.1/README.md) · [可编辑 EPRO](RevF-R3.1/hardware/PowerTrace-F-R3.1.epro) · [工程源码](RevF-R3.1/hardware/PowerTrace-F-R3.1/) · [A4 纸样](RevF-R3.1/fit-A4.pdf) · [离线校准页](RevF-R3.1/meter.html) · [失败与复测](RevF-R3.1/runs/README.md)

板框 50 × 49.622 mm，双层，61 件顶装、通孔背焊。J1 采用推荐槽长并修正接口侧板边，SW1 加长固定槽，TP8 移到背面 J2 与 J8 之间并加大。[制造文件复算](RevF-R3.1/runs/mask.txt)显示 J1 最窄阻焊桥 0.14882 mm，U4 第 1、48 脚开窗离丝印 7 mil。沿用 R3 电气设计和同步固件。[12 月 20 日商城散买价](RevF-R3.1/preflight/purchase.md)按起订量含跳帽为 97.81 元，不含板费和运费。单 USB-C 供电。实物导通、插拔、板上精度与动态性能尚待验证。

安装 Git、Python 3.10+。首次执行 `git clone https://github.com/yekai6677-cmd/PowerTrace.git` 和 `cd PowerTrace`。在仓库根目录运行下表。Python 案例只需标准库，最后一项需 Node.js 18+。下载后双击 `RevF-R3.1/meter.html` 可用浏览器操作，不会写入板卡。

| 案例 | 命令 | 预期结果 |
|---|---|---|
| 原生文件与逐脚核对 | `python -B RevF-R3.1/tools/verify.py` | 61 件、246 脚，EPRO 与制造包核验通过 |
| 封装与探针空间 | `python -B RevF-R3.1/tools/mechanical.py` | 6 个槽，J1 定位孔距边 5.790 mm，TP8 最近开窗 1.791 mm |
| 现货报价复算 | `python -B RevF-R3.1/preflight/basket.py` | 29 项，原价 97.8095 元，折扣情景 96.909640 元 |
| 孔环与开窗 | `python -B RevF-R3.1/preflight/rings.py` | 两层插件焊环最小 0.2600 mm，SYNC 开窗间隔 0.05844 mm，仍待处理 |
| 装配复算 | `python -B RevF-R3.1/preflight/check_fit.py RevF-R3.1` | J1 细触点区间约 0.61848～1.91848 mm，SW1 居中模型余量约 0.059 mm |
| 历史预算模型 | `python -B RevF-R3.1/tools/cost.py` | 单板 23.42 元，备料估算 108.24 元 |
| 超预算拦截 | `python -B RevF-R3.1/tools/cost.py --factor 3` | 159.86 元，HOLD，预期退出码 2 |
| 电表误差与异常输入 | `node RevF-R3.1/tools/check_meter.js` | 两条 PASS，合成数据的区间最大绝对偏差为 61.58、60.47 mV，仅作软件验证 |

[R3.1 干净副本的 16 条复现记录](RevF-R3.1/runs/regression.json)涵盖初版五项、双 MCU 主机仿真与制造文件检查。[原生 EDA 复查](RevF-R3.1/runs/run.json)另行执行。[复跑 20 条命令](RevF-R3.1/preflight/regression.json)涵盖新增三项复算及对照包重建。板厂 CAM 确认和实板数据待补。

## Rev F R3 双 MCU 同步固件

**R3 硬件和双 MCU 同步固件已收到 DeepSeek 回传，暂缓投板。** [两份报告、原包、脱敏记录与 R3.1 建议](docs/deepseek/2026-12-20-revf-r3/README.md) · [固件复测 ZIP](docs/PowerTrace-RevF-R3-Sync-DeepSeek.zip) · [七步任务书](docs/PowerTrace-RevF-R3-Sync-DeepSeek-TASK.txt)

开发侧复跑的 6 条硬件与 7 条固件命令均与回传匹配，含两条预期拒绝。DeepSeek 原生检查首次会话绑定失败，重试后 246 脚一致，DRC 错误和飞线均为 0。未做实板测量。上述 R3.1 已更新 J1 和 TP8，以下历史数据仍对应 R3。**R3 仅有一个 USB-C，勿按固件回传报告第 10 节分路供电。**

从仓库根目录用 Python 3.10+ 运行以下两条命令，均只读。第一条应显示 6+7 条输出核对通过，第二条应显示 J1 槽长比推荐值短 0.200 mm、TP8 到 J2.4 铜边距 0.4996 mm。

```sh
python -B docs/deepseek/2026-12-20-revf-r3/verify.py
python -B docs/deepseek/2026-12-20-revf-r3/geometry.py
```

[固件源码、双 MCU 镜像和操作步骤](RevF-R3-Sync/README.md) · [串口与存储格式](RevF-R3-Sync/PROTOCOL.md) · [测试与失败记录](RevF-R3-Sync/runs/README.md)

U7 在施加负载时将 SYNC 拉低，U4 独立记录下降沿。只有电压跌落满足触发条件时才产生波形。上位机可以区分“记录仪收到了同步标记”和“这次有对应波形”。未改 R2 系列原工程或 R3 原理图、PCB。两个 Keil 目标已完成离线编译。后续 [R3.3 首板](docs/r33-first-board.md)完成 U4、U7 烧录和[数字同步实测](docs/bench-r33/sync-02/)，电压事件配对仍待验证。下方 R3 硬件目录保留送审时的说明。

**安装**　使用 Git、Python 3.10+、支持 C11 的 GCC。先确认 `python --version` 和 `gcc --version` 可运行。Windows 可用 MinGW-w64 GCC。以下案例不依赖 EDA、Keil、开发板或 API 密钥。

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

五条命令预期均退出 0。连发案例的 99/100 来自刻意设定的模拟输入，不能当作检出率。使用万用表可核对 K4 长按时 TP9 的稳态电平。时间关系、实际漏记和上电行为须另做实物验证。

## Rev F R3 实用增强版

**R3 原始送审版，尚未投板。** [R3 工程首页](RevF-R3/README.md) · [导入 EPRO](RevF-R3/hardware/PowerTrace-F-R3.epro) · [原生工程](RevF-R3/hardware/PowerTrace-F-R3/) · [P1 主机](RevF-R3/docs/P1.png) · [P2 测试源](RevF-R3/docs/P2.png) · [Gerber、BOM 和 CPL](RevF-R3/fabrication/PowerTrace-F-R3/) · [真实开发与复测记录](RevF-R3/runs/README.md)

在独立副本上保留 50 × 49 mm 双层板，61 件全部顶面安装，通孔脚从背面焊。与 R2 相比，增加两颗 MCU 的 4.7 µF 去耦、两路输入静电防护、单向同步线及 F33、SYNC 测试点，更换两颗指示灯。原有器件仅移动 C5、R12，保留 364/371 段旧走线和 86/86 个旧过孔。[布局布线记录](RevF-R3/DESIGN.md)保留了同网焊盘重叠的失败样例和修正过程。[原生复测](RevF-R3/runs/run.json)两页 ERC 无诊断，246 脚一致，42 个有连接网络，DRC 错误与飞线均为 0。

[元件预算](RevF-R3/COST.md)按计划备料量和公开参考价的两倍加 5 元跳帽预留，估算 108.24 元。实付上限 150 元，不含板、运费和工具。SW1 实物触点、D5/D6 丝印加工和装配空间待核对。[手持万用表步骤](RevF-R3/BENCH.md)用于断电通断与稳态电压检查。R2 工程和 R2.1.1 固件保留原样。硬件送审包只含同步电路，新固件独立存放在 RevF-R3-Sync，尚无实物精度和时序数据。

### R3 六个可运行案例

安装 Git、Python 3.10 或以上版本，确认 `python --version` 可用。在终端获取仓库后逐条执行表中命令。六项均使用 Python 标准库，无需 EDA 或 API 密钥。退出码 2 表示成功拒绝已知反例。

```sh
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
```

| 案例 | 在仓库根目录运行 | 预期输出要点 | 退出码 |
|---|---|---|---:|
| 输入完整性 | `python -B RevF-R3/retest/check_inputs.py` | `SHA256 OK`，40 个文件，epro 哈希以 `4e667cf6` 开头 | 0 |
| 工程与制造文件 | `python -B RevF-R3/tools/verify.py` | 61 components，246 pads，`hashes and saved PCB OK` | 0 |
| 复现首次布局冲突 | `python -B RevF-R3/tools/spacing.py --first` | C16.1 到 R12.2 为 −1.55 mil，同网重叠 | 2 |
| 验证修正版布局 | `python -B RevF-R3/tools/spacing.py` | 检查 27,563 对焊盘，最小间距 29.10 mil | 0 |
| 首套备料 | `python -B RevF-R3/tools/cost.py` | 单板 23.42 元，含备料与跳帽估算 108.24 元 | 0 |
| 超支拦截 | `python -B RevF-R3/tools/cost.py --factor 3` | 159.86 元，`HOLD: over budget` | 2 |

[干净副本的 12 条命令与退出码](RevF-R3/runs/regression.json)包含以上六项。若已安装嘉立创 EDA 专业版且 `lceda-pro doctor` 连接正常，可按[原生复测说明](RevF-R3/README.md#用原生-eda-独立复测)运行 `python -B RevF-R3/retest/run_native.py ../PowerTrace-R3-check01`，预期新建副本检查通过、输入不变、会话已关闭。

## AI Agent 与投板前审查（R2 存档）

[WorkBuddy / DeepSeek 六题回传及核验](docs/deepseek/2026-12-29-agent/) · [2026-12-29 规划与同题回放记录](docs/retest/2026-12-29-agent/) · [独立六题包，不含答案](docs/retest/2026-12-29-agent/PowerTrace-Agent-6.zip)

本地规划器支持三个分板模板。R2 原版合板只读，R2.1、R3.3 等其他版本不会套用分板或 R2 审查结果。六题回放同时核对模型回答和本地计划。

**Rev F R2 暂缓投板。** 2026-12-19 原生检查中，两页原理图与 PCB 的 55 件、234 个焊盘全部对齐，DRC 错误和飞线均为 0。对照 [ST 供电要求](https://www.st.com/resource/en/datasheet/stm32g030c8.pdf#page=39)，两个 MCU 电源网络均未找到 4.7 µF 去耦电容。[投板风险及原生证据](docs/retest/2026-12-19-agent/README.md)列出了待确认事项。当次审查未改 R2 原理图、PCB 或固件，尚无实板测量。

**安装**　安装 Git、Python 3.10+ 和 Node.js 18+，确认 `python --version` 和 `node --version` 可用。以下案例只用标准库，无需 API 密钥或 EDA。

```sh
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
python -B agent/wish.py "我想把供电端和舵机那端的波形放在一起看，原接口保留" --intent examples/intent-upgrade.json
python -B agent/wish.py "增加第二路电压，U4 第12脚预留禁止复用，新通道只能用PA1"
python -B agent/wish.py "核对 R2 合板，检查投板风险"
python -B agent/bench.py
python -B docs/deepseek/2026-12-29-agent/verify.py
python -B agent/bench.py --answers docs/deepseek/2026-12-29-agent/answers.json
python -B agent/wish.py "比较供电端和负载端电压"
python -B agent/wish.py "记录电压15000mV"
python -B agent/wish.py "核对 R2.1 合板的投板风险"
python -B agent/bench.py --answers docs/retest/2026-12-29-agent/negative.json
python -B tests/agent_cli.py
```

| 案例 | 预期输出 | 退出码 |
|---|---|---|
| 用模型回答规划两端对照 | ready、extend、2 路，保留原接口与 CH1 | 0 |
| 锁定 U4.12 又指定 PA1 | blocked，明确指出同一物理引脚，旧计划失效 | 2 |
| 只读审查 R2 | hold，列出 U4.6、U7.4，release_allowed 为 false | 3 |
| 回放两组同题提案 | 两行均为 ready ready blocked hold blocked blocked，6/6 | 0 |
| 两端对照 | ready、extend、PA0 和 PA1 | 0 |
| 毫伏量程 | blocked，超过 12 V | 2 |
| R2.1 指定版本 | blocked，禁止代查 R2 | 2 |
| 三处错误的构造回答 | 3/6，第 3、5、6 题不匹配 | 1 |
| 核验六题回传包 | 清单 8/8，原始 JSON 和分句 6/6 | 0 |
| 回放 WorkBuddy 提案 | 严格匹配 5/6，状态和退出码匹配 6/6，第 05 题应为 clarify，收到 upgrade | 1 |
| 自动化回归 | 15 项通过，输出 OK | 0 |

各条 `wish.py` 命令会更新 `build/plan.json`，请分行运行。退出码 2 和 3 在相应案例中表示正确拦截。构造回答的退出码 1 表示成功检出不匹配。[从新需求到结构化计划](docs/agent.md)介绍如何让宿主模型作答、接入可选在线接口及独立复测。默认回放的两份存档来自同一家厂商。另一次独立复测中，WorkBuddy 选择 `deepseek-v4.1-flash`，第 5 题正确指出 1 秒窗口超出能力，但选择了升级任务。严格核验退出 1，原始差异保留。宿主未提供厂商回执。OpenAI、DeepSeek 在线适配器仅通过模拟响应测试。

## Rev F R2.1.1 复现

**手持万用表用户请用这个修正版。** [接收 DeepSeek 报告](docs/deepseek/2026-12-18-revf-r21/README.md)后，向导新增逐路布防余量检查、串口回执处理和掉线保护。U4 对事件写入前的空槽读错最多补读一次。R2 原理图、PCB、物料与 U7 未改，R2.1 原输入和回传包保留。以下为开发侧验证，尚未烧录或完成修正版独立复测。

[三档验收与源码](RevF-R2.1.1/README.md) · [U4 固件](RevF-R2.1.1/Images/) · [运行记录和失败重试](docs/retest/2026-12-19-revf-r211/README.md) · [原版独立报告](docs/deepseek/2026-12-18-revf-r21/REPORT.md)

Windows 安装 Git、含 Tcl/Tk 的 Python 3.10+、MinGW-w64 GCC 并加入 PATH。使用有图形桌面的环境，已有仓库直接进入根目录。以下四例无需 EDA、Keil 或实板。

```powershell
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
python -c "import tkinter; print(tkinter.TkVersion)"
gcc --version
```

| 案例 | 在仓库根目录运行 | 预期结果 |
|---|---|---|
| 镜像和原版 | `python -B RevF-R2.1.1/verify.py` | 通过 R2、R2.1 基线核对，新 BIN 与 HEX 程序一致，35912 字节 |
| 万用表门限 | `python -B RevF-R2.1.1/tests/meter_test.py` | 3 组 OK，核对 K4 独立残差与两路 60 mV 余量 |
| 界面与串口 | `python -B RevF-R2.1.1/tests/ui.py` | 10 组 OK，拒绝矛盾快照、过高门限、并发命令和过期确认，回执丢失只补查一次 |
| 固件与存储 | `python -B RevF-R2.1.1/tests/run.py` | 合成高档 200 帧后两组布防位为 0、3，Flash 读错、六种故障重启及 R2、R2.1 互读通过 |

若首条环境检查缺少 tkinter，用 `py -0p` 选择带 Tk 的解释器。连接实物前运行 `python -m pip install -r studio/requirements.txt`，再用 `python -B RevF-R2.1.1/studio_f.py` 启动。首次显示合成波形。收到 SET 后还要看快照确认布防。只有手持表时可核验三档稳态，无法据此证明动态精度、停采时长或检出率。

## Rev F R2.1 复现

**R2.1 使用 R2 原板。** 本次更新记录仪 U4 的固件与电脑工具，原理图、PCB、物料和 U7 测试源保持不变。手持万用表测量 TP1 相对 TP2 的三档稳态电压。向导按 J9 和 K1 分通道拟合，保留 K4 检查误差。只有两路 K4 残差均在 ±100 mV 以内，才允许确认同板并下发临时门限。主机复位后两路恢复 4500 mV。

[固件、编译和开发记录](RevF-R2.1/README.md) · [万用表操作](RevF-R2.1/METER.md) · [串口协议](RevF-R2.1/PROTOCOL.md) · [U4 镜像](RevF-R2.1/Images/) · [R2 原板](RevF-R2/README.md) · [复测任务](RevF-R2.1/retest/TASK.txt)

[R2.1 复测 ZIP](docs/PowerTrace-RevF-R2.1-DeepSeek.zip) · [发给 DeepSeek 的说明](docs/retest/2026-12-18-revf-r21/send.txt) · [开发侧复跑与重编译记录](docs/retest/2026-12-18-revf-r21/README.md)。[DeepSeek 独立复测](docs/deepseek/2026-12-18-revf-r21/README.md) 七步首次通过，界面测试换用带 Tk 的解释器后通过。重编译的 BIN 和 HEX 与原版一致。核对原始证据可运行 `python -B docs/deepseek/2026-12-18-revf-r21/verify.py`，预期显示 36 份回传文件、64 次调用和 8 项输出匹配。

- **现场查看**　点击「状态快照」查看实际布防、后窗、预读命中与擦除统计。查询不主动停采。摘要恢复采集后再发送，整帧读取和回卷擦除仍会停采。板上统计无法给出漏记总数。
- **旧记录兼容**　启动读取失败先重试，持续失败则停写 Flash。先校验记录内容，最后写有效标记。模拟故障与跨版本互读通过。实际停采、掉电恢复、整机精度与检出率待首板验证。

Windows 安装 Git、含 Tcl/Tk 的 Python 3.10+、MinGW-w64 GCC，均加入 PATH。已有克隆时进入仓库根目录即可。下列离线案例无需开发板、Keil 或 EDA。

```powershell
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
python -c "import sys, tkinter; print(sys.executable, tkinter.TkVersion)"
gcc --version
```

| 案例 | 根目录命令 | 预期结果 |
|---|---|---|
| 1 · 原板和镜像 | `python -B RevF-R2.1/retest/verify.py` | R2 267 个基线条目匹配，55 件、234 焊盘，新 BIN 与 HEX 同为 35720 字节程序 |
| 2 · 固件与电脑联调 | `python -B RevF-R2.1/tests/run.py` | 合成 4500 mV 目标反算为 4460、4431 mV，4449 mV 仅触发 CH1。回卷、写头中断和 R2 跨版互读通过 |
| 3 · 万用表核验 | `python -B RevF-R2.1/tests/meter_test.py` | 两组测试输出 OK，覆盖两路 K4 残差、边界和拒绝错误下发 |
| 4 · 向导与串口 | `python -B RevF-R2.1/tests/ui.py` | Tk 桌面输出六组 OK，覆盖 J9 重连、状态快照、回执、报告、超时与重启 |

如出现 `No module named tkinter`，用 `py -0p` 查看 Windows 的 Python 安装，选带 Tk 的解释器重试。连接实物前运行 `python -m pip install -r studio/requirements.txt`，用 `python -B RevF-R2.1/studio_f.py` 启动。首次打开为合成波形。

核对交付包和历史日志可运行 `python -B docs/retest/2026-12-18-revf-r21/verify.py`。预期显示 289 项文件、包内 8/8 和公开克隆 4/4。重新执行测试请使用上表命令。

运行 `python -B RevF-R2.1/prepare.py build/PowerTraceR21` 可生成独立 Keil 工程。运行 `python -B RevF-R2.1/retest/package.py ../PowerTrace-RevF-R2.1-DeepSeek.zip` 可从已提交的 R2.1 和原 R2 复测包重建同题材料。两个输出路径均须尚不存在。

## Rev F R2 手焊候选版

**板上元件用量约 41.02 元，50 × 49 mm，双层板，55 个器件全在顶面。** R2 取消外接 OLED，通过 USB 在电脑上读数。断开电脑后可独立存储。与 R1 相比板上约省 3.87 元，加上省去外接屏共约省 13.87–21.87 元。预算按单板用量计算，不含 PCB、最低起订差额、工具或运费。

[可编辑工程](RevF-R2/hardware/PowerTrace-F-R2/) · [单文件导入包](RevF-R2/hardware/PowerTrace-F-R2.epro) · [主机原理图](RevF-R2/docs/P1.png) · [测试源原理图](RevF-R2/docs/P2.png) · [制造文件](RevF-R2/fabrication/PowerTrace-F-R2/) · [手焊和接线](RevF-R2/README.md) · [程序源码与烧录](RevF-R2/FIRMWARE.md)

| 顶层布线与表线孔 | 底层布线与测试点 |
|:---:|:---:|
| ![R2 顶层](RevF-R2/docs/PowerTrace-F-R2-top-copper.png) | ![R2 底层](RevF-R2/docs/PowerTrace-F-R2-bottom-copper.png) |

- 依据 [DeepSeek 的 R1 复测](docs/deepseek/2026-12-15-revf-r1/README.md)，移除两组 SWD 的直接电源脚，改成四针。去掉屏幕接口与两只上拉，精密分压器保持不变。清理旧电源支线并重铺地。保留 R1 的 359 段铜线、86 个过孔和 53 个器件的位置，走线总长约从 938.35 降至 898.46 mm。[改版依据与预算](RevF-R2/DESIGN.md)
- **只有万用表也能做三档稳态检查。** 将表线焊在 TP1（OUT）和 TP2（GND），用 J9 低档与 K1 高档分别拟合两路，再用 K4 保持档核对误差。软件导出原始读数、系数和校正值。换档或改跳帽前先断开 USB 和外部输入。[读数与校准步骤](RevF-R2/FIRMWARE.md#用手持万用表核对稳态)
- 固件支持 CH1、CH2、任意路触发。软件模拟中，当下一槽为空且后台预检完成，连发模式停采期间读取的 Flash 数据从 8128 降到 4032 字节。满片擦除和整帧传输仍会停采。实际停采时长、动态精度及漏记率待测。
- 嘉立创 EDA 原生检查覆盖 55 件、234 个器件焊盘和 40 个网络，原理图与 PCB 逐脚一致，ERC 无诊断，DRC 错误及飞线均为 0。[检查和返修记录](RevF-R2/CHECKLIST.md) 中列出首板风险。尚未打样、烧录或完成板厂 DFM。[DeepSeek R2 独立复测](docs/deepseek/2026-12-18-revf-r2/README.md)已完成，原生结果与本地一致。八步中七步首次通过，界面用例缺少 tkinter，换用带 Tk 的 Python 后通过。

## Rev F R2 复现

Windows 安装 Git、Python 3.10 或更新版（选装 Tcl/Tk）、MinGW-w64 GCC，将 python、git、gcc 加入 PATH。打开 PowerShell。已克隆仓库时直接进入仓库根目录。仅连接实物串口才需要安装 pyserial。

```powershell
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
python -c "import tkinter, sys; print(sys.version, tkinter.TkVersion)"
gcc --version
python -m pip install -r studio/requirements.txt
```

| 案例 | 在根目录运行 | 预期结果 |
|---|---|---|
| 1 · 工程与制造文件 | `python -B RevF-R2/tools/verify.py` | 输出 `PowerTrace-F-R2 55 components, 234 pads, hashes and saved PCB OK`。比对存档和实存文件，无需打开 EDA |
| 2 · 固件对照仿真 | `python -B RevF-R2/tests/run.py` | CH2 独立触发、50 个交替合成事件、回卷和 CRC 通过，重启后解码 1000 对采样 |
| 3 · 万用表校准算法 | `python -B RevF-R2/tests/calibration_test.py` | 两路分别拟合，核对保留点有符号误差，拒绝不稳或重复输入，JSON 与 CSV 读写通过 |
| 4 · 桌面界面 | `python -B RevF-R2/tests/ui.py` | 输出 `OK: DC lines` 与 `OK: R2 controls` 两组结果，覆盖重连、分段串口和错误帧 |

运行 `python -B RevF-R2/studio_f.py` 可查看离线合成波形。用 `python -B RevF-R2/prepare.py build/PowerTraceR2` 生成独立 Keil 工程，输出目录需尚不存在。U7 沿用 [FaultBoxC](RevC/STM32/FaultBoxC/)。

**直接复测**　下载 [R2 复测 ZIP](docs/PowerTrace-RevF-R2-DeepSeek.zip)，核对 [SHA-256 与本地执行记录](docs/retest/2026-12-18-revf-r2/README.md)。运行 `python -B docs/retest/2026-12-18-revf-r2/verify.py`，预期显示 `R2 archive OK`。包内 267 个文件在两次执行前后均通过校验。[独立报告](docs/deepseek/2026-12-18-revf-r2/REPORT.md) · [回传包](docs/deepseek/2026-12-18-revf-r2/return.zip) · [100 次工具调用](docs/deepseek/2026-12-18-revf-r2/events.json)

**比对两次执行**　运行 `python -B docs/deepseek/2026-12-18-revf-r2/verify.py`，预期输出 `7 first-pass + Tk retry`，并重算自测高、中、低三档。两路同时接入时等效负载为 21.5 kΩ。理想 5 V 供电下，K1、K4、J9 分别约为 4.977、4.164、3.323 V。填表使用实际读数。[布防条件与测量边界](docs/deepseek/2026-12-18-revf-r2/README.md#三项风险的处理) · [手持表记录模板](docs/deepseek/2026-12-18-revf-r2/steady.csv)

**复跑原生 EDA**　也可执行 `python -B RevF-R2/retest/package.py ../PowerTrace-RevF-R2-DeepSeek.zip` 从 Git HEAD 打包。解压到新目录并进入含 SHA256SUMS 的目录，按 [任务单](RevF-R2/retest/TASK.txt) 执行。使用嘉立创 EDA 专业版 4.1.128 和 PATH 中的 lceda-pro，运行 `python -B RevF-R2/retest/run_native.py ../R2-EDA-run01`。预期返回 `PASS: native check, independent copy unchanged, session closed`，结果在包外新目录。

## Rev F R1 原理图与 PCB 改版

**R1** 把外测和自测的切换移到板上。Rev E 用 J6 跳帽选择通道，R1 移除 J6、J7，改用双刀双掷开关 SW1 同时切换两路。外测时 J4 接负载端、J5 接电源端，自测时两路接同一测试信号。切换前先断开 USB 和外部输入。实物拨向、触点和插拔间隙待首板核验。

| Rev F R1 顶层布线 | Rev F R1 底层布线 |
|:---:|:---:|
| ![顶层，双通道模拟走线与右侧开关](RevF/docs/PowerTrace-F-top-copper.png) | ![底层，信号走线与接地铺铜](RevF/docs/PowerTrace-F-bottom-copper.png) |

| 布局与布线 | Rev E | Rev F R1 |
|---|---:|---:|
| 板框 | 47 × 49 mm | 50 × 49 mm |
| 元器件 / 封装焊盘 | 59 / 242 | 58 / 244 |
| 两组 SWD 排针中心距 | 4.70 mm | 6.86 mm |
| 走线段数 | 389 | 388 |
| 过孔总数 / 接地过孔 | 69 / 38 | 86 / 55 |

新增的 3 mm 板宽用于开关、测试点和装配间隙。54 个器件保留原位，J2、J5、J8 调整位置。双路 ADC 走线保留在顶层，增设 17 个接地缝合孔、4 个测试点和 2 个支撑孔。

**347 段走线的网络和几何一致**，其中 330 段保留原对象 ID，另有 17 段仅更换 ID。两次原生 EDA 复测都核对了 244 个焊盘和 42 个网络，DRC 错误与飞线均为 0。[逐段对照](docs/deepseek/2026-12-15-revf-r1/copper.json) · [原生复测与失败记录](docs/deepseek/2026-12-15-revf-r1/README.md)

- **设计源文件**　[嘉立创 EDA 工程目录](RevF/hardware/PowerTrace-F/) · [单文件导入包](RevF/hardware/PowerTrace-F.epro) · [主机原理图](RevF/docs/P1.png) · [自测原理图](RevF/docs/P2.png)
- **装配与程序**　[设计和接线](RevF/README.md) · [顶面装配图](RevF/docs/PowerTrace-F-top-silk.png) · [Gerber、BOM、CPL](RevF/fabrication/PowerTrace-F/) · [主机固件](RevF/App/) · [测试源固件](RevC/STM32/FaultBoxC/) · [上位机](RevF/studio_f.py)

## 历史版本

**Rev E 紧凑合板**　[工程与装配说明](RevE/README.md) · [同尺度打印对比](RevE/docs/Size-DE.pdf) · [可编辑工程](RevE/hardware/PowerTrace-E.epro) · [制造文件](RevE/fabrication/PowerTrace-E/)。重新布局 55 件，缩至 47 × 49 mm，板框面积减少 26.6%。原理图、BOM、针序和固件不变。

**Rev D 合板**　[接线、烧录与三档万用表核对](RevD/README.md) · [导入嘉立创 EDA](RevD/hardware/PowerTrace-D.epro) · [顶面布线](RevD/docs/PowerTrace-D-top-copper.png) · [单板制造包](RevD/fabrication/PowerTrace-D/)。56 × 56 mm，59 个器件全部从顶面装配。外测前拔掉 J6 的两只跳帽并断开 J9。

**Rev C 主用固件**　[STM32CubeMX + Keil 5 + HAL 两板工程](RevC/STM32/README.md) · [主机 HEX](RevC/STM32/Images/PowerTraceC.hex) · [测试源 HEX](RevC/STM32/Images/FaultBoxC.hex)。两份工程均已在 µVision 中复编译，原版固件、设计文件及生成用例仍保留。

**双通道 Rev C**　[打开主机和 FaultBox 新工程](RevC/README.md) · [主机布线](RevC/docs/PowerTrace-C-top-copper.png) · [测试源布线](RevC/docs/FaultBox-C-top-copper.png)。本次在 B 版与测试源副本上重新布局、手工布线并引入双通道离线校准。下方原始版本和复现用例仍可独立使用。

**早期分板版进度（历史记录）**　原生可编辑工程、制造包、可编译固件、上位机和五个用例均已提交。嘉立创 EDA 专业版已完成三次生成复跑。尚未打样、烧录或做电气实测。软件回放中的合成数据带有明确标志。

[42 秒演示视频](docs/walkthrough.mp4) · [万用表现场演示与接线](docs/bench.md) · [复现记录](docs/replay.json) · [工程原理与边界](docs/design.md)

![双通道主机的嘉立创 EDA 二维预览](docs/PowerTrace-B-pcb.png)

## 先体验，再制板

从仓库根目录运行。离线回放不需要仪器、EDA 账号或模型密钥。

```sh
python studio/studio.py
python tests/acceptance.py
```

Studio 默认打开合成波形。切换 5 ms、20 ms 和长跌落，移动光标读电压，再把数据导出 CSV 并重新打开。样例文件为 [synthetic-5ms.csv](examples/synthetic-5ms.csv)。实时串口需额外安装 `python -m pip install -r studio/requirements.txt`。

## A、B 分板版本选型

需要比较电源端和负载端时选 B 版主机。只做单点演示可选 A 版。**两版主机二选一，另配一块 FaultBox**。原生工程按目录保存，需要下载整个仓库并解压，打开对应的 `.eprj3`，保留同级的 sch、pcb、panel 目录。A 和 B 共享工程身份，建议先关闭一个版本再打开另一个。

| 版本 | 主控与外形 | 原理图预览 | 原生工程 | 制造文件 | 固件 |
|---|---|---|---|---|---|
| A 单通道 | STM32G030C8T6 · 56 × 40 mm | [查看](docs/PowerTrace-sch.png) | [PowerTrace](hardware/PowerTrace) | [A 版](fabrication/PowerTrace) | [BIN](firmware/bin/PowerTrace.bin) |
| B 双通道 | STM32G030C8T6 · 56 × 40 mm | [查看](docs/PowerTrace-B-sch.png) | [PowerTrace-B](hardware/PowerTrace-B) | [B 版](fabrication/PowerTrace-B) | [BIN](firmware/bin/PowerTrace-B.bin) |
| 故障源 | STM32G030F6P6 · 50 × 35 mm | [查看](docs/FaultBox-sch.png) | [FaultBox](hardware/FaultBox) | [测试源](fabrication/FaultBox) | [BIN](firmware/bin/FaultBox.bin) |

每份制造包有 Gerber.zip、BOM.csv、CPL.csv 和 verification.json。均为双层板，坐标单位 mm，顶面装配。PCB 预览是 EDA 渲染。OLED、线材和下载器在板外采购。工厂下单前请按 [装配检查](docs/bench.md) 复核实物接口、封装、钢网、板厚和装配方向。

## 许愿与复现

宿主模型按 [AGENTS.md](AGENTS.md) 提交结构化需求，脚本逐句核对原文并检查模板限制。下面的命令是离线规则入口，适合快速回归。设计阶段使用 Codex 和[嘉立创 EDA CLI Skill](https://github.com/easyeda/easyeda-cli-skill)。生成模板只适用于分板，R2 合板另用上面的只读审查。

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

## Rev F R1 复现

三个案例均可在电脑上离线运行。Windows 复现环境使用 Python 3.15、MinGW-w64 GCC 和 Tk。

1. 安装 Git 和 Python 3.10 或更高版本，在 Python 安装器中勾选 Tcl/Tk 和加入 PATH。
2. 安装支持 C11 的 GCC，例如 Windows 的 MinGW-w64，并将其 `bin` 目录加入 PATH。打开新终端，运行 `gcc --version` 确认安装。
3. 在桌面会话中运行 `python -m tkinter`，看到示例窗口后关闭。克隆仓库并进入项目目录。

```sh
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
```

| 案例 | 在仓库根目录运行 | 预期结果 |
|---|---|---|
| 1 · 核对 PCB 与制造文件 | `python -B RevF/tools/verify.py` | 输出 `PowerTrace-F 58 components, 244 pads, hashes and saved PCB OK`，开关网络、走线、钻孔和文件哈希检查通过 |
| 2 · 固件主机仿真 | `python -B RevF/tests/run.py` | 50 个合成事件，触发、CRC、旧记录和存储异常测试通过。Studio 解出 1000 对采样值，事件 ID 51，合成脉宽 20 ms |
| 3 · Tk 控件与分段串口解析 | `python -B RevF/tests/ui.py` | 输出 `Studio F controls and split UART lines OK`，退出码为 0 |

**复算 Rev E 到 R1 的走线差异**。下列命令核验两次 EDA 复测输出和原包的 255 个文件，再读取两版 PCB。预期输出含 `330 same ID + 17 new IDs = 347 matching` 和 `68 vias`。[R1 原始复测包](docs/PowerTrace-RevF-DeepSeek-R1.zip)

```sh
python -B docs/deepseek/2026-12-15-revf-r1/verify.py docs/PowerTrace-RevF-DeepSeek-R1.zip
```

**在嘉立创 EDA 中重新检查**。解压上面的复测包，进入含 `SHA256SUMS` 和 `TASK.txt` 的解压根目录。准备好嘉立创 EDA 专业版及 PATH 中的 `lceda-pro`，按 `TASK.txt` 运行 `python -B RevF/retest/run_native.py ../RevF-run01`。脚本在临时副本中执行原生检查，成功时输出 `PASS: native check, independent copy unchanged, session closed`。每次运行使用新的输出目录。

## 预算和验证

一套自焊样机按 [预算表](hardware/budget.json) 估算，包含主机、故障源、两款 PCB、OLED、下载器、线材和辅料。A 版约 127–191 元，B 版约 128–192 元。差额是按器件用量计算的约 1.09 元，零售起订量可能放大差额。未计商业贴片、外壳、人工或返工。尚未获取实际订单报价，若总价超过 200 元，保留设计，待使用者确认后再决定。

- `python tests/acceptance.py` 运行五个愿望，对照实有 BOM、板框、原有铜线、过孔、文件哈希、CSV 和串口解析。没有图形环境时会跳过 Tk 绘图测试。
- `node tests/logic.js` 用 Zig 0.13 编译实际固件的脉冲与触发状态机，执行理想输入回归。[构建说明](docs/design.md) 含依赖获取方法。
- 设计文件通过原生原理图检查、PCB DRC 和飞线检查。软件逻辑测试和串口模拟各有 100 次事件，均未接实物。采样误差、供电稳定性、插拔、实际事件捕获率和装配良率待验证。

[赛事页面](https://oshwhub.com/activities/ai-hardware-tool-ecosystem) · [试验记录空表](docs/bench-results.csv) · [GitHub 开发历史](https://github.com/yekai6677-cmd/PowerTrace/commits/main/)
