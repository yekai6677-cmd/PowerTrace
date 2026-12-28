# R3.3 双 MCU 数字同步实测

2026-12-28，UTC+8。使用首板正常固件。操作者确认断电切到 EXT，J4、J5、J9 留空，无下载器，只接 USB。此时板载故障源与模拟输入分开，U7 仍会驱动 SYNC。[U7 控制逻辑](../../../RevF-R3-Sync/U7/app.c) · [U4 计数逻辑](../../../RevF-R3-Sync/U4/app.c) · [协议](../../../RevF-R3-Sync/PROTOCOL.md)

## 两次连接

[第一轮记录](interrupted.txt)含 498 条回复，其中 496 条 SYNC 的 seen 均为 0。最后一条是 22:00:33.678，随后串口写入报错 The port is closed，测试进程退出。下次检查时电脑未看到板子，原因未确定。该轮没有按键结果，未合并到正式计数。

[第二轮原始记录](keys.txt)从 22:30:40 至 22:35:12。操作者翻转板端 USB-C 重接后，COM7 连续记录 593 条格式有效的回复，含 589 条 y 和 q、s 各两条，无超时。串口只记录了命令回复，按键次数来自操作者确认。

| 操作 | 电脑首次观察到计数变化的时间 | U4 累计下降沿 | 增量 |
|---|---|---|---|
| K2，标称 5 ms | 22:30:54、22:30:57 | 0 → 1 → 2 | 2 |
| K3，标称 20 ms | 22:31:34 | 2 → 3 | 1 |
| K5，按一次启动自动序列 | 22:31:49 至 22:35:08 | 3 → 103 | 100 |

K2 最初反馈按了一次，看到两次变化后，操作者确认实际按了两次，未追加按键。K5 的 100 次增量对应程序设定的 100 次注入。相邻 SYNC 查询中有 103 次加 1、485 次不变，无计数跳跃或回退。stopped 和 paired 全程为 0，首尾 storage=1，latest=0。

**本轮通过数字同步计数检查。** U4 只计下降沿，没有逐脉冲来源编号或独立波形参考。电脑时间是收到回复的时间。计数一致不能排除漏计与误计相抵，也不能验证脉宽、电压跌落检出率、配对准确率或写入性能。D2、D3 更换后再以 TEST 档验证真实事件。

## 复现

1. 断电完成上述连接。以 115200 8N1 打开串口，发送单字节 q、s 各一次，每次等待完整回复。随后约每 0.45 秒发一次 y，保存回复和本地时间。
2. 从 seen=0 开始，分开按 K2 两次、K3 一次，每次确认增量。确认 seen=3 后按 K5 一次，约 200 秒内不碰其他按键，继续观察到计数稳定。最后发送 q、s、y，预期 seen=103、stopped=0。
3. 在仓库根目录用 Python 3 复核本次已存日志。预期输出 increments 103 K5 100。

```python
from pathlib import Path
lines = Path('docs/bench-r33/sync-02/keys.txt').read_text().splitlines()
rows = [list(map(int, line.split('SYNC,')[1].split(',')))
        for line in lines if ' y -> SYNC,' in line]
seen = [r[1] for r in rows]
steps = [b-a for a,b in zip(seen,seen[1:])]
assert len(lines)==593 and len(rows)==589
assert seen[0]==0 and seen[-1]==103 and set(steps)=={0,1}
assert all(r[2:]==[0,0,0,0,0] for r in rows)
print('increments', steps.count(1), 'K5', seen[-1]-3)
```

本轮另在干净副本复跑 base、upgrade、source，依次得到 ready/generate、ready/extend、ready/generate。acceptance.py、logic.js、tools/build.py 和 RevF-R3-Sync/verify.py 通过。软件回归与上述实测分开统计。
