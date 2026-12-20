"""Estimate one hand-built board and the planned parts basket. No online orders."""
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path
import argparse
import csv
import re

root = Path(__file__).resolve().parents[1]


def basket():
    with (root / 'BOM.csv').open(encoding='utf-8-sig') as f:
        parts = defaultdict(dict)
        for row in csv.DictReader(f):
            parts[row['立创料号']][row['位号']] = D(row['参考单价(元)'])
    seen = set()
    unit = total = D(0)
    for line in (root / 'COST.md').read_text(encoding='utf8').splitlines():
        if not line.startswith('| [C'):
            continue
        link, refs, count, buy, price, subtotal = (v.strip() for v in line.split('|')[1:-1])
        sku = re.fullmatch(r'\[(C\d+)\]\(https://item\.szlcsc\.com/\d+\.html\)', link)[1]
        if (sku in seen or set(parts[sku]) != set(refs.split('、'))
                or not int(buy) >= int(count) == len(parts[sku])
                or set(parts[sku].values()) != {D(price)} or D(price)*int(buy) != D(subtotal)):
            raise ValueError('BOM / COST mismatch: ' + sku)
        seen.add(sku)
        unit += int(count)*D(price)
        total += D(subtotal)
    if len(seen) != 28 or seen != set(parts) or sum(map(len, parts.values())) != 61:
        raise ValueError('Incomplete basket')
    return unit, total


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--factor', type=D, default=D('2'))
    args = parser.parse_args()
    if not args.factor.is_finite() or args.factor <= 0:
        parser.error('factor must be finite and positive')
    unit, total = basket()
    amount = total * args.factor + D('5')
    print(f'BOM {unit:.2f} CNY; basket x{args.factor} + jumpers = {amount:.2f} / 150.00 CNY')
    print('Estimate only. Check the actual cart before buying.')
    if amount > 150:
        print('HOLD: over budget')
        raise SystemExit(2)
