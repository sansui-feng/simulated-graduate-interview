"""Plot available mirror datasets while retaining their provenance."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
data_dir = root / '历史数据'
plot_dir = root / '图表'
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

def save(data, date, columns, title, unit, name):
    frame = data.loc[data[date] >= '2021-01-01'].sort_values(date)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for field, label in columns:
        ax.plot(frame[date], frame[field], label=label)
    ax.set_title(title)
    ax.set_ylabel(unit)
    ax.grid(axis='y', alpha=.25)
    ax.legend()
    fig.autofmt_xdate()
    fig.text(.1, .01, '数据渠道：AKShare 公开镜像，需对照官方原始发布', fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    fig.savefig(plot_dir / name, dpi=130)
    plt.close(fig)

pmi = pd.read_csv(data_dir / '中国_PMI_AKShare.csv')
pmi['日期'] = pd.to_datetime(pmi['月份'], format='%Y年%m月份')
save(pmi, '日期', [('制造业-指数','制造业PMI'), ('非制造业-指数','非制造业商务活动')], '中国采购经理指数', '指数', '中国_PMI_AKShare.png')
lpr = pd.read_csv(data_dir / '中国_LPR_AKShare.csv')
lpr['日期'] = pd.to_datetime(lpr['TRADE_DATE'])
save(lpr, '日期', [('LPR1Y','1年期'), ('LPR5Y','5年期以上')], '贷款市场报价利率', '%', '中国_LPR_AKShare.png')

for filename, fields, title, unit in [
    ('中国_CPI_AKShare', [('全国-同比增长', '全国同比')], '居民消费价格同比', '%'),
    ('中国_PPI_AKShare', [('当月同比增长', '当月同比')], '工业生产者出厂价格同比', '%'),
    ('中国_社会消费品零售_AKShare', [('同比增长', '当月同比'), ('累计-同比增长', '累计同比')], '社会消费品零售总额增速', '%'),
    ('中国_工业增加值_AKShare', [('同比增长', '当月同比'), ('累计增长', '累计同比')], '规模以上工业增加值增速', '%'),
    ('中国_财政收入_AKShare', [('累计-同比增长', '累计同比')], '财政收入累计同比', '%'),
    ('中国_货币供应_AKShare', [('货币和准货币(M2)-同比增长', 'M2同比'), ('货币(M1)-同比增长', 'M1同比')], '货币供应量同比', '%'),
    ('中国_进出口_AKShare', [('当月出口额-同比增长', '出口同比'), ('当月进口额-同比增长', '进口同比')], '进出口当月同比', '%'),
]:
    frame = pd.read_csv(data_dir / (filename + '.csv'))
    frame['日期'] = pd.to_datetime(frame['月份'], format='%Y年%m月份')
    save(frame, '日期', fields, title, unit, filename + '.png')
