import { getTheme, schoolThemes, themeFor } from '../01_视觉样式/school-themes.js';
import { h, option, title } from './page-elements.js';
import { scheduleSettings } from './schedule-panel.js';

export function settingsPage(settings) {
  const preview = themeFor(settings);
  const active = getTheme(settings);
  const schools = Object.entries(schoolThemes);
  return `${title('练习设置', '调整目标院校、页面主题和每周练习目标。')}
  <form class="panel form-panel settings-panel" data-form="settings">
    <label>目标院校 <input name="target" value="${h(settings.target)}" maxlength="60" placeholder="例如中山大学岭南学院" list="school-names"></label>
    <datalist id="school-names">${schools.map(([, item]) => `<option value="${h(item.name)}"></option>`).join('')}</datalist>
    <label>页面主题 <select name="theme">${option('auto', '跟随目标院校', settings.theme)}${option('lingnan', '岭南学院 · 深红', settings.theme)}${option('neutral', '通用 · 藏蓝', settings.theme)}
      ${schools.map(([id, item]) => option(id, item.name, settings.theme)).join('')}</select></label>
    <fieldset class="theme-picker"><legend>院校主题预览</legend>
      <div class="theme-current"><div role="status"><strong id="theme-name">${h(active.name)}</strong>
        <p id="theme-motto">${active.motto ? h((active.mottoLabel ?? '校训') + ' · ' + active.motto) : ''}</p></div>
        <a id="theme-reference" href="${h(active.reference ?? '')}" ${active.reference ? '' : 'hidden'} target="_blank" rel="noopener noreferrer">官方校徽资料 ↗</a>
      </div>
      <label class="theme-search">搜索院校 <input type="search" id="theme-search" placeholder="例如哈工大"></label>
      <div class="theme-swatches">${schools.map(([id, item]) => `
        <button type="button" class="theme-swatch" data-action="preview-theme" data-theme-id="${id}" data-search="${h(item.name + ' ' + item.short)}" style="--swatch: ${item.accent}; --swatch-tint: ${item.tint}" aria-pressed="${preview === id}">
          <span aria-hidden="true"></span>${h(item.name)}</button>`).join('')}</div>
    </fieldset>
    <label>每周练习目标（轮） <input name="weekly" type="number" min="1" max="30" required value="${settings.weekly}"></label>
    <div class="form-end"><button class="button primary">保存设置</button></div>
  </form>
  ${scheduleSettings(settings)}`;
}
