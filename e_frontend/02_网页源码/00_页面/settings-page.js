import { schoolThemes, themeFor } from '../01_视觉样式/school-themes.js';
import { h, option, title } from './page-elements.js';

export function settingsPage(settings) {
  const preview = themeFor(settings);
  const schools = Object.entries(schoolThemes);
  return `${title('练习设置', '调整目标院校、页面主题和每周练习目标。')}
  <form class="panel form-panel settings-panel" data-form="settings">
    <label>目标院校 <input name="target" value="${h(settings.target)}" maxlength="60" placeholder="例如中山大学岭南学院" list="school-names"></label>
    <datalist id="school-names">${schools.map(([, item]) => `<option value="${h(item.name)}"></option>`).join('')}</datalist>
    <label>页面主题 <select name="theme">${option('auto', '跟随目标院校', settings.theme)}${option('lingnan', '岭南学院 · 深红', settings.theme)}${option('neutral', '通用 · 藏蓝', settings.theme)}
      ${schools.map(([id, item]) => option(id, item.name, settings.theme)).join('')}</select></label>
    <fieldset class="theme-picker"><legend>六校主题预览</legend>
      <p class="theme-current small muted" role="status">当前预览 · ${h(schoolThemes[preview]?.name ?? (preview === 'lingnan' ? '岭南学院' : '通用'))}</p>
      <div class="theme-swatches">${schools.map(([id, item]) => `
        <button type="button" class="theme-swatch" data-action="preview-theme" data-theme-id="${id}" style="--swatch: ${item.accent}; --swatch-tint: ${item.tint}" aria-pressed="${preview === id}">
          <span aria-hidden="true"></span>${h(item.name)}</button>`).join('')}</div>
    </fieldset>
    <label>每周练习目标（轮） <input name="weekly" type="number" min="1" max="30" required value="${settings.weekly}"></label>
    <label>我打算什么时候练习 <input name="rhythm" maxlength="70" value="${h(settings.rhythm)}" placeholder="例如周一、三、五晚饭后"></label>
    <div class="form-end"><button class="button primary">保存设置</button></div>
  </form>`;
}
