# R3.3 首板 USB-C 翻面与只读通信

2026-12-29，Windows，Python 3.15.0，pySerial 3.5。手焊首板、正常固件，SW1 在 EXT，J4/J5/J9 及 ST-Link 断开，不按键，不打开 Studio。L1、L2 是两根数据线。操作者更正了接口信息，前八次经扩展坞的长方形 USB-A 口连接，板端为 USB-C。该组按同一扩展坞端口操作，未独立记录主机拓扑。插接操作及无异常发热由操作者反馈。设备快照和回执由电脑记录。

每根线单独选一面做标记。标记朝元件面记 A，朝背面记 B。两根线的标记没有电气对应关系。一次插接只计一次。同标签的 `-check` 是未拔线复查。

| 顺序 | 板端 | Windows 结果 | 只读查询及日志 |
|---|---|---|---|
| 1 | L1 A | [描述符失败 43](L1-A1.json) · [复查](L1-A1-check.json) | 未发 |
| 2 | L1 B | [COM7](L1-B1.json) | [30/30](L1-B1.txt) |
| 3 | L1 A | [描述符失败 43](L1-A2.json) · [复查](L1-A2-check.json) | 未发 |
| 4 | L1 B | [COM7](L1-B2.json) | [300/300，62.157 秒](L1-B2.txt) |
| 5 | L2 A | [COM7](L2-A1.json) | [30/30](L2-A1.txt) |
| 6 | L2 B | [描述符失败 43](L2-B1.json) · [复查](L2-B1-check.json) | 未发 |
| 7 | L2 B 同向重插 | [描述符失败 43](L2-B2.json) · [复查](L2-B2-check.json) | 未发 |
| 8 | L2 A | [端口先出现](L2-A2.json) · [复查确认 CH340](L2-A2-check.json) | [300/300，62.027 秒](L2-A2.txt) |
| 对照 | 拔掉板端 | [COM7 消失，筛选后无异常 USB 设备](off.json) | 未发 |
| 9 | 直连 L2 A | [描述符失败 43](direct-L2-A1.json) · [复查](direct-L2-A1-check.json) | 未发 |
| 10 | 直连 L2 B | [COM12](direct-L2-B1.json) | [30/30](direct-L2-B1.txt) |
| 11 | 直连 L2 A | [描述符失败 43](direct-L2-A2.json) · [复查](direct-L2-A2-check.json) | 未发 |
| 12 | 直连 L2 B | [COM12](direct-L2-B2.json) | [300/300，61.998 秒](direct-L2-B2.txt) |

前八次经扩展坞。L1 只有 B 成功，L2 只有 A 成功，每个方向各重复两次。枚举成功 4/8，四段已建立的串口连接共 660/660 条有效回复。分母只含实际发出的查询。不能把 660/660 当成插拔成功率或长期稳定性。两次长测各约一分钟，秒数取主机日志首末时间差。

更换连接方式后，第二根线直接接电脑 USB-A，主机端固定，板端按 A、B、A、B 操作。操作者无法确认与扩展坞组的标记是否一致，因而只在各组内部对比。不能据此推断主机接口改变了可用方向，或将某个字母对应到 CC1、CC2。

**双向插接验收未通过。** 直连枚举 2/4，已建立连接后 330/330 条回复有效。两组共 6/12 次枚举成功，收到 990/990 条有效回复。 这是一块首板的定向排障，样本按计划均衡插接，不能用成功次数估算日常故障概率。协议见 [U4 源码](../../../RevF-R3-Sync/U4/app.c)。每轮按 `q`、`y`、`s` 顺序发出三个单字节查询，分别读取记录仪状态、同步计数和存储等统计。枚举失败的六次均未发送，不计作串口超时。

## 如何定位

直连和扩展坞都能复现，扩展坞无法单独解释现象。优先检查板端 J1 的两组 USB 2.0 数据触点、尾脚和焊点，其次考虑插头配合、线材及共用数据通路。没有证据锁定某一引脚，未排除间歇接触。不能仅靠换驱动解决接触问题。

Windows 的具体消息是“设备描述符请求失败”。结合 CH340 未出现，可定位到 [USB 枚举阶段](https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/case-study--troubleshooting-an-unknown-usb-device-by-using-etw-and-netmon)。单凭代码 43 不能定位焊点。脚本仅保存当前串口列表、WCH 设备和异常 USB 类设备，未记录 Windows 实例路径。两项查询先后进行，快照可能处于设备切换过程中。

按 [R3.3 焊盘坐标](../../../RevF-R3.3/verification/PowerTrace-F-R3.3/pcb-readback.json) 与 [引脚网表](../../../RevF-R3.3/runs/native-raw.json)，元件面朝上、USB 开口朝下，J1 一排 12 个尾脚从左到右，不计金属壳固定脚。引脚定义参见 [USB Type-C 规范](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019_0.pdf#page=30)。

| 从左数 | J1 脚号 | 设计网络 | 便于复查的同网点 |
|---|---|---|---|
| 5、7 | B7、A7 | D− (DN) | U2.3、U3.2 |
| 6、8 | A6、B6 | D+ (DP) | U2.1、U3.1 |
| 4、10 | A5、B5 | CC1、CC2，各自独立 | 分别到 R1.1、R2.1 |

优先在完全断电且两端线缆均拔下后，放大查看 J1 数据脚的焊接及插座内部触点。按[万用表通断检查说明](https://www.fluke.com/en-us/learn/blog/electrical/what-is-continuity)断电后，测同网应接近短接表笔时的读数。应接触引脚金属本体，只量 PCB 焊盘会漏掉引脚虚焊。表笔过粗时跳过，勿伸进插座或带电测电阻。即使尾脚导通，也不能证明插头与插座内部接触或USB 信号质量。可借助能分别引出两组数据触点的无源测试板进一步定位。暂不据此更换 CH340、刷机或改版。

## 如何复核

在仓库根目录用 Python 3.10 或更高版本运行 `python -B docs/bench-r33/usb-03/verify.py`。不需要串口或第三方包。逐项检查设备快照、时间顺序、指令和回执行数、字段格式、存储可用位、溢出和发送错误计数。输出应包含六次枚举失败、三次 30/30、三次 300/300 和一次拔线对照。这里的“通过”只表示存档与所述观察一致。

### 在 Windows 上重做实板实验

仅连接一块已确认的 R3.3，退出上位机和其他串口软件。断电设置 EXT 档，J4、J5、J9 和下载器留空。固定同一电脑端口，插头做标记，保持插到底且静止，异常发热立即断开。用已安装 [pySerial 3.5](https://github.com/pyserial/pyserial) 的 Python，或先在独立环境运行 `python -m pip install pyserial==3.5`。在仓库根目录启动 PowerShell，示例如下。

```powershell
$tools = (Resolve-Path docs/bench-r33/usb-03).Path
New-Item -ItemType Directory -Path build/usb-repeat -Force | Out-Null
Set-Location build/usb-repeat
& "$tools/snapshot.ps1" my-A1
```

如无 CH340，间隔约 5 秒用新标签 `my-A1-check` 再拍快照。仅当快照明确有唯一的目标 CH340、状态 OK 且端口列表有该 COM 号时，才运行下一步。将 COM7 替换为实物端口。出现未知设备、其他 CH340 或端口归属不明时停止发送。

```powershell
python -B "$tools/query.py" COM7 my-A1.txt --rounds 10
```

预期末行为带时间戳的 `PASS 30/30`。退出后才拔板端，等 5 秒再翻面或原向重插，每次换新标签。长测用 `--rounds 100`，预期 `PASS 300/300`。运行失败留档，不覆盖、不自动重连。每条查询单独等换行，读超时 1 秒，回复后等待 0.2 秒。记录为带主机时间的文本，未采集总线包或电气波形。

离线回放开发时发现，在未安装 pySerial 的环境中，直接导入采集模块会触发 `ModuleNotFoundError`。已将串口库导入移至采集入口，未更改通信命令和报文判据。[干净副本复跑结果](checks.txt)包含记录回放、三项主机模拟和固件镜像核对。未重新烧录，未写 Flash，未验证模拟通道、实际脉宽或电压精度。
