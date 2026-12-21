"""Check public retail price snapshot and BOM quantities. Offline, no cart or ordering."""
import csv
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def check(test, message):
    if not test:
        raise ValueError(message)


def main():
    parts = read(HERE.parent/'BOM.csv')
    quotes = read(HERE/'prices.csv')
    order = read(HERE/'order.csv')
    items = {r['立创料号']: r for r in quotes}
    needed = {r['立创料号'] for r in parts}
    check(len(parts) == len({r['位号'] for r in parts}) == 61 and len(needed) == 28, 'BOM')
    check(set(items) == needed | {'C2998930'} and len(quotes) == len(order) == 29, 'items')
    unit = D(0)
    for r in parts:
        code = r['立创料号']
        model = r['型号'].removesuffix('_C20917')
        check(model == items[code]['型号'], code)
        unit += D(items[code]['常规单价元']) * int(r['用量'])
    normal = discounted = D(0)
    for r, row in zip(quotes, order):
        code = r['立创料号']
        qty = int(r['起订及购买量'])
        use = sum(int(p['用量']) for p in parts if p['立创料号'] == code) or 1
        check([code, str(qty), r['型号']] == list(row.values()), code)
        check(use <= qty <= int(r['现货']), code)
        a, b = D(r['常规单价元']), D(r['页面优惠后单价元'])
        check(0 < b <= a and a*qty == D(r['常规金额元']) and b*qty == D(r['页面优惠后金额元']), code)
        normal += a * qty
        discounted += b * qty
    spare = sum(D(items[p['立创料号']]['常规单价元']) for p in parts if p['位号'] in ('U3','U4','U5','U7'))
    print('61 placements, 28 parts + J9 shunt, 29 lines at published minimum quantities')
    print(f'Board usage excluding shunt {unit:f} CNY. Basket regular {normal:f}, displayed discounts {discounted:f}')
    print(f'Headroom {150-normal:f} CNY. One extra U3/U4/U5/U7 each: {normal+spare:f} CNY at same unit rates')
    if normal > 150:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
