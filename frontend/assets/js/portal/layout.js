/* LC.layout.mount(): renders the shared portal chrome (top bar, sidebar, main) for any role.
   Usage: const main = await LC.layout.mount({ role:'parent', page:'dashboard' }); */
(function () {
  const { esc, modal, submitForm } = LC.ui;
  const ROOT = document.body.dataset.root || '';
  const initials = me => ((me.first_name || '?')[0] + (me.last_name || '')[0] || '').toUpperCase();
  const ROLE_TAG = { doctor: ['Doctor', 'role-doctor'], admin: ['Admin', 'role-admin'] };

  function navLinks(items, page, cls) {
    return items.map(n => `<a href="${ROOT + n.href}" class="${n.key === page ? 'on' : ''}" ${n.key === page ? 'aria-current="page"' : ''}>${cls ? `<span class="nav-ic"><i data-icon="${n.icon}"></i></span>` : ''}${esc(n.label)}</a>`).join('');
  }

  async function mount({ role, page }) {
    const me = await LC.auth.requireRole(role);
    if (!me) return null;
    const items = LC_NAV[role], tag = ROLE_TAG[role];
    const name = [me.first_name, me.last_name].filter(Boolean).join(' ') || me.email || 'Account';
    document.getElementById('app').innerHTML = `
      ${LC.mock.active ? '<div class="mock-banner" role="note">Development mock data (' + esc(LC.mock.scenario) + '). Not real patient information.</div>' : ''}
      <header class="topbar">
        <a class="brand" href="${ROOT + items[0].href}"><img src="${ROOT}assets/images/logo/logo.png" alt="">LittleCare</a>
        ${tag ? `<span class="role-tag ${tag[1]}">${tag[0]}</span>` : ''}
        <button class="menu-btn" aria-label="Menu" aria-controls="main-nav"></button>
        <nav class="nav" id="main-nav" aria-label="Main">${navLinks(items, page)}</nav>
        <div class="top-actions">
          ${role === 'parent' ? `<form class="search" role="search" style="width:210px" data-live id="top-search"><input name="q" placeholder="Search doctors..." aria-label="Search doctors"></form>` : ''}
          <details class="switch bell"><summary class="icon-btn" aria-label="Notifications"><i data-icon="bell"></i><span class="dot" hidden></span></summary><div class="menu notif" id="notif-menu"><div class="muted small pad">Loading…</div></div></details>
          <details class="switch"><summary class="userchip" aria-label="Account menu"><span class="avatar">${esc(initials(me))}</span>${esc(me.first_name || 'Account')} <i data-icon="chevron-down"></i></summary>
            <div class="menu"><div class="who"><b>${esc(name)}</b><span class="muted small">${esc(me.email || '')}</span></div>
              <button type="button" data-act="settings"><i data-icon="gear"></i> Account settings</button>
              <button type="button" data-act="logout"><i data-icon="right-from-bracket"></i> Sign out</button></div></details>
        </div>
      </header>
      <div class="shell">
        <aside class="sidebar" aria-label="Sidebar">${navLinks(items, page, true)}<img class="mascot" src="${ROOT}assets/images/illustrations/bear.png" alt=""></aside>
        <main class="main" id="main" tabindex="-1"></main>
      </div>`;
    hydrateIcons(document.getElementById('app'));
    const nav = document.querySelector('.menu-btn'); nav.innerHTML = icon('bars');
    nav.addEventListener('click', () => { const n = document.getElementById('main-nav'); n.classList.toggle('open'); nav.setAttribute('aria-expanded', n.classList.contains('open')); });

    const notice = sessionStorage.getItem('lc_notice');
    if (notice) { sessionStorage.removeItem('lc_notice'); toast(notice, 'info'); }

    document.querySelector('[data-act=logout]').onclick = () => LC.auth.logout();
    document.querySelector('[data-act=settings]').onclick = () => { document.querySelectorAll('details.switch[open]').forEach(d => d.removeAttribute('open')); settings(me); };
    const search = document.getElementById('top-search');
    if (search) search.addEventListener('submit', e => { e.preventDefault(); location.href = ROOT + 'parent/find-doctors.html?q=' + encodeURIComponent(search.q.value); });
    notifications();
    return document.getElementById('main');
  }

  function settings(me) {
    const m = modal('Account settings', `<form class="stack" novalidate>
      <div class="field"><label for="s-fn">First name</label><input id="s-fn" class="in" name="first_name" value="${esc(me.first_name)}" required></div>
      <div class="field"><label for="s-ln">Last name</label><input id="s-ln" class="in" name="last_name" value="${esc(me.last_name)}" required></div>
      <div class="field"><label for="s-mo">Mobile number</label><input id="s-mo" class="in" name="mobile" value="${esc(me.mobile)}" inputmode="tel"></div>
      <div class="field"><label>Email</label><input class="in" value="${esc(me.email)}" disabled></div>
      <div class="modal-actions"><button type="button" class="btn ghost" data-close>Cancel</button><button class="btn primary" type="submit">Save changes</button></div></form>`);
    submitForm(m.el.querySelector('form'), async v => {
      await LC.api.patch('/me', { first_name: v.first_name.trim(), last_name: v.last_name.trim(), mobile: v.mobile.trim() || undefined });
      m.close(); toast('Account updated.'); setTimeout(() => location.reload(), 600);
    });
  }

  async function notifications() {
    const menu = document.getElementById('notif-menu'), dot = document.querySelector('.bell .dot');
    try {
      const r = await LC.api.get('/notifications', { page_size: 8 });
      const list = r.data || [], unread = (r.meta && r.meta.unread_count) || 0;
      dot.hidden = !unread;
      menu.innerHTML = list.length
        ? `<div class="notif-head"><b>Notifications</b><button type="button" class="link" data-readall>Mark all read</button></div>` + list.map(n =>
          `<div class="notif-item ${n.read_at ? '' : 'new'}"><b>${esc(n.title)}</b><span>${esc(n.body)}</span><span class="muted small">${esc(LC.ui.fmtDate(n.created_at))}</span></div>`).join('')
        : '<div class="muted small pad">You’re all caught up.</div>';
      menu.querySelector('[data-readall]')?.addEventListener('click', async () => {
        try { await LC.api.post('/notifications/read-all'); dot.hidden = true; menu.querySelectorAll('.new').forEach(x => x.classList.remove('new')); } catch (e) { toast(e.message, 'error'); }
      });
    } catch (e) { menu.innerHTML = `<div class="muted small pad">${esc(e.code === 'DRY_RUN' ? 'Notifications unavailable until the database is connected.' : 'Could not load notifications.')}</div>`; }
  }
  window.LC.layout = { mount };
})();
