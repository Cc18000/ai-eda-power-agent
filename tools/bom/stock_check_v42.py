#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stock_check_v42.py — 对 BOM_v4.2.csv 全部立创料号查询当前库存（LCSC product/detail API），输出报告（ECO-018 替换后复核）"""
import csv, io, json, re, time, urllib.request, urllib.parse, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
rows = list(csv.DictReader(io.open(ROOT / 'hardware/bom/BOM_v4.2.csv', encoding='utf-8-sig')))
items = defaultdict(lambda: {'qty': 0, 'refs': [], 'value': '', 'mpn': ''})
for r in rows:
    lc = (r.get('LCSC') or '').strip()
    if not re.match(r'^C\d+$', lc):
        continue
    des = (r.get('Designator') or '').strip()
    qty = int(float(r.get('Qty') or 1))
    items[lc]['qty'] += qty
    items[lc]['refs'].append(des)
    items[lc]['value'] = (r.get('Value_or_Spec') or '')[:80]
    items[lc]['mpn'] = (r.get('MPN') or '')[:50]
print('unique LCSC ids:', len(items), 'total purchase qty:', sum(v['qty'] for v in items.values()))
out, errs = [], []
for i, (lc, it) in enumerate(sorted(items.items())):
    url = 'https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=' + urllib.parse.quote(lc)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        d = json.loads(urllib.request.urlopen(req, timeout=25).read().decode('utf-8'))
        r = d.get('result') or {}
        stock = r.get('stockNumber')
        if stock is None:
            stock = ((r.get('domesticStockVO') or {}).get('total') or 0) + ((r.get('overseasStockVO') or {}).get('total') or 0)
        price = None
        try:
            price = (r.get('productPriceList') or [{}])[0].get('usdPrice')
        except Exception:
            pass
        rec = {'lcsc': lc, 'model': r.get('productModel'), 'brand': r.get('brandNameEn'), 'stock': stock,
               'qty_board': it['qty'], 'boards_cover': round(stock / it['qty'], 1) if stock is not None and it['qty'] else None,
               'min_buy': r.get('minBuyNumber'), 'usd1': price, 'refs': ';'.join(it['refs'])[:60], 'value': it['value'], 'mpn': it['mpn']}
    except Exception as e:
        rec = {'lcsc': lc, 'error': str(e), 'refs': ';'.join(it['refs'])[:60], 'value': it['value'], 'qty_board': it['qty']}
        errs.append(rec)
    out.append(rec)
    if i % 10 == 9: print('checked', i + 1, flush=True)
    time.sleep(0.12)
now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
(ROOT / 'hardware/bom/stock_v42.json').write_text(json.dumps({'time': now, 'items': out, 'errors': errs}, ensure_ascii=False, indent=1), encoding='utf-8')
# report
outs = sorted([x for x in out if 'stock' in x], key=lambda x: (x['boards_cover'] if x['boards_cover'] is not None else 1e9))
lines = [f'# BOM v4.2 立创商城库存核对（{now}）', '', f'- 说明：ECO-018 替换后全料号实时复核（覆盖板数 = ⌊库存 ÷ 每套用量⌋；T1 C39327599 为已知 D 级仅 10 只例外标注）', f'- 唯一立创料号：{len(items)}；采购件总数/套：{sum(v["qty"] for v in items.values())}；查询失败：{len(errs)}', '']
low = [x for x in outs if (x['boards_cover'] or 0) < 10]
new_ids = ['C15874', 'C23212', 'C1589', 'C167967', 'C2992384', 'C544529', 'C53190548', 'C46595982', 'C125331', 'C39327599']
new_rows = [next((x for x in out if x['lcsc'] == lc), {'lcsc': lc, 'error': 'missing'}) for lc in new_ids]
zero = [x for x in outs if (x['stock'] or 0) <= 0]
lines += ['## 低库存（按每套用量折算可覆盖板数 <10）', '', '| LCSC | 型号 | 位号 | 每套用量 | 库存 | 可覆盖板数 | 1+ USD |', '|---|---|---|---:|---:|---:|---:|']
for x in low:
    lines.append(f"| {x['lcsc']} | {x['model']} | {x['refs']} | {x['qty_board']} | {x['stock']} | {x['boards_cover']} | {x['usd1']} |")
lines += ['', f'- 零库存料号：{len(zero)}', '', '## ECO-018 新料/保留件实时复核（本次查询）', '', '| LCSC | 型号 / 品牌 | 位号 | 每套 | 库存 | 可覆盖板数 | 1+ USD | MOQ |', '|---|---|---|---:|---:|---:|---:|---:|']
for x in new_rows:
    if 'stock' in x:
        lines.append(f"| {x['lcsc']} | {x['model']} / {x['brand']} | {x['refs']} | {x['qty_board']} | {x['stock']} | {x['boards_cover']} | {x['usd1']} | {x['min_buy']} |")
    else:
        lines.append(f"| {x['lcsc']} | QUERY FAILED: {x.get('error')} | | | | | | |")
lines += ['', '## 全料号库存表（按可覆盖板数升序）', '', '| LCSC | 型号/品牌 | 位号 | 每套 | 库存 | 可覆盖板数 | 1+ USD |', '|---|---|---|---:|---:|---:|---:|']
for x in outs:
    lines.append(f"| {x['lcsc']} | {x['model']} / {x['brand']} | {x['refs']} | {x['qty_board']} | {x['stock']} | {x['boards_cover']} | {x['usd1']} |")
if errs:
    lines += ['', '## 查询失败', ''] + [f"- {e['lcsc']} {e.get('error')}" for e in errs]
(ROOT / 'hardware/bom/STOCK_v4.2.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('new ids:', [(x['lcsc'], x.get('model'), x.get('stock'), x.get('qty_board'), x.get('boards_cover')) for x in new_rows])
print('low<10:', [(x['lcsc'], x['model'], x['stock'], x['qty_board'], x['boards_cover']) for x in low])
print('zero:', [(x['lcsc'], x['model'], x['stock']) for x in zero], 'errs', len(errs))
print('min 5 boards_cover:', [(x['lcsc'], x['model'], x['stock'], x['boards_cover']) for x in outs[:5]])
