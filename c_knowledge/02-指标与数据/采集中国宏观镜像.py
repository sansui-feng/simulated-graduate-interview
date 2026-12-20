"""Fetch public macro datasets through AKShare; retain original columns and flag mirror provenance."""
import contextlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import akshare as ak

root = Path(__file__).resolve().parent
folder = root / '历史数据'
folder.mkdir(exist_ok=True)
now = datetime.now(timezone.utc).isoformat(timespec='seconds')
series = [
    ('中国_PMI_AKShare', 'macro_china_pmi'),
    ('中国_LPR_AKShare', 'macro_china_lpr'),
    ('中国_社会融资规模_AKShare', 'macro_china_shrzgm'),
    ('中国_GDP_AKShare', 'macro_china_gdp'),
    ('中国_CPI_AKShare', 'macro_china_cpi'),
    ('中国_PPI_AKShare', 'macro_china_ppi'),
    ('中国_社会消费品零售_AKShare', 'macro_china_consumer_goods_retail'),
    ('中国_固定资产投资_AKShare', 'macro_china_gdzctz'),
    ('中国_工业增加值_AKShare', 'macro_china_gyzjz'),
    ('中国_房地产景气_AKShare', 'macro_china_real_estate'),
    ('中国_进出口_AKShare', 'macro_china_hgjck'),
    ('中国_财政收入_AKShare', 'macro_china_czsr'),
    ('中国_货币供应_AKShare', 'macro_china_money_supply'),
]
result = []
for name, method in series:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            data = getattr(ak, method)()
        if data.empty:
            raise ValueError('空表')
        data.to_csv(folder / f'{name}.csv', index=False, encoding='utf-8-sig')
        result.append({'名称':name, '状态':'成功', '行数':len(data), '字段':list(data.columns), '数据渠道':'AKShare，第三方镜像，需对照原始发布', '函数':method, '采集时间UTC':now})
    except Exception as exc:
        result.append({'名称':name, '状态':'失败', '错误':str(exc), '函数':method})
    print(json.dumps(result[-1], ensure_ascii=False), flush=True)
    (root / '中国宏观镜像采集结果.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
(root / '中国宏观镜像采集结果.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
