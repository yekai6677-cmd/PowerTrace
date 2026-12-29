"""Read-only test for a user-confirmed PowerTrace CH340 port. Never auto-reconnect."""
import argparse
import re
import time
from datetime import datetime
from pathlib import Path

PATTERNS = {
    'q': rb'R21(?:,[0-9]+){5},[dbl](?:,[0-9]+){12}',
    'y': rb'SYNC,[01](?:,[0-9]+){6}',
    's': rb'STAT,[dbl](?:,[0-9]+){7}',
}


def main():
    import serial
    from serial.tools.list_ports import comports

    parser = argparse.ArgumentParser()
    parser.add_argument('port')
    parser.add_argument('log', type=Path)
    parser.add_argument('--rounds', type=int, default=10)
    args = parser.parse_args()
    matches = [p.device for p in comports() if p.vid == 0x1A86 and 'CH340' in p.description]
    if matches != [args.port] or not 1 <= args.rounds <= 500:
        parser.error('Confirm exactly one CH340 and 1..500 rounds')
    with args.log.open('x', encoding='utf8') as f:
        def record(line):
            stamp = datetime.now().astimezone().isoformat(timespec='milliseconds')
            print(stamp, line, file=f, flush=True)

        record(f'{args.port} 115200 8N1 rounds={args.rounds}')
        passed = 0
        try:
            with serial.Serial(args.port, 115200, timeout=1, write_timeout=1) as port:
                time.sleep(0.3)
                port.reset_input_buffer()
                for _ in range(args.rounds):
                    for cmd, pattern in PATTERNS.items():
                        if port.write(cmd.encode()) != 1:
                            record(f'FAIL {cmd} short write')
                            return 1
                        raw = port.read_until(b'\n', 160)
                        line = raw.rstrip(b'\r\n')
                        if not raw.endswith(b'\n') or not re.fullmatch(pattern, line):
                            record(f'FAIL {cmd} timeout or malformed response ({len(raw)} bytes)')
                            return 1
                        record(f'{cmd} -> {line.decode()}')
                        passed += 1
                        time.sleep(0.2)
        except (OSError, serial.SerialException) as exc:
            record(f'FAIL {type(exc).__name__} after {passed} valid replies')
            return 1
        record(f'PASS {passed}/{args.rounds * 3}')
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
