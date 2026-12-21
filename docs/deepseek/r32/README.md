# Rev F R3.2 独立复测材料

在仓库根目录运行 `python -B docs/deepseek/r32/pack.py`，需要 Python 3.10+。脚本用已提交的版本清单、官方报告和同步固件测试依赖在 docs 下重新生成 ZIP 和配套任务书，覆盖同名文件。压缩库版本可能改变外层摘要，以当次任务书为准。输入清单缺失或不符时停止。原生 EDA 和 DFM 需另外执行。

把[配套任务书](../../PowerTrace-RevF-R3.2-DeepSeek-TASK.txt)全文及[唯一 ZIP](../../PowerTrace-RevF-R3.2-DeepSeek.zip)一并交给复测方。等收到回传后再登记宿主模型、时间与复测结论。此目录为任务准备记录。

## 本地解压复跑

[离线记录](developer-smoke.json)及[本机原生复查](developer-run.json)均使用本目录任务对应的实际 ZIP 解压件。[原生输出](developer-native-raw.json)含逐脚映射。复查后再次运行全包校验，159 个清单项未变。本机独立副本检查不计入厂商模型实测。
