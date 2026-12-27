import { programsFor } from '../03_服务适配/target-programs.js';
import { online } from '../03_服务适配/practice-service.js';
import { modelSettings } from './model-settings.js';
import { customThemeSettings, getTheme, schoolSearchText, schoolThemes, targetSchool, themeFor } from '../01_视觉样式/school-themes.js';
import { button, h, option, sectionNav, title } from './page-elements.js';
import { scheduleSettings } from './schedule-panel.js';
import { schoolCrest } from './school-identity.js';

const themeChoices = [
  ['auto', '跟随目标院校'], ['school', '指定其他配色'],
  ['neutral', '通用主题'], ['custom', '自定义配色']
];
export const rgbChannels = [['red', '红色 R'], ['green', '绿色 G'], ['blue', '蓝色 B']];

export const customProgram = '__custom__';

export function programFields(target, project = '') {
  if (!target.trim()) return '<p class="small muted">先选择或输入目标院校。</p>';
  const programs = programsFor(targetSchool(target));
  const builtIn = programs.some(([name]) => name === project);
  const selected = !project || builtIn ? project : customProgram;
  const freeInput = !programs.length || selected === customProgram;
  return `${programs.length ? `<label for="target-program">目标项目</label>
    <select id="target-program" name="programChoice">
      ${option('', '请选择目标项目', selected)}
      ${programs.map(([name]) => option(name, name, selected)).join('')}
      ${option(customProgram, '自定义项目', selected)}
    </select>` : ''}
    <label class="custom-program-field" ${freeInput ? '' : 'hidden'}>${programs.length ? '自定义项目名称' : '目标项目'}
      <input name="customProgram" maxlength="80" autocomplete="off" placeholder="输入项目名称"
        value="${h(builtIn ? '' : project)}" ${freeInput ? '' : 'disabled'}>
    </label>`;
}

export function settingsPage(settings) {
  const id = themeFor(settings);
  const theme = getTheme(settings);
  const selected = targetSchool(settings.target);
  const schools = Object.entries(schoolThemes);
  const chosen = Object.hasOwn(schoolThemes, settings.theme) ? 'school' : settings.theme;
  const choice = themeChoices.some(([key]) => key === chosen) ? chosen : 'auto';
  const personal = customThemeSettings(settings.customTheme);
  return `${title('练习设置')}
  ${sectionNav([['target-school', '院校与项目'], ['page-theme', '页面主题'], ['practice-plan', '每周练习计划']])}
  <form class="settings-layout" data-form="settings">
    <section class="panel form-panel settings-section jump-target" id="target-school" tabindex="-1" aria-labelledby="target-heading">
      <h2 id="target-heading">院校与项目</h2>
      <div data-school-picker>
        <label for="school-target">目标院校</label>
        <div class="school-picker-control">
          <input id="school-target" name="target" role="combobox" aria-autocomplete="list" aria-expanded="false"
            aria-controls="school-options" value="${h(settings.target)}" maxlength="60" autocomplete="off" placeholder="输入学校全称或简称">
          ${button('查看院校', 'toggle-schools', 'button secondary', 'aria-controls="school-browser" aria-expanded="false"')}
        </div>
        <div id="school-browser" class="school-browser" hidden>
          <ul id="school-options" class="school-options" role="listbox" aria-label="内置院校">${schools.map(([key, item]) => `
            <li id="school-${key}" role="option" aria-selected="${selected === key}" data-school-id="${key}" data-search="${h(schoolSearchText(key))}" style="--crest-base:${item.deep}">
              ${schoolCrest(key, item.name, true)}<span>${h(item.name)}</span><span class="school-color" aria-hidden="true" style="--swatch:${item.accent}"></span>
            </li>`).join('')}</ul>
          <p class="small muted" id="school-empty" role="status" hidden>没有匹配的内置院校，可直接使用你输入的学校。</p>
          ${button('输入其他院校', 'other-school', 'text-button')}
        </div>
      </div>
      <div id="target-program-fields" class="target-program-fields" data-original-project="${h(settings.targetProgram)}">${programFields(settings.target || '', settings.targetProgram)}</div>
    </section>

    <section class="panel form-panel settings-section jump-target" id="page-theme" tabindex="-1" aria-labelledby="theme-heading">
      <h2 id="theme-heading">页面主题</h2>
      <fieldset class="theme-choices"><legend>主题来源</legend>
        ${themeChoices.map(([value, label]) => `<label class="theme-choice"><input type="radio" name="themeMode" value="${value}" ${choice === value ? 'checked' : ''}><span>${label}</span></label>`).join('')}
      </fieldset>
      <div class="school-theme-field" ${choice === 'school' ? '' : 'hidden'}>
        <label>院校配色 <select name="schoolTheme">${schools.map(([key, item]) => option(key, item.name, settings.theme)).join('')}</select></label>
      </div>
      <div class="custom-theme-fields" ${choice === 'custom' ? '' : 'hidden'}>
        <label>校训（选填） <input name="motto" maxlength="100" value="${h(personal.motto)}" placeholder="输入想在首页展示的校训"></label>
        <fieldset class="rgb-controls"><legend>主题主色</legend>
          ${rgbChannels.map(([key, label], index) => `<label for="theme-${key}"><span>${label} <output id="value-${key}" for="theme-${key}">${personal.rgb[index]}</output></span>
            <input type="range" id="theme-${key}" name="${key}" min="0" max="255" step="1" value="${personal.rgb[index]}"></label>`).join('')}
        </fieldset>
      </div>
      <div class="theme-current" data-campus-background>
        <span id="theme-crest">${schoolCrest(id, theme.name)}</span>
        <div><p class="overline">主题预览</p><strong id="theme-name">${h(theme.name)}</strong><p id="theme-motto">${h(theme.motto ?? '')}</p></div>
        <output id="theme-rgb" class="theme-color-value" ${choice === 'custom' ? '' : 'hidden'}>${h(theme.detail ?? theme.accent)}</output>
      </div>
      <div class="form-end">
        ${button('撤销修改', 'reset-theme', 'button secondary')}
        <button type="submit" class="button primary">保存设置</button>
      </div>
      <p id="settings-status" class="small" role="status"></p>
    </section>
  </form>
  ${scheduleSettings(settings)}
  ${online ? modelSettings() : ''}`;
}
