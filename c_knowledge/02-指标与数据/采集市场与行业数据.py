"""Collect selected public market series with isolated timeouts and provenance."""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parent
series = [
    ('中美国债收益率', 'bond_zh_us_rate', {'start_date': '20210101'}, 'https://data.eastmoney.com/cjsj/zmgzsyl.html'),
    ('上证50ETF_510050行情', 'fund_etf_hist_sina', {'symbol': 'sh510050'}, 'https://finance.sina.com.cn/fund/quotes/510050/bc.shtml'),
    ('螺纹钢连续_RB0行情', 'futures_zh_daily_sina', {'symbol': 'RB0'}, 'https://finance.sina.com.cn/futures/'),
    ('浦发银行_600000财务指标', 'stock_financial_analysis_indicator', {'symbol': '600000', 'start_year': '2021'}, 'https://money.finance.sina.com.cn/corp/go.php/vFD_FinancialGuideLine/stockid/600000.phtml'),
    ('原保险保费收入', 'macro_china_insurance_income', {}, 'https://data.eastmoney.com/cjsj/hyzs_list_EMM00088870.html'),
    ('北京上海新房价格指数', 'macro_china_new_house_price', {'city_first': '北京', 'city_second': '上海'}, 'https://data.eastmoney.com/cjsj/newhouse.html'),
    ('全国城镇调查失业率', 'macro_china_urban_unemployment', {}, 'https://data.stats.gov.cn/dg/website/page.html'),
    ('中国新增信贷', 'macro_china_new_financial_credit', {}, 'https://data.eastmoney.com/cjsj/xzxd.html'),
    ('美国CPI月率与预期', 'macro_usa_cpi_monthly', {}, 'https://datacenter.jin10.com/reportType/dc_usa_cpi'),
    ('美国GDP发布与预期', 'macro_usa_gdp_monthly', {}, 'https://datacenter.jin10.com/reportType/dc_usa_gdp'),
    ('美国失业率与预期', 'macro_usa_unemployment_rate', {}, 'https://datacenter.jin10.com/reportType/dc_usa_unemployment_rate'),
    ('美联储利率决议与预期', 'macro_bank_usa_interest_rate', {}, 'https://datacenter.jin10.com/reportType/dc_usa_interest_rate_decision'),
    ('人民币汇率中间价', 'macro_china_rmb', {}, 'https://datacenter.jin10.com/reportType/dc_rmb_data'),
    ('贵州茅台估值', 'stock_value_em', {'symbol': '600519'}, 'https://data.eastmoney.com/gzfx/detail/600519.html'),
    ('贵州茅台财务指标', 'stock_financial_analysis_indicator', {'symbol': '600519', 'start_year': '2021'}, 'https://money.finance.sina.com.cn/corp/go.php/vFD_FinancialGuideLine/stockid/600519.phtml'),
    ('贵州茅台财务摘要', 'stock_financial_abstract', {'symbol': '600519'}, 'https://money.finance.sina.com.cn/corp/go.php/vFD_FinancialSummary/stockid/600519.phtml'),
    ('螺纹钢主力基差', 'futures_spot_sys', {'symbol': '螺纹钢', 'indicator': '主力基差'}, 'https://www.100ppi.com/sf/'),
    ('铜期货库存', 'futures_inventory_em', {'symbol': '铜'}, 'https://data.eastmoney.com/ifdata/kcsj.html'),
    ('沪铜连续合约', 'futures_zh_daily_sina', {'symbol': 'CU0'}, 'https://finance.sina.com.cn/futures/quotes/CU0.shtml'),
    ('黄金连续合约', 'futures_zh_daily_sina', {'symbol': 'AU0'}, 'https://finance.sina.com.cn/futures/quotes/AU0.shtml'),
    ('原油连续合约', 'futures_zh_daily_sina', {'symbol': 'SC0'}, 'https://finance.sina.com.cn/futures/quotes/SC0.shtml'),
]
report_path = root / '市场与行业采集结果.json'
names = set(sys.argv[1:])
results = json.loads(report_path.read_text(encoding='utf-8')) if names and report_path.exists() else []
for name, method, kwargs, source in series:
    if names and name not in names:
        continue
    target = root / '历史数据' / f'{name}_AKShare.csv'
    code = '''
import json, sys, contextlib, io
import akshare as ak
method, kwargs, target = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    data = getattr(ak, method)(**kwargs)
if data.empty:
    raise ValueError('空表')
data.to_csv(target, index=False, encoding='utf-8-sig')
print(json.dumps({'rows':len(data),'columns':list(data.columns)}, ensure_ascii=False))
'''
    item = {'名称': name, '来源': source, '渠道': 'AKShare公开镜像，需逐期核对原始发布', '函数': method, '参数': kwargs, '采集时间UTC': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    try:
        process = subprocess.run([sys.executable, '-X', 'utf8', '-B', '-c', code, method, json.dumps(kwargs), str(target)], capture_output=True, text=True, encoding='utf-8', timeout=35)
        if process.returncode:
            raise RuntimeError(process.stderr[-500:])
        item.update(json.loads(process.stdout.strip().splitlines()[-1]))
        item['状态'] = '成功'
    except (subprocess.TimeoutExpired, RuntimeError, json.JSONDecodeError) as exc:
        item['状态'] = '失败'
        item['错误'] = str(exc)
    results = [previous for previous in results if previous['名称'] != name]
    results.append(item)
    report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(item, ensure_ascii=False), flush=True)
