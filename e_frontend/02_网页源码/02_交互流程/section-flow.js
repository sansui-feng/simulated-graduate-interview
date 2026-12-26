export function bindSectionFlow(app) {
  let frame;
  const sectionFor = button => document.getElementById(button.dataset.sectionJump);

  function select(button) {
    const current = button?.closest('nav').querySelector('[aria-current="location"]');
    if (!button || current === button) return;
    current?.removeAttribute('aria-current');
    button.setAttribute('aria-current', 'location');
  }

  function sync() {
    const nav = app.querySelector('.section-nav');
    if (!nav) return;
    const buttons = [...nav.querySelectorAll('[data-section-jump]')].filter(button => !button.hidden && !sectionFor(button)?.hidden);
    if (!buttons.length) return;
    const line = Math.min(innerHeight - 1, Math.max(90, nav.getBoundingClientRect().bottom + 28));
    let current = buttons[0];
    let top = -Infinity;
    for (const button of buttons) {
      const section = sectionFor(button);
      if (!section) continue;
      const rect = section.getBoundingClientRect();
      if (rect.top > line || rect.top < top) continue;
      if (rect.top === top && !section.contains(document.activeElement) && !button.hasAttribute('aria-current')) continue;
      current = button;
      top = rect.top;
    }
    select(current);
  }

  function refresh() {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(sync);
  }

  app.addEventListener('click', event => {
    const jump = event.target.closest('[data-section-jump]');
    if (!jump || jump.hidden) return;
    const section = sectionFor(jump);
    if (!section || section.hidden) return;
    if (section instanceof HTMLDetailsElement) section.open = true;
    select(jump);
    section.focus({ preventScroll: true });
    const behavior = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';
    section.scrollIntoView({ block: 'start', behavior });
  });

  app.addEventListener('toggle', refresh, true);
  window.addEventListener('scroll', refresh, { passive: true });
  window.addEventListener('resize', refresh, { passive: true });
  return { refresh };
}
