import { practiceService as service, phaseOf } from '../03_服务适配/practice-service.js';
import { formatTime } from '../00_页面/page-elements.js';

export function createInterviewFlow(view, recording) {
  const { render, isCurrent, showError } = view;
  const state = { reading: null };
  let speechTimeout;
  let countdown;
  let countdownKey;

  function canPrepare(record) {
    if (!record?.interview || !service.asrAvailable() || !isCurrent(record.id)) return false;
    const phase = phaseOf(record);
    return record.stage === 'awaiting_' + phase && !record.locked[phase] &&
      recording.state.active?.record.id !== record.id;
  }

  function cancelSpeech() {
    if (!state.reading) return;
    state.reading = null;
    clearTimeout(speechTimeout);
    window.speechSynthesis?.cancel();
  }

  function cancelCountdown() {
    clearInterval(countdown);
    countdownKey = null;
  }

  function watchCountdown(record) {
    const phase = phaseOf(record);
    const key = record.id + ':' + phase;
    const deadline = record.interview.thinkingDeadline[phase];
    if (countdownKey === key || deadline === undefined || deadline <= Date.now()) return;
    cancelCountdown();
    countdownKey = key;
    countdown = setInterval(() => {
      if (!canPrepare(service.get(record.id))) { cancelCountdown(); return; }
      const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      const timer = document.querySelector('#thinking-timer');
      if (timer) timer.textContent = formatTime(remaining);
      if (remaining) return;
      cancelCountdown();
      render({ focus: '#stage-title' });
      if (document.visibilityState !== 'hidden' && recording.state.checked) startAnswer(record);
    }, 125);
  }

  async function startThinking(record, { auto = true } = {}) {
    if (!canPrepare(record)) return null;
    cancelSpeech();
    const next = await service.startThinking(record.id, phaseOf(record));
    render({ focus: '#stage-title' });
    if (next.interview.thinkingDeadline[phaseOf(next)] <= Date.now()) {
      if (auto && recording.state.checked && document.visibilityState !== 'hidden') startAnswer(next);
    } else {
      watchCountdown(next);
    }
    return next;
  }

  async function startAnswer(record) {
    if (!canPrepare(record)) return;
    const phase = phaseOf(record);
    const ready = record.interview.thinkingDeadline[phase] === undefined
      ? await startThinking(record, { auto: false }) : record;
    cancelCountdown();
    return recording.beginRecording(ready);
  }

  function readQuestion(record) {
    if (!canPrepare(record) || state.reading) return;
    const phase = phaseOf(record);
    if (record.interview.thinkingDeadline[phase] !== undefined) return;
    if (!window.speechSynthesis || typeof SpeechSynthesisUtterance !== 'function') {
      void startThinking(record).catch(showError);
      return;
    }
    const phrase = phase === 'initial' ? record.question.stem : record.followup;
    const utterance = new SpeechSynthesisUtterance(phrase);
    utterance.lang = record.question.language === 'en' ? 'en-US' : 'zh-CN';
    utterance.rate = .95;
    state.reading = { id: record.id, phase };
    render({ focus: '[data-action="skip-reading"]' });
    const finish = () => {
      if (state.reading?.id !== record.id || state.reading.phase !== phase || !isCurrent(record.id)) return;
      void startThinking(service.get(record.id)).catch(showError);
    };
    utterance.onend = finish;
    utterance.onerror = finish;
    speechTimeout = setTimeout(finish, 55000);
    try {
      window.speechSynthesis.speak(utterance);
    } catch {
      finish();
    }
  }

  function sync(record, { autoRead = false } = {}) {
    if (!canPrepare(record)) return;
    const phase = phaseOf(record);
    if (record.interview.thinkingDeadline[phase] !== undefined) watchCountdown(record);
    else if (phase === 'revision' && autoRead && recording.state.checked) readQuestion(record);
  }

  function stopIfLeaving() {
    if (state.reading && !isCurrent(state.reading.id)) cancelSpeech();
    cancelCountdown();
  }

  function dispose() {
    cancelCountdown();
    cancelSpeech();
  }

  return { state, sync, readQuestion, startThinking, startAnswer, stopIfLeaving, dispose };
}
