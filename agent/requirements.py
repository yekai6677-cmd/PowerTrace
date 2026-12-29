"""Fixed capabilities of the existing PowerTrace designs. No editor calls."""
import re
import unicodedata


def normalize(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text).lower())


VOLTAGE = r'(\d+(?:\.\d+)?)(mv|毫伏|v|伏)'
RATE = r'(\d+(?:\.\d+)?)([km]?)(?:s/s|sps|hz|赫兹)'


def millivolts(number, unit):
    return float(number) * (1 if unit in ('mv', '毫伏') else 1000)


def conflicts(t, second, fault):
    errors = []
    if re.search(r'(?:移动|挪动|调整|更换|换掉|取消|删除|改变|改小|缩小|加宽|重新布局)(?:原有|原来|原|旧)?的?(?:板框|安装孔|接口|usb|type-c|j[1-4]|探头|主控|swd|屏幕|ch1)',t):
        errors.append('板框、原接口和 CH1 已锁定')
    if re.search(r'市电|交流|高压|负压|隔离测量|锂电池充电|(?<!\d)[-−]' + VOLTAGE, t):
        errors.append('仅支持共地正向直流 0–12 V')
    if re.search(r'三路|四路|(?:[3-9]|\d{2,})(?:路|通道)|电流(?:采样|测量)|测电流',t):
        errors.append('本版只支持一至两路电压')
    if any(millivolts(n, unit) > 12000 for n, unit in re.findall(VOLTAGE, t)):
        errors.append('量程超过 12 V')
    rates = re.findall(RATE, t)
    if (any(float(n) * {'': 1, 'k': 1000, 'm': 1000000}[unit] != 10000 for n, unit in rates)
            or re.search(r'采样(?:率|频率)(?!(?:为|是|设为|改为|[:=])?' + RATE + r')', t)):
        errors.append('采样率固定为每通道 10 kS/s，无法核对时请明确数值和单位')
    for label in re.finditer(r'阈值|门限', t):
        value = re.match(r'(?:为|是|设为|改为|[:=])?' + VOLTAGE, t[label.end():])
        if not value or millivolts(*value.groups()) != 4500:
            errors.append('分板生成模板使用 4500 mV 初始门限，不支持自定义固件')
            break
    if re.search(r'窗口|前窗|后窗|记录时长|记录\d+(?:\.\d+)?(?:秒|毫秒|ms|s)',t):
        durations = re.findall(r'(\d+(?:\.\d+)?)(ms|毫秒|秒|s)',t)
        ms = [float(n)*(1 if unit in ('ms','毫秒') else 1000) for n,unit in durations]
        if ms not in ([100],[20,80]) or ('前窗' in t and ms != [20,80]):
            errors.append('记录窗口固定 100 ms（前 20 ms、后 80 ms）')
    if re.search(r'预算|整套|压到',t) and re.search(r'\d+元|预算', t):
        errors.append('自定义预算须核对整套采购清单，不能按默认估价放行')
    if re.search(r'替换主控|换主控|更换主控|主控换|主控改',t) or any(
            m != ('stm32g030f6p6' if fault else 'stm32g030c8t6')
            for m in re.findall(r'stm32[a-z]\d+[a-z0-9]*', t)):
        errors.append('主控型号已锁定，需单独评审')
    locked = r'锁定|预留|禁止|不能|不可|不许|勿用|不要|不用|别用|不动|不得|不允许'
    clauses = re.split('[,。;!?]', t)
    first_pad = r'pa0(?!\d)|(?<!\d)(?:11|十一)(?:脚|号引脚|引脚)|u4[.:-]11(?!\d)'
    second_pad = r'pa1(?!\d)|(?<!\d)(?:12|十二)(?:脚|号引脚|引脚)|u4[.:-]12(?!\d)'
    if not fault and any(re.search(first_pad, c) and re.search(locked, c) for c in clauses):
        errors.append('CH1 固定 U4.11 = PA0，检测到引脚限制，请确认允许使用此脚')
    if second and any(re.search(second_pad, c) and re.search(locked + '|保留', c) for c in clauses):
        errors.append('U4.12 = PA1 已禁用，标准 CH2 必须使用此脚。请解除预留或另行评审换脚')
    if second and (re.search(r'(?:第一路|ch1)[^,。;]{0,8}pa1(?!\d)', t) or
                   any(x!='12' for x in re.findall(r'(?:第二路|ch2|新通道)(?:只|只能)?(?:接|用)?(?:u4[.的]?)?第?(\d+)(?:脚|号脚)', t))):
        errors.append('CH1 固定 U4.11 / PA0，CH2 固定 U4.12 / PA1')
    for pin in re.findall(r'p[a-k]\d+', t):
        if fault or pin not in (['pa0','pa1'] if second else ['pa0']) or (
                pin=='pa0' and re.search(r'(?:第二路|ch2|新通道)[^,。;]{0,9}pa0',t)):
            errors.append(f'{pin.upper()} 与固定引脚分配冲突，记录仪 CH1=PA0，CH2=PA1')
    if re.search(r'板框(?:改|变|调)|尺寸(?:改|变|调)|\d+(?:\.\d+)?[×x*]\d+(?:\.\d+)?(?:mm|毫米)',t):
        errors.append('不支持指定新板框尺寸，原分板模板保持不变')
    if re.search(r'r2(?![0-9])|合板|一体板|板载故障源|取消oled|去掉oled',t) or (second and fault):
        errors.append('生成器只支持分板。合板请用 R2 投板审查，禁止自动改图')
    return list(dict.fromkeys(errors))
