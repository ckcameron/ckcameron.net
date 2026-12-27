/* No tracking, remote JS, cookies or external embeds. Menus support mouse, keyboard and touch. */
const nav = document.querySelector('.nav');
const toggle = document.querySelector('.mobile-toggle');
const dropdowns = Array.from(document.querySelectorAll('.nav-item button.nav-main'));
document.documentElement.classList.add('nav-ready');
const desktopRail = matchMedia('(min-width:1024px) and (hover:hover)');
function closeMenus(except) {
  for (const button of dropdowns) if (button !== except) {
    button.parentElement.classList.remove('open');
    button.setAttribute('aria-expanded', 'false');
  }
}
toggle?.addEventListener('click', () => {
  const open = nav.classList.toggle('open');
  toggle.setAttribute('aria-expanded', String(open));
  if (!open) closeMenus();
});
for (const button of dropdowns) {
  const item = button.parentElement;
  button.addEventListener('click', event => {
    const open = (event.detail > 0 && desktopRail.matches) || !item.classList.contains('open');
    closeMenus(button);
    item.classList.toggle('open', open);
    button.setAttribute('aria-expanded', String(open));
  });
  item.addEventListener('pointerenter', event => {
    if (event.pointerType === 'mouse' && desktopRail.matches) {
      closeMenus(button);
      item.classList.add('open');
      button.setAttribute('aria-expanded', 'true');
    }
  });
  item.addEventListener('focusout', event => {
    if (!item.contains(event.relatedTarget) && !item.matches(':hover')) {
      item.classList.remove('open');
      button.setAttribute('aria-expanded', 'false');
    }
  });
  item.addEventListener('pointerleave', event => {
    if (event.pointerType === 'mouse' && !item.contains(document.activeElement)) {
      item.classList.remove('open');
      button.setAttribute('aria-expanded', 'false');
    }
  });
}
document.addEventListener('click', event => { if (!event.target.closest('.nav-item')) closeMenus(); });
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    const active = document.activeElement?.closest('.nav-item')?.querySelector('button');
    closeMenus();
    if (active) active.focus();
  }
});
const filter = document.querySelector('#feed-filter');
filter?.addEventListener('change', () => {
  let count = 0;
  document.querySelectorAll('.feed-row[data-source]').forEach(row => {
    const show = filter.value === 'all' || row.dataset.source === filter.value;
    row.hidden = !show;
    row.classList.toggle('hidden', !show);
    if (show) count++;
  });
  document.querySelector('#feed-empty').classList.toggle('hidden', count !== 0);
  document.querySelector('#feed-count').textContent = count + ' updates shown';
});
for (const link of document.querySelectorAll('.interest-link')) {
  link.addEventListener('click', event => {
    if (!matchMedia('(hover:none)').matches || link.classList.contains('is-open')) return;
    event.preventDefault();
    document.querySelectorAll('.interest-link.is-open').forEach(x => x.classList.remove('is-open'));
    link.classList.add('is-open');
  });
}
