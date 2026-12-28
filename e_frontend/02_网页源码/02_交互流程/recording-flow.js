import { practiceService as service, online, phaseOf } from '../03_服务适配/practice-service.js';
import { openRecorder } from '../03_服务适配/browser-recorder.js';
import { formatTime } from '../00_页面/page-elements.js';

export function createRecordingFlow(view, pending) {
  const { render, focusStage, showError, clearError, isCurrent } = view;
  const mic = { checked: false, pending: false, active: null, timer: 0, clips: new Map() };

  async function checkMic() {
    if (mic.pending || !service.asrAvailable()) return;
    mic.pending = true;
    const route = location.hash;
    const checker = document.querySelector('[data-action="check-mic"]');
    if (checker) { checker.disabled = true; checker.textContent = '正在检查…'; }
    try {
      const recorder = await openRecorder();
      await recorder.stop();
      mic.checked = true;
    } catch (error) {
      mic.checked = false;
      if (location.hash === route) showError(error);
    } finally {
      mic.pending = false;
      if (location.hash === route && checker) {
        checker.disabled = false;
        checker.textContent = '检查麦克风';
        document.querySelector('#mic-status').textContent = mic.checked ? '麦克风可用' : '进场前请检查麦克风';
        document.querySelector('#start-practice').disabled = !mic.checked;
        if (mic.checked) checker.closest('form').querySelector('.notice.error')?.remove();
      }
    }
  }

  async function beginRecording(record) {
    if (!service.asrAvailable()) {
      showError(new Error(service.asrMessage()));
      return;
    }
    const phase = phaseOf(record);
    const key = record.id + ':' + phase;
    if (mic.active || pending.has(key) || record.stage !== 'awaiting_' + phase || (record.mode==='mock' && record.locked[phase])) return;
    pending.add(key);
    clearError();
    render();
    try {
      const recorder = await openRecorder();
      if (!isCurrent(record.id)) {
        await recorder.stop();
        return;
      }
      const authoritative = online && record.mode==='mock' ? await service.startAudio(record.id,phase).catch(async e=>{await recorder.stop();throw e}) : null;
      if(authoritative!==null && authoritative <= Date.now()){await recorder.stop();throw new Error('本段时限已到，且没有已上传录音。请结束本轮，重新开始。')}
      const deadline = authoritative ?? (record.mode === 'mock' ? recorder.started + record[phase + 'Seconds'] * 1000 : Infinity);
      mic.clips.delete(key);
      mic.active = { key, record, phase, recorder, deadline };
      if (Number.isFinite(deadline)) {
        mic.timer = setInterval(() => {
          const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
          const timer = document.querySelector('#timer');
          if (timer) timer.textContent = formatTime(remaining);
          if (!remaining) void stopRecording();
        }, 150);
      }
    } catch (error) {
      if (isCurrent(record.id)) showError(error);
    } finally {
      pending.delete(key);
      if (isCurrent(record.id)) render({ focus: mic.active?.key === key ? '[data-action="stop-recording"]' : '#stage-title' });
    }
  }

  async function processAudio(record, phase, clip, retry=false) {
    const key = record.id + ':' + phase;
    if (!service.asrAvailable()) throw new Error(service.asrMessage());
    const result = await service.transcribe({ blob: clip?.blob, language: record.question.language, pid:record.id, phase, token:clip?.token,retry });
    if (result?.demo || !result?.text?.trim()) throw new Error('没有可用的真实转写，未提交作答。');
    if (record.mode === 'mock') {
      const saved = await service.submit(record.id, phase, { ...result, input: 'voice', duration: result.duration ?? clip?.duration });
      mic.clips.delete(key);
      return saved;
    }
    const text = service.get(record.id).drafts[phase];
    service.draft(record.id, phase, [text, result.text].filter(Boolean).join('\n').slice(0, 8000));
    mic.clips.set(key, { duration: result.duration ?? clip?.duration, demo: result.demo, transcribed: true });
  }

  async function stopRecording(cancelled = false) {
    if (!mic.active) return;
    const { key, record, phase, recorder, deadline } = mic.active;
    mic.active = null;
    clearInterval(mic.timer);
    if (record.mode === 'mock') {
      const duration = (Math.min(deadline, Date.now()) - recorder.started) / 1000;
      service.lock(record.id, phase, duration);
    }
    pending.add(key);
    if (isCurrent(record.id)) render();
    try {
      const clip = await recorder.stop();
      if (cancelled && record.mode !== 'mock') return;
      clip.token ??= crypto.randomUUID().replaceAll('-','');
      mic.clips.set(key, clip);
      await processAudio(record, phase, clip);
    } catch (error) {
      if (isCurrent(record.id)) showError(error);
    } finally {
      pending.delete(key);
      if (isCurrent(record.id)) focusStage();
    }
  }

  async function retryAudio(record) {
    const phase = phaseOf(record);
    const key = record.id + ':' + phase;
    const clip = mic.clips.get(key);
    if ((!clip && (!online || !record.clips?.[phase])) || pending.has(key)) return;
    clearError();
    pending.add(key);
    render();
    try {
      await processAudio(record, phase, clip, true);
    } catch (error) {
      if (isCurrent(record.id)) showError(error);
    } finally {
      pending.delete(key);
      if (isCurrent(record.id)) focusStage();
    }
  }

  function stopIfLeaving() {
    if (mic.active && !isCurrent(mic.active.record.id)) void stopRecording(true);
  }

  function dispose() {
    if (!mic.active) return;
    const { record, phase, recorder, deadline } = mic.active;
    clearInterval(mic.timer);
    mic.active = null;
    void recorder.stop().catch(() => {});
    if (record.mode === 'mock') {
      service.lock(record.id, phase, (Math.min(deadline, Date.now()) - recorder.started) / 1000);
    }
  }

  return { state: mic, checkMic, beginRecording, stopRecording, retryAudio, stopIfLeaving, dispose };
}
