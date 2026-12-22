# Rev F R3.3 机械改版

基于 [R3.2 评估](../RevF-R3.2/preflight/CAM.md)独立复制。H1/H2 目标为 Ø2.70 非金属化安装孔，消除两面同径铜盘并验证避铜。J1 C165948 两定位孔以原中线对称，孔距从 5.79984 mm 改至原厂 5.78 mm。保持 Ø0.60 mm 推荐孔径，装配须结合公差判断。保留 SW1、TP8、板框、双层、顶面装配、原理图电气关系、所有线段和过孔，禁止自动布线。测量前端、供电、SYNC 和固件不变。复用原 BOM，预算 150 元，不含板费。只在目标机械项有实际问题时再改。

## 版次与重建

原理图两页和 P1/P2 图片沿用 R3.2，图内 R3.2 表示电气版次。PCB 及制造输出为 R3.3。原厂资料见 [R3.2 设计依据](../RevF-R3.2/DESIGN.md)。J1 仅修改本地封装的定位孔和相应辅助线，未改公共元件库。H1/H2 从独立焊盘改为机械孔和四个分层禁铺铜区。机械尺寸和风险详见[工艺复核](preflight/)。

如需重建改动，可在仓库根目录运行以下命令，目标目录须不存在。

```sh
python -B RevF-R3.3/tools/patch.py RevF-R3.2/hardware/PowerTrace-F-R3.2 build/rebuild33/PowerTrace
```

输出仅为重铺铜前的中间副本，不能用作生产输入。开发时在独立 headless 会话用 [export.js](tools/export.js) 重铺两层铜、保存、核对、取得 Gerber/BOM/CPL/epro 的 Base64 并解码。此脚本会保存，勿在原件上调用。评审使用只读的 [run_native.py](retest/run_native.py)。[real.json](verification/PowerTrace-F-R3.3/real.json) 按不变的原线和过孔沿用，[free.json](verification/PowerTrace-F-R3.3/free.json) 排除已转机械孔的 H1/H2，独立回读见 [pcb-readback.json](verification/PowerTrace-F-R3.3/pcb-readback.json)。
