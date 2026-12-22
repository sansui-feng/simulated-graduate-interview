import { button, h } from './page-elements.js';

export function cameraPanel(camera) {
  return `<section class="camera-panel" aria-label="摄像头预览">
    ${camera.active ? '<video data-camera-preview autoplay muted playsinline aria-label="本机镜像预览"></video>' : ''}
    <div class="camera-controls">
      ${button(camera.active ? '关闭摄像头' : camera.pending ? '正在开启摄像头…' : '开启摄像头',
        'toggle-camera', 'button secondary', camera.pending ? 'disabled' : `aria-pressed="${camera.active}"`)}
      <p class="small muted">仅本机预览</p>
    </div>
    ${camera.error ? `<p class="small camera-error" role="alert">${h(camera.error)}</p>` : ''}
  </section>`;
}
