export async function openRecorder() {
  if (!globalThis.MediaRecorder || !navigator.mediaDevices?.getUserMedia) {
    throw new Error('当前环境无法录音。请用支持麦克风的浏览器打开本地网页。');
  }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  try {
    const recorder = new MediaRecorder(stream);
    const chunks = [];
    const started = Date.now();
    recorder.addEventListener('dataavailable', event => {
      if (event.data.size) chunks.push(event.data);
    });
    const result = new Promise((resolve, reject) => {
      recorder.addEventListener('stop', () => {
        stream.getTracks().forEach(track => track.stop());
        resolve({ blob: new Blob(chunks, { type: recorder.mimeType }), duration: (Date.now() - started) / 1000 });
      }, { once: true });
      recorder.addEventListener('error', () => {
        stream.getTracks().forEach(track => track.stop());
        reject(new Error('录音设备中断。'));
      }, { once: true });
    });
    result.catch(() => {});
    recorder.start();
    return {
      stop() {
        if (recorder.state !== 'inactive') recorder.stop();
        return result;
      },
      started
    };
  } catch (error) {
    stream.getTracks().forEach(track => track.stop());
    throw error;
  }
}
