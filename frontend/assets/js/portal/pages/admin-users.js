(async function () {
  const { esc, empty, fmtDate } = LC.ui, K = LC.kit, S = LC.svc;
  const main = await LC.layout.mount({ role: 'admin', page: 'users' }); if (!main) return;
  let rows = [];
  main.innerHTML = K.pageHead('Users', 'Registered parent accounts.') + `<form class="toolbar" data-live role="search"><input class="in grow" id="q" placeholder="Search name or email…" aria-label="Search users">
    <select class="in" id="st" aria-label="Status"><option value="">All statuses</option><option value="active">Active</option><option value="suspended">Suspended</option></select></form><div class="card" id="body"></div>`;
  const body = main.querySelector('#body'), q = main.querySelector('#q'), st = main.querySelector('#st');
  main.querySelector('form').addEventListener('submit', e => e.preventDefault());
  const draw = () => K.load(body, async () => {
    const r = await S.admin.users({ q: q.value.trim(), status: st.value, page_size: 50 }); rows = r.data || [];
    setTimeout(() => body.querySelectorAll('[data-i]').forEach(b => b.onclick = async () => {
      const u = rows[+b.dataset.i];
      if (b.dataset.a === 'suspend') { const reason = await K.ask('Deactivate account', 'Reason (required)', { required: true, okLabel: 'Deactivate', danger: true }); if (reason && await K.act(() => S.admin.suspend(u.id, reason), 'Account deactivated.')) draw(); }
      else if (await K.confirm('Activate account', 'Reactivate ' + u.name + '?', 'Activate') && await K.act(() => S.admin.reactivate(u.id), 'Account activated.')) draw();
    }), 0);
    if (!rows.length) return empty('users', 'No parent accounts match.');
    return K.table([{ h: 'Name', f: r => `<b>${esc(r.name)}</b><div class="muted small">${esc(r.email)}</div>` }, { h: 'Babies', f: r => esc(r.children_count ?? 0) }, { h: 'Registered', f: r => esc(fmtDate(r.registered_at)) },
      { h: 'Last active', f: r => esc(r.last_active_at ? fmtDate(r.last_active_at) : '—') }, { h: 'Status', f: r => K.statusPill(r.status) },
      { h: '', f: r => { const i = rows.indexOf(r); return r.status === 'suspended' ? `<button class="btn ghost sm" data-a="react" data-i="${i}">Activate</button>` : `<button class="btn ghost sm" data-a="suspend" data-i="${i}">Deactivate</button>`; } }], rows);
  });
  q.addEventListener('input', K.debounce(draw, 350)); st.addEventListener('change', draw); draw();
})();
