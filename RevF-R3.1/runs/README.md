# R3.1 实际开发记录 · 2026-12-20

基线为 `b5089b4`。本轮对 R3 副本做封装及局部走线改动。嘉立创 EDA 专业版 4.1.128.eafc08c8，安装目录 `D:/eda/lceda-pro`，入口 `lceda-pro.exe`。[doctor](doctor.json) 端点 JLCEDAPro7a13014c，连接及版本匹配均为 true，[模式](mode.json) HALF_OFFLINE。Windows PowerShell 5 的探测脚本未识别平台，改用 pwsh 后成功。

1. 根据本机 CLI 的 doc format 核对 PAD、POLY、POUR、STRING。独立副本中同步更新两页与 PCB 的项目内嵌封装、板框、测点。format validate 三个源文件各有一条跨文件引用 INFO，已核对工程板 UUID，四个源文件无警告或错误。open --headless 后通过 invoke 使用原理图 Source API 读回引脚，等待 waitForPersistReady 及 waitForAllDocsConsistent。电气版沿用 R3，新增封装尺寸见 [设计](../DESIGN.md)。35+26 件原理图盲审 P0=0。
2. [首次预排](layout-first.json)有 8 项原生诊断、1 条 F33 飞线。J1.4 与 VBUS 只剩 3.5 mil，其余包括旧地铜与新焊盘冲突。布局复核确认需局部改线。保留规则，底层 VBUS 水平段降至 Y=157 mil，F33 从原过孔经 (409,1095) 接到 (338,1095)。同时更正重复的 R3.1.1 字样。手工确定路径，通过 PCB API 修改、重建地铜并保存。按工程路径、UUID 和会话来源核对，仅关闭自建的临时会话。
3. 重开后导出制造包与 EPRO，61 个器件原位、401/405 段原线、92/92 个过孔、246/246 个 PAD_NET 和 16/16 条规则不变。四段旧线换为五段新线。导出验证脚本首次直接比较角度时将 −90° 和 270° 误判为移动，改为从原 PCB 提取真实位置与旋转，再逐对象比对。见 [差异统计](../verification/PowerTrace-F-R3.1/lock.json) 和 [几何记录](../verification/PowerTrace-F-R3.1/geometry.json)。保留历史直角及 T 分支清单。新改走线为水平或 45°。
4. [首轮丝印检查](silk-first.json)发现 J1.4 轮廓与开窗仅约 0.97 mil。缩短两侧轮廓后复导，最近约 8.87 mil。D5/D6 约 4.35 mil。终检发现旧 TP8 文本距 TP9 更近，且检查脚本仍按旧坐标取到了 J2.4。将 TP8 标注移到 (174,1095) mil，脚本改读 free.json 并断言开窗覆盖中心。重导后 [开窗检查](pre-mask/mask.txt) 顶 253、底 34 个，丝印相交 0，底面无锡膏图形。U4.1 和 U4.48 轮廓与开窗约 0.997 mil，**可能被裁切**，须看板厂预览并核对 1 脚方向。
5. 第一份候选独立复查首次出现 [Project not ready](cold-start-native-raw.json)，[会话已关闭且副本未变](cold-start-run.json)。增加有界会话绑定轮询、启动缓冲和再次核对，另建新副本。[重跑](pre-mask/run.json)通过，6 文件哈希前后一致，自建会话关闭。[原生输出](pre-mask/native-raw.json)含两页检查、逐脚映射、DRC 和飞线。首个标注修正后 EPRO 的 SHA-256 为 `6e74e90034b79822c47404de7ddcf2a58c5d5020ac7cf1fa76fd1efdeb7b334e`。终检盲审 P0=0，P1 为上述 U4 丝印风险。冷启动仍受宿主状态影响，复跑须保留每次输出。
6. [机械复算](mechanical.txt)从钻孔文件读六个 G85 槽。J1.4 到 VBUS 按 EDA 回读圆整尺寸为 0.368 mm，按未圆整封装尺寸约 0.367 mm。未做板厂 DFM、实物试装、烧录或电压测量。所有运行均为开发侧，本次没有 DeepSeek R3.1 同题记录。

基础检查按[工程首页](../README.md)运行。选做几何检查使用 Python 和 Shapely 2.x，在仓库根目录执行 `python -B RevF-R3.1/runs/geometry_audit.py` 与 `python -B RevF-R3.1/runs/mask_audit.py`。两者针对本次固定格式的导出物，不覆盖板厂的全部工艺规则。

## 阻焊补查前的版本

[16 条干净副本验证命令](pre-mask/regression.json)在 `b082963` 运行，15 条返回 0，超预算案例按预期返回 2。测试使用本机缓存的 CMSIS 头文件与 Zig 0.13.0。旧版构建命令仅构建仓库基础版固件。双 MCU 同步固件在这里验证主机逻辑和归档镜像，未重编。

[额外原生复查](pre-mask/availability-run.json)通过，调用 [getDfmAvailability](pre-mask/availability-native-raw.json) 返回 `available=false`、`NOT_PRIVATE`。该安装不能执行内置 DFM。原生电气检查与板厂 DFM 分开记录。

## 手焊优化后的 R3.1 候选

当前 EPRO 的 SHA-256 为 `9fc218a3b1d2512a81eb5775843b21031a6fe0a90c32a68fe49cdb61bb87600a`。Gerber.zip 的 SHA-256 为 `bba9331ac5c0e62a4ff8589338c7a610a190944f3a7c3b4cdcf1846c1fbd627c`。以 [33 项清单](../SHA256SUMS)配套使用。

1. [补查旧版](pre-mask/mask-gap.txt)发现 J1 最窄阻焊桥为 0.09781 mm。[设计依据](../DESIGN.md)列明绿色阻焊、1 oz 的参考条件。在 P1 及 PCB 的内嵌封装中，将 J1 的 12 个贴片触点单侧阻焊扩展设为 1 mil，缩短 U4 四角 8 条轮廓线，保留 1 脚标记。
2. [重导后的开窗和丝印](mask.txt)显示 J1 的 11 处间距最小 0.14882 mm，全板顶面最小 0.11827 mm。U4 第 1、48 脚开窗距丝印从约 0.997 增至 7.000 mil，正反两面丝印与开窗相交数均为零。独立只读复审检查了当前 EPRO 与制造文件，原 U4 风险项关闭。本次变更范围内 P0、P1 均为零，仍需板厂预览和实物试装。
3. [相对 eace141 的加工指令对比](mask-delta.json)按实际选用的光圈比较 Gerber 图形，钻孔排除注释。仅顶层阻焊与顶层丝印有变化。铜层、钢网、板框、底层阻焊与丝印、三份钻孔的加工指令一致。
4. [独立副本复跑](run.json)通过，六文件未变，临时会话关闭。[原生返回](native-raw.json)中两页 61 件、246 脚和 42 网一致，ERC 诊断、DRC 错误与飞线均为零。内置 DFM 返回 `NOT_PRIVATE`，未执行板厂 DFM，也没有样板数据。

## 最终候选复现

[完整命令、标准输出、错误输出与退出码](regression.json)来自 `86fda9c` 的独立浅克隆。16 条命令均符合预期，15 条成功，`--factor 3` 返回 2，拦截 159.86 元的超预算情景。结束时受版本控制的文件无改动。运行中复用了本机 CMSIS 头文件、Zig 和 Python 库。基础固件执行了构建，R3 双 MCU 运行主机仿真与存档镜像核对。校准和同步测试采用合成数据，不能证明硬件精度及连续检出率。
