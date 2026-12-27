import { setCampusBackground } from '../01_视觉样式/campus-backgrounds.js';
import { customProgram, programFields, rgbChannels } from '../00_页面/settings-page.js';
import { schoolCrest } from '../00_页面/school-identity.js';
import { applyTheme, getTheme, schoolThemes, targetSchool, themeFor } from '../01_视觉样式/school-themes.js';
import { practiceService as service } from '../03_服务适配/practice-service.js';

function formSettings(form) {
  const fields = form.elements;
  const target = fields.target.value.trim();
  const school = targetSchool(target);
  return {
    target: schoolThemes[school]?.name ?? target,
    targetProgram: target ? (fields.programChoice && fields.programChoice.value !== customProgram
      ? fields.programChoice.value : fields.customProgram?.value.trim() ?? '') : '',
    theme: fields.themeMode.value === 'school' ? fields.schoolTheme.value : fields.themeMode.value,
    customTheme: {
      motto: fields.motto.value.trim(),
      rgb: rgbChannels.map(([key]) => Number(fields[key].value))
    }
  };
}

function preview(form) {
  const settings = formSettings(form);
  const theme = getTheme(settings);
  const id = themeFor(settings);
  applyTheme(settings);
  setCampusBackground(form.querySelector('.theme-current'), settings);
  form.querySelector('.school-theme-field').hidden = form.elements.themeMode.value !== 'school';
  form.querySelector('.custom-theme-fields').hidden = id !== 'custom';
  form.querySelector('#theme-name').textContent = theme.name;
  form.querySelector('#theme-motto').textContent = theme.motto ? (theme.mottoLabel ?? '校训') + ' · ' + theme.motto : '';
  const crest = form.querySelector('#theme-crest');
  if (crest.dataset.school !== id) {
    crest.dataset.school = id;
    crest.innerHTML = schoolCrest(id, theme.name);
  }
  const color = form.querySelector('#theme-rgb');
  color.hidden = id !== 'custom';
  color.value = theme.detail ?? theme.accent;
  rgbChannels.forEach(([key], index) => { form.querySelector('#value-' + key).value = settings.customTheme.rgb[index]; });
  const school = targetSchool(settings.target);
  form.querySelectorAll('[data-school-id]').forEach(option => {
    option.setAttribute('aria-selected', String(option.dataset.schoolId === school));
  });
}

function targetKey(target) {
  const school = targetSchool(target);
  return school === 'neutral' ? 'custom:' + target.trim() : school;
}

function updateProgramFields(form, project = '', force = false) {
  const field = form.querySelector('#target-program-fields');
  const target = form.elements.target.value;
  const key = targetKey(target);
  if (!force && field.dataset.targetKey === key) return;
  field.dataset.targetKey = key;
  field.innerHTML = programFields(target, project);
}

function setActive(picker, option) {
  const field = picker.querySelector('input');
  picker.querySelector('.school-active')?.classList.remove('school-active');
  if (!option) {
    field.removeAttribute('aria-activedescendant');
    return;
  }
  option.classList.add('school-active');
  field.setAttribute('aria-activedescendant', option.id);
  option.scrollIntoView({ block: 'nearest' });
}

function showSchools(picker, open, query = '') {
  picker.querySelector('input').setAttribute('aria-expanded', String(open));
  picker.querySelector('[data-action="toggle-schools"]').setAttribute('aria-expanded', String(open));
  picker.querySelector('#school-browser').hidden = !open;
  setActive(picker, null);
  if (!open) return;
  const options = [...picker.querySelectorAll('[data-school-id]')];
  const search = query.trim().toLowerCase();
  for (const option of options) option.hidden = !option.dataset.search.includes(search);
  picker.querySelector('#school-empty').hidden = options.some(option => !option.hidden);
}

function chooseSchool(picker, option) {
  const field = picker.querySelector('input');
  const school = schoolThemes[option.dataset.schoolId];
  if (!school) return;
  const program = field.form.querySelector('#target-program-fields');
  program.dataset.targetKey ??= targetKey(field.value);
  field.value = school.name;
  field.focus();
  showSchools(picker, false);
  updateProgramFields(field.form);
  preview(field.form);
  field.form.querySelector('#settings-status').textContent = '已选择' + school.name + '，可继续选择目标项目。';
}

export function bindSettingsFlow(app) {
  let savedSettings = null;
  const setStatus = (form, message = '') => { form.querySelector('#settings-status').textContent = message; };
  function updatePreview(field) {
    preview(field.form);
    setStatus(field.form);
  }

  function rememberTarget(field) {
    const program = field.form.querySelector('#target-program-fields');
    if (!program.hasAttribute('data-target-key')) program.dataset.targetKey = targetKey(field.defaultValue);
  }

  app.addEventListener('input', event => {
    const field = event.target;
    if (field.form?.dataset.form !== 'settings') return;
    if (field.name === 'target') {
      rememberTarget(field);
      showSchools(field.closest('[data-school-picker]'), true, field.value);
      updateProgramFields(field.form);
    }
    updatePreview(field);
  });

  app.addEventListener('change', event => {
    const field = event.target;
    if (field.form?.dataset.form !== 'settings' || field.name === 'target') return;
    if (field.name === 'programChoice') {
      const custom = field.form.elements.customProgram;
      const visible = field.value === customProgram;
      custom.disabled = !visible;
      custom.closest('label').hidden = !visible;
      if (visible) custom.focus();
    }
    updatePreview(field);
  });

  app.addEventListener('keydown', event => {
    const field = event.target;
    if (field.name !== 'target' || field.form?.dataset.form !== 'settings' || event.isComposing) return;
    const picker = field.closest('[data-school-picker]');
    const open = field.getAttribute('aria-expanded') === 'true';
    if (event.key === 'Escape' && open) {
      event.preventDefault();
      showSchools(picker, false);
    } else if (event.key === 'Enter' && open) {
      event.preventDefault();
      const active = picker.querySelector('.school-active');
      if (active) chooseSchool(picker, active);
      else showSchools(picker, false);
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!open) showSchools(picker, true);
      const options = [...picker.querySelectorAll('[data-school-id]:not([hidden])')];
      const index = options.indexOf(picker.querySelector('.school-active'));
      const delta = event.key === 'ArrowDown' ? 1 : -1;
      const next = index < 0 && delta < 0 ? options.length - 1 : Math.min(options.length - 1, Math.max(0, index + delta));
      setActive(picker, options[next]);
    }
  });

  app.addEventListener('mousedown', event => {
    if (event.button === 0 && event.target.closest('[data-school-id]')) event.preventDefault();
  });

  app.addEventListener('focusout', event => {
    const picker = event.target.closest('[data-school-picker]');
    if (picker && event.relatedTarget && !picker.contains(event.relatedTarget)) showSchools(picker, false);
  });

  app.addEventListener('click', event => {
    const picker = app.querySelector('[data-school-picker]');
    if (!picker) return;
    const field = picker.querySelector('input');
    if (!picker.contains(event.target)) showSchools(picker, false);
    const option = event.target.closest('[data-school-id]');
    if (option) {
      chooseSchool(picker, option);
      return;
    }
    const action = event.target.closest('[data-action]')?.dataset.action;
    if (action === 'toggle-schools') {
      field.focus();
      showSchools(picker, field.getAttribute('aria-expanded') === 'false');
    } else if (action === 'other-school') {
      rememberTarget(field);
      field.value = '';
      updateProgramFields(field.form);
      field.focus();
      showSchools(picker, false);
      updatePreview(field);
    } else if (action === 'reset-theme') {
      field.form.reset();
      let project = field.form.querySelector('#target-program-fields').dataset.originalProject;
      if (savedSettings?.form === field.form) {
        const { target, targetProgram, themeMode, schoolTheme, motto, rgb } = savedSettings;
        project = targetProgram;
        const fields = field.form.elements;
        fields.target.value = target;
        fields.themeMode.value = themeMode;
        fields.schoolTheme.value = schoolTheme;
        fields.motto.value = motto;
        rgbChannels.forEach(([key], index) => { fields[key].value = rgb[index]; });
      }
      updateProgramFields(field.form, project, true);
      preview(field.form);
      setStatus(field.form, '已恢复上次保存的设置。');
    }
  });

  app.addEventListener('submit', event => {
    const form = event.target;
    if (form.dataset.form !== 'settings') return;
    event.preventDefault();
    const settings = formSettings(form);
    try {
      service.saveSettings(settings);
      form.elements.target.value = settings.target;
      form.elements.motto.value = settings.customTheme.motto;
      savedSettings = { form, target: settings.target, targetProgram: settings.targetProgram, themeMode: form.elements.themeMode.value,
        schoolTheme: form.elements.schoolTheme.value, ...settings.customTheme };
      preview(form);
      setStatus(form, '练习设置已保存。');
    } catch {
      setStatus(form, '浏览器存储不可用，设置未保存。');
    }
  });
}
