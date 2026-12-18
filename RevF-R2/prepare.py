"""Materialize a standalone Keil candidate, leaving Rev C/E/F untouched."""
from pathlib import Path
import argparse
import shutil
import re
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path, help="new, unused project directory")
out = parser.parse_args().output.resolve()
base = here.parent / 'RevC/STM32/PowerTraceC'
if out.exists() or base.resolve() in out.parents:
    parser.error("use a new directory outside the source project")

def ignore(path, entries):
    skip = {name for name in entries if name.endswith(('.log', '.uvoptx')) or name == 'screen.h'}
    if Path(path).name == 'MDK-ARM':
        skip.update({'PowerTraceC', 'DebugConfig', 'Listings', 'Objects'})
    return skip

shutil.copytree(base, out, ignore=ignore)
for name in ['app.c', 'journal.h']:
    shutil.copyfile(here / 'App' / name, out / 'App' / name)
# Remove the unpopulated OLED from this copy, including CubeMX and Keil inputs.
def remove_block(path, start, end, lines=()):
    source = path.read_text(encoding="utf-8")
    begin = source.index(start)
    source = source[:begin] + source[source.index(end, begin):]
    for line in lines:
        if line not in source:
            raise ValueError(f"unexpected baseline in {path}: missing {line}")
        source = source.replace(line + "\n", "")
    if "I2C" in source:
        raise ValueError(f"unexpected I2C reference in {path}")
    path.write_text(source, encoding="utf-8")

src = out / "Core/Src"
remove_block(src / "main.c", "/**\n  * @brief I2C1 Initialization",
             "/**\n  * @brief SPI1 Initialization",
             ["I2C_HandleTypeDef hi2c1;", "static void MX_I2C1_Init(void);",
              "  MX_I2C1_Init();", "  __HAL_RCC_GPIOB_CLK_ENABLE();"])
remove_block(src / "stm32g0xx_hal_msp.c", "/**\n  * @brief I2C MSP Initialization",
             "/**\n  * @brief SPI MSP Initialization")
config = out / "Core/Inc/stm32g0xx_hal_conf.h"
config.write_text(config.read_text(encoding="utf-8").replace(
    "#define HAL_I2C_MODULE_ENABLED\n", ""), encoding="utf-8")

ioc = out / "PowerTraceC.ioc"
items = []
for line in ioc.read_text(encoding="utf-8").splitlines():
    if line.startswith(("I2C1.", "PB6.", "PB7.", "Mcu.IP2=", "Mcu.Pin11=", "Mcu.Pin12=")):
        continue
    if line.startswith("ProjectManager.functionlistsort="):
        key, entries = line.split("=")
        names = [s.split("-", 1)[1] for s in entries.split(",") if "I2C1" not in s]
        line = key + "=" + ",".join(f"{i}-{name}" for i, name in enumerate(names, 1))
    line = re.sub(r"^Mcu.IP([3-8])=", lambda m: f"Mcu.IP{int(m[1])-1}=", line)
    line = line.replace("Mcu.IPNb=9", "Mcu.IPNb=8").replace("Mcu.PinsNb=15", "Mcu.PinsNb=13")
    items.append(line.replace("Mcu.Pin13=", "Mcu.Pin11=").replace("Mcu.Pin14=", "Mcu.Pin12="))
ioc.write_text("\n".join(items) + "\n", encoding="utf-8")

project = out / "MDK-ARM/PowerTraceC.uvprojx"
tree = ET.parse(project)
for files in tree.iter("Files"):
    for file in files.findall("File"):
        if file.findtext("FileName") in ("screen.h", "stm32g0xx_hal_i2c.c", "stm32g0xx_hal_i2c_ex.c"):
            files.remove(file)
tree.write(project, encoding="UTF-8", xml_declaration=True)
print(project)
