"""Build with Zig 0.13.0. Vendor files are checked against SHA-256 and remain in build/."""
import subprocess, os, sys, hashlib, urllib.request, shutil, json
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
headers={
  "cmsis_compiler.h": "b51963d271c1571ca3463654c76aa7ea50c4eac5d0a2710df10414ac64d9e0f8",
  "cmsis_gcc.h": "43bfd1fe69fbbc2ca70aaf7d43cc3e20f16e0c7f66e1bdef9b51af6dc14b2617",
  "cmsis_version.h": "184c19fd3ee73632edf35a0b4d49cd48be75fbf49e6ccb19d9db05fa83bea4b3",
  "core_cm0plus.h": "a09fa9c6b8b21d1920bce15b98aa56182b027e9278cca0b154812bac2aea3cfa",
  "mpu_armv7.h": "29206b52ee02290ed6f5a5415ebd4187de802cf176d9b3cb844390d8e5571372",
  "stm32g030xx.h": "9af2b7c64ebe6cbe486f8a5672c7e6f2f08c23cd5d24962c138205b1a49b833b",
  "system_stm32g0xx.h": "20ee999e4431472a7c351e2412537aa0ef7f5f5e499a21a92c1d4cc21f84ebf1"
}
b=Path('build')
b.mkdir(exist_ok=True)
for name,digest in headers.items():
    dest=b/name
    if not dest.exists():
        host='STMicroelectronics/cmsis-device-g0/master/Include/' if 'stm32' in name else 'ARM-software/CMSIS_5/5.9.0/CMSIS/Core/Include/'
        for url in ('https://raw.githubusercontent.com/'+host,'https://cdn.jsdelivr.net/gh/'+host.replace('/master/','@master/').replace('/5.9.0/','@5.9.0/')):
            try:
                x=urllib.request.urlopen(url+name,timeout=25).read()
                if hashlib.sha256(x).hexdigest()==digest:
                    dest.write_bytes(x)
                    break
            except OSError as exc:print(exc)
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:
        raise SystemExit('Missing or unexpected CMSIS version: '+name)
zig=os.getenv('ZIG') or shutil.which('zig') or str(b/'zig/ziglang'/('zig.exe' if os.name=='nt' else 'zig'))
def run(*args):
    subprocess.run([zig,*args],check=True)
out=Path('firmware/bin')
out.mkdir(exist_ok=True)
for name,src,channels in [('FaultBox','fault',0),('PowerTrace','main',1),('PowerTrace-B','main',2)]:
    if sys.argv[1:] and name not in sys.argv[1:]: continue
    target=str(b/name)+'.elf'
    run('cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m0plus','-std=gnu11','-Oz','-g0','-fno-stack-protector',
        '-ffunction-sections','-fdata-sections','-Wl,--gc-sections','-nostdlib',
        '-Wl,-e,reset','-Wl,-T,firmware/stm32.ld','-Wall','-Werror','-Ibuild','-DCHANNELS='+str(channels),
        'firmware/start.c','firmware/'+src+'.c','-o',target)
    binary=out/(name+'.bin')
    run('objcopy','-O','binary',target,str(binary))
    x=binary.read_bytes()
    pc=int.from_bytes(x[4:8],'little')
    if not (x[:4]==bytes.fromhex('00200020') and pc%2 and 0x8000000<pc<0x8000000+len(x) and len(x)<=32768):
        raise SystemExit('Unexpected reset vector or flash size')
    print(name,len(x),'bytes',hashlib.sha256(x).hexdigest())
