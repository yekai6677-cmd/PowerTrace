# PowerTrace Rev F R3.3 · 手焊试制候选

[原生工程](hardware/PowerTrace-F-R3.3/) · [导入包](hardware/PowerTrace-F-R3.3.epro) · [制造文件](fabrication/PowerTrace-F-R3.3/) · [设计依据](DESIGN.md) · [验收表](CHECKLIST.md) · [真实运行记录](runs/) · [官方 DFM 及处置](preflight/)

保留 R3.2 原件。原理图 [P1](docs/P1.png) 和 [P2](docs/P2.png) 的 R3.2 图签表示电气版次，PCB 为 R3.3。仅改 H1/H2 机械孔与避铜、J1 定位孔及版本标记。50 × 49.622 mm 双层，61 件顶装，通孔背焊。建议冻结设计供少量试制确认。未下单，未实测。

![顶面](docs/PowerTrace-F-R3.3-top-silk.png)
![底面](docs/PowerTrace-F-R3.3-bottom-silk.png)

## 复现

安装 Python 3.10+，在仓库根目录运行。前三条仅用标准库，勿开 -O。第四条需要嘉立创 EDA 专业版和 PATH 中的 lceda-pro，每次换新的输出目录。

```sh
python -B RevF-R3.3/tools/verify.py
python -B RevF-R3.3/preflight/rings.py
python -B RevF-R3.3/preflight/check_fit.py RevF-R3.3
python -B RevF-R3.3/retest/run_native.py build/r33-native-01
```

预期依次为 61 件、246 脚、407 线、92 过孔，120 镀孔与 4 非镀孔，J1 孔距 5.78 mm 与 TP8 铜径 1.8288 mm，最后为 native check 通过且独立会话关闭。DFM 需另用嘉立创客户端打开完整 Gerber.zip，执行 PCB 检查并导出 PDF。历史报告不能替代重跑。

## 只有万用表时

先看[试装表](preflight/fit.md)和 [A4 纸样](fit-A4.pdf)。按 [R3 同步固件](../RevF-R3-Sync/)核对两颗 MCU。断开外部输入、USB 和下载器后再切换 SW1、改变 J9 或测通断。仅适用共地正极性低压直流，ST-Link 不接供电脚。

沿用 [R3.2 万用表向导](../RevF-R3.2/meter.html)。在 TEST 档同一量程测 TP1 对 TP2，采集 115200 8N1 的 v 回执。J9 低档和 K1 高档分别拟合两路，K4 留作独立核验，保留原始毫伏、校准值和表计误差。仅覆盖局部稳态。TP8 为 F33，勿当成信号校准点。没有仪器证据时，不能承诺全量程精度、动态波形或停采时间。
