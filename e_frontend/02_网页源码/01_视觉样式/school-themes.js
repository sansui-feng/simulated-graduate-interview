const neutral = { name: '通用', accent: '#244577', deep: '#172f52', tint: '#edf1f9' };

export const schoolThemes = {
  tsinghua: {
    name: '清华大学', short: '清华', accent: '#6b238e', deep: '#491966', tint: '#f5edf9',
    motto: '自强不息，厚德载物', reference: 'https://vi.tsinghua.edu.cn/gk/xxbz/scgf/bzs.htm'
  },
  pku: {
    name: '北京大学', short: '北大', accent: '#9d1536', deep: '#6c1129', tint: '#f9edf1',
    motto: '爱国、进步、民主、科学', mottoLabel: '北大传统', reference: 'https://vim.pku.edu.cn/cjwt/index.htm',
    mottoSource: 'https://www.xsg.pku.edu.cn/details/1563.html'
  },
  fudan: {
    name: '复旦大学', short: '复旦', accent: '#0e419c', deep: '#153065', tint: '#edf2fc', detail: '#cc1a1a',
    motto: '博学而笃志，切问而近思', reference: 'https://www.fudan.edu.cn/451/list.htm'
  },
  sjtu: {
    name: '上海交通大学', short: '上交', accent: '#ad2032', deep: '#711925', tint: '#faeded',
    motto: '饮水思源，爱国荣校', reference: 'https://vi.sjtu.edu.cn/index.php/articles/bulletin/16',
    mottoSource: 'https://jwc.sjtu.edu.cn/info/1026/2866.htm'
  },
  ruc: {
    name: '中国人民大学', short: '人大', accent: '#a31b34', deep: '#6e1427', tint: '#f9edf0',
    motto: '实事求是', reference: 'https://news.ruc.edu.cn/1999038066728345602.html',
    mottoSource: 'https://xsg.ruc.edu.cn/xsgc/rdgs/18b50fde6f1b4195be77aac67945e04b.htm'
  },
  sysu: {
    name: '中山大学', short: '中大', accent: '#006a4c', deep: '#034332', tint: '#e9f5ee',
    motto: '博学、审问、慎思、明辨、笃行', reference: 'https://www.sysu.edu.cn/xxg/zdjj1.htm'
  },
};

const themes = { neutral, ...schoolThemes };
const aliases = {
  中大岭南: 'sysu', 中山大学岭南学院: 'sysu', 岭南学院: 'sysu', 上海交大: 'sjtu', 交大: 'sjtu'
};

export function schoolSearchText(id) {
  const { name, short } = schoolThemes[id];
  return [name, short, ...Object.keys(aliases).filter(alias => aliases[alias] === id)].join(' ').toLowerCase();
}

export function targetSchool(target) {
  const school = (target ?? '').trim();
  return Object.entries(schoolThemes).find(([, item]) => school === item.name || school === item.short)?.[0]
    ?? (Object.hasOwn(aliases, school) ? aliases[school] : 'neutral');
}

export function themeFor({ theme, target }) {
  if (theme === 'custom' || Object.hasOwn(themes, theme)) return theme;
  return targetSchool(target);
}

export function customThemeSettings(value) {
  const validColor = Array.isArray(value?.rgb) && value.rgb.length === 3 &&
    value.rgb.every(channel => Number.isInteger(channel) && channel >= 0 && channel <= 255);
  return { rgb: validColor ? value.rgb : [165, 24, 30], motto: String(value?.motto ?? '').trim().slice(0, 100) };
}

const toHex = channels => '#' + channels.map(channel => channel.toString(16).padStart(2, '0')).join('');
const mix = (channels, other, ratio) => channels.map(channel => Math.round(channel * (1 - ratio) + other * ratio));

function contrastAgainstWhite(channels) {
  const linear = channels.map(channel => {
    const value = channel / 255;
    return value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4;
  });
  return 1.05 / (.05 + .2126 * linear[0] + .7152 * linear[1] + .0722 * linear[2]);
}

export function getTheme(settings) {
  const id = themeFor(settings);
  if (id !== 'custom') return themes[id];
  const { rgb, motto } = customThemeSettings(settings.customTheme);
  let accent = rgb;
  for (let shade = 1; contrastAgainstWhite(accent) < 5; shade++) {
    accent = mix(rgb, 0, shade / 16);
  }
  return {
    name: settings.target?.trim() || '自定义主题', motto, accent: toHex(accent),
    deep: toHex(mix(accent, 0, .3)), tint: toHex(mix(rgb, 255, .91)), detail: toHex(rgb)
  };
}

export function applyTheme(settings) {
  const theme = getTheme(settings);
  const root = document.documentElement;
  root.dataset.theme = themeFor(settings);
  root.style.setProperty('--accent', theme.accent);
  root.style.setProperty('--accent-deep', theme.deep);
  root.style.setProperty('--tint', theme.tint);
  root.style.setProperty('--accent-detail', theme.detail ?? theme.accent);
  document.querySelector('meta[name="theme-color"]').content = theme.deep;
}
