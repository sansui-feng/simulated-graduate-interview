export function bindCameraFlow(app, { render, inScope }) {
  const state = { active: false, pending: false, error: '' };
  let stream = null;
  let request = 0;

  function stop() {
    request++;
    const previous = stream;
    stream = null;
    state.active = false;
    state.pending = false;
    state.error = '';
    previous?.getTracks().forEach(track => track.stop());
  }

  function stopIfLeaving() {
    if (!inScope() && (stream || state.pending || state.error)) stop();
  }

  function attach() {
    const video = app.querySelector('[data-camera-preview]');
    if (!video || !stream) return;
    video.muted = true;
    video.srcObject = stream;
    video.play().catch(() => {});
  }

  async function toggle() {
    if (!inScope() || state.pending) return;
    if (stream) {
      stop();
      render({ focus: '[data-action="toggle-camera"]' });
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      state.error = '当前浏览器环境无法使用摄像头。';
      render({ focus: '[data-action="toggle-camera"]' });
      return;
    }
    const attempt = ++request;
    state.pending = true;
    state.error = '';
    render();
    try {
      const opened = await navigator.mediaDevices.getUserMedia({
        audio: false, video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 360 } }
      });
      if (attempt !== request || !inScope()) {
        opened.getTracks().forEach(track => track.stop());
        return;
      }
      stream = opened;
      state.active = true;
      for (const track of stream.getVideoTracks()) {
        track.addEventListener('ended', () => {
          if (stream !== opened) return;
          stop();
          state.error = '摄像头已断开，可以重新开启。';
          if (inScope()) render({ focus: '[data-action="toggle-camera"]' });
        }, { once: true });
      }
    } catch (error) {
      if (attempt !== request || !inScope()) return;
      state.error = error.name === 'NotAllowedError' ? '摄像头权限未开启，你可以继续语音面试。' :
        error.name === 'NotFoundError' ? '没有找到摄像头，你可以继续语音面试。' :
          '摄像头当前无法打开，你可以继续语音面试。';
    } finally {
      if (attempt === request && inScope()) {
        state.pending = false;
        render({ focus: '[data-action="toggle-camera"]' });
      }
    }
  }

  app.addEventListener('click', event => {
    if (event.target.closest('[data-action="toggle-camera"]')) void toggle();
  });
  window.addEventListener('pagehide', stop);
  return { state, attach, stopIfLeaving };
}
