import { practiceService as service, phaseOf } from '../03_服务适配/practice-service.js';

export function bindPracticeFlow(app, view, recording, pending) {
  const { current, navigate, render, focusStage, showError, clearError, isCurrent } = view;
  const { state: mic, checkMic, beginRecording, stopRecording, retryAudio } = recording;
  const filters = { language: '', type: '', topic: '', initialSeconds: 90, revisionSeconds: 60 };
  const inputs = new Map();

  function currentRecord() {
    return service.get(current()[1]);
  }

  function start(options) {
    const record = service.create(options);
    navigate('session/' + record.id);
  }

  async function submitAnswer(record, form) {
    const phase = phaseOf(record);
    const key = record.id + ':' + phase;
    if (pending.has(key)) return;
    const text = new FormData(form).get('answer').trim();
    if (!text) return;
    const clip = mic.clips.get(key);
    const answer = clip?.transcribed ? { text, input: 'voice', duration: clip.duration, demo: clip.demo } : { text, input: 'text' };
    pending.add(key);
    clearError();
    try {
      const submission = service.submit(record.id, phase, answer);
      render({ focus: '#stage-title' });
      await submission;
      mic.clips.delete(key);
    } catch (error) {
      if (isCurrent(record.id)) showError(error);
    } finally {
      pending.delete(key);
      if (isCurrent(record.id)) focusStage();
    }
  }

  async function runGeneration(record, retry = false) {
    const key = record.id + ':' + phaseOf(record);
    if (pending.has(key)) return;
    pending.add(key);
    clearError();
    try {
      const operation = retry ? service.retry(record.id) : service.resume(record.id);
      render({ focus: '#stage-title' });
      await operation;
    } catch (error) {
      if (isCurrent(record.id)) showError(error);
    } finally {
      pending.delete(key);
      if (isCurrent(record.id)) focusStage();
    }
  }

  app.addEventListener('submit', event => {
    const form = event.target;
    event.preventDefault();
    if (form.dataset.form === 'answer') { void submitAnswer(currentRecord(), form); return; }
    const values = Object.fromEntries(new FormData(form));
    try {
      if (form.dataset.form === 'settings') {
        service.saveSettings({ ...values, target: values.target.trim(), rhythm: values.rhythm.trim(), weekly: Number(values.weekly) });
        navigate('');
      } else if (form.dataset.form === 'choose') {
        const mode = form.dataset.mode;
        if (mode === 'mock' && !mic.checked) return;
        const options = mode === 'topic' ? { language: values.language, type: values.type, topic: values.topic } :
          mode === 'mock' ? { initialSeconds: Number(values.initialSeconds), revisionSeconds: Number(values.revisionSeconds) } : {};
        const submit = form.querySelector('button[type="submit"], #start-practice');
        submit.disabled = true;
        try {
          start({ ...options, mode, questionId: mode === 'mock' ? current()[2] : undefined, failOnce: values.failOnce === 'on' });
        } catch (error) {
          submit.disabled = false;
          throw error;
        }
      }
    } catch (error) {
      showError(error);
    }
  });

  app.addEventListener('input', event => {
    const field = event.target;
    if (field.id !== 'answer-text') return;
    const record = currentRecord();
    try {
      service.draft(record.id, phaseOf(record), field.value);
      field.form.querySelector('#draft-status').textContent = '草稿已保存在本浏览器';
      field.form.querySelector('button').disabled = !field.value.trim();
    } catch {
      field.form.querySelector('#draft-status').textContent = '浏览器存储不可用，草稿未保存';
    }
  });

  app.addEventListener('change', event => {
    const field = event.target;
    if (field.form?.dataset.form !== 'choose' || !(field.name in filters)) return;
    filters[field.name] = field.value;
    if (field.form.dataset.mode !== 'topic') return;
    const count = service.countQuestions(filters);
    document.querySelector('#filter-result').textContent = count ? `找到 ${count} 道题目` : '没有符合条件的题目，请调整筛选。';
    document.querySelector('#start-practice').disabled = !count;
  });

  app.addEventListener('click', event => {
    const control = event.target.closest('[data-action]');
    if (!control) return;
    const { action, id } = control.dataset;
    const record = currentRecord();
    try {
      switch (action) {
        case 'random': control.disabled = true; start({ mode: 'random' }); break;
        case 'next': control.disabled = true; start({ mode: 'random', excludeId: record.question.question_id }); break;
        case 'repeat':
          if (record.mode === 'mock') {
            navigate('choose/mock/' + record.question.question_id);
          } else {
            control.disabled = true;
            start({ mode: record.mode, questionId: record.question.question_id });
          }
          break;
        case 'saved-repeat': control.disabled = true; start({ mode: 'topic', questionId: id }); break;
        case 'saved-remove':
        case 'save-review': {
          const saved = service.toggleReview(id ?? record.question.question_id);
          if (id) render({ focus: '.tabs [aria-current]' });
          else {
            const selected = saved.includes(record.question.question_id);
            control.setAttribute('aria-pressed', selected);
            control.textContent = selected ? '已加入待重练' : '加入待重练';
          }
          break;
        }
        case 'check-mic': void checkMic(); break;
        case 'input-text':
        case 'input-voice': {
          inputs.set(record.id + ':' + phaseOf(record), action.slice(6));
          render({ focus: `[data-action="${action}"]` });
          break;
        }
        case 'record': void beginRecording(record); break;
        case 'stop-recording': void stopRecording(); break;
        case 'cancel-recording': void stopRecording(true); break;
        case 'retry-audio': void retryAudio(record); break;
        case 'retry': void runGeneration(record, true); break;
        case 'abandon':
          service.abandon(record.id);
          navigate('choose/mock/' + record.question.question_id);
          break;
        case 'close-material': {
          const details = control.closest('details');
          details.open = false;
          details.querySelector('summary').focus();
          break;
        }
        case 'to-answer': document.querySelector('#answer').focus(); break;
        case 'to-question': document.querySelector('#question').focus(); break;
      }
    } catch (error) {
      control.disabled = false;
      showError(error);
    }
  });

  return { filters, inputs, currentRecord, runGeneration };
}
