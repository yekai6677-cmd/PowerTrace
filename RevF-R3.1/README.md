# PowerTrace Rev F R3.1 · 手持万用表装配候选

#嘉立创EDA AI生态热身赛

**暂缓投板。** 原生检查通过，样件、实际价格、板厂 DFM 和实物测量尚未确认。下单前须单独获得用户确认。

[可编辑 EPRO](hardware/PowerTrace-F-R3.1.epro) · [原生工程](hardware/PowerTrace-F-R3.1/) · [制造文件](fabrication/PowerTrace-F-R3.1/) · [A4 试装纸样](fit-A4.pdf) · [原理图 P1](docs/P1.png) · [P2](docs/P2.png) · [设计依据](DESIGN.md) · [预算](COST.md) · [验收表](CHECKLIST.md) · [失败、修正和复测](runs/README.md)

| 元件面 | 焊接面，已镜像 |
|---|---|
| ![元件面](docs/PowerTrace-F-R3.1-top-silk.png) | ![焊接面](docs/PowerTrace-F-R3.1-bottom-silk.png) |
| [顶层走线](docs/PowerTrace-F-R3.1-top-copper.png) | [底层走线](docs/PowerTrace-F-R3.1-bottom-copper.png) |

R3 电气设计和[双 MCU 固件](../RevF-R3-Sync/README.md)保持不变。图签沿用电气版 R3。请配套使用本目录内嵌封装与制造包。勿覆盖历史工程或用公共库替换封装。板框 50 × 49.622 mm，双层，61 件顶装，通孔背焊。电压测量限共地正直流 0–12 V，不得接市电、负电压或浮地高压。

## 从完整仓库复现

安装 Git 和 Python 3.10+，在仓库根目录执行。前四条仅需标准库。预算沿用原来的公开参考价，实际购物车含备料及跳帽不得超过 150 元。

| 命令 | 预期 |
|---|---|
| `python -B RevF-R3.1/retest/check_inputs.py` | 33 个送验文件 SHA-256 一致 |
| `python -B RevF-R3.1/tools/verify.py` | EPRO、网表、PCB、BOM、CPL、制造资料一致，61 件、246 脚 |
| `python -B RevF-R3.1/tools/mechanical.py` | 6 个槽，J1 孔中心到边 5.790 mm，TP8 最近相邻开窗 1.791 mm |
| `python -B RevF-R3.1/tools/cost.py` | 单板用量 23.42 元，备料估算 108.24 元 |
| `python -B RevF-R3.1/tools/cost.py --factor 3` | 超支反例 159.86 元，预期退出码 2 |

安装嘉立创 EDA 专业版并将 `lceda-pro` 加入 PATH 后，先运行 `lceda-pro doctor` 确认已连接且版本匹配，再执行 `python -B RevF-R3.1/retest/run_native.py build/R31-review01`。输出目录应尚不存在。预期 PASS、六文件未变、自建会话关闭。复跑需换新目录并保留失败日志。

## 试装与接表

A4 纸样按 100% 实际大小打印，量横线应为 100 mm。纸样由钻孔与开窗生成，复生成需 ReportLab 4.x 与中文 TrueType 字体，默认 Windows 微软雅黑，命令 `python -B RevF-R3.1/tools/print_fit.py`。纸样只供比对，成品槽公差、绝缘、焊点和插拔仍待实物核对。

- J1 为唯一供电 USB-C。确认下载器供电脚悬空。J2 主机、J8 测试源按 1–4 脚依次为 DIO、CLK、RST、GND。先拔 USB、下载器和两路外部信号，再换线、切 SW1 或调整 J9。
- 断电核对 SW1。外测档 1–2、4–5，自测档 2–3、5–6，核对非选通端断开。以样件通断核对拨杆方向，禁止带电切换。首次上电优先使用有可靠限流的电源。
- 黑夹 TP2，红线接 V/Ω 插孔。TP8 是**背面 J2 与 J8 之间的大圆盘**，标 F33。TP9 是 SYNC。断电固定绝缘细探头、确认不碰邻脚后测直流电压。无可靠夹具就跳过，禁止用电流档跨接电源。
- K1 对应 RESET，K2 为 5 ms，K3 为 20 ms，K4 为 HOLD，K5 为 ×100。三档参考值见 [R3 台架表](../RevF-R3/BENCH.md)，R3.1 的 TP8 位置及操作以本页为准。手持表只能核对稳态。时间、同步延迟和检出率须用独立参考仪器验证。
