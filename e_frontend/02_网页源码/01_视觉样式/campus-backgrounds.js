import { campusPhotoFor } from '../03_服务适配/target-programs.js';
import { schoolThemes, targetSchool, themeFor } from './school-themes.js';

const images = import.meta.glob('./经管院校背景图_自然版/*.webp', { eager: true, query: '?url', import: 'default' });
const photoUrls = Object.fromEntries(Object.entries(images).map(([path, url]) => [path.split('/').at(-1).slice(0, 2), url]));

export function campusBackground(settings) {
  const target = targetSchool(settings.target);
  const theme = themeFor(settings);
  const school = Object.hasOwn(schoolThemes, theme) ? theme : target;
  const photo = campusPhotoFor(school, school === target ? settings.targetProgram : undefined);
  return { photo, url: photoUrls[photo] ?? '' };
}

export function setCampusBackground(element, settings) {
  const { photo, url } = campusBackground(settings);
  if (element.dataset.campusPhoto === photo) return;
  element.dataset.campusPhoto = url ? photo : '';
  if (url) element.style.setProperty('--campus-photo', `url("${url}")`);
  else element.style.removeProperty('--campus-photo');
}
