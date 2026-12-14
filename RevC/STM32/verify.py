"""Read-only delivery check. Python 3.9+, no compiler or network required."""
import hashlib
import json
import re
import struct
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
FLASH = 0x08000000
if not __debug__:
    raise SystemExit("Run with assertions enabled")


def parse_hex(path):
    """Read Intel HEX, checking checksums, overlap, vector base, and end record."""
    image = {}
    base = 0
    done = False
    for line in path.read_text(encoding="ascii").splitlines():
        assert line.startswith(":") and not done
        raw = bytes.fromhex(line[1:])
        assert len(raw) == raw[0] + 5 and sum(raw) % 256 == 0
        idx, kind = int.from_bytes(raw[1:3], "big"), raw[3]
        data = raw[4:-1]
        if kind == 0:
            for offset, value in enumerate(data, base + idx):
                assert offset not in image
                image[offset] = value
        elif kind in (2, 4):
            assert len(data) == 2
            base = int.from_bytes(data, "big") << (4 if kind == 2 else 16)
        elif kind == 1:
            assert not data
            done = True
        else:
            assert kind in (3, 5) and len(data) == 4
    assert done and min(image) == FLASH
    return bytes(image.get(i, 0) for i in range(FLASH, max(image) + 1))


def check(name, device, capacity, ref, net_pins):
    p = ROOT / name
    ioc = dict(line.split("=", 1) for line in (p / (name + ".ioc")).read_text().splitlines()
               if "=" in line and not line.startswith("#"))
    assert ioc["Mcu.UserName"] == device
    assert ioc["ProjectManager.TargetToolchain"] == "MDK-ARM V5"
    assert ioc["ProjectManager.KeepUserCode"] == "true"
    hz = int(ioc["RCC.APBTimFreq_Value"])
    div = (int(ioc["TIM3.Prescaler"]) + 1) * (int(ioc["TIM3.Period"]) + 1)
    assert hz == 10000 * div
    assert ioc["PA13.Signal"] == "SYS_SWDIO" and ioc["PA14-BOOT0.Signal"] == "SYS_SWCLK"
    code = (p / "Core/Src/main.c").read_text()
    msp = (p / "Core/Src/stm32g0xx_hal_msp.c").read_text()
    irq = (p / "Core/Src/stm32g0xx_it.c").read_text()
    assert "App_Init();" in code and "App_Run();" in code
    assert "htim3.Init.Period = 1599;" in code and "htim3.Init.Prescaler = 0;" in code
    assert "RCC_HSI_DIV1" in code and "RCC_SYSCLKSOURCE_HSI" in code
    if name == "PowerTraceC":
        assert code.index("MX_DMA_Init();") < code.index("MX_ADC1_Init();")
        for symbol in ("ADC_EXTERNALTRIG_T3_TRGO", "ADC_EXTERNALTRIGCONVEDGE_RISING",
                       "hadc1.Init.NbrOfConversion = 2;", "hadc1.Init.DMAContinuousRequests = ENABLE;",
                       "ADC_SAMPLETIME_39CYCLES_5", "TIM_TRGO_UPDATE", "huart1.Init.BaudRate = 115200;"):
            assert symbol in code, symbol
        for i in range(2):
            assert re.search(rf"sConfig.Channel = ADC_CHANNEL_{i};\s+sConfig.Rank = ADC_REGULAR_RANK_{i+1};", code)
        for symbol in ("DMA1_Channel1", "DMA_REQUEST_ADC1", "DMA_CIRCULAR", "DMA_MINC_ENABLE",
                       "DMA_PDATAALIGN_HALFWORD", "DMA_MDATAALIGN_HALFWORD", "__HAL_LINKDMA",
                       "GPIO_AF0_SPI1", "GPIO_AF6_I2C1", "GPIO_AF1_USART1"):
            assert symbol in msp, symbol
        assert "HAL_DMA_IRQHandler(&hdma_adc1);" in irq
        for pin, signal in {"PA0":"ADC1_IN0", "PA1":"ADC1_IN1", "PA4":"GPIO_Output",
                            "PA5":"SPI1_SCK", "PA6":"SPI1_MISO", "PA7":"SPI1_MOSI",
                            "PA8":"GPIO_Output", "PA9":"USART1_TX", "PA10":"USART1_RX",
                            "PB6":"I2C1_SCL", "PB7":"I2C1_SDA"}.items():
            assert ioc[pin + ".Signal"] == signal, pin
    else:
        assert "HAL_TIM_IRQHandler(&htim3);" in irq and "HAL_NVIC_EnableIRQ(TIM3_IRQn)" in msp
        for i, label in enumerate(["KEY1","KEY2","KEY3","KEY4","KEY5","EVENT_LED","LOAD_A","LOAD_B"]):
            assert ioc[f"PA{i}.GPIO_Label"] == label
            assert ioc[f"PA{i}.Signal"] == ("GPIO_Input" if i < 5 else "GPIO_Output")
            if i < 5:
                assert ioc[f"PA{i}.GPIO_PuPd"] == "GPIO_PULLUP"
    proof = ROOT.parent / "verification" / name.replace("C", "-C") / "pad-diff.json"
    if proof.exists():
        rows = json.loads(proof.read_text())["rows"]
        assert {int(pin):net for part,pin,_,net,_ in rows if part == ref and net} == net_pins
    project = ElementTree.parse(p / "MDK-ARM" / (name + ".uvprojx"))
    assert project.findtext(".//Device") == device and project.findtext(".//uAC6") == "1"
    files = [node.text.replace("\\", "/") for node in project.findall(".//FilePath")]
    assert "../App/app.c" in files
    for f in files:
        assert (p / "MDK-ARM" / f).is_file(), f
    out = ROOT / "Images" / name
    binary = out.with_suffix(".bin").read_bytes()
    assert parse_hex(out.with_suffix(".hex")) == binary
    stack, reset = struct.unpack_from("<II", binary)
    assert 0x20000000 < stack <= 0x20002000 and stack % 8 == 0
    assert reset & 1 and FLASH <= reset - 1 < FLASH + len(binary) <= FLASH + capacity
    log = out.with_suffix(".txt").read_text()
    assert "0 Error(s), 0 Warning(s)" in log
    code_size, ro, rw, zi = map(int, re.search(
        r"Code=(\d+) RO-data=(\d+) RW-data=(\d+) ZI-data=(\d+)", log).groups())
    assert code_size + ro + rw <= len(binary) and rw + zi <= 8192
    print(name, "BIN", len(binary), "RAM", rw + zi, "bytes", "SHA256",
          hashlib.sha256(binary).hexdigest(), "pads" if proof.exists() else "standalone", "OK")


if __name__ == "__main__":
    check("PowerTraceC", "STM32G030C8Tx", 65536, "U4", {
        4:"V33",5:"V33",6:"V33",7:"GND",10:"NRST",11:"AN1",12:"AN2",
        15:"CS",16:"SCK",17:"MISO",18:"MOSI",28:"LED",29:"TX",32:"RX",
        35:"DIO",36:"CLK",45:"SCL",46:"SDA"})
    check("FaultBoxC", "STM32G030F6Px", 32768, "U2", {
        4:"V33",5:"GND",6:"NRST",7:"K1",8:"K2",9:"K3",10:"K4",11:"K5",
        12:"LED",13:"GA",14:"GB",18:"DIO",19:"CLK"})
