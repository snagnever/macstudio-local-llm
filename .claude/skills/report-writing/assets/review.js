{
  // One part of the review at a time. A link to a point or to a place opens the part that has it.
  const panes = [...document.querySelectorAll('.rv-pane')], tabs = [...document.querySelectorAll('.rv-bar a')];
  const show = () => {
    const target = document.getElementById(location.hash.slice(1)), pane = target?.closest('.rv-pane') || panes[0];
    panes.forEach(p => p.classList.toggle('on', p === pane));
    tabs.forEach(a => a.hash === '#' + pane.id ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
    if (target && target !== pane) target.scrollIntoView(); else scrollTo(0, 0);
  };
  addEventListener('hashchange', show);
  show();
  // The opinion is Markdown. Without the library it stays as text.
  for (const box of document.querySelectorAll('.rv-md')) {
    if (!window.marked || !window.DOMPurify) break;
    box.innerHTML = DOMPurify.sanitize(marked.parse(box.textContent));
    box.classList.add('done');
  }
}
