"""Fetch known official NBS series using the installed macro-data helper."""
import csv
import importlib.util
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
SOURCE = Path.home() / '.claude' / 'skills' / 'macro-data' / 'scripts' / 'nbs_fetch.py'
spec = importlib.util.spec_from_file_location('nbs_fetch', SOURCE)
nbs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nbs)
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False
retrieved = datetime.now(timezone.utc).isoformat(timespec='seconds')

series = [
    ('中国_M2同比', '82130c6621a745cda3d64b090e733383', 'e03f2232631f41cd9d754a7d7feb4a81', '202101MM-202612MM', '%'),
    ('中国_CPI上年同月等于100_2026', '5c7452825c7c4dcba391db5ca7f335c5', '53180dfb9c14411ba4b762307c85920c', '202601MM-202612MM', '上年同月=100'),
    ('中国_GDP当季现价', '28d936104e304aa191e338eb82b6dc09', 'd22612f09aeb4241bc557ef0ac61b3ba', '202101SS-202604SS', '亿元'),
]
results = []
for name, cid, indicator, interval, expected_unit in series:
    try:
        raw = nbs.data(cid, indicator, interval, quiet=True)
        rows = []
        for date, title, value, unit in raw:
            if value == '':
                continue
            match = re.match(r'(\d{4})年第?([一二三四\d]+)(月|季度)', str(date))
            if not match:
                raise ValueError(f'未识别期别 {date}')
            quarter = {'一': '1', '二': '2', '三': '3', '四': '4'}.get(match[2], match[2])
            period = f'{match[1]}-{int(match[2]):02d}' if match[3] == '月' else f'{match[1]}-Q{quarter}'
            rows.append((period, value, unit, title))
        rows.sort()
        if not rows:
            raise ValueError('返回空数据')
        path = ROOT / '历史数据' / f'{name}.csv'
        path.parent.mkdir(exist_ok=True)
        url = 'https://data.stats.gov.cn/dg/website/page.html'
        with path.open('w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(['统计期', '数值', '单位', '指标原名', '来源链接', '采集时间UTC'])
            writer.writerows((date, value, unit or expected_unit, title, url, retrieved) for date, value, unit, title in rows)
        fig, ax = plt.subplots(figsize=(9, 4.5))
        ax.plot([row[0] for row in rows], [float(row[1]) for row in rows], color='#175d80')
        ax.set(title=name.replace('_', ' '), ylabel=expected_unit)
        ax.xaxis.set_major_locator(plt.MaxNLocator(8))
        ax.grid(axis='y', alpha=.25)
        fig.text(.1, .01, f'来源：国家统计局；采集：{retrieved[:10]}', fontsize=8)
        fig.tight_layout(rect=(0,.04,1,1))
        fig.savefig(ROOT / '图表' / f'{name}.png', dpi=130)
        plt.close(fig)
        results.append({'名称':name, '状态':'成功', '条数':len(rows), '最早期':rows[0][0], '最新期':rows[-1][0], 'cid':cid, 'indicatorId':indicator, '来源':url})
    except Exception as exc:
        results.append({'名称':name, '状态':'失败', '错误':str(exc)})
(ROOT / '国家统计局采集结果.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(results, ensure_ascii=False))
