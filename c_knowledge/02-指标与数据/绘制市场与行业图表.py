"""Render selected series; only plot fields whose units are identifiable."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

def plot(name, x, columns, title, ylabel, filename):
    data = pd.read_csv(root / '历史数据' / f'{name}_AKShare.csv')
    data[x] = pd.to_datetime(data[x], errors='coerce')
    data = data[(data[x] >= '2021-01-01') & (data[x] <= '2026-12-17')].sort_values(x)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for field, label in columns:
        ax.plot(data[x], pd.to_numeric(data[field], errors='coerce'), label=label)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.grid(axis='y', alpha=.25)
    ax.legend()
    fig.autofmt_xdate()
    fig.text(.09,.01,'来源：AKShare公开镜像；数据及口径请回查原始发布',fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    fig.savefig(root / '图表' / filename, dpi=130)
    plt.close(fig)

plot('中美国债收益率','日期',[('中国国债收益率10年','中国10年'),('美国国债收益率10年','美国10年')],'中美国债10年期收益率','年化收益率（%）','中美国债10年收益率.png')
plot('中美国债收益率','日期',[('中国国债收益率10年-2年','中国10年减2年'),('美国国债收益率10年-2年','美国10年减2年')],'中美国债期限利差','百分点','中美国债期限利差.png')
plot('上证50ETF_510050行情','date',[('close','收盘价')],'上证50ETF（510050）收盘价','元/份','上证50ETF收盘价.png')
plot('螺纹钢连续_RB0行情','date',[('close','连续合约收盘价')],'螺纹钢连续合约收盘价','元/吨','螺纹钢连续合约收盘价.png')
plot('浦发银行_600000财务指标','日期',[('每股经营性现金流(元)','每股经营现金流')],'浦发银行每股经营现金流（报告期）','元/股','浦发银行每股经营现金流.png')

house = pd.read_csv(root / '历史数据' / '北京上海新房价格指数_AKShare.csv')
house['日期'] = pd.to_datetime(house['日期'], errors='coerce')
house = house[(house['日期'] >= '2021-01-01') & (house['日期'] <= '2026-12-17')]
fig, ax = plt.subplots(figsize=(9,4.5))
for city in ['北京','上海']:
    sample = house[house['城市'] == city].sort_values('日期')
    ax.plot(sample['日期'], sample['新建商品住宅价格指数-同比'], label=city)
ax.axhline(100, color='#555', linestyle='--', linewidth=.8)
ax.set(title='北京与上海新建商品住宅价格指数', ylabel='上年同月=100')
ax.grid(axis='y', alpha=.25)
ax.legend()
fig.autofmt_xdate()
fig.text(.09,.01,'来源：AKShare公开镜像；数据及口径请回查国家统计局',fontsize=8)
fig.tight_layout(rect=(0,.04,1,1))
fig.savefig(root / '图表' / '北京上海新建住宅价格指数.png',dpi=130)
plt.close(fig)

for name, title in [
    ('美国CPI月率与预期','美国CPI月率发布值与预测值'),
    ('美国GDP发布与预期','美国GDP发布值与预测值'),
    ('美国失业率与预期','美国失业率发布值与预测值'),
    ('美联储利率决议与预期','美联储利率决议发布值与预测值'),
]:
    frame = pd.read_csv(root / '历史数据' / f'{name}_AKShare.csv')
    frame['日期'] = pd.to_datetime(frame['日期'], errors='coerce')
    frame = frame[(frame['日期'] >= '2021-01-01') & (frame['日期'] <= '2026-12-17')].sort_values('日期')
    frame['今值'] = pd.to_numeric(frame['今值'], errors='coerce')
    frame['预测值'] = pd.to_numeric(frame['预测值'], errors='coerce')
    last = frame.loc[frame['今值'].notna(),'日期'].max().strftime('%Y-%m-%d')
    fig, ax = plt.subplots(figsize=(9,4.5))
    ax.plot(frame['日期'],frame['今值'],label='发布值',linewidth=1.5)
    ax.plot(frame['日期'],frame['预测值'],label='预测值',linewidth=1.0,alpha=.7)
    ax.set(title=f'{title}（最新有效值 {last}）',ylabel='%')
    ax.grid(axis='y',alpha=.25)
    ax.legend()
    fig.autofmt_xdate()
    fig.text(.09,.01,'数据渠道：金十数据经AKShare；预测口径、统计期和修订版本待核验',fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    fig.savefig(root / '图表' / f'{name}.png',dpi=130)
    plt.close(fig)

bank = pd.read_csv(root / '历史数据' / '商业银行年度监管指标_2021至2025.csv')
for field, title, output in [
    ('不良贷款率_百分比','商业银行不良贷款率（年末）','商业银行不良贷款率.png'),
    ('拨备覆盖率_百分比','商业银行拨备覆盖率（年末）','商业银行拨备覆盖率.png'),
    ('资本充足率_百分比','商业银行资本充足率（年末）','商业银行资本充足率.png'),
]:
    fig, ax = plt.subplots(figsize=(8,4.5))
    ax.plot(bank['统计期'].str[:4], bank[field], marker='o', linestyle='None', color='#175d80')
    ax.set(title=title, ylabel='%')
    ax.grid(axis='y',alpha=.25)
    note = '2024年起资本充足率按新办法计算，历史口径不可直接比较' if field.startswith('资本') else '数据来源与发布日期见同名CSV'
    fig.text(.1,.01,note,fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    fig.savefig(root / '图表' / output,dpi=130)
    plt.close(fig)
