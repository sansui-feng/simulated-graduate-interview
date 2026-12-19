"""Collect explicitly identified public macro series and record retrieval status."""
import csv
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import requests

ROOT = Path(__file__).resolve().parent
DATA = ROOT / '历史数据'
PLOTS = ROOT / '图表'
DATA.mkdir(exist_ok=True)
PLOTS.mkdir(exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

# Name, FRED series, unit, frequency, origin. Metadata is available at each series page.
FRED = [
    ('美国_CPI指数_季调', 'CPIAUCSL', '1982-1984=100', '月', '美国劳工统计局'),
    ('美国_失业率', 'UNRATE', '%', '月', '美国劳工统计局'),
    ('美国_联邦基金有效利率', 'FEDFUNDS', '%', '月', '纽约联储'),
    ('美国_10年期国债收益率', 'DGS10', '%', '日', '美国财政部'),
    ('美国_2年期国债收益率', 'DGS2', '%', '日', '美国财政部'),
    ('美国_实际GDP', 'GDPC1', '十亿美元，2017年不变价，季调年率', '季', '美国经济分析局'),
    ('美国_名义GDP', 'GDP', '十亿美元，季调年率', '季', '美国经济分析局'),
    ('人民币兑美元_美国纽约', 'DEXCHUS', '人民币元/美元', '日', '美联储'),
    ('美国_商品及服务零售销售', 'RSAFS', '百万美元，季调', '月', '美国人口普查局'),
    ('美国_PPI全部商品', 'PPIACO', '1982=100，未季调', '月', '美国劳工统计局'),
    ('原油_WTI现货', 'DCOILWTICO', '美元/桶', '日', '美国能源信息署'),
    ('美国_抵押贷款利率30年', 'MORTGAGE30US', '%', '周', 'Freddie Mac'),
    ('美国_工业生产指数', 'INDPRO', '2017=100，季调', '月', '美联储'),
    ('美国_住宅新开工', 'HOUST', '千套，季调年率', '月', '美国人口普查局'),
    ('美国_消费者信心密歇根', 'UMCSENT', '1966年一季度=100', '月', '密歇根大学'),
    ('美国_收益率利差10年减2年', 'T10Y2Y', '百分点', '日', 'FRED计算'),
    ('美国_信用利差高收益', 'BAMLH0A0HYM2', '百分点', '日', 'ICE Data Indices'),
    ('美国_预期通胀10年', 'T10YIE', '百分点', '日', 'FRED计算'),
    ('美国_联邦债务占GDP', 'GFDEGDQ188S', '%', '季', '美国财政部及BEA'),
]
WB = [
    ('GDP实际增长率', 'NY.GDP.MKTP.KD.ZG', '%', '世界银行'),
    ('GDP现价美元', 'NY.GDP.MKTP.CD', '美元', '世界银行'),
    ('CPI通胀率', 'FP.CPI.TOTL.ZG', '%', '世界银行'),
    ('失业率_模型估计', 'SL.UEM.TOTL.ZS', '劳动力百分比', '国际劳工组织估计'),
    ('出口占GDP', 'NE.EXP.GNFS.ZS', '%', '世界银行'),
    ('私人信贷占GDP', 'FS.AST.PRVT.GD.ZS', '%', '世界银行'),
    ('经常账户占GDP', 'BN.CAB.XOKA.GD.ZS', '%', '国际货币基金组织'),
    ('人口总数', 'SP.POP.TOTL', '人', '联合国人口司及国家统计机构'),
    ('制造业增加值占GDP', 'NV.IND.MANF.ZS', '%', '世界银行'),
    ('居民消费占GDP', 'NE.CON.PRVT.ZS', '%', '世界银行'),
]

session = requests.Session()
session.headers.update({'User-Agent': 'Mozilla/5.0 research data collection'})
report = []
retrieved = datetime.now(timezone.utc).isoformat(timespec='seconds')

def get(url, params=None):
    last_error = None
    for attempt in range(2):
        try:
            response = session.get(url, params=params, timeout=8)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            last_error = str(exc)
            time.sleep(2 ** attempt)
    raise RuntimeError(last_error)

def write_series(name, rows, source, unit, frequency, origin):
    if not rows:
        raise ValueError('没有有效数据')
    path = DATA / (name + '.csv')
    with path.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['统计期', '数值', '单位', '频率', '原始机构', '来源链接', '采集时间UTC'])
        writer.writerows((date, value, unit, frequency, origin, source, retrieved) for date, value in rows)
    fig, axis = plt.subplots(figsize=(9, 4.5))
    dates = [datetime.fromisoformat(row[0] if len(row[0]) > 4 else row[0] + '-01-01') for row in rows]
    axis.plot(dates, [float(row[1]) for row in rows], color='#175d80', linewidth=1.5)
    axis.set_title(name.replace('_', ' '))
    axis.set_ylabel(unit)
    fig.autofmt_xdate()
    axis.grid(axis='y', alpha=0.25)
    fig.text(0.08, 0.01, f'来源：{origin}；采集：{retrieved[:10]}', fontsize=8)
    fig.tight_layout(rect=(0, .04, 1, 1))
    fig.savefig(PLOTS / (name + '.png'), dpi=130)
    plt.close(fig)
    return {'名称': name, '状态': '成功', '条数': len(rows), '最早期': rows[0][0], '最新期': rows[-1][0], '来源': source, '单位': unit, '频率': frequency, '原始机构': origin}

for name, code, unit, freq, origin in FRED:
    print(f'采集中：{name}', flush=True)
    source = f'https://fred.stlouisfed.org/series/{code}'
    try:
        response = get('https://fred.stlouisfed.org/graph/fredgraph.csv', {'id': code})
        reader = csv.DictReader(io.StringIO(response.text))
        if not reader.fieldnames or code not in reader.fieldnames:
            raise ValueError('返回数据格式不符')
        date_field = reader.fieldnames[0]
        rows = [(row[date_field], row[code]) for row in reader if row[date_field] >= '2021-01-01' and row[date_field] <= '2026-12-17' and row[code] not in ('', '.', None)]
        report.append(write_series(name, rows, source, unit, freq, origin))
    except Exception as exc:
        report.append({'名称': name, '状态': '失败', '错误': str(exc), '来源': source})
    print(json.dumps(report[-1], ensure_ascii=False), flush=True)
    time.sleep(.7)

for name, code, unit, origin in WB:
    for country, country_name in [('CHN', '中国'), ('USA', '美国')]:
        label = f'{country_name}_{name}_WDI'
        print(f'采集中：{label}', flush=True)
        url = f'https://api.worldbank.org/v2/country/{country}/indicator/{code}'
        try:
            data = get(url, {'format': 'json', 'date': '2021:2025', 'per_page': 100}).json()
            if not isinstance(data, list) or len(data) < 2 or not isinstance(data[1], list):
                raise ValueError('返回数据格式不符')
            rows = sorted((row['date'], row['value']) for row in data[1] if row.get('value') is not None)
            report.append(write_series(label, rows, url, unit, '年', origin))
        except Exception as exc:
            report.append({'名称': label, '状态': '失败', '错误': str(exc), '来源': url})
        print(json.dumps(report[-1], ensure_ascii=False), flush=True)
        time.sleep(.7)

(ROOT / '采集结果.json').write_text(json.dumps({'采集时间UTC': retrieved, '序列': report}, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'成功': sum(row['状态'] == '成功' for row in report), '失败': [row for row in report if row['状态'] == '失败']}, ensure_ascii=False))
