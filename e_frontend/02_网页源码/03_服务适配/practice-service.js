import { createLocalService } from './local-practice-service.js';
import { httpService } from './http-practice-service.js';
export const online = document.documentElement.hasAttribute('data-de-studio') && !document.documentElement.hasAttribute('data-local-demo') && location.protocol!=='file:' && !new URLSearchParams(location.search).has('demo');
export const practiceService = online ? httpService() : createLocalService();
export { phaseOf } from './practice-record.js';
