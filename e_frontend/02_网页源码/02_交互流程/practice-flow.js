import { completedQuestionIds } from '../03_服务适配/question-progress.js';
import { attachReviewAttempt, removeQuestionReviews, removeReview, reviewDate, reviewKey, reviewQueue, reviewToday, reviewTrack, scheduleReview } from '../03_服务适配/review-routine.js';
import { alternate, preferred, remember, onSetupInput, onSetupChange } from '../00_页面/interview-track.js';
import { practiceService as service, online, phaseOf } from '../03_服务适配/practice-service.js';

export function bindPracticeFlow(app, view, recording, interview, pending) {
  const { current, navigate, render, focusStage, showError, clearError, isCurrent } = view;
  const { state: mic, checkMic, beginRecording, stopRecording, retryAudio } = recording;
  const filters = { subjectId: '', chapterId: '', language: '', type: '', topic: '', detailsOpen: false, failOnce: false, questionCount: 1, initialThinking: 30, revisionThinking: 15, initialSeconds: 90, revisionSeconds: 60 };
  const inputs = new Map();
  const bankFilters = { subjectId: '', type: '' };

  function currentRecord() {
    return service.get(current()[1]);
  }

  async function start(options) {
    const record = await service.create(options);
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
    let keepForm = false;
    try {
      const submission = service.submit(record.id, phase, answer);
      if (online || service.get(record.id)?.stage.endsWith('_running')) render({ focus: '#stage-title' });
      await submission;
      mic.clips.delete(key);
    } catch (error) {
      if (isCurrent(record.id)) {
        keepForm = form.isConnected;
        if (keepForm) {
          form.querySelector('#draft-status').textContent = '提交失败。当前作答仍在输入框中，可重新提交。';
          form.querySelector('#draft-status').classList.add('draft-error');
        } else showError(error);
      }
    } finally {
      pending.delete(key);
      if (!keepForm && isCurrent(record.id)) focusStage();
    }
  }

  async function runGeneration(record, retry = false) {
    if (!online && record.mode === 'mock') return;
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

  app.addEventListener('submit', async event => {
    const form = event.target;
    if (form.dataset.form === 'review-schedule') {
      event.preventDefault();
      const status = form.parentElement.querySelector('[data-schedule-status]');
      try {
        const { question, track, source } = form.dataset;
        scheduleReview(question, track, source, form.elements.due.value);
        if (service.getMastered().has(question)) service.setMastered(question, false);
        if (current()[0] === 'review' && !current()[1]) render({ focus: 'h1' });
        else {
          const mastery = app.querySelector('[data-action="toggle-mastery"]');
          if (mastery) {
            mastery.textContent = '掌握';
            mastery.setAttribute('aria-pressed', 'false');
          }
          form.parentElement.querySelector('summary').textContent = '调整重练日期 · ' + form.elements.due.value;
          status.textContent = '已保存重练安排。';
        }
      } catch (error) {
        status.textContent = error.message;
      }
      return;
    }
    if (!['answer', 'choose'].includes(form.dataset.form)) return;
    event.preventDefault();
    if (form.dataset.form === 'answer') { void submitAnswer(currentRecord(), form); return; }
    const values = Object.fromEntries(new FormData(form));
    try {
      const mode = form.dataset.mode;
      if (mode === 'mock' && (!mic.checked || !service.asrAvailable())) return;
      const options = mode === 'topic' ? { subjectId: filters.subjectId, chapterId: filters.chapterId, language: filters.language, type: filters.type, topic: filters.topic } :
        mode === 'mock' ? {
          initialSeconds: Number(values.initialSeconds), revisionSeconds: Number(values.revisionSeconds),
          initialThinking: Number(values.initialThinking), revisionThinking: Number(values.revisionThinking)
        } : {};
      const submit = form.querySelector('button[type="submit"], #start-practice');
      submit.disabled = true;
      try {
        await start({ ...options, mode, interview_track: values.interview_track || preferred(),
          questionId: mode === 'mock' ? current()[2] : mode === 'random' ? values.demo_question || undefined : undefined,
          questionCount: values.demo_question ? 1 : Number(values.questionCount ?? 1), failOnce: values.failOnce === 'on' });
        filters.failOnce = false;
      } catch (error) {
        submit.disabled = false;
        throw error;
      }
    } catch (error) {
      showError(error);
    }
  });

  app.addEventListener('input', event => {
    const field = event.target;
    onSetupInput(field);
    if (field.id !== 'answer-text') return;
    const record = currentRecord();
    try {
      service.draft(record.id, phaseOf(record), field.value);
      const status = field.form.querySelector('#draft-status');
      status.textContent = '草稿已保存，刷新当前标签页可恢复';
      status.classList.remove('draft-error');
    } catch {
      const status = field.form.querySelector('#draft-status');
      status.textContent = '当前草稿未能保存，请保留答案后再离开。';
      status.classList.add('draft-error');
    }
    field.form.querySelector('button[type="submit"]').disabled = !field.value.trim();
  });

  app.addEventListener('change', event => {
    const field = event.target;
    if (field.hasAttribute('data-bank-filter')) {
      bankFilters[field.name] = field.value;
      render({ focus: `[data-bank-filter][name="${field.name}"]` });
      return;
    }
    onSetupChange(field);
    if (field.form?.dataset.form !== 'choose' || !(field.name in filters)) return;
    filters[field.name] = field.type === 'checkbox' ? field.checked : field.value;
    if (field.form.dataset.mode !== 'topic' || field.type === 'checkbox' || field.name === 'questionCount') return;
    if (field.name === 'chapterId') filters.topic = '';
    filters.detailsOpen = field.form.querySelector('.topic-filters').open;
    render({ focus: `[name="${field.name}"]` });
  });

  app.addEventListener('click', async event => {
    const control = event.target.closest('[data-action]');
    if (!control) return;
    const { action, id } = control.dataset;
    const record = currentRecord();
    try {
      switch (action) {
        case 'select-subject':
          filters.detailsOpen = control.form.querySelector('.topic-filters').open;
          filters.subjectId = id;
          filters.chapterId = '';
          filters.topic = '';
          render({ focus: '[data-action="select-subject"][aria-pressed="true"]' });
          break;
        case 'choose-mode':
          control.focus({ preventScroll: true });
          document.querySelector('#mode-dialog')?.showModal();
          break;
        case 'next': control.disabled = true; await start({ mode: 'random', interview_track: record.interviewTrack || preferred(), excludeId: record.question.question_id }); break;
        case 'repeat-other-track': {
          if (!record || !['academic','professional'].includes(record.interviewTrack)) break;
          const track = alternate(record.interviewTrack);
          control.disabled = true;
          await start({mode: 'random', questionId: record.question.question_id, interview_track: track, questionCount: 1});
          break;
        }
        case 'repeat':
          if (record.mode === 'mock') {
            remember(record.interviewTrack);
            navigate('choose/mock/' + record.question.question_id);
          } else {
            control.disabled = true;
            await start({ mode: record.mode, interview_track: record.interviewTrack || preferred(), questionId: record.question.question_id });
          }
          break;
        case 'toggle-mastery': {
          const mastered = !service.getMastered().has(id);
          if (mastered) removeQuestionReviews(id);
          service.setMastered(id, mastered);
          render({ focus: `[data-action="toggle-mastery"][data-id="${CSS.escape(id)}"]` });
          break;
        }
        case 'toggle-bank-review': {
          if (reviewQueue().some(entry => entry.questionId === id)) removeQuestionReviews(id);
          else {
            const source = service.list().find(item => item.stage === 'complete' && item.question.question_id === id);
            const today = reviewToday(service.getSettings().schedule?.zone);
            scheduleReview(id, source?.interviewTrack, source?.id, reviewDate(today, 1));
            if (service.getMastered().has(id)) service.setMastered(id, false);
          }
          render({ focus: `[data-action="toggle-bank-review"][data-id="${CSS.escape(id)}"]` });
          break;
        }
        case 'review-date': {
          control.form.elements.due.value = control.dataset.date;
          break;
        }
        case 'queue-remove':
          removeReview(id);
          render({ focus: 'h1' });
          break;
        case 'queued-repeat': {
          const entry = reviewQueue().find(item => reviewKey(item.questionId, item.track) === id);
          if (!entry) break;
          const existing = entry.attemptId && service.get(entry.attemptId);
          if (existing && existing.stage !== 'abandoned') {
            navigate('session/' + existing.id);
            break;
          }
          const track = entry.track ?? reviewTrack(control.closest('.review-queue-card')?.querySelector('[data-legacy-track]')?.value);
          if (!track) {
            control.closest('.review-queue-card')?.querySelector('[data-legacy-track]')?.focus();
            throw new Error('这条旧记录没有面试方向，请先选择本次重练的方向。');
          }
          control.disabled = true;
          const attempt = await service.create({ mode: 'topic', questionId: entry.questionId, interview_track: track, questionCount: 1 });
          attachReviewAttempt(entry, attempt);
          navigate('session/' + attempt.id);
          break;
        }
        case 'task-new': {
          const seen = completedQuestionIds(service.list());
          const mastered = service.getMastered();
          const candidates = service.listQuestions().filter(question => !seen.has(question.question_id) && !mastered.has(question.question_id));
          if (!candidates.length) break;
          control.disabled = true;
          await start({ mode: 'random', questionId: candidates[Math.floor(Math.random() * candidates.length)].question_id,
            interview_track: preferred(), questionCount: 1 });
          break;
        }
        case 'next-in-group': {
          control.disabled = true;
          const next = await service.nextInGroup(id);
          navigate(next ? 'session/' + next.id : 'group-review/' + id);
          break;
        }
        case 'end-group': {
          control.disabled = true;
          const from=location.hash;await service.endGroup(id);if(location.hash!==from)break;
          if (current()[0] === 'group-review') render({ focus: 'h1' });
          else navigate('group-review/' + id);
          break; }
        case 'check-mic': void checkMic(); break;
        case 'input-text':
        case 'input-voice': {
          if (action === 'input-voice' && !service.asrAvailable()) break;
          inputs.set(record.id + ':' + phaseOf(record), action.slice(6));
          render({ focus: `[data-action="${action}"]` });
          break;
        }
        case 'read-question': interview.readQuestion(record); break;
        case 'skip-reading': await interview.startThinking(record); break;
        case 'start-interview-answer': void interview.startAnswer(record); break;
        case 'record': void beginRecording(record); break;
        case 'stop-recording': void stopRecording(); break;
        case 'cancel-recording': void stopRecording(true); break;
        case 'retry-audio':
          if(online && record.mode==='mock' && !service.audioMayResume(record.id,phaseOf(record))){
            if(!window.confirm('这段录音来自先前的配置。是否按当前页面显示的模型服务重新提交转写文字？'))break;
            service.approveAudio(record.id,phaseOf(record));
          }
          void retryAudio(record);break;
        case 'retry':
          if(online && service.coachProvider().mode==='compatible' && !window.confirm('将已保存的本段作答再次发送到当前显示的模型服务，可能产生费用。确认重发？'))break;
          void runGeneration(record,true);break;
        case 'end-practice':
          if(!window.confirm('结束本次练习？已提交的作答记录将保留，不会重新发送。'))break;
          control.disabled=true;
          if(record.groupId)await service.endGroup(record.groupId);else await service.abandon(record.id);
          navigate('settings');break;
        case 'abandon':
          await service.abandon(record.id);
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

  return { filters, bankFilters, inputs, currentRecord, runGeneration };
}
