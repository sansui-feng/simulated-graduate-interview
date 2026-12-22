import { h, option, title } from './page-elements.js';

export function settingsPage(settings) {
  return `${title('练习设置', '调整目标院校、页面主题和每周练习目标。')}
  <form class="panel form-panel" data-form="settings">
    <label>目标院校 <input name="target" value="${h(settings.target)}" maxlength="60" placeholder="例如中山大学岭南学院"></label>
    <label>页面主题 <select name="theme">${option('auto', '跟随目标院校', settings.theme)}${option('lingnan', '岭南 · 深红', settings.theme)}${option('neutral', '通用 · 藏蓝', settings.theme)}</select></label>
    <label>每周练习目标（轮） <input name="weekly" type="number" min="1" max="30" required value="${settings.weekly}"></label>
    <label>我打算什么时候练习 <input name="rhythm" maxlength="70" value="${h(settings.rhythm)}" placeholder="例如周一、三、五晚饭后"></label>
    <div class="form-end"><button class="button primary">保存设置</button></div>
  </form>`;
}
