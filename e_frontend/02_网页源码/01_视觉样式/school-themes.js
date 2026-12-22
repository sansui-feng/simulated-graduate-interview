const neutral = { name: '通用', accent: '#244577', deep: '#172f52', tint: '#edf1f9' };
const lingnan = { name: '岭南学院', accent: '#a5181e', deep: '#731317', tint: '#faeeeb' };

export const schoolThemes = {
  sysu: { name: '中山大学', accent: '#006a4c', deep: '#034332', tint: '#e9f5ee' },
  tsinghua: { name: '清华大学', accent: '#6b238e', deep: '#491966', tint: '#f5edf9' },
  pku: { name: '北京大学', accent: '#9d1536', deep: '#6c1129', tint: '#f9edf1' },
  fudan: { name: '复旦大学', accent: '#0e419c', deep: '#153065', tint: '#edf2fc', detail: '#cc1a1a' },
  sjtu: { name: '上海交通大学', accent: '#ad2032', deep: '#711925', tint: '#faeded' },
  ruc: { name: '中国人民大学', accent: '#a31b34', deep: '#6e1427', tint: '#f9edf0' }
};
const themes = { neutral, lingnan, ...schoolThemes };
const aliases = { 清华: 'tsinghua', 北大: 'pku', 复旦: 'fudan', 上交: 'sjtu', 人大: 'ruc', 中大: 'sysu' };

export function themeFor({ theme, target }) {
  if (Object.hasOwn(themes, theme)) return theme;
  const school = target.trim();
  if (school.includes('岭南学院')) return 'lingnan';
  return Object.entries(schoolThemes).find(([, item]) => school.includes(item.name))?.[0]
    ?? (Object.hasOwn(aliases, school) ? aliases[school] : 'neutral');
}

export function applyTheme(settings) {
  const id = themeFor(settings);
  const theme = themes[id];
  const root = document.documentElement;
  root.dataset.theme = id;
  root.style.setProperty('--accent', theme.accent);
  root.style.setProperty('--accent-deep', theme.deep);
  root.style.setProperty('--tint', theme.tint);
  root.style.setProperty('--accent-detail', theme.detail ?? theme.accent);
  document.querySelector('meta[name="theme-color"]').content = theme.deep;
  return id;
}

export function previewSettingsTheme(form) {
  const id = applyTheme({ theme: form.elements.theme.value, target: form.elements.target.value });
  form.querySelector('.theme-current').textContent = '当前预览 · ' + themes[id].name;
  form.querySelectorAll('[data-theme-id]').forEach(button =>
    button.setAttribute('aria-pressed', String(button.dataset.themeId === id)));
}
